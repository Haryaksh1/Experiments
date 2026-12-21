package com.haryaksh.voicebrowser

import org.junit.Assert.assertEquals
import org.junit.Test

class CommandsTest {
    @Test fun singleCommands() {
        assertEquals(Step("search", "cute cats"), Commands.parse("Search for cute cats."))
        assertEquals(Step("open", "https://youtube.com"), Commands.parse("open YouTube"))
        assertEquals(Step("result", number = 2), Commands.parse("open the second result"))
        assertEquals(Step("scroll", "bottom"), Commands.parse("go to the end of the page"))
        assertEquals(Step("click", "sign in"), Commands.parse("click on sign in"))
        assertEquals(Step("search", "best places to visit in kerala"), Commands.parse("open the best places to visit in kerala"))
        assertEquals(Step("search", "laptops under 50000"), Commands.parse("search for laptops under 50,000"))
        assertEquals(null, Commands.parse("thank you"))
    }

    @Test fun severalSteps() {
        assertEquals(listOf(Step("new_tab"), Step("search", "paneer butter masala recipe")),
            Commands.steps("open a new tab and search for paneer butter masala recipe"))
        assertEquals(listOf(Step("search", "cats and dogs")), Commands.steps("search for cats and dogs"))
        assertEquals(listOf(Step("search", "cheap phones"), Step("result", number = 1)),
            Commands.steps("search for cheap phones and open the first result"))
        assertEquals(listOf(Step("search", "news")), Commands.steps("open browser and search for news"))
    }
}
