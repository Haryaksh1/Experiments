"""Old pipeline (fixed 5 s clips, rule parser) vs new (Silero VAD endpointing, rules + local LLM planner).

Each command is placed in a simulated microphone stream with a random amount of silence before it,
the way real speech arrives, then cut into pieces by each method and transcribed by the same Whisper.

    python benchmark.py

Audio comes from bench_audio/NN.wav. Missing files are generated with Windows text to speech.
Record your own voice over them (16 kHz mono WAV, same names) for a more realistic run.
"""
import os
import random
import re
import subprocess
import time
import wave

import numpy as np

import assistant as A

# (spoken command, expected steps). For text arguments, every expected word must appear in the result.
TESTS = [
    ("search for machine learning", [("search", "machine learning")]),
    ("open youtube", [("open", "youtube")]),
    ("scroll down", [("scroll", "down")]),
    ("go back", [("back", None)]),
    ("open the second result", [("result", 2)]),
    ("close the tab", [("close_tab", None)]),
    ("refresh the page", [("refresh", None)]),
    ("open a new tab and search for white sky", [("new_tab", None), ("search", "white sky")]),
    ("go to wikipedia dot org", [("open", "wikipedia")]),
    ("open the browser and search for the latest news about the indian cricket team",
     [("search", "news indian cricket team")]),
    ("can you please search for the best restaurants near connaught place in new delhi",
     [("search", "restaurants connaught place delhi")]),
    ("search for how to make masala chai at home with ginger and cardamom",
     [("search", "masala chai ginger cardamom")]),
    ("please search for the weather forecast for bangalore this weekend",
     [("search", "weather bangalore weekend")]),
    ("scroll up a little bit so I can read the heading again", [("scroll", "up")]),
    ("show me some cute cat videos on youtube", [("search", "cat videos")]),
    ("I want to read about black holes", [("search", "black holes")]),
    ("find the best laptop under fifty thousand rupees and open the second result",
     [("search", "laptop"), ("result", 2)]),
    ("could you make the page go up a little", [("scroll", "up")]),
    ("what is the weather like in mumbai today", [("search", "weather mumbai")]),
    ("I need directions to the nearest metro station", [("search", "directions metro station")]),
    ("thank you so much", []),
]
OLD_WINDOW_S = 5      # the old app recorded fixed 5 s clips
OLD_PEAK_GATE = 0.02  # and skipped clips whose loudest sample was below this
AUDIO_DIR = "bench_audio"


