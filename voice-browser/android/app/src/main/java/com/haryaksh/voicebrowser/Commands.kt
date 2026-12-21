package com.haryaksh.voicebrowser

// The same rules as parse() and parse_steps() in v4/assistant.py, so the phone understands the same sentences.

data class Step(val action: String, val arg: String? = null, val number: Int = 0)

object Commands {
    private val ORDINALS = linkedMapOf(
        "first" to 1, "one" to 1, "second" to 2, "two" to 2, "third" to 3, "three" to 3,
        "fourth" to 4, "four" to 4, "fifth" to 5, "five" to 5, "sixth" to 6, "six" to 6,
        "seventh" to 7, "seven" to 7, "eighth" to 8, "eight" to 8, "ninth" to 9, "nine" to 9,
        "tenth" to 10, "ten" to 10,
    )
    private val NUM = "(\\d+|" + ORDINALS.keys.joinToString("|") + ")(?:st|nd|rd|th)?"
    private const val PAGE_WORD = "(?:result|link|web ?page|page|web ?site|site|one)\\b"

    // Order matters, the first match wins, so search beats open
    private val RULES = listOf(
        "type" to "^type (.+)",
        "search" to "\\bsearch (?:for )?(.+)",
        "search" to "^(?:find(?: me)?|look up|show me) (.+)",
        "result" to "\\b(?:open|click) (?:the )?$NUM $PAGE_WORD",
        "result" to "\\b(?:open|click) (?:the )?$PAGE_WORD (?:number )?$NUM",
        "new_tab" to "\\bnew tab\\b",
        "close_browser" to "\\bclose (?:the )?(?:browser|chrome|window)\\b",
        "close_tab" to "\\bclose (?:the |this )?tab\\b",
        "scroll" to "\\b(bottom|top|end|start) of (?:the |this )?page\\b",
        "open" to "\\b(?:open|go to) (?:the )?(.+)",
        "click" to "\\bclick (?:on )?(.+)",
        "scroll" to "\\bscroll (down|up)\\b",
        "back" to "\\bback\\b",
        "forward" to "\\bforward\\b",
        "refresh" to "\\b(?:refresh|reload)\\b",
        "enter" to "\\bpress enter\\b|^enter$",
    ).map { (action, pattern) -> action to Regex(pattern, RegexOption.IGNORE_CASE) }

    private val NEW_TAB = Regex("\\b(?:in |and )?(?:open )?(?:a )?new tab\\b", RegexOption.IGNORE_CASE)
    private val AND = Regex(",?\\s+and\\s+(?:then\\s+)?", RegexOption.IGNORE_CASE)
    private val BROWSER_WORDS = setOf("browser", "chrome", "google chrome", "chromium", "web browser")
    const val HOME = "https://www.bing.com"

    fun toUrl(spoken: String): String {
        var site = spoken.lowercase().replace(" dot ", ".").replace(" ", "")
        if (site.startsWith("http")) return site
        if ("." !in site) site += ".com"
        return "https://$site"
    }

    fun parse(raw: String): Step? {
        val text = raw.replace(Regex("(?<=\\d),(?=\\d)"), "")
            .replace(Regex("\\s*[,;]\\s*"), " ").trim().trim(' ', '.', '!', '?')
        for ((action, regex) in RULES) {
            val m = regex.find(text) ?: continue
            val arg = m.groupValues.getOrNull(1)?.takeIf { it.isNotEmpty() }?.trim(' ', '.', ',', '!', '?')
            return when (action) {
                "result" -> Step(action, number = arg!!.toIntOrNull() ?: ORDINALS.getValue(arg.lowercase()))
                "open" -> when {
                    arg!!.lowercase() in BROWSER_WORDS -> Step("open", HOME)
                    arg.lowercase().replace(" dot ", ".").split(" ").size > 3 -> Step("search", arg)
                    else -> Step("open", toUrl(arg))
                }
                "scroll" -> Step(action, mapOf("end" to "bottom", "start" to "top")[arg!!.lowercase()] ?: arg.lowercase())
                else -> Step(action, arg)
            }
        }
        return null
    }

    /** "new tab and search cats" or "open the second result and scroll down" become several steps. */
    fun steps(text: String): List<Step> {
        if (NEW_TAB.containsMatchIn(text)) {
            val rest = parse(NEW_TAB.replace(text, " "))
            return listOf(Step("new_tab")) + listOfNotNull(rest)
        }
        val clauses = text.trim().split(AND)
        val steps = mutableListOf<Step>()
        for ((i, clause) in clauses.withIndex()) {
            val step = parse(clause) ?: return emptyList()
            if (step.action == "search" || step.action == "type") {
                // A query keeps the rest ("search for cats and dogs") except commands at the end ("... and open the first result")
                val after = clauses.drop(i + 1)
                var k = after.size
                while (k > 0 && parse(after[k - 1])?.action !in setOf(null, "search", "type", "open")) k--
                steps += parse(clauses.subList(i, i + 1 + k).joinToString(" and "))!!
                steps += after.drop(k).mapNotNull { parse(it) }
                break
            }
            steps += step
        }
        // "open browser and search ..." needs no separate step to open the browser
        return steps.filterIndexed { k, s -> !(s == Step("open", HOME) && k < steps.size - 1) }
    }
}
