"""Check a recorded session: transcribe every clip with stock Whisper and flag clips whose audio
seems to be a different sentence (shifted reading) or cut off, so they can be re-recorded.
Mishearings of names are expected and are NOT flagged, they are what training fixes.

    python review.py train2
    python review.py train1 --only 1,6,7
"""
import argparse
import json
import os
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import assistant as A  # noqa: E402
from evaluate import edit_distance, words  # noqa: E402
from prompts import SESSIONS  # noqa: E402


def main():
    import whisper

    ap = argparse.ArgumentParser()
    ap.add_argument("session", choices=list(SESSIONS))
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    items = SESSIONS[args.session]
    only = {int(x) - 1 for x in args.only.split(",") if x}
    model = whisper.load_model("base")
    suspects = []
    for line in open(os.path.join("data", args.session, "manifest.jsonl"), encoding="utf-8"):
        d = json.loads(line)
        if only and d["index"] not in only:
            continue
        with wave.open(os.path.join("data", args.session, d["file"])) as w:
            audio = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        heard = model.transcribe(audio, fp16=False, language="en", initial_prompt=A.WHISPER_HINT)["text"].strip()
        score = lambda t: edit_distance(words(t), words(heard)) / max(1, len(words(t)))
        own = score(d["text"])
        best = min(range(len(items)), key=lambda i: score(items[i][1]))
        shifted = best != d["index"] and score(items[best][1]) < own - 0.3
        short = len(words(heard)) < 0.5 * len(words(d["text"]))
        tag = "SHIFTED?" if shifted else "SHORT?" if short else "ok" if own == 0 else "misheard"
        if shifted or short:
            suspects.append(d["index"] + 1)
        print(f"{d['index'] + 1:>3} {tag:<9} said: {d['text']}   heard: {heard}")
    print("\nre-record:", ",".join(map(str, suspects)) if suspects else "nothing")


if __name__ == "__main__":
    main()
