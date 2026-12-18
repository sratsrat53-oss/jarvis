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

        # --- permissions ---
        "perm_confirm": "Allow «{tool}» to run? (y/n): ",
        "perm_denied": "Tool «{tool}» is denied by policy.",
        "perm_denied_user": "Cancelled by user.",
        "perm_session_note": "Allowed for this session.",
        "perm_workspace_auto": "Allowed: path is inside workspace.",
        "perm_usage": "Usage: /perm show | /perm allow <tool> | /perm deny <tool> | /perm reset",
        "perm_list_title": "Current permissions:",
        "perm_unknown": "Unknown tool: {tool}",
        "perm_reset": "Session permissions cleared.",
        "perm_allow_saved": "«{tool}» is now allowed always.",
        "perm_deny_saved": "«{tool}» is now denied always.",

        # --- numbers / prompts ---
        "enter_number": "Enter a number from 1 to {n}.",

        # --- error explanations ---
        "err_401": "Key rejected (401). Check the API key and provider address.",
        "err_404": "Not found (404). Check the model name and API address.",
        "err_429": "Rate limit or empty balance (429).",
        "err_connect": "No connection to the server. For Ollama run: ollama serve",
        "err_timeout": "Timed out waiting for the server response.",

        # --- providers ---
        "provider_custom_default": "Custom OpenAI-compatible endpoint",
        "api_key_prompt": "API key for {name} (hidden input): ",
        "prov_note_ollama": "Free, local. Run: ollama serve",
        "prov_note_lmstudio": "Free, local. Enable the local server in LM Studio.",
        "prov_note_llamacpp": "Free, local. Start the server with the --api flag.",
        "prov_note_openrouter": "Free models with the :free suffix plus cheap paid ones.",
        "prov_note_groq": "Fast inference, free tier available.",
        "prov_note_deepseek": "Usually cheaper than most cloud models.",
        "prov_note_mistral": "Inexpensive models, sometimes free tier.",
        "prov_note_together": "Hosting for open models.",
        "prov_note_gemini": "OpenAI-compatible mode, free tier available.",
        "prov_note_openai": "Paid, but you can use mini models only.",
        "prov_note_custom": "For example: http://127.0.0.1:1234/v1 or http://127.0.0.1:8080/v1",

        # --- microphone / models / connection ---
        "warn_sounddevice": "Local recognition unavailable: install sounddevice.",
        "warn_mic_offline": "Microphone unavailable — keyboard input, spoken replies.",
        "models_fetching": "Fetching model list...",
        "models_list_fail": "Model list unavailable: {err}",
        "model_enter_manual": "Enter a model name manually: ",
        "models_section": "MODELS",
        "models_total_hint": "  ... {n} total; you can type a name manually",
        "models_enter_num": "Enter a number or a model name.",
        "model_prompt": "Model: ",
        "enter_empty": "Empty input.",
        "err_no_api_key": "No API key entered. Exiting.",
        "msg_no_config": "No saved settings jarvis_config.json. Place it next to the exe or run Jarvis from a console.",
        "section_connection": "CONNECTION",
        "hint_cheap": "Cheap/free options: Ollama, LM Studio, llama.cpp, OpenRouter :free, Groq, Gemini free tier.",
        "prov_prompt": "Provider: ",
        "api_addr_prompt": "API address (e.g. http://127.0.0.1:1234/v1): ",
        "err_empty_addr": "API address is empty. Exiting.",
        "err_no_key": "No key entered. Exiting.",
        "save_settings_prompt": "\nSave settings for next launches? (y/n): ",
        "warn_key_open": "The key will be saved in PLAIN TEXT in the settings file.",
        "save_key_prompt": "Save the key too? (y/n): ",

        # --- voices ---
        "edge_not_installed": "edge-tts is not installed: python -m pip install edge-tts",
        "edge_voices_fail": "Failed to fetch the voice list: {err}",
        "section_ru_voices": "VOICES",
        "voices_total": "Total voices in edge-tts: {n}.",
        "voices_enter": "Enter a number from the list or a full code, e.g. en-US-GuyNeural.",
        "voice_prompt": "Voice: ",
        "voice_set": "Voice set: {name}",
        "voice_not_found": "Voice not found, kept the previous one.",
        "piper_not_installed": "piper-tts is not installed: python -m pip install piper-tts",
        "section_piper_voices": "PIPER VOICES",
        "word_ready": "ready",
        "word_not_downloaded": "not downloaded",
        "voice_not_downloaded": "Voice not downloaded, TTS falls back to the backup engine.",

        # --- local voice / stt ---
        "local_voice_unavailable": "Local voice unavailable: {err}",
        "stt_no_sounddevice": "Local recognition unavailable: no sounddevice.",
        "stt_no_engine": "No recognition engine: install vosk or faster-whisper.",
        "stt_no_model": "Local recognition unavailable (no model).",

        # --- status / flags ---
        "flag_on": "ON",
        "flag_off": "OFF",
        "flags_line": "🔊 voice: {tts} | 🎤 mic: {mic}",
        "hotkey_mic_unavailable": "[F9] Local recognition is not installed — microphone unavailable.",

        # --- tray / shutdown / background ---
        "tray_unavailable": "Tray unavailable: {err}",
        "tray_no_pillow": "Tray unavailable: no Pillow.",
        "tray_title": "Jarvis",
        "tray_show": "Show terminal",
        "tray_exit": "Exit",
        "shutdown_msg": "Jarvis stopped.",
        "bg_unavailable": "Background listening unavailable: {err}",
        "bg_busy": "Microphone busy with the main loop — background wake word off.",
        "bg_no_vosk": "No Vosk model — background wake word «Jarvis» unavailable.",
        "bg_start": "Background listening: say «Jarvis».",

        # --- assistant turn ---
        "empty_reply": "(empty reply)",
        "tool_limit": "Tool step limit reached.",

        # --- main loop / commands ---
        "tray_hidden": "Hiding the terminal to tray, sir.",
        "history_cleared": "History cleared, sir.",
        "model_changed": "Model changed to {name}, sir.",
        "model_ok": "Model: {name}",
        "stt_usage": "Usage: /stt auto, /stt vosk or /stt whisper.",
        "stt_whisper_missing": "faster-whisper is not installed, sir.",
        "stt_whisper_notready": "The faster-whisper model is not ready, sir.",
        "stt_switched": "Recognition switched to {name}, sir.",
        "tts_usage": "Usage: /tts on or /tts off.",
        "tts_on": "Voice replies: on.",
        "tts_off": "Voice replies: off.",
        "mic_usage": "Usage: /mic on or /mic off.",
        "mic_unavailable": "Local recognition is not installed, sir.",
        "mic_on": "Microphone: on.",
        "mic_off": "Microphone: off.",
        "error_prefix": "Error: {err}",
        "games_none": "No games yet, sir.",
        "games_list_title": "Created games:",
        "help_text": (
            "Commands:\n"
            "/help — help\n"
            "/status — connection and mode status\n"
            "/model — change model\n"
            "/games — list created games\n"
            "/voices — choose voice (piper or edge-tts)\n"
            "/tts on|off — voice replies\n"
            "/mic on|off — voice input\n"
            "/stt auto|vosk|whisper — recognition engine\n"
            "/clear — clear chat history\n"
            "/perm show|allow|deny|reset — tool permissions\n"
            "/tray — hide terminal to tray\n"
            "Hotkeys: F9 — microphone, F10 — voice (in both modes)"
        ),
        "status_text": (
            "Version: {version}\n"
            "Provider: {provider}\n"
            "Address: {url}\n"
            "Model: {model}\n"
            "Mode: {mode}\n"
            "{flags}\n"
            "TTS engine: {tts_engine}\n"
            "Recognition: {stt}\n"
            "Working folder: {ws}\nGames: {games}"
        ),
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

        # --- permissions ---
        "perm_confirm": "Разрешить «{tool}»? (y/n): ",
        "perm_denied": "Инструмент «{tool}» запрещён политикой.",
        "perm_denied_user": "Отменено пользователем.",
        "perm_session_note": "Разрешено на эту сессию.",
        "perm_workspace_auto": "Разрешено: путь внутри рабочей папки.",
        "perm_usage": "Использование: /perm show | /perm allow <tool> | /perm deny <tool> | /perm reset",
        "perm_list_title": "Текущие разрешения:",
        "perm_unknown": "Неизвестный инструмент: {tool}",
        "perm_reset": "Сессионные разрешения сброшены.",
        "perm_allow_saved": "«{tool}» теперь разрешён всегда.",
        "perm_deny_saved": "«{tool}» теперь запрещён всегда.",

        # --- numbers / prompts ---
        "enter_number": "Введите число от 1 до {n}.",

        # --- error explanations ---
        "err_401": "Ключ не принят (401). Проверьте API-ключ и адрес провайдера.",
        "err_404": "Не найдено (404). Проверьте имя модели и адрес API.",
        "err_429": "Лимит запросов или пустой баланс (429).",
        "err_connect": "Нет соединения с сервером. Для Ollama запустите: ollama serve",
        "err_timeout": "Превышено время ожидания ответа от сервера.",

        # --- providers ---
        "provider_custom_default": "Свой OpenAI-совместимый адрес",
        "api_key_prompt": "API-ключ для {name} (ввод скрыт): ",
        "prov_note_ollama": "Бесплатно, локально. Запустите: ollama serve",
        "prov_note_lmstudio": "Бесплатно, локально. Включите локальный сервер в LM Studio.",
        "prov_note_llamacpp": "Бесплатно, локально. Запустите сервер с флагом --api.",
        "prov_note_openrouter": "Есть бесплатные модели с суффиксом :free и дешёвые платные.",
        "prov_note_groq": "Быстрый инференс, есть бесплатные лимиты.",
        "prov_note_deepseek": "Обычно дешевле многих облачных моделей.",
        "prov_note_mistral": "Недорогие модели, иногда бесплатные лимиты.",
        "prov_note_together": "Хостинг открытых моделей.",
        "prov_note_gemini": "OpenAI-совместимый режим, есть бесплатные лимиты.",
        "prov_note_openai": "Платный, но можно использовать только мини-модели.",
        "prov_note_custom": "Например: http://127.0.0.1:1234/v1 или http://127.0.0.1:8080/v1",

        # --- microphone / models / connection ---
        "warn_sounddevice": "Локальное распознавание недоступно: установите sounddevice.",
        "warn_mic_offline": "Микрофон недоступен — ввод с клавиатуры, ответы голосом.",
        "models_fetching": "Получаю список моделей...",
        "models_list_fail": "Список моделей недоступен: {err}",
        "model_enter_manual": "Введите имя модели вручную: ",
        "models_section": "МОДЕЛИ",
        "models_total_hint": "  ... всего {n}; имя можно ввести вручную",
        "models_enter_num": "Введите номер или имя модели.",
        "model_prompt": "Модель: ",
        "enter_empty": "Пустой ввод.",
        "err_no_api_key": "API-ключ не введён. Завершение.",
        "msg_no_config": "Нет сохранённых настроек jarvis_config.json. Положите его рядом с exe или запустите Jarvis из консоли.",
        "section_connection": "ПОДКЛЮЧЕНИЕ",
        "hint_cheap": "Дешёвые/бесплатные варианты: Ollama, LM Studio, llama.cpp, OpenRouter :free, Groq, Gemini free tier.",
        "prov_prompt": "Провайдер: ",
        "api_addr_prompt": "Адрес API (например http://127.0.0.1:1234/v1): ",
        "err_empty_addr": "Адрес API пустой. Завершение.",
        "err_no_key": "Ключ не введён. Завершение.",
        "save_settings_prompt": "\nСохранить настройки для следующих запусков? (y/n): ",
        "warn_key_open": "Ключ будет сохранён ОТКРЫТЫМ ТЕКСТОМ в файле настроек.",
        "save_key_prompt": "Сохранить и ключ? (y/n): ",

        # --- voices ---
        "edge_not_installed": "edge-tts не установлен: python -m pip install edge-tts",
        "edge_voices_fail": "Не удалось получить список голосов: {err}",
        "section_ru_voices": "РУССКИЕ ГОЛОСА",
        "voices_total": "Всего голосов в edge-tts: {n}.",
        "voices_enter": "Можно ввести номер из списка или полный код, например en-US-GuyNeural.",
        "voice_prompt": "Голос: ",
        "voice_set": "Голос установлен: {name}",
        "voice_not_found": "Голос не найден, оставлен прежний.",
        "piper_not_installed": "piper-tts не установлен: python -m pip install piper-tts",
        "section_piper_voices": "ГОЛОСА PIPER",
        "word_ready": "готов",
        "word_not_downloaded": "не скачан",
        "voice_not_downloaded": "Голос не скачан, озвучка уйдёт на запасной движок.",

        # --- local voice / stt ---
        "local_voice_unavailable": "Локальный голос недоступен: {err}",
        "stt_no_sounddevice": "Локальное распознавание недоступно: нет sounddevice.",
        "stt_no_engine": "Нет движка распознавания: установите vosk или faster-whisper.",
        "stt_no_model": "Локальное распознавание недоступно (нет модели).",

        # --- status / flags ---
        "flag_on": "ВКЛ",
        "flag_off": "ВЫКЛ",
        "flags_line": "🔊 озвучка: {tts} | 🎤 микрофон: {mic}",
        "hotkey_mic_unavailable": "[F9] Локальное распознавание не установлено — микрофон недоступен.",

        # --- tray / shutdown / background ---
        "tray_unavailable": "Трей недоступен: {err}",
        "tray_no_pillow": "Трей недоступен: нет Pillow.",
        "tray_title": "Джарвис",
        "tray_show": "Показать терминал",
        "tray_exit": "Выход",
        "shutdown_msg": "Джарвис остановлен.",
        "bg_unavailable": "Фоновое прослушивание недоступно: {err}",
        "bg_busy": "Микрофон занят основным циклом — фоновое слово «Джарвис» отключено.",
        "bg_no_vosk": "Нет модели Vosk — фоновое слово «Джарвис» недоступно.",
        "bg_start": "Фоновое прослушивание: скажите «Джарвис».",

        # --- assistant turn ---
        "empty_reply": "(пустой ответ)",
        "tool_limit": "Лимит шагов инструментов исчерпан.",

        # --- main loop / commands ---
        "tray_hidden": "Скрываю терминал в трей, сэр.",
        "history_cleared": "История очищена, сэр.",
        "model_changed": "Модель изменена на {name}, сэр.",
        "model_ok": "Модель: {name}",
        "stt_usage": "Использование: /stt auto, /stt vosk или /stt whisper.",
        "stt_whisper_missing": "faster-whisper не установлен, сэр.",
        "stt_whisper_notready": "Модель faster-whisper не готова, сэр.",
        "stt_switched": "Распознавание переключено на {name}, сэр.",
        "tts_usage": "Использование: /tts on или /tts off.",
        "tts_on": "Озвучивание ответов: включено.",
        "tts_off": "Озвучивание ответов: выключено.",
        "mic_usage": "Использование: /mic on или /mic off.",
        "mic_unavailable": "Локальное распознавание не установлено, сэр.",
        "mic_on": "Микрофон: включён.",
        "mic_off": "Микрофон: выключен.",
        "error_prefix": "Ошибка: {err}",
        "games_none": "Сэр, игр пока нет.",
        "games_list_title": "Созданные игры:",
        "help_text": (
            "Команды:\n"
            "/help — помощь\n"
            "/status — статус подключения и режима\n"
            "/model — сменить модель\n"
            "/games — список созданных игр\n"
            "/voices — выбрать голос (piper или edge-tts)\n"
            "/tts on|off — озвучивание ответов\n"
            "/mic on|off — ввод голосом\n"
            "/stt auto|vosk|whisper — движок распознавания\n"
            "/clear — очистить историю чата\n"
            "/perm show|allow|deny|reset — разрешения инструментов\n"
            "/tray — скрыть терминал в трей\n"
            "Хоткеи: F9 — микрофон, F10 — озвучка (в обоих режимах)"
        ),
        "status_text": (
            "Версия: {version}\n"
            "Провайдер: {provider}\n"
            "Адрес: {url}\n"
            "Модель: {model}\n"
            "Режим: {mode}\n"
            "{flags}\n"
            "Движок озвучки: {tts_engine}\n"
            "Распознавание: {stt}\n"
            "Рабочая папка: {ws}\nИгры: {games}"
        ),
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


def t(key: str, **kw) -> str:
    text = TEXTS[JARVIS_LANG].get(key, TEXTS["en"].get(key, key))
    return text.format(**kw) if kw else text
