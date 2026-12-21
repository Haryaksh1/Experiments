"""Builds release/VoiceBrowser-Setup.exe.

    python build.py <work folder>

Run it with a clean Python that has only the app's packages (CPU torch, numpy 1.26.4, openai-whisper,
faster-whisper, silero-vad, sounddevice, keyboard, playwright, pywebview, pyinstaller). Needs Inno Setup 6
for the last step. Speech models are not bundled: they download on first start.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
work = os.path.abspath(sys.argv[1])

subprocess.run([
    sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed", "--name", "VoiceBrowser",
    "--distpath", os.path.join(work, "dist"), "--workpath", os.path.join(work, "build"), "--specpath", work,
    "--paths", ROOT, "--paths", os.path.join(ROOT, "voice_training"),
    "--icon", os.path.join(HERE, "icon.ico"),
    "--add-data", os.path.join(HERE, "ui.html") + os.pathsep + ".",
    "--collect-data", "whisper", "--collect-all", "silero_vad", "--collect-all", "playwright",
    "--collect-all", "webview", "--collect-all", "_sounddevice_data",
    "--collect-all", "faster_whisper", "--collect-all", "ctranslate2", "--collect-all", "av",
    "--collect-submodules", "tiktoken_ext", "--hidden-import", "tiktoken_ext.openai_public",
    "--exclude-module", "matplotlib", "--exclude-module", "pandas", "--exclude-module", "IPython",
    os.path.join(HERE, "app.py"),
], check=True)

iscc = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Inno Setup 6", "ISCC.exe")
if not os.path.exists(iscc):
    iscc = r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
subprocess.run([iscc, "/DDist=" + os.path.join(work, "dist", "VoiceBrowser"),
                "/DOutDir=" + os.path.join(ROOT, "release"), os.path.join(HERE, "installer.iss")], check=True)
print("Built", os.path.join(ROOT, "release", "VoiceBrowser-Setup.exe"))
