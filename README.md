# Jarvis

Jarvis is a local voice assistant for Windows. You talk to it, it answers out loud,
and it can look at your screen when a question is about the screen. Speech stays on
your machine — no cloud voice service, no account.

Install (Windows 10/11, Python 3.10+): `pip install -r requirements.txt`. Voice
models download into `models/` on first run, only after you confirm.

Run: `python Jarvis.py`. A prebuilt `Jarvis.exe` is on the Releases page.

Commands: `/help`, `/status`, `/model`, `/voices`, `/tts on|off`, `/mic on|off`,
`/stt auto|vosk|whisper`, `/clear`, `/tray`. Hotkeys: F9 toggles the microphone,
F10 toggles spoken replies.

`jarvis_config.json` sits next to `Jarvis.py` or the exe and stores the provider,
address, model and voice. The first launch asks `[1] English / [2] Русский`
(Enter = English); the choice is saved there. Override it with `JARVIS_LANG=en`
or `JARVIS_LANG=ru`.

Current release: **v0.2.2**.
