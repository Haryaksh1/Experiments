# Speech model comparison on session 'test' (46 clips never used in training)

| Metric | `base` | `models/whisper-base-me.pt` | `small` | `models/whisper-small-me.pt` |
|---|---|---|---|---|
| WER all | 50.4% | 33.5% | 29.8% | 25.4% |
| WER cmd | 61.5% | 28.2% | 21.8% | 14.1% |
| WER free | 16.9% | 15.7% | 15.7% | 12.4% |
| WER names | 76.5% | 58.0% | 53.1% | 50.6% |
| commands right | 7/35 | 11/35 | 15/35 | 15/35 |
| sentences exactly right | 9/46 | 13/46 | 18/46 | 20/46 |
| WER general English (21 clips) | 2.6% | 2.6% | 2.6% | 1.9% |
| seconds to transcribe one clip (CPU) | 1.6 s | 1.0 s | 3.0 s | 2.4 s |

Lower WER is better. Commands right counts sentences the rule parser turns into a browser action.

## `base`

| Category | Said | Heard | Word errors |
|---|---|---|---|
| cmd | search for artificial intelligence courses | Search for active visual intelligence courses. | 2 |
| cmd | open twitter | Openli4 Press Settings. Openioh def. | 5 |
| cmd | go to reddit.com | Go to reddit.com. | 0 |
| cmd | open the fifth result | Open the web browser result. | 2 |
| cmd | scroll down please | Scroll down please. | 0 |
| cmd | scroll up a bit | Scroll up a bit. | 0 |
| cmd | go back one page | Go back amongst those. | 2 |
| cmd | refresh | Voice commands from bottom to bottom. Volunteer to cloud on | 10 |
| cmd | open a new tab and search for football news | Open a new tab for input buttons. | 4 |
| cmd | close this tab | Close the tab. | 1 |
| cmd | click on contact us | Click on contactors. | 2 |
| cmd | search for java interview questions | Search for | 3 |
| cmd | open netflix | Open it, clicks. | 2 |
| cmd | search for bus tickets to jaipur | gor's website. | 6 |
| cmd | open instagram in a new tab | Open Instagram, and a new tab. | 1 |
| cmd | type my name is harman | Type my name as Urban. | 2 |
| cmd | search for how to learn guitar | Search for how to land it on. | 3 |
| cmd | open result number two | Open results from 2. | 3 |
| free | show me funny dog videos | Show me funny dog videos. | 0 |
| free | I want to read about the solar system | I want to read about full-assystem. | 3 |
| free | find the cheapest flight to chennai and open the first result | Find the cheapest flight to Chennai and open the first result. | 0 |
| free | could you take me to the top of the page | Would you take me to the top of the page? | 1 |
| free | what is the temperature in kolkata right now | What is the temperature in cold cutter right now? | 2 |
| free | show me the best books of this year | Show me the best books of this year. | 0 |
| free | find me a recipe for chocolate cake | Find me a recipe for chocolate cake. | 0 |
| free | I want to see the latest iphone reviews | I want to see the latest iPhone reviews. | 0 |
| free | help me find a coding bootcamp | Help me find a coding book here. | 2 |
| free | show me photos of the himalayas | Show me what was up dim alias. | 5 |
| free | find a hospital near me | Sign the hospital near me. | 2 |
| free | what are the top tech news today | What are the top tech news today? | 0 |
| names | search for lodhi garden timings | Search for Lodi Garden timings. | 1 |
| names | search for hampi ruins | Search for, welcome producer means to somebody. | 5 |
| names | search for pav bhaji recipe | Search for Power By The Recipe. | 3 |
| names | search for whitefield tech parks | Search for white field deck blocks. | 4 |
| names | search for golden temple amritsar | Search for golden blur Spencer. | 2 |
| names | search for rohit sharma batting average | Search for, search for my waiting average. | 4 |
| names | search for lucknow kebabs | Search for, let me come up. | 4 |
| names | search for coorg coffee estates | Search for cool, coffee estates. | 1 |
| names | search for vada pav in dadar | Search for what I go in the other. | 5 |
| names | search for andheri to bandra local train | Search for un-very-to-panda local terrain. | 4 |
| names | search for jim corbett national park | forward training bug. | 6 |
| names | search for idli sambar near me | Search for, at least on Banyan view. | 5 |
| names | search for priyanka chopra films | Search for pre-enriched over-of-films. | 4 |
| names | search for varanasi ghats | Search for a run as he gets. | 5 |
| names | search for kolkata rosogolla | Search for, call the address of the web browser. | 7 |
| names | search for manali snowfall | Search for, analysis, snowball. | 2 |

## `models/whisper-base-me.pt`

