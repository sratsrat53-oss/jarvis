# Jarvis

**Jarvis: a local voice assistant with PC vision and streaming TTS.**

Jarvis runs on your own desktop. You talk to it, it looks at your screen when the question is about the screen, and it answers out loud. The voice part stays on the machine — no cloud speech service, no account.

Current release: **v0.2.0** (alpha).

## Features

### Local voice stack (Vosk + Piper)
Wake word and speech recognition run through Vosk, synthesis through Piper — both offline, both local. Optional faster-whisper handles longer dictation. Audio never leaves the machine.

### PC vision and analysis
When a request is about what's on screen, Jarvis grabs a screenshot and passes it to a vision-capable LLM, then describes what it sees: the active window, an error dialog, a game frame.

### TTS streaming and barge-in
Answers are spoken while they are still being generated, instead of waiting for the full text. Start talking over it and it stops mid-sentence — barge-in cuts the audio and takes your next request.

### Memory v2 (SQLite)
Conversation history and facts about the user live in a local SQLite file, so Jarvis remembers you between sessions. Say "remember that…" and the fact goes in permanently and comes back when it matters.

### Telegram dispatcher and bridge
Jarvis can send you notifications to Telegram, and you can write to it from Telegram — an incoming bridge thread feeds your messages straight into the main loop. Handy when the console is hidden in the tray.

### Bilingual EN / RU (default EN)
The interface, the voice models and the assistant's replies follow one language setting. English is the default; Russian is optional. Pick it on first launch (`[1] English / [2] Русский`), or set `"language": "ru"` in `jarvis_config.json` / `JARVIS_LANG=ru` in the environment.

## Roadmap

- [x] Local voice stack (Vosk + Piper)
- [x] Vision and screen analysis
- [x] TTS streaming and barge-in
- [x] Memory v2 — long-term memory across sessions
- [x] Telegram integration
- [x] Bilingual interface (EN / RU, English by default)
- [x] Game agent (Minecraft)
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
