"""VoiceBrowser, control a Chromium browser with your voice.

F8  = toggle listening on/off
ESC = quit
"""
import base64
import collections
import json
import os
import queue
import re
import sys
import time
import urllib.request
from urllib.parse import parse_qs, quote_plus, urlparse

# Whisper small fine-tuned on my voice (v3). Stock options: "tiny", "base", "small". See voice_training/.
WHISPER_MODEL = "voice_training/models/whisper-small-me.pt"
SAMPLE_RATE = 16000
FRAME = 512                 # Silero VAD reads 512-sample frames (32 ms at 16 kHz)
FRAME_MS = FRAME * 1000 // SAMPLE_RATE
VAD_THRESHOLD = 0.5         # speech probability; raise if background noise triggers commands
END_SILENCE_MS = 700        # this much silence ends a command; raise if you get cut off mid-pause
MIN_SPEECH_MS = 250         # ignore clicks and coughs shorter than this
MAX_UTTERANCE_S = 10
PRE_ROLL_MS = 200           # audio kept from just before speech starts, so the first syllable survives
PLANNER_MODEL = "qwen2.5:1.5b"  # local Ollama model for sentences the rules miss; None to turn it off
OLLAMA_URL = "http://localhost:11434/api/generate"
SCROLL_PIXELS = 800
# Nudges Whisper toward command words ("Open Your" -> "Open YouTube").
WHISPER_HINT = ("Voice commands for a web browser. Search for, open YouTube, open Google, new tab, "
                "close tab, close browser, open the first result, second result, scroll down, "
                "scroll up, go back, go forward, refresh.")

ORDINALS = {
    "first": 1, "one": 1, "second": 2, "two": 2, "third": 3, "three": 3,
    "fourth": 4, "four": 4, "fifth": 5, "five": 5, "sixth": 6, "six": 6,
    "seventh": 7, "seven": 7, "eighth": 8, "eight": 8, "ninth": 9, "nine": 9,
    "tenth": 10, "ten": 10,
}
NUM = r"(\d+|" + "|".join(ORDINALS) + r")(?:st|nd|rd|th)?"
PAGE_WORD = r"(?:result|link|web ?page|page|web ?site|site|one)\b"

# Commands can appear anywhere in the sentence ("open browser and search for cats").
# Order matters: first match wins, so search beats open.
COMMANDS = [
    ("type",       r"^type (.+)"),
    ("search",     r"\bsearch (?:for )?(.+)"),
    ("search",     r"^(?:find(?: me)?|look up|show me) (.+)"),
    ("result",     rf"\b(?:open|click) (?:the )?{NUM} {PAGE_WORD}"),
    ("result",     rf"\b(?:open|click) (?:the )?{PAGE_WORD} (?:number )?{NUM}"),
    ("new_tab",    r"\bnew tab\b"),
    ("close_browser", r"\bclose (?:the )?(?:browser|chrome|window)\b"),
    ("close_tab",  r"\bclose (?:the |this )?tab\b"),
    ("scroll",     r"\b(bottom|top|end|start) of (?:the |this )?page\b"),  # before "go to <site>"
    ("open",       r"\b(?:open|go to) (?:the )?(.+)"),
    ("click",      r"\bclick (?:on )?(.+)"),
    ("scroll",     r"\bscroll (down|up)\b"),
    ("back",       r"\bback\b"),
    ("forward",    r"\bforward\b"),
    ("refresh",    r"\b(?:refresh|reload)\b"),
    ("enter",      r"\bpress enter\b|^enter$"),
]
NEW_TAB = r"\b(?:in |and )?(?:open )?(?:a )?new tab\b"
BROWSER_WORDS = {"browser", "chrome", "google chrome", "chromium", "web browser"}


