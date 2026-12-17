# Jarvis

**Jarvis: a local voice assistant with PC vision and streaming TTS.**

Jarvis runs on your own desktop. You talk to it, it looks at your screen when the question is about the screen, and it answers out loud. The voice part stays on the machine — no cloud speech service, no account.

Current release: **v0.2.1** (alpha).

## Features

- **Local voice stack (Vosk + Piper)** — wake word and speech recognition through Vosk, synthesis through Piper, all offline. Optional faster-whisper for longer dictation. Audio never leaves the machine.
- **PC vision** — grab a screenshot, hand it to a vision-capable LLM, and get a description of the active window, an error dialog or a game frame.
- **Streaming TTS + barge-in** — answers are spoken while they are still being generated; start talking over it and it stops mid-sentence.
- **Memory v2 (SQLite)** — conversation history and facts about you persist locally, so Jarvis remembers between sessions. Say "remember that…" and it stays.
- **Telegram** — outgoing notifications plus an incoming bridge that feeds your messages straight into the main loop, handy when the console is hidden in the tray.
- **Bilingual EN / RU (default EN)** — one language setting drives the interface, the voice models and the replies.
- **Game agent** — describe a game and the agent scaffolds the project and checks it against the engine's tools.

## Roadmap

- [x] Local voice stack (Vosk + Piper)
- [x] Vision and screen analysis
- [x] TTS streaming and barge-in
- [x] Memory v2 — long-term memory across sessions
- [x] Telegram integration
- [x] Bilingual interface (EN / RU, English by default)
- [x] Game agent
- [ ] YOLO code mode — run generated code without asking first
- [ ] Computer use — mouse and keyboard control
- [ ] Plugins — drop-in tools loaded at startup
- [ ] Packaging — installer, signed build, auto-update
- [ ] Cross-platform builds (Linux, macOS)

## Running from source

Windows, Python 3.10+. Screen capture and audio go through Win32 APIs, so this build is Windows-only for now.

```
pip install -r requirements.txt
python Jarvis.py
```

Put your LLM endpoint and API key into `jarvis_config.json`. Voice models are downloaded into `models/` on first run. A prebuilt Windows binary is available on the Releases page.

On the first launch Jarvis asks for a language: `[1] English / [2] Русский`, Enter means English. The choice is saved to `jarvis_config.json`, and you can override it any time with the `JARVIS_LANG` environment variable.

## ⚠️ Disclaimer

Jarvis already takes screenshots and reads them. The features still on the roadmap — YOLO code mode and computer use — will let it run code and drive the mouse and keyboard on your machine. That means real access to your PC, your files, and whatever is open on your desktop.

Use those features at your own risk. The author is not responsible for data loss, broken files, leaked information, or anything else that happens while the assistant is doing what you told it to do. Run it on a machine you can afford to break, and keep backups.

## Fun fact

The first version of the agent had no proper exit command. When it got tired of the conversation — which in practice meant when its context ran out — it answered **"Exit"** in chat and shut itself down. No goodbye, no explanation, just Exit. The shutdown logic has been rewritten since, but the phrase stayed as a running joke.
