# Voice Browser

![Voice Browser pipeline, from speech to Whisper to parser to Playwright](cover.png)

A hands-free browser assistant. You speak, Whisper turns your voice into text on your own machine, a small parser works out what you meant, and Playwright does it in Chromium.

Everything runs locally. No API keys, no cloud speech service, no paid tools.

The full write up, covering why fixed audio windows break, the math behind them and how this compares with Thinking Machines Lab's interaction models, is on Medium.

📖 [Hey Browser, Do This.](https://medium.com/@haryakshbhardwaj/is-speech-recognition-still-the-hard-part-of-a-voice-controlled-browser-82067c75daad)

## How it works

```
Your voice
    ↓
Microphone clip (5 seconds, 16 kHz)
    ↓
Whisper (local speech to text, nudged toward command words)
    ↓
Command parser (finds the intent inside a normal sentence)
    ↓
Playwright browser agent
    ↓
Chromium does the action
```

Example

```
"Open new tab and search for white sky"
    ↓ Whisper
"Open new tab and search white sky."
    ↓ Parser
[ new_tab, search "white sky" ]
    ↓ Browser
New tab opens and DuckDuckGo shows the results
```

## Setup

```bash
pip install -r requirements.txt
playwright install chromium
```

## Run

```bash
python assistant.py
```

| Key | Does |
|---|---|
| F8 | Start or stop listening. A beep means it is recording |
| ESC | Quit |

## What you can say

| Say | Does |
|---|---|
| `search for <anything>` | DuckDuckGo search |
| `open <site>` or `go to <site>` | `open youtube` goes to youtube.com and `open google dot co dot in` goes to google.co.in |
| `open first result` or `open result 3` or `open the second webpage` | Opens that search result |
| `click <text>` | Clicks the link or element with that text |
| `scroll down` or `scroll up` | Scrolls the page |
| `go back` or `go forward` or `refresh` | Navigation |
| `new tab` or `close tab` or `close browser` | Tabs and window |
| `open new tab and search <x>` or `open <site> in a new tab` | Does it in a new tab |
| `type <text>` or `press enter` | Keyboard input into the focused field |

Commands work inside normal sentences too, so "can you scroll down a bit" works. If a spoken site does not load, it searches for the words instead.

## Tuning

These constants sit at the top of `assistant.py`.

| Constant | What it changes |
|---|---|
| `WHISPER_MODEL` | `tiny` is fastest, `base` is the default, `small` is more accurate but slower |
| `RECORD_SECONDS` | Length of each listening window |
| `SILENCE_THRESHOLD` | Raise it if background noise triggers commands, lower it if quiet speech is ignored |
| `WHISPER_HINT` | Words Whisper should expect, which cuts down on mishearings |

## Test

```bash
python test_parse.py
```

The parser test includes real sentences from live sessions that used to break, such as "Open browser and search for cats", which once sent the browser to a made-up domain.

## What I learned

Browser automation turned out to be the easy part. Speech interaction was the hard part. The biggest problem was never recognising words. It was knowing when the user had started and finished speaking, and cutting audio into the right pieces. Fixed five second clips cut sentences in half, silent clips made Whisper invent phrases like "Thank you", and a strict parser broke the moment someone spoke naturally.

## Project structure

```
voice-browser/
├── README.md
├── requirements.txt
├── assistant.py        # The app
├── test_parse.py       # Parser test with real spoken sentences
└── prototypes/         # Earlier versions and the first mic, Whisper and browser tests
```

## Later versions (results only, code not published)

The code in this folder is version 1. Two later versions were built and measured but are kept private. Their code is available on request.

**Version 2** replaces the fixed 5 second clips with Silero VAD, so it listens continuously and a short pause ends a command, and adds a local LLM planner (`qwen2.5:1.5b` through Ollama) for sentences the rules cannot read. Every step the planner suggests is checked against the allowed actions before it runs. On 21 test commands spoken by a text to speech voice, it executed 18 correctly, against 12 for version 1.

**Version 3** keeps version 2 and replaces stock Whisper with Whisper `small` fine-tuned on my own voice. The training data was 135 short clips, about 8 minutes of audio. 90 were recorded on the laptop microphone in my normal voice, and 45 on a phone in normal, fast, slow, quiet and far away styles. Only the decoder was trained, on a laptop CPU, in 23 minutes.

Measured on 46 of my own spoken sentences that were never used in training.

| | Stock Whisper `base` (versions 1 and 2) | Whisper `small` trained on my voice (version 3) |
|---|---|---|
| Words wrong in browser commands | 61.5% | **14.1%** |
| Words wrong in all sentences | 50.4% | **25.4%** |
| Words wrong in Indian names and places | 76.5% | **50.6%** |
| Sentences transcribed exactly right | 9 of 46 | **20 of 46** |
| Words wrong on a standard synthetic voice (21 clips), to check nothing broke | 2.6% | 1.9% |

Replaying five of those recordings through the full app, all five commands did the right thing, finishing about 1.5 to 2.6 seconds after the app detected the end of speech.

Honest limits. It is trained on one speaker. The test set is small. Indian names are still about half wrong. Whisper `small` keeps a laptop CPU busy for about 1.5 seconds per command.

## Next steps

1. Record on more days and in more conditions (tired, nervous, noisy rooms) so the model holds up when my voice changes
2. Add many more Indian names and places, which are still the weakest point
3. Collect voices from other people, tested only on speakers the model never trained on, to make it work beyond one person
4. Find a lighter model that keeps the accuracy without keeping the CPU busy

## License

All rights reserved. You may view and run this code only to evaluate it. Copying, modifying, redistributing or using it in any product needs written permission. See [LICENSE](LICENSE). The MIT License at the root of this repository does not apply to this folder.