| Category | Said | Heard | Word errors |
|---|---|---|---|
| cmd | search for artificial intelligence courses | search for artificial intelligence courses | 0 |
| cmd | open twitter | open vatar | 1 |
| cmd | go to reddit.com | go to reddit.com | 0 |
| cmd | open the fifth result | open the first result | 1 |
| cmd | scroll down please | scroll down please | 0 |
| cmd | scroll up a bit | scroll up a little | 1 |
| cmd | go back one page | go back vantage | 2 |
| cmd | refresh | refresh | 0 |
| cmd | open a new tab and search for football news | open a new tab for football games | 3 |
| cmd | close this tab | close the tab | 1 |
| cmd | click on contact us | click on contact us | 0 |
| cmd | search for java interview questions | search for java interv University s | 3 |
| cmd | open netflix | open it clicks | 2 |
| cmd | search for bus tickets to jaipur | search for bostigat for japur | 4 |
| cmd | open instagram in a new tab | open instagram in a new tab | 0 |
| cmd | type my name is harman | type my name is urban | 1 |
| cmd | search for how to learn guitar | search for how to lend it out | 3 |
| cmd | open result number two | open result number two | 0 |
| free | show me funny dog videos | show me funny dog videos | 0 |
| free | I want to read about the solar system | I want to read about fuller system | 2 |
| free | find the cheapest flight to chennai and open the first result | find the cheapest flight to jn i and open the first result | 2 |
| free | could you take me to the top of the page | would you take me to the top of the page | 1 |
| free | what is the temperature in kolkata right now | what is the temperature in cold kata right now | 2 |
| free | show me the best books of this year | show me the best books of this year | 0 |
| free | find me a recipe for chocolate cake | find me a recipe for chocolate cake | 0 |
| free | I want to see the latest iphone reviews | I want to see the latest iPhone reviews | 0 |
| free | help me find a coding bootcamp | help me find out a coding book here | 3 |
| free | show me photos of the himalayas | show me how to adapt dimalias | 4 |
| free | find a hospital near me | find a hospital near me | 0 |
| free | what are the top tech news today | what are the top tech news today | 0 |
| names | search for lodhi garden timings | search for lothigarden timings | 2 |
| names | search for hampi ruins | search for hampiru instruction | 2 |
| names | search for pav bhaji recipe | search for power recipe | 2 |
| names | search for whitefield tech parks | search for white field textbooks | 3 |
| names | search for golden temple amritsar | search for golden table of richard | 3 |
| names | search for rohit sharma batting average | search for ruchar mav vatting average | 3 |
| names | search for lucknow kebabs | search for latinu kebabs | 1 |
| names | search for coorg coffee estates | search for kohr coffee estates | 1 |
| names | search for vada pav in dadar | search for what i go into the other | 6 |
| names | search for andheri to bandra local train | search for unberry to pandal opal train | 3 |
| names | search for jim corbett national park | forward national bug | 5 |
| names | search for idli sambar near me | search for it list on banyan view | 5 |
| names | search for priyanka chopra films | search for pre-engarch over films | 3 |
| names | search for varanasi ghats | search for a rms ehertz | 3 |
| names | search for kolkata rosogolla | search for golgata rasubulla | 2 |
| names | search for manali snowfall | search for minalis snow vol | 3 |

## `small`

| Category | Said | Heard | Word errors |
|---|---|---|---|
| cmd | search for artificial intelligence courses | Search for artificial intelligence courses. | 0 |
| cmd | open twitter | Open Twitter. | 0 |
| cmd | go to reddit.com | Go to reddit.com. | 0 |
| cmd | open the fifth result | Open the web browser. | 2 |
| cmd | scroll down please | Scroll down please. | 0 |
| cmd | scroll up a bit | Scroll up a bit. | 0 |
| cmd | go back one page | Go back one page. | 0 |
| cmd | refresh | Refresh. | 0 |
| cmd | open a new tab and search for football news | Open a new tab or put your name. | 5 |
| cmd | close this tab | Go to the tab. | 3 |
| cmd | click on contact us | Click on Contact Us. | 0 |
| cmd | search for java interview questions | Search for Java interview questions. | 0 |
| cmd | open netflix | Open Netflix. | 0 |
| cmd | search for bus tickets to jaipur | Search for results to get to Change App. | 5 |
| cmd | open instagram in a new tab | Open Instagram, open a new tab. | 1 |
| cmd | type my name is harman | Type my name is Herman. | 1 |
| cmd | search for how to learn guitar | Search for how to learn guitar. | 0 |
| cmd | open result number two | Open result number two. | 0 |
| free | show me funny dog videos | Show me funny dog videos. | 0 |
| free | I want to read about the solar system | I want to read about fuller system. | 2 |
| free | find the cheapest flight to chennai and open the first result | Find the cheapest flight to Chennai and open the first result. | 0 |
| free | could you take me to the top of the page | Would you take me to the top of the page? | 1 |
| free | what is the temperature in kolkata right now | What is the temperature in cold cutter right now? | 2 |
| free | show me the best books of this year | Show me the best books of this year. | 0 |
| free | find me a recipe for chocolate cake | Find me a recipe for chocolate cake. | 0 |
| free | I want to see the latest iphone reviews | Now I want to see the latest iPhone reviews. | 1 |
| free | help me find a coding bootcamp | Help me find a recording boot camp. | 3 |
| free | show me photos of the himalayas | Show me photos of the malias. | 1 |
| free | find a hospital near me | Sign the hospital name. | 4 |
| free | what are the top tech news today | What are the top tech news today? | 0 |
| names | search for lodhi garden timings | Search for load the garden timings. | 2 |
| names | search for hampi ruins | Search for Amperu Instructions. | 2 |
| names | search for pav bhaji recipe | Search for PowerWidi Recipe. | 2 |
| names | search for whitefield tech parks | Search for whitefield tech box. | 1 |
| names | search for golden temple amritsar | Search for, golden temple of red sir. | 3 |
| names | search for rohit sharma batting average | Search for Roots on my batting average. | 3 |
| names | search for lucknow kebabs | Search for Lucknow kebabs. | 0 |
| names | search for coorg coffee estates | Search for, cool coffee estates. | 1 |
| names | search for vada pav in dadar | Search for what I want in the other. | 5 |
| names | search for andheri to bandra local train | Search for, undere to pander local train. | 2 |
| names | search for jim corbett national park | Superb | 6 |
| names | search for idli sambar near me | Search for at least on the new. | 5 |
| names | search for priyanka chopra films | Search for pre-engaged opera films. | 3 |
| names | search for varanasi ghats | Search for our RNSE cards. | 3 |
| names | search for kolkata rosogolla | Search for, call God, the Rasulullah. | 4 |
| names | search for manali snowfall | Search for Monalees, Snowfall. | 1 |

