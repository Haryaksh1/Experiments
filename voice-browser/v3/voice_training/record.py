"""Hands-free recording of one session in your own voice.

    python record.py train1          (then train2, then test)
    python record.py train1 --redo 4,17   re-record just those sentences

A sentence appears, you hear a beep, you read it and stop talking. The clip saves itself after a
pause and the next sentence appears on its own. No keys needed. Ctrl+C stops safely, and running
the same session again continues where it stopped.
Clips go to data/<session>/NNN.wav (16 kHz) with manifest.jsonl recording what was said.
"""
import argparse
import json
import os
import queue
import sys
import time
import wave

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import assistant as A  # noqa: E402  the app's own VAD endpointer, so clips are cut exactly like live use
from prompts import SESSIONS  # noqa: E402

A.END_SILENCE_MS = 1500     # people pause after "search for", so wait longer than the live app does
NO_SPEECH_TIMEOUT_S = 10
MAX_TRIES = 3


def save_wav(path, audio):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(A.SAMPLE_RATE)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())


def listen(endpointer, sd):
    """One utterance from the microphone, or None if nothing was said in time."""
    frames = queue.Queue()
    endpointer.reset()
    with sd.InputStream(samplerate=A.SAMPLE_RATE, channels=1, dtype="float32", blocksize=A.FRAME,
                        callback=lambda d, n, t, s: frames.put(d[:, 0].copy())):
        start = time.time()
        while True:
            audio = endpointer.feed(frames.get())
            if audio is not None:
                return audio
            if not endpointer.frames and time.time() - start > NO_SPEECH_TIMEOUT_S:
                return None


def plausible(audio, text):
    """Rough check that the clip is the whole sentence. Speech time excludes the pre-roll and the
    trailing pause the endpointer keeps. Allows fast speech (0.17 s a word) up to slow (0.9 s a word)."""
    secs = len(audio) / A.SAMPLE_RATE - (A.END_SILENCE_MS + A.PRE_ROLL_MS) / 1000
    n = len(text.split())
    if secs < 0.17 * n:
        return "sounded cut off"
    if secs > 0.9 * n + 2.5:
        return "was much longer than the sentence"
    return None


def main():
    import sounddevice as sd
    from silero_vad import load_silero_vad

    ap = argparse.ArgumentParser()
    ap.add_argument("session", choices=list(SESSIONS))
    ap.add_argument("--redo", default="", help="comma separated sentence numbers to re-record")
    args = ap.parse_args()

    items = SESSIONS[args.session]
    out_dir = os.path.join("data", args.session)
    os.makedirs(out_dir, exist_ok=True)
    manifest = os.path.join(out_dir, "manifest.jsonl")
    done = {}
    if os.path.exists(manifest):
        for line in open(manifest, encoding="utf-8"):
            d = json.loads(line)
            done[d["index"]] = d

    def write_manifest():
        with open(manifest, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(done[i], ensure_ascii=False) + "\n" for i in sorted(done))

    if args.redo:
        todo = [int(x) - 1 for x in args.redo.split(",")]
    else:
        todo = [i for i in range(len(items)) if i not in done]

    print(f"\nMicrophone: {sd.query_devices(kind='input')['name']}")
    print(f"Session '{args.session}': {len(todo)} sentences to record.")
    print("Read each sentence after the beep, then pause. It moves on by itself. Ctrl+C stops.\n")
    endpointer = A.Endpointer(load_silero_vad())
    time.sleep(2)

    try:
        for i in todo:
            category, text = items[i]
            for attempt in range(1, MAX_TRIES + 1):
                print("=" * 64)
                print(f"  [{i + 1}/{len(items)}]  SAY:\n")
                print(f"      {text}\n")
                print("=" * 64)
                time.sleep(1.2)  # time to read it before the beep
                A.beep()
                print("  listening...", flush=True)
                audio = listen(endpointer, sd)
                if audio is None:
                    print("  Didn't hear anything. Same sentence again.\n")
                    continue
                problem = plausible(audio, text)
                if problem and attempt < MAX_TRIES:
                    print(f"  That {problem}. Please say it once more.\n")
                    continue
                name = f"{i:03d}.wav"
                save_wav(os.path.join(out_dir, name), audio)
                done[i] = {"index": i, "file": name, "text": text, "category": category,
                           "seconds": round(len(audio) / A.SAMPLE_RATE, 2), "flag": problem}
                write_manifest()
                print(f"  saved ({len(audio) / A.SAMPLE_RATE:.1f} s)\n")
                time.sleep(0.6)
                break
    except KeyboardInterrupt:
        print("\nStopped. Run the same command again to continue.")
    print(f"\nSession '{args.session}': {len(done)} of {len(items)} sentences recorded.")


if __name__ == "__main__":
    main()
