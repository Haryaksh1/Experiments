# Benchmark results

21 commands, Whisper `base`, planner `qwen2.5:1.5b`, CPU only.

| Metric | Old (5 s clips, rules) | New VAD, rules only | New VAD, rules + LLM |
|---|---|---|---|
| Commands executed correctly | 12/21 | 13/21 | 18/21 |
| Spoken words captured | 96% | 98% | 98% |
| Mean delay, end of speech to action decided | 3.4 s | 1.4 s | 2.9 s |
| Mean delay on the 6 commands the LLM planned | 3.3 s |  | 5.1 s |

| Command | Old | New | Old heard | New heard | New steps |
|---|---|---|---|---|---|
| search for machine learning | ✅ | ✅ | Search for machine learning. | Search for machine learning. | [('search', 'machine learning')] |
| open youtube | ✅ | ✅ | Open YouTube. | Open YouTube. | [('open', 'https://youtube.com')] |
| scroll down | ✅ | ✅ | Scroll down. | Scroll down. | [('scroll', 'down')] |
| go back | ✅ | ✅ | Go back. | Go back. | [('back', None)] |
| open the second result | ✅ | ✅ | Open the second result. | Open the second result. | [('result', 2)] |
| close the tab | ✅ | ✅ | Close the tab. | Close the tab. | [('close_tab', None)] |
| refresh the page | ✅ | ✅ | Refresh the page. | refresh the page. | [('refresh', None)] |
| open a new tab and search for white sky | ✅ | ✅ | Open a new tab and search for white sky. | Open a new tab and search for white sky. | [('new_tab', None), ('search', 'white sky')] |
| go to wikipedia dot org | ✅ | ✅ | Go to Wikipedia.org. | Go to Wikipedia.org. | [('open', 'https://wikipedia.org')] |
| open the browser and search for the latest news about the indian cricket team | ❌ | ✅ | Open the browser and search for the latest news about | Find out the Indian cricket team. | Open the browser and search for the latest news about the Indian cricket team. | [('search', 'the latest news about the Indian cricket team')] |
| can you please search for the best restaurants near connaught place in new delhi | ❌ | ❌ | Can you please search for the... | Best restaurants near Khankat place in New Delhi. | Can you please search for the best restaurants near Kahnat Place in New Delhi? | [('search', 'the best restaurants near Kahnat Place in New Delhi')] |
| search for how to make masala chai at home with ginger and cardamom | ❌ | ❌ | Search for how to make Missolachai at home with Ginger. | game. | Search for how to make Missala Chai at home with Ginger and Cardamom. | [('search', 'how to make Missala Chai at home with Ginger and Cardamom')] |
| please search for the weather forecast for bangalore this weekend | ✅ | ✅ | Please search for the weather forecast for Bangalore this weekend. | Please search for the weather forecast for Bangalore this weekend. | [('search', 'the weather forecast for Bangalore this weekend')] |
| scroll up a little bit so I can read the heading again | ✅ | ✅ | Scroll up a little bit so I can re- | Read the heading again. | Scroll up a little bit so I can read the heading again. | [('scroll', 'up')] |
| show me some cute cat videos on youtube | ❌ | ✅ (LLM) | Show me some cute cat videos on YouTube. | Show me some cute cat videos on YouTube. | [('search', 'cute cat videos on youtube')] |
| I want to read about black holes | ❌ | ✅ (LLM) | I want to read about black holes. | I want to read about black holes. | [('search', 'black holes')] |
| find the best laptop under fifty thousand rupees and open the second result | ❌ | ✅ (LLM) | Find the best laptop. | Under 50,000 rupees and open the second result. | Find the best laptop under 50,000 rupees and open the second result. | [('search', 'best laptops under 50000'), ('result', 2)] |
| could you make the page go up a little | ❌ | ✅ (LLM) | Could you make the page? | Go up a little. | Could you make the page go up a little? | [('scroll', 'up')] |
| what is the weather like in mumbai today | ❌ | ✅ (LLM) | What is the weather like in Mumbai to? | Today. | What is the weather like in Mumbai today? | [('search', 'weather in Mumbai today')] |
| I need directions to the nearest metro station | ❌ | ❌ (LLM) | I need directions to the new. | Here is Metro Station. | I need directions to the nearest metro station. | [('search', 'nearest metro station')] |
| thank you so much | ✅ | ✅ | Thank you so much. | Thank you so much. | [] |
