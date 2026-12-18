## Jarvis v0.2.2

A safety and tooling release. Tool calls now go through a permission layer, the tool definitions moved into their own registry, and a few rough edges in prompts, Telegram mirroring and voice input are cleaned up.

### ✨ New Features
- 🛡️ **Tool permissions** — every tool now has a policy (`safe`, `ask`, `dangerous`). Risky calls ask for confirmation before running, and the answer can be remembered. New `/perm show | allow <tool> | deny <tool> | reset` command manages the rules; `write_file` inside the workspace is allowed automatically.
- 🧰 **Tool registry** — tool schemas and dispatch moved to `tools_registry.py`, with the model now choosing tools itself (`tool_choice="auto"`).

### 🔧 Improvements
- 🌐 System prompt is built separately for English and Russian instead of mixing both languages.
- 📝 README rewritten as a short, plain English page.
- 📦 `requirements.txt` now separates the core dependency from optional extras (voice, hotkeys, web search, PC control, Windows Runtime bindings).
- 🏷️ Version bumped to v0.2.2.

### 🐞 Bug Fixes
- 💬 Telegram bridge now clears the pending-reply flag even when the reply is empty, so it cannot stay stuck.
- 📂 `launch_app` only opens known document and image types that actually exist.
- 🎙️ Voice wake-word listener takes its language from `JARVIS_LANG` instead of always using Russian.
- 🔁 Model retry without tools now happens only on genuine "tools not supported" API errors (HTTP 400/422).
