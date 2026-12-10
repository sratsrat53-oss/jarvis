# Jarvis

**Jarvis: a local voice assistant with PC vision and streaming TTS.**

Jarvis runs on your own desktop. You talk to it, it looks at your screen when the question is about the screen, and it answers out loud. The voice part stays on the machine — no cloud speech service, no account.

Current release: **v0.1.0** (alpha).

## Features

### Local voice stack (Vosk + Piper)
Wake word and speech recognition run through Vosk, synthesis through Piper — both offline, both local. Optional faster-whisper handles longer dictation. Audio never leaves the machine.

### PC vision and analysis
When a request is about what's on screen, Jarvis grabs a screenshot and passes it to a vision-capable LLM, then describes what it sees: the active window, an error dialog, a game frame.

### TTS streaming and barge-in
Answers are spoken while they are still being generated, instead of waiting for the full text. Start talking over it and it stops mid-sentence — barge-in cuts the audio and takes your next request.

## Roadmap

- [x] Local voice stack (Vosk + Piper)
- [x] Vision and screen analysis
- [x] TTS streaming and barge-in
- [ ] YOLO code mode — run generated code without asking first
- [ ] Computer use — mouse and keyboard control
- [ ] Telegram integration
- [ ] Memory v2 — long-term memory across sessions
- [ ] Plugins — drop-in tools loaded at startup
- [ ] Game agent (Minecraft)
- [ ] Packaging — installer, signed build, auto-update
- [ ] Cross-platform builds (Linux, macOS)

## Running from source

Windows, Python 3.10+. Screen capture and audio go through Win32 APIs, so this build is Windows-only for now.

```
pip install -r requirements.txt
python Jarvis.py
```

Put your LLM endpoint and API key into `jarvis_config.json`. Voice models are downloaded into `models/` on first run. A prebuilt Windows binary is available on the Releases page.

## ⚠️ Disclaimer

Jarvis already takes screenshots and reads them. The features still on the roadmap — YOLO code mode and computer use — will let it run code and drive the mouse and keyboard on your machine. That means real access to your PC, your files, and whatever is open on your desktop.

Use those features at your own risk. The author is not responsible for data loss, broken files, leaked information, or anything else that happens while the assistant is doing what you told it to do. Run it on a machine you can afford to break, and keep backups.

## Fun fact

The first version of the agent had no proper exit command. When it got tired of the conversation — which in practice meant when its context ran out — it answered **"Exit"** in chat and shut itself down. No goodbye, no explanation, just Exit. The shutdown logic has been rewritten since, but the phrase stayed as a running joke.