## `models/whisper-small-me.pt`

| Category | Said | Heard | Word errors |
|---|---|---|---|
| cmd | search for artificial intelligence courses | search for artificial intelligence courses | 0 |
| cmd | open twitter | open twitter | 0 |
| cmd | go to reddit.com | go to reddit.com | 0 |
| cmd | open the fifth result | open the fifth result | 0 |
| cmd | scroll down please | scroll down please | 0 |
| cmd | scroll up a bit | scroll up a little bit | 1 |
| cmd | go back one page | go back one page | 0 |
| cmd | refresh | refresh | 0 |
| cmd | open a new tab and search for football news | open a new tab for football news | 2 |
| cmd | close this tab | go to the tab | 3 |
| cmd | click on contact us | click on contact us | 0 |
| cmd | search for java interview questions | search for java interview questions | 0 |
| cmd | open netflix | open netflix | 0 |
| cmd | search for bus tickets to jaipur | search for the most secrets for jaipur | 4 |
| cmd | open instagram in a new tab | open instagram in a new tab | 0 |
| cmd | type my name is harman | type my name is herman | 1 |
| cmd | search for how to learn guitar | search for how to learn guitar | 0 |
| cmd | open result number two | open result number two | 0 |
| free | show me funny dog videos | show me funny dog videos | 0 |
| free | I want to read about the solar system | I want to read about fuller system | 2 |
| free | find the cheapest flight to chennai and open the first result | find the cheapest flight to chennai and open the first result | 0 |
| free | could you take me to the top of the page | would you take me to the top of the page | 1 |
| free | what is the temperature in kolkata right now | what is the temperature in kolkata right now | 0 |
| free | show me the best books of this year | show me the best books of this year | 0 |
| free | find me a recipe for chocolate cake | find me a recipe for chocolate cake | 0 |
| free | I want to see the latest iphone reviews | I want to see the latest iPhone reviews | 0 |
| free | help me find a coding bootcamp | help me find a recording book here | 3 |
| free | show me photos of the himalayas | show me photos of the malayas | 1 |
| free | find a hospital near me | sign the hospital name | 4 |
| free | what are the top tech news today | what are the top tech news today | 0 |
| names | search for lodhi garden timings | search for lo di garden timings | 2 |
| names | search for hampi ruins | search for hampirou instaurant | 2 |
| names | search for pav bhaji recipe | search for power byg recipe | 2 |
| names | search for whitefield tech parks | search for whitefield tech clubs | 1 |
| names | search for golden temple amritsar | search for kohliudin templeamritsar | 3 |
| names | search for rohit sharma batting average | search for rohacharma batting average | 2 |
| names | search for lucknow kebabs | search for laknow kebabs | 1 |
| names | search for coorg coffee estates | search for kohr coffee estates | 1 |
| names | search for vada pav in dadar | search for what i go in the other | 5 |
| names | search for andheri to bandra local train | search for hundari to pander lukhildrain | 4 |
| names | search for jim corbett national park | go forward national park | 4 |
| names | search for idli sambar near me | search for idli sambani anniu | 3 |
| names | search for priyanka chopra films | search for pre-engagement over the films | 4 |
| names | search for varanasi ghats | search for our hirannessy cards | 3 |
| names | search for kolkata rosogolla | search for kolkata rasubulla | 1 |
| names | search for manali snowfall | search for manalis snow ball | 3 |
