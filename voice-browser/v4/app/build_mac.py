"""Builds release/VoiceBrowser-mac-beta.dmg on a Mac.

    python build_mac.py <work folder>

Same packages as build.py, minus keyboard and Inno Setup. Speech models are not bundled, they download on first start.
The app is signed ad hoc, not by a registered developer, so the first launch needs right click and Open.
"""
import os
import plistlib
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
work = os.path.abspath(sys.argv[1])
dist = os.path.join(work, "dist")

subprocess.run([
    sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed", "--name", "VoiceBrowser",
    "--osx-bundle-identifier", "com.haryaksh.voicebrowser",
    "--distpath", dist, "--workpath", os.path.join(work, "build"), "--specpath", work,
    "--paths", ROOT, "--paths", os.path.join(ROOT, "voice_training"),
    "--icon", os.path.join(HERE, "icon.png"),
    "--add-data", os.path.join(HERE, "ui.html") + os.pathsep + ".",
    "--collect-data", "whisper", "--collect-all", "silero_vad", "--collect-all", "playwright",
    "--collect-all", "webview", "--collect-all", "_sounddevice_data",
    "--collect-all", "faster_whisper", "--collect-all", "ctranslate2", "--collect-all", "av",
    "--collect-submodules", "tiktoken_ext", "--hidden-import", "tiktoken_ext.openai_public",
    "--exclude-module", "matplotlib", "--exclude-module", "pandas", "--exclude-module", "IPython",
    os.path.join(HERE, "app.py"),
], check=True)

app = os.path.join(dist, "VoiceBrowser.app")
info = os.path.join(app, "Contents", "Info.plist")
with open(info, "rb") as f:
    plist = plistlib.load(f)
# macOS only lets an app use the microphone if it says why
plist["NSMicrophoneUsageDescription"] = "VoiceBrowser listens for your spoken commands. Your voice stays on this device."
# and why it wants to drive Safari, which macOS asks the person to allow once
plist["NSAppleEventsUsageDescription"] = "VoiceBrowser opens, searches, scrolls and clicks in Safari when you ask it to."
plist["CFBundleDisplayName"] = "VoiceBrowser"
plist["CFBundleShortVersionString"] = "4.0"
with open(info, "wb") as f:
    plistlib.dump(plist, f)
subprocess.run(["codesign", "--force", "--deep", "--sign", "-", app], check=True)

out = os.path.join(ROOT, "release")
os.makedirs(out, exist_ok=True)
stage = os.path.join(work, "dmg")
shutil.rmtree(stage, ignore_errors=True)
os.makedirs(stage)
shutil.copytree(app, os.path.join(stage, "VoiceBrowser.app"), symlinks=True)
os.symlink("/Applications", os.path.join(stage, "Applications"))
# ULMO is LZMA compression, a much smaller download than the default zlib, and opens on any recent macOS
dmg = os.path.join(out, "VoiceBrowser-mac-beta.dmg")
subprocess.run(["hdiutil", "create", "-volname", "VoiceBrowser", "-srcfolder", stage, "-ov", "-format", "ULMO", dmg],
               check=True)
print("Built", dmg)
