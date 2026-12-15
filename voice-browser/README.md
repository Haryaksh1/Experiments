# Voice Browser

Talk to your browser. Speech recognition, intent parsing and browser control, all running on a laptop. No cloud, no API keys, nothing leaves the machine.

[![Watch the 40 second video](demo.png)](demo.mp4)

▶ [Watch the 40 second video](demo.mp4). What it is, how to run it, and how to train it on your own voice.

It comes in three versions. Each one exists because the previous one failed in a specific, measurable way, and the third is a speech model fine tuned on my own voice.

📖 The story of version 1 is on Medium, [Hey Browser, Do This.](https://medium.com/@haryakshbhardwaj/is-speech-recognition-still-the-hard-part-of-a-voice-controlled-browser-82067c75daad)

## The three versions

| Version | What it adds | Why it exists | Folder |
|---|---|---|---|
| **v1** | Whisper `base` speech to text, a rule based command parser and Playwright browser control | The first working version. It proved the pipeline, and showed that listening in fixed 5 second clips cuts sentences in half | [v1](v1/) |
| **v2** | Silero VAD listens continuously and a short pause ends a command. A small local LLM (Qwen2.5 1.5B through Ollama) plans sentences the rules cannot read, and every step it suggests is checked before it runs | v1 could not follow natural sentences like "find the best laptop under 50000 and open the second result" | [v2](v2/) |
| **v3** | Whisper `small` fine tuned on my own voice, plus speed fixes (warm up at start, no slow retries) and multi step commands | v2 followed commands well but still misheard my accent, Indian names and site names | [v3](v3/) |

## Results

**v1 against v2.** 21 test commands spoken by a text to speech voice, each after a random pause, Whisper `base` for both.

| | v1 method | v2 |
|---|---|---|
| Commands executed correctly | 12 of 21 | **18 of 21** |

**Stock Whisper against v3.** 46 of my own spoken sentences that were never used in training.

| | Stock Whisper `base` (v1, v2) | Whisper `small` trained on my voice (v3) |
|---|---|---|
| Words wrong in browser commands | 61.5% | **14.1%** |
| Words wrong in all sentences | 50.4% | **25.4%** |
| Words wrong in Indian names and places | 76.5% | **50.6%** |
| Sentences transcribed exactly right | 9 of 46 | **20 of 46** |
| Words wrong on a standard synthetic voice, to check nothing broke | 2.6% | 1.9% |

In the full app, v3 transcribes a command in about 2 seconds on a laptop CPU. The training data was 135 short clips, about 8 minutes of audio. Training took 23 minutes on the CPU. Per sentence results are in [v3/voice_training/results.md](v3/voice_training/results.md).

Honest limits. v3 is trained on one speaker and tested on 46 sentences. Indian names are still about half wrong. Whisper `small` keeps a laptop CPU busy for a moment on every command. It controls a browser, not the whole computer.

## Try it (v2, no training needed)

Tested on Windows 11 with Python 3.12.

```bash
git clone https://github.com/Haryaksh1/Experiments
cd Experiments/voice-browser/v2
pip install -r requirements.txt
playwright install chromium
python assistant.py
```

Press **F8** to start listening, then just talk. A short pause ends each command. **ESC** quits.

For free form sentences, install [Ollama](https://ollama.com) and pull the planner model. Without it, the rules still work.

```bash
ollama pull qwen2.5:1.5b
```

### What you can say

| Say | Does |
|---|---|
| `search for <anything>` | DuckDuckGo search |
| `open youtube`, `go to github.com` | Opens the site |
| `open the second result` | Opens that search result |
| `click on login` | Clicks the matching link or button |
| `scroll down`, `go to the bottom of the page` | Scrolls |
| `go back`, `go forward`, `refresh` | Navigation |
| `find the history of mysore palace and open the first result` | Several steps in one sentence |
| `open a new tab and search for cricket` | Opens a tab, then searches |
| `what's the weather in bangalore today`, `can you take me to the bbc website` | Free form, planned by the local LLM |

## Train it on your own voice

About 15 minutes of reading 136 short sentences aloud, then about 25 minutes of training on a laptop CPU. No GPU needed.

```bash
cd v3/voice_training
python record.py train1
python record.py train2
python record.py test
python train.py --base small --epochs 6 --lr 1e-5 --batch 4
python evaluate.py --models small models/whisper-small-me.pt
cd ..
python assistant.py
```

`record.py` shows one sentence at a time, beeps, and saves the clip when you stop talking, so no keys are needed. `test` uses sentences that never appear in training, so the evaluation measures your voice and not memorised sentences. v3 picks up the trained model from `voice_training/models/whisper-small-me.pt`. Without one it uses stock Whisper `small`. v3 also understands "search for X and open the first result" in one sentence.

How the training works. The Whisper encoder stays frozen and its outputs are cached once per clip, for the clean clip and two copies with speed, gain and noise changes. Only the decoder trains, which fits a CPU and about 2 GB of free memory. The best epoch is picked on held out clips, which also catches over training early.

## How it was built

Built on weekends since June 2026.

| When | What |
|---|---|
| June 2026 | First prototypes, a microphone test, a Whisper test and two early assistants, kept in [v1/prototypes](v1/prototypes/) |
| October 2026 | v1, then v2 with continuous listening, the local planner and a benchmark |
| December 2026 | v3, recording my own voice, fine tuning Whisper and fixing what live testing exposed |

What I learned. Browser automation was the easy part. Hearing was the hard part, first deciding when a sentence starts and ends, then recognising one person's accent and the names they actually say.

## Folder structure

```
voice-browser/
├── v1/                     # Whisper base, fixed clips, rule parser, plus the June prototypes
├── v2/                     # VAD listening, local LLM planner, benchmark.py and its results
└── v3/                     # The current app
    └── voice_training/     # record.py, train.py, evaluate.py, review.py and the test results
```

Recordings and trained models are not included. They are my voice.

## License

All rights reserved. You may view and run this code only to evaluate it. Copying, modifying, redistributing or using it in any product needs written permission. See [LICENSE](LICENSE). The MIT License at the root of this repository does not apply to this folder.
