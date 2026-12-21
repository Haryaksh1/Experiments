"""VoiceBrowser desktop app. A window with two choices, Start (general voice model) and
Customize to my voice (trained on the person's own recordings, with a one time training wizard)."""
import json
import multiprocessing
import os
import queue
import shutil
import sys
import threading

HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
if not getattr(sys, "frozen", False):  # the installed app has these modules bundled
    sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "..", "voice_training")]

if sys.platform == "darwin":
    DATA = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "VoiceBrowser")
else:
    DATA = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "VoiceBrowser")
os.makedirs(DATA, exist_ok=True)
if sys.stdout is None or getattr(sys, "frozen", False):
    # A windowed app has no console, and Whisper's download progress bar writes to one
    sys.stdout = sys.stderr = open(os.path.join(DATA, "log.txt"), "a", encoding="utf-8", buffering=1)
import faulthandler  # noqa: E402
faulthandler.enable(sys.stderr)  # a crash leaves its traceback in the log
if os.environ.get("VOICEBROWSER_DEBUG"):  # seconds: dump every thread's stack that often, to find a hang
    faulthandler.dump_traceback_later(int(os.environ["VOICEBROWSER_DEBUG"]), repeat=True, file=sys.stderr)

import webview  # noqa: E402

import assistant as A  # noqa: E402
import record  # noqa: E402
import train  # noqa: E402
from prompts import SESSIONS  # noqa: E402

# 30 of the 45 lines, about 3 minutes of talking. Picked for the widest spread of sounds with every kind of
# line kept (commands, free speech, names). In tests 20, 30 and 45 lines scored about the same.
SENTENCES = [SESSIONS["train1"][i] for i in (0, 2, 4, 6, 7, 8, 9, 10, 11, 12, 13, 16, 18, 20, 21, 22, 23, 24, 25, 28,
                                              30, 31, 32, 33, 34, 35, 37, 38, 42, 43)]
RECORDINGS = os.path.join(DATA, "recordings")
VOICE_MODEL = os.path.join(DATA, "my-voice.pt")  # the app runs the 8-bit copy, my-voice-fast, and deletes this
VOICE_FAST = os.path.join(DATA, "my-voice-fast")
GENERAL_MODEL = "small"


def _customize(events):
    """Trains on the recordings and saves the 8-bit voice model. Runs in a child process, see Api._record_then_train."""
    emit = lambda event, text="", **data: events.put((event, text, data))
    try:
        cache = os.path.join(DATA, "cache")
        out = train.train([RECORDINGS], VOICE_MODEL + ".new", base=GENERAL_MODEL, epochs=6, lr=1e-5, batch=4,
                          cache_dir=cache, emit=emit)
        shutil.rmtree(cache, ignore_errors=True)  # the cached features take about half a gigabyte
        if out is None:
            emit("train_failed")
            return
        os.replace(out, VOICE_MODEL)
        train.export_fast(VOICE_MODEL, VOICE_FAST)
        os.remove(VOICE_MODEL)  # about 1 GB, the fast copy is a quarter of that
        emit("trained")
    except Exception as e:
        emit("error", f"Something went wrong: {e}")


class Api:
    """Every public method here can be called from the page as window.pywebview.api.<name>()."""

    def __init__(self):
        self._window = None
        self._state = {"on": False, "quit": False, "model": None}
        self._engine = None  # one engine thread for the app's life: Stop only pauses it, so Start again is instant
        self._active = False
        self._stop_recording = threading.Event()
        self._busy = False

    def emit(self, event, text="", **data):
        print(text or event)
        if self._window:
            self._window.evaluate_js(f"onEvent({json.dumps({'event': event, 'text': text, **data}, default=str)})")

    def status(self):
        return {"trained": os.path.isdir(VOICE_FAST) or os.path.exists(VOICE_MODEL),
                "recorded": len(record.load_manifest(RECORDINGS)),
                "total": len(SENTENCES)}

    def start(self, personal):
        self._state.update(model=VOICE_MODEL if personal else GENERAL_MODEL, on=True)
        self._active = True
        if self._engine is None or not self._engine.is_alive():
            self._engine = threading.Thread(target=self._run, args=(self._state["model"],), daemon=True)
            self._engine.start()

    def _run(self, model):
        try:
            A.run_assistant(self._state, self.emit, model)
        except Exception as e:
            self.emit("error", f"Something went wrong: {e}")
        self._active = False
        self.emit("stopped")

    def toggle(self):
        if not self._active:
            return False
        self._state["on"] = not self._state["on"]
        if self._state["on"]:
            A.beep()
        return self._state["on"]

    def stop(self):
        """Pauses and goes home. The browser and models stay loaded until the app closes."""
        self._state["on"] = False
        self._active = False

    def record(self):
        """Records the sentences not yet recorded, then trains and starts. Pausing keeps what was said."""
        if self._busy:
            return
        self._busy = True
        self._stop_recording.clear()
        threading.Thread(target=self._record_then_train, daemon=True).start()

    def pause_recording(self):
        self._stop_recording.set()

    def retrain(self):
        shutil.rmtree(RECORDINGS, ignore_errors=True)

    def _record_then_train(self):
        try:
            done = record.record(SENTENCES, RECORDINGS, emit=self.emit, stop=self._stop_recording)
            if done < len(SENTENCES):
                self.emit("paused", done=done, total=len(SENTENCES))
                return
            self.emit("training")
            # Training needs a few GB, so it runs in its own process: when that ends, Windows gets it all back
            events = multiprocessing.Queue()
            child = multiprocessing.Process(target=_customize, args=(events,), daemon=True)
            child.start()
            while child.is_alive() or not events.empty():
                try:
                    event, text, data = events.get(timeout=1)
                except queue.Empty:
                    continue
                self.emit(event, text, **data)
                if event in ("trained", "train_failed"):
                    break
            else:
                raise RuntimeError("training stopped unexpectedly")
            child.join()
        except Exception as e:
            self.emit("error", f"Something went wrong: {e}")
            self.emit("paused", done=len(record.load_manifest(RECORDINGS)), total=len(SENTENCES))
        finally:
            self._busy = False


def main():
    api = Api()
    api._window = webview.create_window("VoiceBrowser", os.path.join(HERE, "ui.html"), js_api=api,
                                       width=520, height=680, min_size=(420, 560))

    try:  # F8 toggles listening on Windows. macOS blocks global hotkeys for normal apps, so there the button does it
        import keyboard
        keyboard.add_hotkey("f8", api.toggle)
    except Exception:
        pass
    api._window.events.closed += api.stop
    webview.start()


if __name__ == "__main__":
    multiprocessing.freeze_support()  # the installed app starts the training process from its own exe
    main()
