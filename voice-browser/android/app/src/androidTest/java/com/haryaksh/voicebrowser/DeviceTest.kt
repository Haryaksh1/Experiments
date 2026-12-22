package com.haryaksh.voicebrowser

import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** Runs the app on a device and feeds it sentences as if they were heard. */
@RunWith(AndroidJUnit4::class)
class DeviceTest {
    private fun <T> read(scenario: ActivityScenario<MainActivity>, get: (MainActivity) -> T): T {
        var value: T? = null
        scenario.onActivity { value = get(it) }
        @Suppress("UNCHECKED_CAST") return value as T
    }

    private fun waitFor(seconds: Int, check: () -> Boolean): Boolean {
        repeat(seconds * 2) { if (check()) return true; Thread.sleep(500) }
        return check()
    }

    private fun evalInt(scenario: ActivityScenario<MainActivity>, js: String): Int {
        var y = -1
        scenario.onActivity { a -> a.web.evaluateJavascript(js) { y = it.toIntOrNull() ?: -1 } }
        waitFor(3) { y >= 0 }
        return y
    }

    private fun scrollY(scenario: ActivityScenario<MainActivity>) = evalInt(scenario, "Math.round(scrollY)")

    @Test fun searchesAndScrollsFromSpokenSentences() {
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            assertTrue("home page did not load", waitFor(30) { read(scenario) { it.web.url.orEmpty() }.contains("bing.com") })

            scenario.onActivity { it.handle("search for cute cats") }
            assertTrue("search did not run", waitFor(30) { read(scenario) { it.web.url.orEmpty() }.contains("q=cute+cats") })
            // The emulator can be slow to lay out the results, so wait until the page is taller than the screen
            waitFor(20) { evalInt(scenario, "document.readyState == 'complete' && document.documentElement.scrollHeight > innerHeight + 200 ? 1 : 0") == 1 }

            val before = scrollY(scenario)
            // A slow emulator can drop a single scroll while it is still drawing, so give the spoken command up to 3 tries
            val scrolled = (1..3).any {
                scenario.onActivity { it.handle("scroll down") }
                waitFor(10) { scrollY(scenario) > before }
            }
            assertTrue("page did not scroll", scrolled)

            scenario.onActivity { it.handle("go to wikipedia") }
            assertTrue("site did not open", waitFor(30) { read(scenario) { it.web.url.orEmpty() }.contains("wikipedia.org") })

            scenario.onActivity { it.handle("go back") }
            assertTrue("back did not work", waitFor(20) { read(scenario) { it.web.url.orEmpty() }.contains("bing.com") })
        }
    }
}