def parse(text):
    """Turn a transcript into (action, argument), or (None, None)."""
    # Whisper inserts commas where you pause ("Search, chatgpt"), which would break the patterns
    text = re.sub(r"(?<=\d),(?=\d)", "", text)  # but keep numbers whole: "50,000" -> "50000"
    text = re.sub(r"\s*[,;]\s*", " ", text).strip().strip(" .!?")
    for action, pattern in COMMANDS:
        m = re.search(pattern, text, re.I)
        if not m:
            continue
        arg = m.group(1).strip(" .,!?") if m.groups() else None
        if action == "result":
            arg = int(arg) if arg.isdigit() else ORDINALS[arg.lower()]
        elif action == "open":
            if arg.lower() in BROWSER_WORDS:
                return "open", "https://www.bing.com"
            if len(arg.lower().replace(" dot ", ".").split()) > 3:  # a sentence, not a site name, so search it instead
                return "search", arg
            arg = to_url(arg)
        elif action == "scroll":
            arg = {"end": "bottom", "start": "top"}.get(arg.lower(), arg.lower())
        return action, arg
    return None, None


def parse_steps(text):
    """Like parse, but "new tab and search cats" / "open youtube in a new tab" -> [new_tab, <command>]."""
    if not re.search(NEW_TAB, text, re.I):
        # "open the second result and go to the bottom of the page" -> one step per clause
        clauses = re.split(r",?\s+and\s+(?:then\s+)?", text.strip(), flags=re.I)
        steps = []
        for i, clause in enumerate(clauses):
            action, arg = parse(clause)
            if action is None:
                return []  # "find X and open the second result": the rules miss X, so let the planner read it all
            if action in ("search", "type"):
                # a query keeps the rest ("search for cats and dogs") except commands at the end ("... and open the first result")
                rest = clauses[i + 1:]
                k = len(rest)
                while k and parse(rest[k - 1])[0] not in (None, "search", "type", "open"):
                    k -= 1
                steps.append(parse(" and ".join(clauses[i:i + 1 + k])))
                steps += [parse(c) for c in rest[k:]]
                break
            steps.append((action, arg))
        # "open browser and search ..." needs no separate step to open the browser
        return [s for k, s in enumerate(steps) if not (s == ("open", "https://www.bing.com") and k < len(steps) - 1)]
    action, arg = parse(re.sub(NEW_TAB, " ", text, flags=re.I))
    return [("new_tab", None)] + ([(action, arg)] if action else [])


PLANNER_PROMPT = """You control a web browser. Turn the user's request into JSON {{"steps": [...]}}.
Each step is {{"action": ..., "arg": ...}} using only these actions:
search (arg = search query), open (arg = website), result (arg = number of the search result to open),
click (arg = link text), scroll (arg = "up", "down", "top" or "bottom"), back, forward, refresh, new_tab, close_tab,
close_browser, type (arg = text), enter. Actions without an arg use null.
Copy the user's words and numbers exactly into search queries.
If the request is not a browser command, return {{"steps": []}}.

Request: show me some pictures of the eiffel tower
{{"steps": [{{"action": "search", "arg": "pictures of the eiffel tower"}}]}}
Request: find cheap phones under 20000 and open the first one
{{"steps": [{{"action": "search", "arg": "cheap phones under 20000"}}, {{"action": "result", "arg": 1}}]}}
Request: take me to wikipedia and then scroll a bit
{{"steps": [{{"action": "open", "arg": "wikipedia.org"}}, {{"action": "scroll", "arg": "down"}}]}}
Request: thank you
{{"steps": []}}
Request: {text}
"""
NO_ARG = {"back", "forward", "refresh", "enter", "new_tab", "close_tab", "close_browser"}
# Short pleasantries, including Whisper's favourite hallucinations on silence. The small model
# turns these into junk searches, so they never reach it.
# A simple phrase list. Swap it for an "is this a command?" classifier if real speech gets dropped.
FILLER = re.compile(r"^(?:ok(?:ay)?|thanks?|thank you|bye|you|yes|no|hmm|um|uh)\b(?:\W+\w+){0,3}\W*$", re.I)


def bing_target(href):
    """Bing result links go through a slow redirect page (bing.com/ck/a?...&u=a1<base64 url>). Returns the real url."""
    u = parse_qs(urlparse(href).query).get("u", [""])[0]
    if u.startswith("a1"):
        try:
            return base64.urlsafe_b64decode(u[2:] + "=" * (-len(u[2:]) % 4)).decode()
        except ValueError:
            pass
    return href


def looped(text):
    """Whisper's usual mistake on background noise: one phrase repeated ("Thank you. Thank you. ...")."""
    words = re.findall(r"\w+", text.lower())
    return len(words) > 6 and len(set(words)) <= len(words) // 3


