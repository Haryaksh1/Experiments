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

    private fun scrollY(scenario: ActivityScenario<MainActivity>): Int {
        var y = -1
        scenario.onActivity { a -> a.web.evaluateJavascript("Math.round(scrollY)") { y = it.toIntOrNull() ?: -1 } }
        waitFor(3) { y >= 0 }
        return y
    }

    @Test fun searchesAndScrollsFromSpokenSentences() {
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            assertTrue("home page did not load", waitFor(30) { read(scenario) { it.web.url.orEmpty() }.contains("bing.com") })

            scenario.onActivity { it.handle("search for cute cats") }
            assertTrue("search did not run", waitFor(30) { read(scenario) { it.web.url.orEmpty() }.contains("q=cute+cats") })
            Thread.sleep(3000)

            val before = scrollY(scenario)
            scenario.onActivity { it.handle("scroll down") }
            assertTrue("page did not scroll", waitFor(10) { scrollY(scenario) > before })

            scenario.onActivity { it.handle("go to wikipedia") }
            assertTrue("site did not open", waitFor(30) { read(scenario) { it.web.url.orEmpty() }.contains("wikipedia.org") })

            scenario.onActivity { it.handle("go back") }
            assertTrue("back did not work", waitFor(20) { read(scenario) { it.web.url.orEmpty() }.contains("bing.com") })
        }
    }
}
