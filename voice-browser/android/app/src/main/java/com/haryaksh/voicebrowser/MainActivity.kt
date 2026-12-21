package com.haryaksh.voicebrowser

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.view.Gravity
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONObject
import java.net.URLEncoder

/** A browser you drive by voice. Speech is recognised on the phone when the phone supports it. */
class MainActivity : Activity() {
    internal lateinit var web: WebView  // internal so the device test can read the page address
    private lateinit var status: TextView
    private lateinit var toggle: Button
    private var recognizer: SpeechRecognizer? = null
    private var listening = false
    private val main = Handler(Looper.getMainLooper())
    private val queue = ArrayDeque<Step>()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val dark = Color.parseColor("#100a05")
        val lime = Color.parseColor("#dcf24f")

        status = TextView(this).apply {
            setTextColor(Color.parseColor("#f1e9d8")); textSize = 14f
            text = "Tap Start talking, then say what you want"
            layoutParams = LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f)
        }
        toggle = Button(this).apply {
            text = "Start talking"; setTextColor(dark); setBackgroundColor(lime); isAllCaps = false
            setOnClickListener { if (listening) stopListening() else startListening() }
        }
        val beta = TextView(this).apply {
            text = "BETA"; setTextColor(lime); textSize = 11f; typeface = Typeface.DEFAULT_BOLD; setPadding(0, 0, 24, 0)
        }
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL
            setBackgroundColor(dark); setPadding(32, 24, 24, 24)
            addView(beta); addView(status); addView(toggle)
        }
        web = WebView(this).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            webViewClient = object : WebViewClient() {
                override fun onPageFinished(view: WebView, url: String) = runNextSoon(600)
            }
            layoutParams = LinearLayout.LayoutParams(MATCH_PARENT, 0, 1f)
        }
        setContentView(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(bar, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
            addView(web)
        })
        web.loadUrl(Commands.HOME)
    }

    // Listening

    private fun startListening() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 1)
            return
        }
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            status.text = "This phone has no speech recognition installed."
            return
        }
        listening = true
        toggle.text = "Stop"
        listenOnce()
    }

    private fun stopListening() {
        listening = false
        toggle.text = "Start talking"
        recognizer?.destroy(); recognizer = null
        status.text = "Paused"
    }

    private fun listenOnce() {
        if (!listening) return
        recognizer?.destroy()
        val onDevice = Build.VERSION.SDK_INT >= 31 && SpeechRecognizer.isOnDeviceRecognitionAvailable(this)
        recognizer = (if (onDevice) SpeechRecognizer.createOnDeviceSpeechRecognizer(this)
                      else SpeechRecognizer.createSpeechRecognizer(this)).apply {
            setRecognitionListener(object : RecognitionListener {
                override fun onReadyForSpeech(p: Bundle?) { status.text = if (onDevice) "Listening, on this phone" else "Listening" }
                override fun onResults(results: Bundle) {
                    val heard = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull().orEmpty()
                    handle(heard)
                    main.postDelayed({ listenOnce() }, 400)
                }
                override fun onError(error: Int) { main.postDelayed({ listenOnce() }, if (error == SpeechRecognizer.ERROR_RECOGNIZER_BUSY) 800 else 250) }
                override fun onBeginningOfSpeech() {}
                override fun onRmsChanged(rms: Float) {}
                override fun onBufferReceived(b: ByteArray?) {}
                override fun onEndOfSpeech() { status.text = "Working on it" }
                override fun onPartialResults(p: Bundle?) {}
                override fun onEvent(t: Int, p: Bundle?) {}
            })
        }
        recognizer?.startListening(Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true)
        })
    }

    override fun onRequestPermissionsResult(code: Int, permissions: Array<String>, grants: IntArray) {
        if (grants.firstOrNull() == PackageManager.PERMISSION_GRANTED) startListening()
        else status.text = "VoiceBrowser needs the microphone to hear you."
    }

    // Doing what was said

    /** Runs what was heard. The device test calls this directly, since an emulator has no voice. */
    internal fun handle(heard: String) {
        if (heard.isBlank()) return
        val steps = Commands.steps(heard)
        if (steps.isEmpty()) { status.text = "Heard \"$heard\" but didn't catch a command"; return }
        status.text = "\"$heard\""
        queue.clear(); queue.addAll(steps)
        runNextSoon(0)
    }

    private fun runNextSoon(delay: Long) {
        main.removeCallbacks(runNext)
        if (queue.isNotEmpty()) main.postDelayed(runNext, delay)
    }

    private val runNext = Runnable {
        val step = queue.removeFirstOrNull() ?: return@Runnable
        val navigates = run(step)
        if (!navigates) runNextSoon(500)  // otherwise onPageFinished runs the next step
    }

    /** Runs one step. Returns true if it loads a page, so the next step waits for it. */
    private fun run(step: Step): Boolean {
        val arg = step.arg.orEmpty()
        when (step.action) {
            "search" -> web.loadUrl("${Commands.HOME}/search?q=" + URLEncoder.encode(arg, "UTF-8"))
            "open" -> web.loadUrl(arg)
            "new_tab", "close_tab" -> web.loadUrl(Commands.HOME)
            "close_browser" -> { stopListening(); finish() }
            "back" -> if (web.canGoBack()) web.goBack() else return false
            "forward" -> if (web.canGoForward()) web.goForward() else return false
            "refresh" -> web.reload()
            "result" -> { js(OPEN_RESULT.replace("N", step.number.toString())) { if (it != "-1") say("Only $it results on this page") }; return true }
            "click" -> { js(CLICK + "(" + JSONObject.quote(arg.replace(Regex("^(?:the|a)\\s+|\\s+(?:link|button)$", RegexOption.IGNORE_CASE), "")) + ")") { if (it == "false") say("Nothing on the page matches \"$arg\"") }; return false }
            "scroll" -> { js(when (arg) { "top" -> "scrollTo(0,0)"; "bottom" -> "scrollTo(0,document.body.scrollHeight)"; "up" -> "scrollBy(0,-innerHeight*0.8)"; else -> "scrollBy(0,innerHeight*0.8)" }); return false }
            "type" -> { js(TYPE + "(" + JSONObject.quote(arg) + ")"); return false }
            "enter" -> { js(ENTER); return true }
            else -> return false
        }
        return true
    }

    private fun js(code: String, done: (String) -> Unit = {}) = web.evaluateJavascript(code) { done(it ?: "") }
    private fun say(text: String) = main.post { status.text = text }

    override fun onBackPressed() { if (web.canGoBack()) web.goBack() else super.onBackPressed() }
    override fun onDestroy() { recognizer?.destroy(); super.onDestroy() }

    companion object {
        // Bing's organic results, the same selector the Windows app uses
        const val OPEN_RESULT = """(() => { const a = document.querySelectorAll('#b_results > li.b_algo h2 a');
            if (a.length < N) return a.length; location.href = a[N - 1].href; return -1; })()"""
        // Clicks the visible element whose text matches, exact matches before partial ones
        const val CLICK = """(want => { const norm = s => (s || '').toLowerCase().replace(/[^a-z0-9]/g, ''); want = norm(want);
            const els = document.querySelectorAll('a, button, [role=button], [role=link], input[type=submit], input[type=button]');
            let partial = null;
            for (const e of els) { const r = e.getBoundingClientRect(); if (!r.width || !r.height) continue;
              const t = norm(e.innerText || e.getAttribute('aria-label') || e.value || e.title); if (!t) continue;
              if (t === want) { e.click(); return true; } if (!partial && t.includes(want)) partial = e; }
            if (partial) { partial.click(); return true; } return false; })"""
        const val TYPE = """(text => { let e = document.activeElement;
            if (!e || !e.matches('input, textarea, [contenteditable=true]')) e = [...document.querySelectorAll('input[type=text], input[type=search], input:not([type]), textarea')].find(x => x.offsetParent);
            if (!e) return false; e.focus();
            if (e.isContentEditable) e.innerText += text; else { const set = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e), 'value').set; set.call(e, (e.value || '') + text); }
            e.dispatchEvent(new Event('input', { bubbles: true })); return true; })"""
        const val ENTER = """(() => { const e = document.activeElement;
            if (e && e.form) { e.form.requestSubmit ? e.form.requestSubmit() : e.form.submit(); return true; }
            if (e) ['keydown', 'keyup'].forEach(t => e.dispatchEvent(new KeyboardEvent(t, { key: 'Enter', keyCode: 13, bubbles: true }))); return false; })()"""
    }
}