def plan_with_llm(text):
    """Ask the local LLM for steps when the rules found none. Returns [] if Ollama is off."""
    if not PLANNER_MODEL or FILLER.match(text.strip()):
        return []
    body = json.dumps({"model": PLANNER_MODEL, "prompt": PLANNER_PROMPT.format(text=text),
                       "format": "json", "stream": False, "keep_alive": "30m",
                       "options": {"temperature": 0, "num_predict": 120}}).encode()
    req = urllib.request.Request(OLLAMA_URL, body, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return validate_plan(json.loads(r.read())["response"], text)
    except OSError as e:
        print("Planner unavailable (is Ollama running?):", e)
        return []


def validate_plan(raw, text=""):
    """Keep only well-formed steps from the LLM's JSON. Anything unexpected is dropped, never run.
    Closing tabs or the browser also needs the word "close" in what was said, because the model
    tends to read "thank you" (a common Whisper hallucination on silence) as a goodbye."""
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return []
    steps = data.get("steps") if isinstance(data, dict) else data
    plan = []
    for step in steps if isinstance(steps, list) else []:
        if not isinstance(step, dict):
            continue
        action, arg = step.get("action"), step.get("arg")
        if action in ("close_tab", "close_browser") and "close" not in text.lower():
            continue
        if action in NO_ARG:
            plan.append((action, None))
        elif action == "scroll" and str(arg).lower() in ("up", "down", "top", "bottom"):
            plan.append(("scroll", str(arg).lower()))
        elif action == "result" and str(arg).isdigit() and 1 <= int(arg) <= 10:
            plan.append(("result", int(arg)))
        elif action in ("search", "click", "type", "open") and isinstance(arg, str) and arg.strip():
            plan.append((action, to_url(arg.strip()) if action == "open" else arg.strip()))
    return plan


class Endpointer:
    """Cuts a live stream of 32 ms frames into whole utterances, using Silero VAD to find speech."""

    def __init__(self, vad, end_silence_ms=END_SILENCE_MS):
        self.vad = vad
        self.end_silence_ms = end_silence_ms
        self.reset()

    def reset(self):
        self.vad.reset_states()
        self.pre_roll = collections.deque(maxlen=PRE_ROLL_MS // FRAME_MS + 1)
        self.frames, self.voiced, self.silent = [], 0, 0

    def feed(self, frame):
        """Returns the finished utterance (float32 array) when speech ends, otherwise None."""
        import numpy as np
        import torch
        prob = self.vad(torch.from_numpy(frame), SAMPLE_RATE).item()
        if not self.frames:
            if prob < VAD_THRESHOLD:
                self.pre_roll.append(frame)
                return None
            self.frames = list(self.pre_roll)
        self.frames.append(frame)
        # Hysteresis: once talking, a slightly lower probability still counts as speech.
        talking = prob >= VAD_THRESHOLD - 0.15
        self.voiced += talking
        self.silent = 0 if talking else self.silent + 1
        too_long = len(self.frames) * FRAME_MS >= MAX_UTTERANCE_S * 1000
        if self.silent * FRAME_MS < self.end_silence_ms and not too_long:
            return None
        audio, voiced_ms = np.concatenate(self.frames), self.voiced * FRAME_MS
        self.reset()
        return audio if voiced_ms >= MIN_SPEECH_MS else None


def to_url(spoken):
    """'YouTube' -> https://youtube.com, 'google dot co dot in' -> https://google.co.in"""
    site = spoken.lower().replace(" dot ", ".").replace(" ", "")
    if site.startswith("http"):
        return site
    if "." not in site:
        site += ".com"
    return "https://" + site


CLICKABLE = "a, button, [role=button], [role=link], input[type=submit], input[type=button]"
# Index of the element to click: compares text with spaces, case and punctuation removed ("login" = "Log in"),
# exact matches before partial ones, and skips anything hidden or covered by a pop-up.
PICK_CLICKABLE = """(els, want) => {
  const norm = s => (s || '').toLowerCase().replace(/[^a-z0-9]/g, '');
  const onTop = e => {
    const r = e.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) return false;
    const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    return hit !== null && (hit === e || e.contains(hit) || hit.contains(e));
  };
  const label = e => norm(e.innerText || e.getAttribute('aria-label') || e.value || e.title);
  let partial = -1;
  for (let i = 0; i < els.length; i++) {
    const t = label(els[i]);
    if (!t || !onTop(els[i])) continue;
    if (t === want) return i;
    if (partial < 0 && t.includes(want)) partial = i;
  }
  return partial;
}"""


def print_event(event, text="", **data):
    """Default event handler for the command line. The app passes its own to show them in the UI."""
    if text:
        print(text)


class Browser:
    def __init__(self, playwright, emit=print_event):
        self.pw = playwright
        self.emit = emit
        self.browser = None
        self.context = None
        self.page = None

    def ensure(self):
        """Launch (or relaunch if the user closed it) and return the active page."""
        if self.browser is None or not self.browser.is_connected():
            # Every Windows PC has Edge, so the app needs no browser of its own. On a Mac it uses Chrome, or Edge
            channels = ["chrome", "msedge"] if sys.platform == "darwin" else ["msedge"]
            for channel in channels + [None]:
                try:
                    self.browser = self.pw.chromium.launch(headless=False, channel=channel)
                    break
                except Exception:
                    if channel is None:
                        raise RuntimeError("No browser found. Install Google Chrome or Microsoft Edge and try again.")
            self.context = self.browser.new_context(no_viewport=True)
            self.page = None
        if self.page is None or self.page.is_closed():
            open_pages = [p for p in self.context.pages if not p.is_closed()]
            self.page = open_pages[-1] if open_pages else self.context.new_page()
        self.page.bring_to_front()
        return self.page

    def has_page(self):
        return (self.browser is not None and self.browser.is_connected()
                and any(not p.is_closed() for p in self.context.pages))

    @staticmethod
    def bot_check(page):
        """After many quick searches Bing can ask the person to prove they are human."""
        if page.get_by_text(re.compile(r"verify you are human|solve the challenge|captcha", re.I)).count():
            return "Bing wants a quick human check. Solve it in the browser window, then say the command again."

    def run(self, action, arg):
        nav_actions = {"search", "open", "new_tab"}
        if action not in nav_actions and not self.has_page():
            self.emit("error", "No page open. Say 'open <site>' or 'search <something>' first.")
            return
        page = self.ensure()

        if action == "search":
            page.goto(f"https://www.bing.com/search?q={quote_plus(arg)}", wait_until="domcontentloaded")  # Edge's own engine
            self.emit("did", f"Searching: {arg}")
        elif action == "open":
            try:
                page.goto(arg, wait_until="domcontentloaded", timeout=15000)
                self.emit("did", f"Opened {arg}")
            except Exception:
                query = re.sub(r"^https?://|\.com$", "", arg)
                self.emit("did", f"Couldn't open {arg}, searching '{query}' instead")
                self.run("search", query)
        elif action == "result":
            # Bing-specific selector (organic results, no ads), breaks if Bing changes its markup
            links = page.locator("#b_results > li.b_algo h2 a")
            try:
                links.first.wait_for(timeout=5000)  # results render after page load
            except Exception:
                pass
            if links.count() < arg:
                self.emit("error", self.bot_check(page) or f"Only {links.count()} results on this page.")
                return
            page.goto(bing_target(links.nth(arg - 1).get_attribute("href")), wait_until="domcontentloaded")
            self.emit("did", f"Opened result {arg}")
        elif action == "click":
            wanted = re.sub(r"^(?:the|a)\s+|\s+(?:link|button)$", "", arg.strip(), flags=re.I)
            clickable = page.locator(CLICKABLE)
            index = clickable.evaluate_all(PICK_CLICKABLE, re.sub(r"[^a-z0-9]", "", wanted.lower()))
            if index < 0:
                self.emit("error", self.bot_check(page) or f"Nothing on the page matches '{wanted}'.")
                return
            clickable.nth(index).click(timeout=5000)
            self.emit("did", f"Clicked '{wanted}'")
        elif action == "scroll":
            if arg in ("top", "bottom"):
                page.keyboard.press("Home" if arg == "top" else "End")
            else:
                page.mouse.wheel(0, SCROLL_PIXELS if arg == "down" else -SCROLL_PIXELS)
            self.emit("did", f"Scrolled {arg}")
        elif action == "back":
            page.go_back()
            self.emit("did", "Went back")
        elif action == "forward":
            page.go_forward()
            self.emit("did", "Went forward")
        elif action == "refresh":
            page.reload()
            self.emit("did", "Refreshed")
        elif action == "new_tab":
            self.page = self.context.new_page()
            self.emit("did", "Opened new tab")
        elif action == "close_tab":
            page.close()
            self.page = None
            self.emit("did", "Closed tab")
        elif action == "close_browser":
            self.close()
            self.emit("did", "Closed browser")
        elif action == "type":
            page.keyboard.type(arg)
            self.emit("did", f"Typed: {arg}")
        elif action == "enter":
            page.keyboard.press("Enter")
            self.emit("did", "Pressed Enter")

    def close(self):
        if self.browser and self.browser.is_connected():
            self.browser.close()


# Page scripts the Safari mode runs, the same behaviour as the Android app
SAFARI_TYPE = """(text => { let e = document.activeElement;
  if (!e || !e.matches('input, textarea, [contenteditable=true]')) e = [...document.querySelectorAll('input[type=text], input[type=search], input:not([type]), textarea')].find(x => x.offsetParent);
  if (!e) return false; e.focus();
  if (e.isContentEditable) e.innerText += text; else { const set = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e), 'value').set; set.call(e, (e.value || '') + text); }
  e.dispatchEvent(new Event('input', { bubbles: true })); return true; })"""
SAFARI_ENTER = """(() => { const e = document.activeElement;
  if (e && e.form) { e.form.requestSubmit ? e.form.requestSubmit() : e.form.submit(); return true; }
  if (e) ['keydown', 'keyup'].forEach(t => e.dispatchEvent(new KeyboardEvent(t, { key: 'Enter', keyCode: 13, bubbles: true }))); return false; })()"""
SAFARI_SETUP = ("To click, type and pick results, Safari needs one setting. In Safari open Settings, then Advanced, "
                "tick Show features for web developers, then in the Developer tab tick Allow JavaScript from Apple Events.")


class SafariBrowser:
    """On a Mac, drives the person's own Safari through AppleScript, so their logins and bookmarks are there.
    Opening pages works straight away. Clicking, typing and picking results run small page scripts, which Safari
    only allows after the person ticks Allow JavaScript from Apple Events once (SAFARI_SETUP)."""

    def __init__(self, emit=print_event):
        self.emit = emit

    @staticmethod
    def _osa(lines, *args):
        import subprocess
        cmd = ["osascript"]
        for line in lines:
            cmd += ["-e", line]
        done = subprocess.run(cmd + list(args), capture_output=True, text=True, timeout=30)
        if done.returncode:
            raise RuntimeError(done.stderr.strip())
        return done.stdout.strip()

    def ensure(self):
        self._osa(['tell application "Safari"', "activate",
                   "if (count of windows) = 0 then make new document", "end tell"])

    def _go(self, url):
        self.ensure()
        self._osa(["on run argv", 'tell application "Safari" to set URL of current tab of front window to (item 1 of argv)',
                   "end run"], url)
        self._wait_loaded()

    def _js(self, code):
        try:
            return self._osa(["on run argv", 'tell application "Safari" to do JavaScript (item 1 of argv) in current tab of front window',
                              "end run"], code)
        except RuntimeError as e:
            if "Apple Events" in str(e):
                raise RuntimeError(SAFARI_SETUP) from None
            raise

    def _wait_loaded(self, seconds=15):
        time.sleep(0.8)  # let the new page start loading before asking whether it is done
        end = time.time() + seconds
        while time.time() < end:
            try:
                if self._js("document.readyState") == "complete":
                    return
            except RuntimeError:
                time.sleep(2)  # page scripts are off, so just give the page a moment
                return
            time.sleep(0.3)

    def bot_check(self):
        try:
            if self._js("/verify you are human|solve the challenge|captcha/i.test(document.body.innerText)") == "true":
                return "Bing wants a quick human check. Solve it in Safari, then say the command again."
        except RuntimeError:
            pass

    def run(self, action, arg):
        try:
            self._run(action, arg)
        except RuntimeError as e:
            self.emit("error", str(e))

    def _run(self, action, arg):
        if action == "search":
            self._go(f"https://www.bing.com/search?q={quote_plus(arg)}")
            self.emit("did", f"Searching: {arg}")
        elif action == "open":
            self._go(arg)
            self.emit("did", f"Opened {arg}")
        elif action == "result":
            href = ""
            for _ in range(20):  # results render after the page loads
                href = self._js(f"(a => a.length >= {int(arg)} ? a[{int(arg) - 1}].href : String(a.length))"
                                "(document.querySelectorAll('#b_results > li.b_algo h2 a'))")
                if href.startswith("http"):
                    break
                time.sleep(0.25)
            if not href.startswith("http"):
                self.emit("error", self.bot_check() or f"Only {href or 0} results on this page.")
                return
            self._go(bing_target(href))
            self.emit("did", f"Opened result {arg}")
        elif action == "click":
            wanted = re.sub(r"^(?:the|a)\s+|\s+(?:link|button)$", "", arg.strip(), flags=re.I)
            want = re.sub(r"[^a-z0-9]", "", wanted.lower())
            index = self._js(f"(() => {{ const els = [...document.querySelectorAll({json.dumps(CLICKABLE)})];"
                             f" const i = ({PICK_CLICKABLE})(els, {json.dumps(want)}); if (i >= 0) els[i].click(); return i; }})()")
            if index in ("", "-1"):
                self.emit("error", self.bot_check() or f"Nothing on the page matches '{wanted}'.")
                return
            self.emit("did", f"Clicked '{wanted}'")
        elif action == "scroll":
            self._js({"top": "scrollTo(0, 0)", "bottom": "scrollTo(0, document.body.scrollHeight)",
                      "up": f"scrollBy(0, -{SCROLL_PIXELS})"}.get(arg, f"scrollBy(0, {SCROLL_PIXELS})"))
            self.emit("did", f"Scrolled {arg}")
        elif action in ("back", "forward", "refresh"):
            self._js({"back": "history.back()", "forward": "history.forward()", "refresh": "location.reload()"}[action])
            self._wait_loaded()
            self.emit("did", {"back": "Went back", "forward": "Went forward", "refresh": "Refreshed"}[action])
        elif action == "new_tab":
            self.ensure()
            self._osa(['tell application "Safari" to tell front window to set current tab to (make new tab)'])
            self.emit("did", "Opened new tab")
        elif action == "close_tab":
            self._osa(['tell application "Safari" to if (count of windows) > 0 then close current tab of front window'])
            self.emit("did", "Closed tab")
        elif action == "close_browser":
            self._osa(['tell application "Safari" to if (count of windows) > 0 then close front window'])
            self.emit("did", "Closed the Safari window")
        elif action == "type":
            self._js(f"({SAFARI_TYPE})({json.dumps(arg)})")
            self.emit("did", f"Typed: {arg}")
        elif action == "enter":
            self._js(SAFARI_ENTER)
            self._wait_loaded()
            self.emit("did", "Pressed Enter")

    def close(self):
        pass  # it is the person's own Safari, so it stays open when VoiceBrowser stops


def make_browser(emit=print_event):
    """Safari on a Mac, so the person's own browser is used. Elsewhere, or if Safari can't be controlled,
    Edge or Chrome through Playwright as before. Set VOICEBROWSER_BROWSER=chrome on a Mac to skip Safari."""
    if sys.platform == "darwin" and os.environ.get("VOICEBROWSER_BROWSER", "safari").lower() == "safari":
        safari = SafariBrowser(emit)
        try:
            safari.ensure()
            return safari, None
        except Exception as e:
            emit("status", f"Couldn't use Safari ({e}). Using Chrome or Edge instead.")
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    return Browser(pw, emit), pw


def beep():
    try:
        import winsound
        winsound.Beep(1000, 150)
    except Exception:
        print("\a", end="", flush=True)


def run_assistant(state, emit=print_event, model=WHISPER_MODEL):
    """Loads the models, opens the browser, then turns speech into browser actions until state["quit"].
    state["on"] switches listening and state["model"] swaps the speech model, so a hotkey or an app
    button can change them from another thread.
    Everything the person should see goes to emit(event, text): status, listening, heard, planned,
    did, error. Call it from one thread only, because Playwright's sync API is tied to its thread."""
    import numpy as np
    import sounddevice as sd
    import torch
    from faster_whisper import WhisperModel
    from playwright.sync_api import sync_playwright
    from silero_vad import load_silero_vad

    frames = queue.Queue()
    here = os.path.dirname(os.path.abspath(__file__))

    def load(model):
        """Whisper by name ("small") or a trained .pt, run 8-bit on the fast engine (a quarter of the RAM,
        1.3x the speed in tests). A .pt is converted once, to a folder next to it ending in -fast."""
        emit("status", "Loading the speech model...")
        if model.endswith(".pt"):
            path = os.path.join(here, model)  # an absolute model path stays as it is
            fast = path[:-3] + "-fast"
            if not os.path.isdir(fast) and os.path.exists(path):
                emit("status", "Getting your voice model ready, one time...")
                import sys
                sys.path.append(os.path.join(here, "voice_training"))
                import train
                train.export_fast(path, fast)
            if os.path.isdir(fast):
                model = fast
            else:
                emit("status", f"No trained model at {model}, using the general speech model.")
                model = "small"
        engine = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=max(1, (os.cpu_count() or 2) // 2))
        # temperature 0 = no re-tries when Whisper is unsure: worst case 3.9 s -> 1.9 s, same accuracy
        hear = lambda audio: " ".join(s.text for s in engine.transcribe(
            audio, language="en", beam_size=1, temperature=0.0, initial_prompt=WHISPER_HINT,
            without_timestamps=True)[0]).strip()
        emit("status", "Warming up...")
        hear(np.zeros(SAMPLE_RATE, np.float32))  # the first transcription is slow, so it happens now
        return hear

    state.setdefault("model", model)
    hear = load(model)
    endpointer = Endpointer(load_silero_vad())
    torch.set_num_threads(os.cpu_count())  # loading Silero VAD drops PyTorch to 1 thread, which made Whisper 2x slower

    def on_audio(indata, n_frames, time_info, status):
        if state["on"]:
            frames.put(indata[:, 0].copy())

    browser, pw = make_browser(emit)
    browser.ensure()  # open the browser now so the first command doesn't wait for it
    emit("status", "Ready")
    stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                            blocksize=FRAME, callback=on_audio)
    stream.start()
    was_on = None
    try:
        while not state["quit"]:
            if state["model"] != model:  # the app switched between the general and the customized model
                model = state["model"]
                hear = load(model)
                emit("status", "Ready")
            if state["on"] != was_on:
                was_on = state["on"]
                emit("listening", "Listening... (speak any time)" if was_on else "Paused", on=was_on)
            try:
                frame = frames.get(timeout=0.1)
            except queue.Empty:
                if not state["on"] and endpointer.frames:
                    endpointer.reset()  # paused mid-sentence, so drop the half utterance
                continue
            audio = endpointer.feed(frame)
            if audio is None:
                continue
            speech_end = time.perf_counter()
            emit("thinking")
            text = hear(audio)
            if not text or looped(text):
                emit("done")  # nothing, or only noise, was said
                continue
            emit("heard", f"Heard: {text}", heard=text, seconds=round(time.perf_counter() - speech_end, 1))
            steps = parse_steps(text)
            if not steps:
                steps = plan_with_llm(text)
                if steps:
                    emit("planned", f"Planned: {steps}", steps=steps)
            if not steps:
                emit("error", "Didn't get that. Try saying it again.")
                emit("done")
                continue
            try:
                for action, arg in steps:
                    browser.run(action, arg)
            except Exception as e:
                emit("error", f"Command error: {e}")
            emit("done", f"(done {time.perf_counter() - speech_end:.1f} s after you stopped talking)")
    finally:
        stream.stop()
        browser.close()
        if pw:
            pw.stop()
        emit("status", "Stopped")


def main():
    import keyboard

    state = {"on": False, "quit": False}

    def toggle():
        state["on"] = not state["on"]
        if state["on"]:
            beep()

    keyboard.add_hotkey("f8", toggle)
    keyboard.add_hotkey("esc", lambda: state.update(quit=True))
    print("F8 = toggle listening, ESC = quit")
    run_assistant(state)


if __name__ == "__main__":
    main()
