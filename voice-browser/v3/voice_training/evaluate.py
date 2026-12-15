"""Compare speech models on your held-out test session.

    python evaluate.py                                   stock base vs models/whisper-base-me.pt
    python evaluate.py --models base small models/whisper-base-me.pt

Reports, per model: word error rate (WER, share of words wrong) overall and per category, how
often the browser command comes out the same as from the written sentence, and WER on the 21
general benchmark clips, which catches a model that learned my voice but forgot ordinary English.
Writes results.md.
"""
import argparse
import json
import os
import re
import sys
import time
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import assistant as A  # noqa: E402


def words(s):
    s = s.lower().replace("'", "").replace("-", " ")
    s = re.sub(r"(\d),(\d)", r"\1\2", s)                  # 50,000 -> 50000
    s = re.sub(r"(?<=[a-z])\.(?=[a-z])", " dot ", s)       # google.com -> google dot com
    return re.sub(r"[^\w\s]", " ", s).split()


def edit_distance(a, b):
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, d[0] = d[0], i
        for j, y in enumerate(b, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (x != y))
    return d[len(b)]


def steps(text):
    return [(a, " ".join(words(str(g))) if isinstance(g, str) else g) for a, g in A.parse_steps(text)]


def load(path):
    with wave.open(path) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def main():
    import whisper

    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["base", "models/whisper-base-me.pt"])
    ap.add_argument("--session", default="test")
    args = ap.parse_args()

    test = [json.loads(line) for line in open(os.path.join("data", args.session, "manifest.jsonl"), encoding="utf-8")]
    test = [(load(os.path.join("data", args.session, d["file"])), d["text"], d["category"]) for d in test if d.get("file")]
    sys.path.insert(0, os.path.join(HERE, ".."))
    from benchmark import TESTS
    bench_dir = os.path.join(HERE, "..", "bench_audio")
    general = [(load(os.path.join(bench_dir, f"{i:02d}.wav")), t) for i, (t, _) in enumerate(TESTS)] \
        if os.path.exists(os.path.join(bench_dir, "00.wav")) else []
    if not general:
        print("No ../bench_audio clips (run python ../benchmark.py once to make them), skipping the general English check.")

    results, detail = {}, {}
    for name in args.models:
        if name.endswith(".pt") and not os.path.exists(name):
            print(f"skipping {name}, not trained yet")
            continue
        print(f"\n== {name} ==")
        model = whisper.load_model(name, device="cpu")
        hear = lambda audio: model.transcribe(audio, fp16=False, language="en", initial_prompt=A.WHISPER_HINT)["text"].strip()
        errs, totals, cmd_ok, cmd_n, rows = {}, {}, 0, 0, []
        start = time.perf_counter()
        for audio, ref, cat in test:
            hyp = hear(audio)
            e, n = edit_distance(words(ref), words(hyp)), len(words(ref))
            for key in (cat, "all"):
                errs[key] = errs.get(key, 0) + e
                totals[key] = totals.get(key, 0) + n
            want = steps(ref)
            if want:
                cmd_n += 1
                cmd_ok += steps(hyp) == want
            rows.append((cat, ref, hyp, e))
            print(f"  {'ok ' if e == 0 else f'{e} x'}  {ref}  ->  {hyp}")
        secs_per_clip = (time.perf_counter() - start) / len(test)
        g_err = sum(edit_distance(words(t), words(hear(a))) for a, t in general)
        g_tot = sum(len(words(t)) for _, t in general) or 1
        results[name] = {
            "WER all": errs["all"] / totals["all"],
            **{f"WER {c}": errs[c] / totals[c] for c in sorted(totals) if c != "all"},
            "commands right": f"{cmd_ok}/{cmd_n}",
            "sentences exactly right": f"{sum(r[3] == 0 for r in rows)}/{len(rows)}",
            "WER general English (21 clips)": g_err / g_tot if general else "not run",
            "seconds to transcribe one clip (CPU)": f"{secs_per_clip:.1f} s",
        }
        detail[name] = rows

    names = list(results)
    metrics = list(next(iter(results.values())))
    fmt = lambda v: f"{v:.1%}" if isinstance(v, float) else v
    lines = [f"# Speech model comparison on session '{args.session}' ({len(test)} clips never used in training)", "",
             "| Metric | " + " | ".join(f"`{n}`" for n in names) + " |", "|---|" + "---|" * len(names)]
    lines += [f"| {m} | " + " | ".join(fmt(results[n][m]) for n in names) + " |" for m in metrics]
    lines += ["", "Lower WER is better. Commands right counts sentences the rule parser turns into a browser action.", ""]
    for n in names:
        lines += [f"## `{n}`", "", "| Category | Said | Heard | Word errors |", "|---|---|---|---|"]
        lines += [f"| {c} | {r} | {h} | {e} |" for c, r, h, e in detail[n]]
        lines.append("")
    open("results.md", "w", encoding="utf-8").write("\n".join(lines))
    print("\n" + "\n".join(lines[:4 + len(metrics)]))
    print("\nFull per-sentence table in results.md")


if __name__ == "__main__":
    main()
