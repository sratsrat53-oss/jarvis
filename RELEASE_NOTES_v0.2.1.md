## Jarvis v0.2.1

A cleanup release. Jarvis is now fully English by default — no leftover Russian text in the console, the status bar, the logs or the error messages. The Russian path is still there behind the same language switch.

### ✨ New Features
- 🔤 Every user-facing string now comes from the language dictionary: the status bar (`voice: ON | mic: OFF`), voice/model/pip setup prompts, download and "model missing" messages, hotkeys, `/help`, `/status` and all command replies. English mode shows no Russian at all.

### 🔧 Improvements
- 🌍 Provider menu and notes, error explanations, voice pickers and the assistant's tool feedback all follow the language setting.
- 🏷️ Version bumped to v0.2.1.

### 🐞 Bug Fixes
- 🎙️ faster-whisper now transcribes in the selected language instead of always Russian.

### 📝 Notes
- English is still the default; switch to Russian with `[2]` on first launch, `"language": "ru"` in `jarvis_config.json`, or `JARVIS_LANG=ru`.
- An existing `jarvis_config.json` keeps working — an old Russian provider name is simply re-detected on next launch.