def tts(text, path):
    """Windows text to speech straight to a 16 kHz mono WAV."""
    ps = ("Add-Type -AssemblyName System.Speech; "
          "$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, "
          "[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono); "
          "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          f"$s.SetOutputToWaveFile('{os.path.abspath(path)}', $f); $s.Speak('{text}'); $s.Dispose()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


def load(path):
    with wave.open(path) as w:
        assert w.getframerate() == A.SAMPLE_RATE and w.getnchannels() == 1, f"{path} must be 16 kHz mono"
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def matches(got, expected):
    if len(got) != len(expected):
        return False
    for (ga, garg), (ea, earg) in zip(got, expected):
        if ga != ea:
            return False
        if isinstance(earg, str):
            if not all(word in str(garg).lower() for word in earg.split()):
                return False
        elif garg != earg:
            return False
    return True


def word_recall(spoken, heard):
    """Share of the spoken words that made it into the transcripts (catches cut off sentences)."""
    words = re.findall(r"[a-z]+", spoken.lower())
    got = set(re.findall(r"[a-z]+", heard.lower()))
    return sum(w in got for w in words) / len(words)


def main():
    import whisper
    from silero_vad import load_silero_vad

    os.makedirs(AUDIO_DIR, exist_ok=True)
    clips = []
    for i, (text, _) in enumerate(TESTS):
        path = os.path.join(AUDIO_DIR, f"{i:02d}.wav")
        if not os.path.exists(path):
            tts(text, path)
        clips.append(load(path))

    model = whisper.load_model(A.WHISPER_MODEL)
    endpointer = A.Endpointer(load_silero_vad())
    A.plan_with_llm("open youtube")  # load the planner model once so the first test isn't charged for it

    def transcribe(audio):
        start = time.perf_counter()
        text = model.transcribe(audio, fp16=False, language="en", initial_prompt=A.WHISPER_HINT)["text"].strip()
        return text, time.perf_counter() - start

    rng = random.Random(0)
    rows = []
    for (spoken, expected), clip in zip(TESTS, clips):
        lead = rng.uniform(0.2, 4.0)  # the user starts talking at a random moment
        n_lead = int(lead * A.SAMPLE_RATE)
        stream = np.concatenate([np.zeros(n_lead, np.float32), clip, np.zeros(int(2.5 * A.SAMPLE_RATE), np.float32)])
        stream += np.random.default_rng(len(rows)).normal(0, 0.003, stream.size).astype(np.float32)  # room hiss
        speech_end = (n_lead + clip.size) / A.SAMPLE_RATE

        # Old: back to back 5 s clips, peak gate, rules only. Latency = wait for the clip to end + Whisper.
        win = OLD_WINDOW_S * A.SAMPLE_RATE
        old_steps, old_heard, old_latency = [], [], None
        for k in range(0, stream.size, win):
            chunk = stream[k:k + win]
            if np.abs(chunk).max() < OLD_PEAK_GATE:
                continue
            text, secs = transcribe(chunk)
            old_heard.append(text)
            old_steps += A.parse_steps(text)
            clip_end = min(k + win, stream.size) / A.SAMPLE_RATE
            if clip_end >= speech_end and old_latency is None:
                old_latency = clip_end - speech_end + secs

        # New: VAD endpointing, rules first, LLM planner only if the rules find nothing.
        endpointer.reset()
        new_steps, rule_steps, new_heard, new_latency, rules_latency, used_llm = [], [], [], None, None, False
        for k in range(0, stream.size - A.FRAME + 1, A.FRAME):
            utterance = endpointer.feed(stream[k:k + A.FRAME])
            if utterance is None:
                continue
            emitted = (k + A.FRAME) / A.SAMPLE_RATE
            text, secs = transcribe(utterance)
            new_heard.append(text)
            steps = A.parse_steps(text)
            rule_steps += steps
            if rules_latency is None and emitted >= speech_end:
                rules_latency = emitted - speech_end + secs
            if not steps and text:
                start = time.perf_counter()
                steps = A.plan_with_llm(text)
                secs += time.perf_counter() - start
                used_llm = used_llm or bool(steps)
            new_steps += steps
            if new_latency is None and emitted >= speech_end:
                new_latency = emitted - speech_end + secs

        rows.append(dict(spoken=spoken, lead=lead,
                         old_ok=matches(old_steps, expected), rules_ok=matches(rule_steps, expected),
                         new_ok=matches(new_steps, expected), used_llm=used_llm,
                         old_recall=word_recall(spoken, " ".join(old_heard)),
                         new_recall=word_recall(spoken, " ".join(new_heard)),
                         old_latency=old_latency, new_latency=new_latency, rules_latency=rules_latency,
                         old_heard=" | ".join(old_heard), new_heard=" | ".join(new_heard),
                         old_steps=old_steps, new_steps=new_steps))
        r = rows[-1]
        print(f"{'OK ' if r['old_ok'] else 'BAD'} -> {'OK ' if r['new_ok'] else 'BAD'}  {spoken}")
    report(rows)


def report(rows):
    n = len(rows)
    mean = lambda xs: sum(xs) / len(xs) if xs else float("nan")
    lat = lambda key, rs=rows: mean([r[key] for r in rs if r[key] is not None])
    llm_rows = [r for r in rows if r["used_llm"]]
    summary = [
        ("Commands executed correctly", f"{sum(r['old_ok'] for r in rows)}/{n}",
         f"{sum(r['rules_ok'] for r in rows)}/{n}", f"{sum(r['new_ok'] for r in rows)}/{n}"),
        ("Spoken words captured", f"{mean([r['old_recall'] for r in rows]):.0%}",
         f"{mean([r['new_recall'] for r in rows]):.0%}", f"{mean([r['new_recall'] for r in rows]):.0%}"),
        ("Mean delay, end of speech to action decided", f"{lat('old_latency'):.1f} s",
         f"{lat('rules_latency'):.1f} s", f"{lat('new_latency'):.1f} s"),
        (f"Mean delay on the {len(llm_rows)} commands the LLM planned", f"{lat('old_latency', llm_rows):.1f} s",
         "", f"{lat('new_latency', llm_rows):.1f} s"),
    ]
    lines = ["# Benchmark results", "",
             f"{n} commands, Whisper `{A.WHISPER_MODEL}`, planner `{A.PLANNER_MODEL}`, CPU only.", "",
             "| Metric | Old (5 s clips, rules) | New VAD, rules only | New VAD, rules + LLM |",
             "|---|---|---|---|"]
    lines += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in summary]
    lines += ["", "| Command | Old | New | Old heard | New heard | New steps |", "|---|---|---|---|---|---|"]
    for r in rows:
        tag = " (LLM)" if r["used_llm"] else ""
        lines.append(f"| {r['spoken']} | {'✅' if r['old_ok'] else '❌'} | {'✅' if r['new_ok'] else '❌'}{tag} "
                     f"| {r['old_heard']} | {r['new_heard']} | {r['new_steps']} |")
    open("bench_results.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines[:10]))
    print("\nFull table written to bench_results.md")


if __name__ == "__main__":
    main()
