# Voice Browser

Just say it. Your browser does it. Search, open, scroll and click without touching your device. It runs fully on your own computer, so your voice never leaves it. And it can learn your voice.

## ⬇ [Download VoiceBrowser 4 for Windows](https://github.com/Haryaksh1/Experiments/releases/download/voice-browser-v4/VoiceBrowser-Setup.exe)

Download it, double click it, and press **Start talking**. No setup, no code. This download is version 4.

Mac and Android versions are in beta. [Download for Mac (beta)](https://github.com/Haryaksh1/Experiments/releases/download/voice-browser-beta/VoiceBrowser-mac-beta.dmg) or [download for Android (beta)](https://github.com/Haryaksh1/Experiments/releases/download/voice-browser-beta/VoiceBrowser-android-beta.apk).

[![Watch the 40 second video](demo.png)](demo.mp4)

▶ [Watch the 40 second video](demo.mp4). What it is, how to run it, and how to train it on your own voice.

| | What you get | Folder |
|---|---|---|
| **v4** | The app. One installer, a simple window, and customizing to your voice takes about 3 minutes inside the app | [v4](v4/) |
| **v2** | Works out of the box. Always listening, follows commands and free form sentences with a small local LLM | [v2](v2/) |
| **v3** | Learns your voice. Record a few minutes of speech, train it on your laptop, and it hears you far better | [v3](v3/) |

## Trained on my voice

46 of my own spoken sentences that were never used in training. About 8 minutes of my speech went into the training.

| | Stock Whisper | v3, trained on my voice |
|---|---|---|
| Words wrong in browser commands | 61.5% | **14.1%** |
| Words wrong in all sentences | 50.4% | **25.4%** |
| Sentences transcribed exactly right | 9 of 46 | **20 of 46** |

Per sentence results are in [v3/voice_training/results.md](v3/voice_training/results.md).

## Install the app (v4)

1. [Download VoiceBrowser-Setup.exe](https://github.com/Haryaksh1/Experiments/releases/download/voice-browser-v4/VoiceBrowser-Setup.exe) and double click it. It installs for your user only, so it needs no admin rights.
2. Windows may say it protected your PC, because the app is new and not yet signed. Click **More info**, then **Run anyway**.
3. Press **Start talking**. The first start downloads the speech model once, about 500 MB, so stay online for it.
4. Say what you want. **F8** pauses and resumes listening from anywhere.
5. To make it yours, press **Customize to my voice** and read 30 short lines out loud. It tunes itself for a few minutes, then starts with your voice.

It runs on Windows 10 and 11 and uses Microsoft Edge, which every Windows PC has. To build the installer yourself, see [v4/app/build.py](v4/app/build.py).

## Try it from code (v2)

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
| `search for <anything>` | Bing search in v4, DuckDuckGo in v2 and v3 |
| `open youtube`, `go to github.com` | Opens the site |
| `open the second result` | Opens that search result |
| `click on login` | Clicks the matching link or button |
| `scroll down`, `go to the bottom of the page` | Scrolls |
| `go back`, `go forward`, `refresh` | Navigation |
| `open a new tab and search for cricket` | Opens a tab, then searches |
| `what's the weather in bangalore today`, `can you take me to the bbc website` | Free form, planned by the local LLM |
| `find the history of mysore palace and open the first result` | Several steps in one sentence (v3) |

## Train it on your own voice (v3)

Read 136 short sentences aloud, about 15 minutes, then train for about 25 minutes. An ordinary laptop is enough, no GPU needed.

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

`record.py` shows one sentence at a time, beeps, and saves the clip when you stop talking, so no keys are needed. `test` uses sentences that never appear in training, so `evaluate.py` measures your voice and not memorised sentences. v3 picks up the trained model from `voice_training/models/whisper-small-me.pt`, and uses stock Whisper `small` until you have one.

How the training works. The Whisper encoder stays frozen and its outputs are cached once per clip, for the clean clip and two copies with speed, gain and noise changes. Only the decoder trains, so it fits in about 2 GB of free memory. The best epoch is picked on held out clips, which also stops over training early.

## Journey

Voice Browser started as a personal weekend project in June 2026. The first version is written up on Medium, [Hey Browser, Do This.](https://medium.com/@haryakshbhardwaj/is-speech-recognition-still-the-hard-part-of-a-voice-controlled-browser-82067c75daad)

| When | What |
|---|---|
| June 2026 | First prototypes, a microphone test, a Whisper test and two early assistants, kept in [v1/prototypes](v1/prototypes/) |
| October 2026 | **v1**, Whisper `base`, a rule based parser and Playwright. It proved the idea, but listening in fixed 5 second clips cut sentences in half. Then **v2**, with Silero VAD listening continuously and a local LLM (Qwen2.5 1.5B) for sentences the rules cannot read |
| December 2026 | **v3**, Whisper `small` fine tuned on my own voice, plus speed fixes and multi step commands |
| December 2026 | **v4**, a Windows app with one installer. Customizing takes 30 lines inside the app, speech runs 8 bit on a faster engine that needs about a third of the memory, and search uses Bing |

v1 against v2, on 21 test commands spoken by a text to speech voice after random pauses. v1's method executed 12 correctly, v2 executed 18.

What I learned. Browser automation was the easy part. Hearing was the hard part, first deciding when a sentence starts and ends, then recognising one person's accent and the names they actually say. Indian names are still the hardest, about half of those words are wrong even after training, and that is the next thing to fix.

## Folder structure

```
voice-browser/
├── v1/                     # The first version, plus the June prototypes
├── v2/                     # Works out of the box, benchmark.py and its results
├── v3/                     # Learns your voice
│   └── voice_training/     # record.py, train.py, evaluate.py, review.py and the test results
├── v4/                     # The app, the same engine with a window and an installer, for Windows and Mac
│   ├── app/                # app.py, ui.html, build.py, build_mac.py and installer.iss
│   └── voice_training/     # record.py and train.py, as the app uses them
└── android/                # The Android beta, the same command rules with the phone's own speech recognition
```

Recordings and trained models are not included. They are my voice.

## License

All rights reserved, for every version including v4. You may view the code and use the apps on your own computer or phone for your own personal use. Copying, modifying, building something new from it, redistributing it or using it in any product needs written permission, even if you credit me. If you want to use it in any other way, contact me through [GitHub](https://github.com/Haryaksh1). See [LICENSE](LICENSE). The MIT License at the root of this repository does not apply to this folder.
