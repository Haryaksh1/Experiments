from assistant import parse, parse_steps

CASES = {
    " Search for cats and dogs.": ("search", "cats and dogs"),
    "search R&D jobs": ("search", "R&D jobs"),
    "Open YouTube.": ("open", "https://youtube.com"),
    "Show me pictures of the Eiffel Tower.": ("search", "pictures of the Eiffel Tower"),
    "find me a hotel in Goa": ("search", "a hotel in Goa"),
    "go to google dot co dot in": ("open", "https://google.co.in"),
    "Open stack overflow": ("open", "https://stackoverflow.com"),
    "Open the first result.": ("result", 1),
    "open second result": ("result", 2),
    "Open result number 3": ("result", 3),
    "click the 4th link": ("result", 4),
    "Open a new tab": ("new_tab", None),
    "close tab": ("close_tab", None),
    "Click on Sign in.": ("click", "Sign in"),
    "Scroll down.": ("scroll", "down"),
    "scroll up": ("scroll", "up"),
    "Go back.": ("back", None),
    "go forward": ("forward", None),
    "Refresh": ("refresh", None),
    "Type Hello World.": ("type", "Hello World"),
    "type search for cats": ("type", "search for cats"),
    "Press enter.": ("enter", None),
    "Thank you.": (None, None),
    # natural speech
    "Open browser and search for cats.": ("search", "cats"),
    "Can you search for cats please": ("search", "cats please"),
    "search for type 2 diabetes": ("search", "type 2 diabetes"),
    "Please open YouTube.": ("open", "https://youtube.com"),
    "Open the browser.": ("open", "https://www.bing.com"),
    "Open the best pizza place near me": ("search", "best pizza place near me"),
    "Okay, scroll down a bit.": ("scroll", "down"),
    "Can you go back?": ("back", None),
    "Open second webpage.": ("result", 2),
    "Open the third web page": ("result", 3),
    "open the first one": ("result", 1),
    "Close browser.": ("close_browser", None),
    "Close the browser.": ("close_browser", None),
    "Close the tab.": ("close_tab", None),
    "show me entertainment news": ("search", "entertainment news"),
    # from the first live voice test on 2 Dec 2026
    "Open browser and search, chat poozha.": ("search", "chat poozha"),
    "Go to bottom of page.": ("scroll", "bottom"),
    "take me to the top of the page": ("scroll", "top"),
    "Search for, jalebi near hauz khas.": ("search", "jalebi near hauz khas"),
}

for text, expected in CASES.items():
    assert parse(text) == expected, f"{text!r}: got {parse(text)}, want {expected}"
print(f"all {len(CASES)} parse cases pass")

# compound "new tab" commands (cases from a real session log)
STEPS = {
    "Open a new tab.": [("new_tab", None)],
    "Open new tab and search white sky.": [("new_tab", None), ("search", "white sky")],
    "open youtube in a new tab": [("new_tab", None), ("open", "https://youtube.com")],
    "Open browser and search botan.": [("search", "botan")],
    "Use browser": [],
    # an unknown first clause hands the whole sentence to the planner instead of half-running it
    "I want to read about the Kerala backwaters and open the first result.": [],
    "Find the best laptop under 50,000 rupees and open the second result.": [("search", "the best laptop under 50000 rupees"), ("result", 2)],
    "Search for cats and dogs.": [("search", "cats and dogs")],
    "Search for cats and open the first result.": [("search", "cats"), ("result", 1)],
    "search for cats and dogs and open the first one": [("search", "cats and dogs"), ("result", 1)],
    "Find the history of Mysore Palace and open the first result.": [("search", "the history of Mysore Palace"), ("result", 1)],
    "Search for rock and roll.": [("search", "rock and roll")],
    "Open the second result and go to the bottom of the page.": [("result", 2), ("scroll", "bottom")],
    "Go back and scroll down.": [("back", None), ("scroll", "down")],
    "Open browser and search, chat poozha.": [("search", "chat poozha")],
}
for text, expected in STEPS.items():
    assert parse_steps(text) == expected, f"{text!r}: got {parse_steps(text)}, want {expected}"
print(f"all {len(STEPS)} step cases pass")

# the LLM planner's output is only trusted after validate_plan
from assistant import validate_plan

PLANS = {
    '{"steps": [{"action": "search", "arg": "cats"}, {"action": "result", "arg": 2}]}': [("search", "cats"), ("result", 2)],
    '{"steps": [{"action": "open", "arg": "youtube.com"}, {"action": "scroll", "arg": "Down"}]}': [("open", "https://youtube.com"), ("scroll", "down")],
    '{"steps": [{"action": "back", "arg": null}]}': [("back", None)],
    '{"steps": [{"action": "delete_files", "arg": "C:/"}, {"action": "result", "arg": 99}]}': [],
    '{"steps": []}': [],
    'not json at all': [],
}
for raw, expected in PLANS.items():
    assert validate_plan(raw, "close it") == expected, f"{raw!r}: got {validate_plan(raw, 'close it')}, want {expected}"
# closing needs the word "close" in what was actually said
CLOSE = '{"steps": [{"action": "close_browser", "arg": null}]}'
assert validate_plan(CLOSE, "thank you so much") == []
assert validate_plan(CLOSE, "please close everything") == [("close_browser", None)]
print(f"all {len(PLANS)} planner validation cases pass")

# pleasantries never reach the planner
from assistant import FILLER
for t in ["Thank you.", "thank you so much", "Thanks for watching!", "Okay.", "you", "Bye bye."]:
    assert FILLER.match(t), t
for t in ["show me some cat videos", "okay now show me the news about cricket today", "could you make the page go up a little"]:
    assert not FILLER.match(t), t
print("filler checks pass")

from assistant import looped
assert looped("That's it. Thank you. Thank you. Thank you. Thank you. Thank you. Thank you.")
for t in ["search for the best laptop under 50000 rupees", "open the first result", "go back go back go back"]:
    assert not looped(t), t
print("noise loop checks pass")

from assistant import bing_target
assert bing_target("https://www.bing.com/ck/a?!&&p=abc&u=a1aHR0cHM6Ly93d3cua2VyYWxhdG91cmlzbS5vcmcv&ntb=1") == "https://www.keralatourism.org/"
assert bing_target("https://example.com/page") == "https://example.com/page"
print("bing link checks pass")
