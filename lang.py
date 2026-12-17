"""Jarvis language: "en" (default) or "ru".

Choice order: env JARVIS_LANG -> jarvis_config.json ("language") ->
console prompt on first launch (Enter = English).
"""

import json
import os
import sys
from pathlib import Path


TEXTS = {
    "en": {
        "language_prompt": "[1] English / [2] Русский (Enter = English): ",
        "you": "You:",
        "thinking": "Thinking...",
        "ai_command": "AI Command:",
        "execute_confirm": "Execute? (y/n): ",
        "write_confirm": "Allow writing? (y/n): ",
        "run_confirm": "Allow launch? (y/n): ",
        "clipboard_confirm": "Allow writing to clipboard? (y/n): ",
        "fact_confirm": "Allow saving the fact? (y/n): ",
        "cancelled": "Cancelled by user.",
        "not_heard": "... (didn't catch that)",
        "listening_mic": "🎤 Listening...",
        "greeting_voice": "Jarvis activated. I'm listening, sir.",
        "greeting_text": "Jarvis activated. Type your question, sir.",
        "goodbye": "Goodbye, sir.",
        "wake_ack": "Yes, sir",
        "hotkeys_hint": "Hotkeys: F9 — mic, F10 — voice  ·  /help — commands",
        "hotkeys_missing": "Hotkeys unavailable (pip install keyboard). Use /mic and /tts",
        "banner_sub": "voice assistant · ",
        "mode_section": "MODE",
        "mode_voice": "voice",
        "mode_voice_hint": "I listen to the mic and answer out loud",
        "mode_chat": "chat",
        "mode_chat_hint": "you type, I answer in text",
        "mode_hint": "  F9 — mic, F10 — voice: switchable in any mode",
        "mode_prompt": "Mode (1/2): ",
        "mode_invalid": "Enter 1 or 2.",
        "no_console": "No console — running in the background: say \"Jarvis\".",
        "saved_section": "SAVED SETTINGS",
        "saved_model": "  model: ",
        "saved_url": "  address: ",
        "saved_use": "Use these? (y/n): ",
        "assistant": "🤖 Jarvis:",
        "vosk_not_ready": "Vosk is not ready: wake word and offline recognition unavailable.",
        "vosk_ready": "Vosk ready: offline recognition of English speech.",
        "piper_not_ready": "Piper voice not ready — TTS falls back to edge-tts/pyttsx3.",
        "piper_ready": "Piper ready: voice ",
        "whisper_missing": "faster-whisper unavailable — commands go through Vosk.",
        "dl_vosk": "Download the Vosk model {name} (~{size}) for offline speech recognition?",
        "dl_whisper": "Download the faster-whisper small int8 model (~460 MB)?",
        "dl_piper": "Download the Piper voice {name} (~65 MB)?",
        "dl_confirm": "Download? (y/n): ",
        "app_name": "Jarvis",
        "fact_saved": "Got it, sir. I'll remember that.",
        "fact_already": "I already know that, sir.",
    },
    "ru": {
        "language_prompt": "[1] English / [2] Русский (Enter = English): ",
        "you": "Ты:",
        "thinking": "Думаю...",
        "ai_command": "КОМАНДА:",
        "execute_confirm": "Выполнить? (y/n): ",
        "write_confirm": "Разрешить запись? (y/n): ",
        "run_confirm": "Разрешить запуск? (y/n): ",
        "clipboard_confirm": "Разрешить запись в буфер? (y/n): ",
        "fact_confirm": "Разрешить сохранить факт? (y/n): ",
        "cancelled": "Отменено пользователем.",
        "not_heard": "... (не разобрал)",
        "listening_mic": "🎤 Слушаю...",
        "greeting_voice": "Джарвис активирован. Слушаю вас, сэр.",
        "greeting_text": "Джарвис активирован. Печатайте вопрос, сэр.",
        "goodbye": "Всего доброго, сэр.",
        "wake_ack": "Да, сэр",
        "hotkeys_hint": "Хоткеи: F9 — микрофон, F10 — озвучка  ·  /help — список команд",
        "hotkeys_missing": "Хоткеи недоступны (pip install keyboard). Используйте /mic и /tts",
        "banner_sub": "голосовой ассистент · ",
        "mode_section": "РЕЖИМ РАБОТЫ",
        "mode_voice": "голосовой",
        "mode_voice_hint": "слушаю микрофон, отвечаю голосом",
        "mode_chat": "чат",
        "mode_chat_hint": "печатаете текст, отвечаю текстом",
        "mode_hint": "  F9 — микрофон, F10 — озвучка: переключаются в любом режиме",
        "mode_prompt": "Режим (1/2): ",
        "mode_invalid": "Нужно ввести 1 или 2.",
        "no_console": "Консоли нет — работаю в фоне: скажите «Джарвис».",
        "saved_section": "СОХРАНЁННЫЕ НАСТРОЙКИ",
        "saved_model": "  модель: ",
        "saved_url": "  адрес:  ",
        "saved_use": "Использовать их? (y/n): ",
        "assistant": "🤖 Джарвис:",
        "vosk_not_ready": "Vosk не готов: слово «Джарвис» и офлайн-распознавание недоступны.",
        "vosk_ready": "Vosk готов: офлайн-распознавание русской речи.",
        "piper_not_ready": "Голос Piper не готов — озвучка уйдёт на edge-tts/pyttsx3.",
        "piper_ready": "Piper готов: голос ",
        "whisper_missing": "faster-whisper недоступен — слушаю команды через Vosk.",
        "dl_vosk": "Скачать модель Vosk {name} (~{size}) для офлайн-распознавания речи?",
        "dl_whisper": "Скачать модель faster-whisper small int8 (~460 МБ)?",
        "dl_piper": "Скачать голос Piper {name} (~65 МБ)?",
        "dl_confirm": "Скачать? (y/n): ",
        "app_name": "Джарвис",
        "fact_saved": "Запомнил, сэр.",
        "fact_already": "Я это уже знаю, сэр.",
    },
}


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _config_paths():
    paths = [_base_dir() / "jarvis_config.json"]
    cwd = Path.cwd() / "jarvis_config.json"
    if cwd != paths[0]:
        paths.append(cwd)
    return paths


def _load_config():
    for path in _config_paths():
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return path, data
        except Exception:
            continue
    return None, {}


def _save_language(path, cfg: dict, lang: str) -> None:
    target = path or _config_paths()[0]
    data = dict(cfg or {})
    data["language"] = lang
    try:
        with open(target, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _select_language() -> str:
    env = os.environ.get("JARVIS_LANG", "").strip().lower()
    if env in TEXTS:
        return env

    path, cfg = _load_config()
    cfg_lang = str(cfg.get("language", "")).strip().lower()
    if cfg_lang in TEXTS:
        return cfg_lang

    try:
        interactive = sys.stdin is not None and sys.stdin.isatty()
    except Exception:
        interactive = False
    if not interactive:
        return "en"

    try:
        answer = input(TEXTS["en"]["language_prompt"]).strip()
    except (EOFError, KeyboardInterrupt, RuntimeError):
        answer = ""
    lang = "ru" if answer == "2" else "en"
    _save_language(path, cfg, lang)
    return lang


JARVIS_LANG = _select_language()


def t(key: str) -> str:
    return TEXTS[JARVIS_LANG].get(key, TEXTS["en"].get(key, key))
