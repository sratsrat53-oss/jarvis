import os
import re
import sys
import time
import json
import logging
import queue
import threading
import getpass
import shutil
import subprocess
import webbrowser
import uuid
import asyncio
import tempfile
import ctypes
import warnings
import contextlib
import io
import urllib.parse
import urllib.request
import html as html_lib
from pathlib import Path
from dataclasses import dataclass
from typing import List, Optional

import dispatcher
import telegram_bridge

_BASE_FOR_LOGS = (Path(sys.executable).resolve().parent
                  if getattr(sys, "frozen", False)
                  else Path(__file__).resolve().parent)
LOG_PATH = _BASE_FOR_LOGS / "jarvis.log"

_log_handlers = []

try:
    _log_handlers.append(logging.FileHandler(LOG_PATH, encoding="utf-8"))
except Exception:
    LOG_PATH = Path(tempfile.gettempdir()) / "jarvis.log"
    _log_handlers.append(logging.FileHandler(LOG_PATH, encoding="utf-8"))

if sys.stdout is not None:
    _log_handlers.append(logging.StreamHandler(sys.stdout))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    datefmt="%H:%M:%S",
    handlers=_log_handlers,
)

STDIN_AVAILABLE = sys.stdin is not None
STDIN_EOF = False

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

try:
    from openai import OpenAI
except ImportError:
    logging.info("Нужно установить: python -m pip install openai")
    raise SystemExit(1)

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

try:
    import edge_tts
except ImportError:
    edge_tts = None

try:
    import keyboard
    HAS_HOTKEYS = True
except ImportError:
    keyboard = None
    HAS_HOTKEYS = False

try:
    import game_agent
    GAME_AGENT_IMPORT_ERROR = ""
except Exception as e:
    game_agent = None
    GAME_AGENT_IMPORT_ERROR = str(e)

try:
    import pyperclip
except ImportError:
    pyperclip = None

try:
    import sys_tools
    SYS_TOOLS_IMPORT_ERROR = ""
except Exception as e:
    sys_tools = None
    SYS_TOOLS_IMPORT_ERROR = str(e)

try:
    import local_voice
    LOCAL_VOICE_IMPORT_ERROR = ""
except Exception as e:
    local_voice = None
    LOCAL_VOICE_IMPORT_ERROR = str(e)

try:
    from voice_listener import WAKE_ONLY, WakeWordListener
    VOICE_LISTENER_IMPORT_ERROR = ""
except Exception as e:
    WAKE_ONLY = "__WAKE_ONLY__"
    WakeWordListener = None
    VOICE_LISTENER_IMPORT_ERROR = str(e)

warnings.filterwarnings("ignore", message="This package .* has been renamed")

from lang import JARVIS_LANG, t
import memory

try:
    from duckduckgo_search import DDGS
    HAS_DDGS = True
except ImportError:
    try:
        from ddgs import DDGS
        HAS_DDGS = True
    except ImportError:
        DDGS = None
        HAS_DDGS = False


# --- 0. Пути, константы и состояние ---


VERSION = "alpha"

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent

CONFIG_PATH = BASE_DIR / "jarvis_config.json"
MEMORY_PATH = BASE_DIR / "memory.json"

_BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
               "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
GAMES_ROOT = BASE_DIR / "games"
WORKSPACE_ROOT = BASE_DIR / "workspace"

GAMES_ROOT.mkdir(parents=True, exist_ok=True)
WORKSPACE_ROOT.mkdir(parents=True, exist_ok=True)

MAX_MAIN_TOOL_STEPS = 5
MAX_FILE_BYTES = 200000
MAIN_CMD_TIMEOUT = 90

POWERSHELL_BLOCK = re.compile(
    r"(encodedcommand|invoke-expression|iex\s|downloadstring|downloadfile|"
    r"new-object\s+net\.webclient|remove-item|del\s|erase\s|format-volume|"
    r"shutdown|reg\s|regedit|takeown|icacls|set-executionpolicy|"
    r"start-process|stop-process|clear-recyclebin|"
    r"invoke-webrequest|invoke-restmethod|iwr\s|irm\s|curl\s|wget\s|"
    r"new-item|set-content|add-content|out-file|set-item|rename-item|"
    r"\brm\s|\bri\s|\brd\s|taskkill|wmic|"
    r"register-scheduledtask|schtasks|"
    r"start-job|register-objectevent)",
    re.I,
)

LAUNCH_BLOCK = re.compile(
    r"[;|&<>`$\r\n]|\bcmd(\.exe)?\s+/|\bpowershell(\.exe)?\s+-|\.(bat|cmd|ps1|vbs)\b",
    re.I,
)


# --- 0.1 Оформление консоли ---


def _enable_ansi() -> bool:
    if os.name != "nt":
        return True
    try:
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if not k.GetConsoleMode(h, ctypes.byref(mode)):
            return False
        return bool(k.SetConsoleMode(h, mode.value | 0x0004))
    except Exception:
        return False


ANSI = _enable_ansi()

C_RESET = "\033[0m" if ANSI else ""
C_DIM = "\033[90m" if ANSI else ""
C_CYAN = "\033[96m" if ANSI else ""
C_BLUE = "\033[94m" if ANSI else ""
C_GREEN = "\033[92m" if ANSI else ""
C_YELLOW = "\033[93m" if ANSI else ""
C_RED = "\033[91m" if ANSI else ""
C_BOLD = "\033[1m" if ANSI else ""

UI_WIDTH = 64


def banner() -> None:
    line = "═" * UI_WIDTH
    logging.info(f"{C_CYAN}{C_BOLD}╔{line}╗")
    logging.info(f"║{'J A R V I S'.center(UI_WIDTH)}║")
    logging.info(f"║{(t('banner_sub') + VERSION).center(UI_WIDTH)}║")
    logging.info(f"╚{line}╝{C_RESET}")


def section(title: str) -> None:
    logging.info(f"\n{C_BOLD}{C_CYAN}▌ {title}{C_RESET}")


def option(num, text: str, note: str = "") -> None:
    logging.info(f"  {C_CYAN}{num}{C_RESET} — {text}")
    if note:
        logging.info(f"      {C_DIM}{note}{C_RESET}")


def ok(text: str) -> None:
    logging.info(f"{C_GREEN}✔{C_RESET} {text}")


def warn(text: str) -> None:
    logging.info(f"{C_YELLOW}!{C_RESET} {text}")


def err(text: str) -> None:
    logging.info(f"{C_RED}✖{C_RESET} {text}")


def hint(text: str) -> None:
    logging.info(f"{C_DIM}{text}{C_RESET}")


def ask(text: str) -> str:
    global STDIN_EOF

    if not STDIN_AVAILABLE or STDIN_EOF:
        return ""

    try:
        return input(f"{C_CYAN}{text}{C_RESET}")
    except (EOFError, RuntimeError):
        STDIN_EOF = True
        return ""


def status_bar() -> None:
    logging.info(f"{C_DIM}{'─' * UI_WIDTH}{C_RESET}")
    logging.info(f"{C_GREEN}●{C_RESET} {MODEL} {C_DIM}@{C_RESET} {BASE_URL}"
          f"  {C_DIM}|{C_RESET}  {VERSION}  {C_DIM}|{C_RESET}  {_flags_line()}")
    logging.info(f"{C_DIM}{'─' * UI_WIDTH}{C_RESET}")


@dataclass
class Provider:
    name: str
    base_url: Optional[str]
    env_key: str
    default_models: List[str]
    needs_key: bool
    note: str = ""


PROVIDERS = [
    Provider("Ollama локально", "http://localhost:11434/v1", "",
             ["qwen2.5:3b", "llama3.1:8b", "mistral"], False,
             "Бесплатно, локально. Запустите: ollama serve"),
    Provider("LM Studio локально", "http://localhost:1234/v1", "",
             ["local-model"], False,
             "Бесплатно, локально. Включите локальный сервер в LM Studio."),
    Provider("llama.cpp server локально", "http://localhost:8080/v1", "",
             ["local-model"], False,
             "Бесплатно, локально. Запустите сервер с флагом --api."),
    Provider("OpenRouter", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY",
             ["openrouter/auto", "meta-llama/llama-3.1-8b-instruct:free",
              "qwen/qwen-2.5-7b-instruct:free", "deepseek/deepseek-chat"], True,
             "Есть бесплатные модели с суффиксом :free и дешёвые платные."),
    Provider("Groq", "https://api.groq.com/openai/v1", "GROQ_API_KEY",
             ["llama-3.1-8b-instant", "llama-3.3-70b-versatile"], True,
             "Быстрый инференс, есть бесплатные лимиты."),
    Provider("DeepSeek", "https://api.deepseek.com/v1", "DEEPSEEK_API_KEY",
             ["deepseek-chat", "deepseek-reasoner"], True,
             "Обычно дешевле многих облачных моделей."),
    Provider("Mistral AI", "https://api.mistral.ai/v1", "MISTRAL_API_KEY",
             ["mistral-small-latest", "open-mistral-nemo"], True,
             "Недорогие модели, иногда бесплатные лимиты."),
    Provider("Together AI", "https://api.together.xyz/v1", "TOGETHER_API_KEY",
             ["meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo"], True,
             "Хостинг открытых моделей."),
    Provider("Google Gemini", "https://generativelanguage.googleapis.com/v1beta/openai/",
             "GOOGLE_API_KEY", ["gemini-2.0-flash", "gemini-1.5-flash"], True,
             "OpenAI-совместимый режим, есть бесплатные лимиты."),
    Provider("OpenAI", "https://api.openai.com/v1", "OPENAI_API_KEY",
             ["gpt-4o-mini", "gpt-4o"], True,
             "Платный, но можно использовать только мини-модели."),
    Provider("Свой OpenAI-совместимый адрес", None, "JARVIS_API_KEY", [], False,
             "Например: http://127.0.0.1:1234/v1 или http://127.0.0.1:8080/v1"),
]

client = None
MODEL = None
BASE_URL = None
API_KEY = None
PROVIDER = None
MODE = None
USE_MIC = False
USE_TTS = False

voice_queue = queue.Queue()
voice_listener = None
tray_icon = None

TTS_ENGINE = "piper"         # "piper" | "edge" | "pyttsx3"
PIPER_VOICE = "en_US-lessac-medium" if JARVIS_LANG == "en" else "ru_RU-dmitri-medium"
EDGE_VOICE = "ru-RU-DmitryNeural"
STT_ENGINE = "auto"          # "auto" | "whisper" | "vosk"


# --- 1. Вспомогательные функции ---


def ask_number(max_n: int, prompt: str) -> int:
    while True:
        s = ask(prompt).strip()
        if s.isdigit() and 1 <= int(s) <= max_n:
            return int(s)
        if STDIN_EOF:
            return 1
        warn(f"Введите число от 1 до {max_n}.")


def _config_candidates() -> list:
    paths = [CONFIG_PATH]
    cwd_path = Path.cwd() / "jarvis_config.json"

    if cwd_path != CONFIG_PATH:
        paths.append(cwd_path)

    return paths


def load_config() -> Optional[dict]:
    for path in _config_candidates():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            continue
    return None


def save_config(cfg: dict) -> None:
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        logging.info(f"Настройки сохранены: {CONFIG_PATH}")
    except Exception as e:
        logging.info(f"Не удалось сохранить настройки: {e}")


def explain_error(e: Exception) -> str:
    t = str(e).lower()
    if "401" in t or "unauthorized" in t or "invalid api key" in t:
        return "Ключ не принят (401). Проверьте API-ключ и адрес провайдера."
    if "404" in t:
        return "Не найдено (404). Проверьте имя модели и адрес API."
    if "429" in t:
        return "Лимит запросов или пустой баланс (429)."
    if "connect" in t:
        return "Нет соединения с сервером. Для Ollama запустите: ollama serve"
    if "timeout" in t:
        return "Превышено время ожидания ответа от сервера."
    return str(e)


def _decode_bytes(data: bytes) -> str:
    if not data:
        return ""
    for enc in ("utf-8", "cp866", "windows-1251"):
        try:
            return data.decode(enc)
        except Exception:
            pass
    return data.decode("utf-8", errors="replace")


def _provider_by_name(name: Optional[str]) -> Optional[Provider]:
    if not name:
        return None
    for p in PROVIDERS:
        if p.name == name:
            return p
    return None


def resolve_api_key(provider_name: Optional[str], saved_key: Optional[str] = None) -> str:
    prov = _provider_by_name(provider_name)

    if prov is None:
        return (saved_key or os.environ.get("JARVIS_API_KEY", "") or "local").strip()

    if not prov.needs_key:
        return saved_key or "local"

    key = (
        saved_key
        or os.environ.get(prov.env_key, "")
        or os.environ.get("JARVIS_API_KEY", "")
    ).strip()

    if key:
        return key

    if not STDIN_AVAILABLE:
        return ""

    return getpass.getpass(f"API-ключ для {prov.name} (ввод скрыт): ").strip()


# --- 2. Режим, подключение, модель ---


def choose_mode() -> None:
    global MODE, USE_MIC, USE_TTS

    section(t("mode_section"))

    if not STDIN_AVAILABLE:
        MODE, USE_MIC, USE_TTS = "voice", False, True
        hint(t("no_console"))
        return

    option(1, t("mode_voice"), t("mode_voice_hint"))
    option(2, t("mode_chat"), t("mode_chat_hint"))
    hint(t("mode_hint"))

    while True:
        choice = ask(t("mode_prompt")).strip()
        if STDIN_EOF:
            MODE, USE_MIC, USE_TTS = "text", False, False
            return
        if choice == "1":
            MODE, USE_MIC, USE_TTS = "voice", True, True
            return
        if choice == "2":
            MODE, USE_MIC, USE_TTS = "text", False, False
            return
        warn(t("mode_invalid"))


def check_mic() -> None:
    global USE_MIC

    if not USE_MIC:
        return

    if local_voice is None or not getattr(local_voice, "HAS_SD", False):
        USE_MIC = False
        warn("Локальное распознавание недоступно: установите sounddevice.")
        return

    try:
        local_voice.check_microphone()
    except Exception:
        USE_MIC = False
        warn("Микрофон недоступен — ввод с клавиатуры, ответы голосом.")


def choose_model(default_models: List[str]) -> str:
    hint("Получаю список моделей...")
    names = []

    try:
        names = sorted({m.id for m in client.models.list().data})
    except Exception as e:
        warn(f"Список моделей недоступен: {explain_error(e)}")

    options = []
    for m in list(default_models) + names:
        if m and m not in options:
            options.append(m)

    if not options:
        return ask("Введите имя модели вручную: ").strip() or "qwen2.5:3b"

    shown = options[:50]

    section("МОДЕЛИ")
    for i, n in enumerate(shown, 1):
        option(i, n)

    if len(options) > len(shown):
        hint(f"  ... всего {len(options)}; имя можно ввести вручную")

    hint("Введите номер или имя модели.")

    while True:
        s = ask("Модель: ").strip()
        if s.isdigit() and 1 <= int(s) <= len(shown):
            return shown[int(s) - 1]
        if s:
            return s
        warn("Пустой ввод.")


def setup_backend() -> None:
    global client, MODEL, BASE_URL, API_KEY, PROVIDER
    global TTS_ENGINE, EDGE_VOICE, PIPER_VOICE, STT_ENGINE

    cfg = load_config()

    if cfg:
        TTS_ENGINE = cfg.get("tts_engine", TTS_ENGINE)
        EDGE_VOICE = cfg.get("edge_voice", EDGE_VOICE)
        PIPER_VOICE = cfg.get("piper_voice", PIPER_VOICE)
        STT_ENGINE = cfg.get("stt_engine", STT_ENGINE)

    if cfg and cfg.get("base_url") and cfg.get("model"):
        section(t("saved_section"))
        logging.info(f"{t('saved_model')}{C_BOLD}{cfg.get('model')}{C_RESET}")
        logging.info(f"{t('saved_url')}{cfg.get('base_url')}")
        if not STDIN_AVAILABLE or ask(t("saved_use")).strip().lower() == "y":
            PROVIDER = cfg.get("provider", "Свой OpenAI-совместимый адрес")
            BASE_URL = cfg["base_url"]
            API_KEY = resolve_api_key(PROVIDER, cfg.get("api_key"))
            MODEL = cfg["model"]

            prov = _provider_by_name(PROVIDER)
            if prov and prov.needs_key and not API_KEY:
                err("API-ключ не введён. Завершение.")
                sys.exit(1)

            client = OpenAI(base_url=BASE_URL, api_key=API_KEY,
                            timeout=60.0, max_retries=2)
            return

    if not STDIN_AVAILABLE:
        msg = ("Нет сохранённых настроек jarvis_config.json. "
               "Положите его рядом с exe или запустите Jarvis из консоли.")
        err(msg)
        try:
            ctypes.windll.user32.MessageBoxW(None, msg, t("app_name"), 0x10)
        except Exception:
            pass
        sys.exit(1)

    section("ПОДКЛЮЧЕНИЕ")
    hint("Дешёвые/бесплатные варианты: Ollama, LM Studio, llama.cpp, OpenRouter :free, Groq, Gemini free tier.")

    for i, p in enumerate(PROVIDERS, 1):
        option(i, p.name, p.note)

    idx = ask_number(len(PROVIDERS), "Провайдер: ")
    prov = PROVIDERS[idx - 1]
    PROVIDER = prov.name

    if prov.base_url is None:
        BASE_URL = ask("Адрес API (например http://127.0.0.1:1234/v1): ").strip()
    else:
        BASE_URL = prov.base_url

    if not BASE_URL:
        err("Адрес API пустой. Завершение.")
        sys.exit(1)

    if prov.needs_key:
        API_KEY = resolve_api_key(prov.name, None)
        if not API_KEY:
            err("Ключ не введён. Завершение.")
            sys.exit(1)
    else:
        API_KEY = os.environ.get("JARVIS_API_KEY", "").strip() or "local"

    client = OpenAI(base_url=BASE_URL, api_key=API_KEY,
                    timeout=60.0, max_retries=2)

    MODEL = choose_model(prov.default_models)

    if ask("\nСохранить настройки для следующих запусков? (y/n): ").strip().lower() == "y":
        new_cfg = {
            "provider": PROVIDER,
            "base_url": BASE_URL,
            "model": MODEL,
            "tts_engine": TTS_ENGINE,
            "piper_voice": PIPER_VOICE,
            "edge_voice": EDGE_VOICE,
            "stt_engine": STT_ENGINE,
        }

        if prov.needs_key and API_KEY:
            warn("Ключ будет сохранён ОТКРЫТЫМ ТЕКСТОМ в файле настроек.")
            if ask("Сохранить и ключ? (y/n): ").strip().lower() == "y":
                new_cfg["api_key"] = API_KEY

        save_config(new_cfg)


# --- 3. Голос: edge-tts + fallback pyttsx3 ---


VOICE_ID = None


def _find_russian_voice() -> None:
    global VOICE_ID

    if pyttsx3 is None:
        return

    try:
        eng = pyttsx3.init()
        for v in eng.getProperty("voices"):
            if "ru" in v.id.lower() or "russian" in v.name.lower():
                VOICE_ID = v.id
                break
        eng.stop()
    except Exception:
        pass


_find_russian_voice()


def _mci_play(path: str, kind: str) -> None:
    if os.name != "nt":
        raise RuntimeError("MCI-воспроизведение доступно только на Windows.")

    alias = "tts" + uuid.uuid4().hex[:8]
    winmm = ctypes.windll.winmm
    err = winmm.mciSendStringW(f'open "{path}" type {kind} alias {alias}', None, 0, 0)

    if err:
        raise RuntimeError(f"MCI не открыл файл (код {err}).")

    try:
        err = winmm.mciSendStringW(f"play {alias} wait", None, 0, 0)

        if err:
            raise RuntimeError(f"MCI не воспроизвёл файл (код {err}).")
    finally:
        winmm.mciSendStringW(f"close {alias}", None, 0, 0)


def _play_mp3(path: str) -> None:
    _mci_play(path, "mpegvideo")


def _play_wav(path: str) -> None:
    _mci_play(path, "waveaudio")


def _speak_edge(text: str) -> bool:
    path = None
    try:
        fd, path = tempfile.mkstemp(suffix=".mp3")
        os.close(fd)
        asyncio.run(
            asyncio.wait_for(
                edge_tts.Communicate(text, EDGE_VOICE).save(path),
                timeout=20,
            )
        )
        _play_mp3(path)
        return True
    except Exception as e:
        logging.info(f"[edge-tts ошибка: {e}]")
        return False
    finally:
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass


def _speak_piper(text: str) -> bool:
    if local_voice is None or not getattr(local_voice, "HAS_PIPER", False):
        return False

    path = None
    try:
        fd, path = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        local_voice.synthesize_piper(text, PIPER_VOICE, path)
        _play_wav(path)
        return True
    except Exception as e:
        logging.info(f"[piper ошибка: {e}]")
        return False
    finally:
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass


def _speak_pyttsx(text: str) -> None:
    if pyttsx3 is None:
        return

    try:
        engine = pyttsx3.init()
        engine.setProperty("rate", 180)

        if VOICE_ID:
            engine.setProperty("voice", VOICE_ID)

        engine.say(text)
        engine.runAndWait()
        engine.stop()
        del engine
    except Exception as e:
        logging.info(f"[TTS ошибка: {e}]")


def speak(text: str) -> None:
    logging.info(f"{C_BOLD}{C_CYAN}{t('assistant')}{C_RESET} {text}")
    telegram_bridge.mirror(text)

    if not USE_TTS:
        return

    clean = re.sub(r"[*_#`~]", "", str(text)).replace("\n", " ").strip()

    if not clean:
        return

    if len(clean) > 1000:
        clean = clean[:1000] + "..."

    if TTS_ENGINE == "piper":
        if local_voice is not None and local_voice.stream_speak(clean, PIPER_VOICE):
            return
        if _speak_piper(clean):
            return
        if edge_tts is not None and _speak_edge(clean):
            return
    elif TTS_ENGINE == "edge" and edge_tts is not None:
        if _speak_edge(clean):
            return
        if _speak_piper(clean):
            return

    _speak_pyttsx(clean)


def choose_edge_voice() -> None:
    global EDGE_VOICE

    if edge_tts is None:
        warn("edge-tts не установлен: python -m pip install edge-tts")
        return

    try:
        voices = asyncio.run(edge_tts.list_voices())
    except Exception as e:
        err(f"Не удалось получить список голосов: {e}")
        return

    voices = sorted(voices, key=lambda v: v["ShortName"])
    ru = [v for v in voices if v["Locale"].startswith("ru")]

    section("РУССКИЕ ГОЛОСА")
    for i, v in enumerate(ru, 1):
        mark = f" {C_GREEN}<-- текущий{C_RESET}" if v["ShortName"] == EDGE_VOICE else ""
        option(i, f"{v['ShortName']} {C_DIM}({v['Gender']}){C_RESET}{mark}")

    hint(f"Всего голосов в edge-tts: {len(voices)}.")
    hint("Можно ввести номер из списка или полный код, например en-US-GuyNeural.")

    s = ask("Голос: ").strip()

    if s.isdigit() and 1 <= int(s) <= len(ru):
        EDGE_VOICE = ru[int(s) - 1]["ShortName"]
        ok(f"Голос установлен: {EDGE_VOICE}")
        return

    known = {v["ShortName"] for v in voices}
    if s in known:
        EDGE_VOICE = s
        ok(f"Голос установлен: {EDGE_VOICE}")
        return

    warn("Голос не найден, оставлен прежний.")


def choose_piper_voice() -> None:
    global PIPER_VOICE

    if local_voice is None or not getattr(local_voice, "HAS_PIPER", False):
        warn("piper-tts не установлен: python -m pip install piper-tts")
        return

    names = list(local_voice.PIPER_VOICES)

    section("ГОЛОСА PIPER")
    for i, name in enumerate(names, 1):
        mark = f" {C_GREEN}<-- текущий{C_RESET}" if name == PIPER_VOICE else ""
        ready = C_GREEN + "готов" + C_RESET if local_voice.piper_voice_path(name) else C_DIM + "не скачан" + C_RESET
        option(i, f"{name} {C_DIM}({ready}{C_DIM}){C_RESET}{mark}")

    s = ask("Голос: ").strip()

    if not (s.isdigit() and 1 <= int(s) <= len(names)):
        warn("Голос не найден, оставлен прежний.")
        return

    PIPER_VOICE = names[int(s) - 1]

    if local_voice.ensure_piper_voice(PIPER_VOICE, _confirm_download) is None:
        warn("Голос не скачан, озвучка уйдёт на запасной движок.")
        return

    ok(f"Голос установлен: {PIPER_VOICE}")


# --- 4. Локальный голос: Vosk, faster-whisper, Piper ---


def _confirm_download(question: str) -> bool:
    if STDIN_AVAILABLE:
        hint(question)
        return ask(t("dl_confirm")).strip().lower() == "y"

    try:
        r = ctypes.windll.user32.MessageBoxW(
            None, question, t("app_name"), 0x04 | 0x40)
        return r == 6
    except Exception:
        return False


def prepare_local_voice() -> None:
    global STT_ENGINE

    if local_voice is None:
        if USE_MIC:
            warn("Локальный голос недоступен: " + LOCAL_VOICE_IMPORT_ERROR)
        return

    if local_voice.ensure_vosk_model(_confirm_download) is None:
        warn(t("vosk_not_ready"))
    else:
        hint(t("vosk_ready"))

    if TTS_ENGINE == "piper":
        if local_voice.ensure_piper_voice(PIPER_VOICE, _confirm_download) is None:
            warn(t("piper_not_ready"))
        else:
            hint(f"{t('piper_ready')}{PIPER_VOICE}.")

    if STT_ENGINE == "whisper":
        if local_voice.get_whisper_model(_confirm_download) is None:
            warn(t("whisper_missing"))
            STT_ENGINE = "auto"


def _listen_from_mic() -> str:
    if local_voice is None or not getattr(local_voice, "HAS_SD", False):
        warn("Локальное распознавание недоступно: нет sounddevice.")
        return ""

    engines = getattr(local_voice, "HAS_WHISPER", False) or getattr(local_voice, "HAS_VOSK", False)

    if not engines:
        warn("Нет движка распознавания: установите vosk или faster-whisper.")
        return ""

    try:
        hint(t("listening_mic"))
        text = local_voice.listen_command(prefer=STT_ENGINE)

        if text is not None:
            return text
    except Exception as e:
        logging.info(f"[local-stt ошибка: {e}]")

    warn("Локальное распознавание недоступно (нет модели).")
    return ""


# --- 5. Хоткеи (кнопки) голоса и микрофона ---


def _flags_line() -> str:
    tts = "ВКЛ" if USE_TTS else "ВЫКЛ"
    mic = "ВКЛ" if USE_MIC else "ВЫКЛ"
    return f"🔊 озвучка: {tts} | 🎤 микрофон: {mic}"


def _hotkey_tts() -> None:
    global USE_TTS
    USE_TTS = not USE_TTS
    logging.info(f"\n[F10] {_flags_line()}")


def _hotkey_mic() -> None:
    global USE_MIC

    if (local_voice is None or not getattr(local_voice, "HAS_SD", False)) and not USE_MIC:
        logging.info("\n[F9] Локальное распознавание не установлено — микрофон недоступен.")
        return

    USE_MIC = not USE_MIC

    if USE_MIC:
        stop_voice_listener()
    else:
        start_voice_listener()

    logging.info(f"\n[F9] {_flags_line()}")


if HAS_HOTKEYS:
    try:
        keyboard.add_hotkey("f10", _hotkey_tts)
        keyboard.add_hotkey("f9", _hotkey_mic)
    except Exception as e:
        HAS_HOTKEYS = False
        logging.info(f"[Хоткеи недоступны: {e}]")


# --- 6. Безопасные пути и инструменты ПК ---


def _is_within(path: Path, root: Path) -> bool:
    try:
        return path.is_relative_to(root)
    except AttributeError:
        try:
            return os.path.commonpath([str(path), str(root)]) == str(root)
        except ValueError:
            return False


def _safe_workspace_path(rel_path: str) -> Path:
    rel_path = str(rel_path).replace("\\", "/").lstrip("/")

    if not rel_path:
        raise ValueError("Пустой путь.")

    if ".." in Path(rel_path).parts:
        raise ValueError("Выход за пределы рабочей зоны запрещён.")

    root = WORKSPACE_ROOT.resolve()
    path = (root / rel_path).resolve()

    if not _is_within(path, root):
        raise ValueError("Путь вне рабочей зоны запрещён.")

    return path


def execute_powershell(command: str) -> str:
    command = (command or "").strip()

    if not command:
        return "Пустая команда."

    if "\n" in command or "\r" in command:
        return "Команда содержит недопустимые переводы строк."

    if POWERSHELL_BLOCK.search(command):
        return "Команда заблокирована по соображениям безопасности."

    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True,
            timeout=MAIN_CMD_TIMEOUT,
        )

        out = _decode_bytes(result.stdout).strip()
        err = _decode_bytes(result.stderr).strip()
        text = out or err

        if result.returncode != 0:
            return f"код={result.returncode}\n{text}"

        return text or "Успешно."
    except Exception as e:
        return f"Ошибка: {e}"


def write_file(filepath: str, content: str) -> str:
    try:
        if len(content.encode("utf-8")) > MAX_FILE_BYTES:
            return "Файл слишком большой."

        path = _safe_workspace_path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return f"Файл записан: {path}"
    except Exception as e:
        return f"Ошибка: {e}"


def launch_app(query: str) -> str:
    query = (query or "").lower()

    for word in ["пожалуйста", "мне", "быстро", "срочно", "пж"]:
        query = query.replace(word, " ")

    query = re.sub(r"\s+", " ", query).strip(" .,!?\t\n")

    if not query:
        return "Сэр, не указано, что запускать."

    if LAUNCH_BLOCK.search(query):
        return "Сэр, в запросе обнаружены недопустимые символы."

    steam_games = {
        "postal 2": "223470",
        "postal": "223470",
        "постал": "223470",
        "my singing monsters": "1419170",
        "singing monsters": "1419170",
        "монстры": "1419170",
        "бимка": "284160",
        "beamng": "284160",
        "скайрим": "72850",
        "skyrim": "72850",
        "гта 5": "271590",
        "gta 5": "271590",
    }

    for game, app_id in steam_games.items():
        if game in query:
            webbrowser.open(f"steam://rungameid/{app_id}")
            return f"Сэр, запускаю {game} через Steam."

    if "ютуб" in query or "youtube" in query:
        webbrowser.open("https://youtube.com")
        return "Сэр, открываю YouTube."

    if "яндекс" in query and "музык" in query:
        webbrowser.open("https://music.yandex.ru")
        return "Сэр, открываю Яндекс Музыку."

    if query.startswith(("http://", "https://")):
        webbrowser.open(query)
        return f"Сэр, открываю ссылку: {query}"

    exe = shutil.which(query)
    if exe:
        subprocess.Popen([exe])
        return f"Сэр, приложение {query} запущено."

    safe_query = query.replace("'", "''")

    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             f"Start-Process '{safe_query}' -ErrorAction Stop"],
            capture_output=True,
            timeout=30,
        )

        if result.returncode == 0:
            return f"Сэр, приложение {query} запущено."
    except Exception as e:
        return f"Сэр, ошибка при запуске: {e}"

    if os.name == "nt":
        try:
            os.startfile(query)
            return f"Сэр, открываю {query}."
        except Exception:
            pass

    return f"Сэр, не удалось найти приложение '{query}'."


def list_games() -> str:
    if not GAMES_ROOT.exists():
        return "Сэр, игр пока нет."

    dirs = [p.name for p in sorted(GAMES_ROOT.iterdir()) if p.is_dir()]

    if not dirs:
        return "Сэр, игр пока нет."

    lines = ["Созданные игры:"]
    for i, name in enumerate(dirs, 1):
        lines.append(f"{i}. {name}")

    return "\n".join(lines)


def create_game(spec: str, engine: str = "auto") -> str:
    if game_agent is None:
        return f"Модуль game_agent недоступен: {GAME_AGENT_IMPORT_ERROR}"

    return game_agent.create_game(
        client=client,
        model=MODEL,
        spec=spec,
        engine=engine,
        confirm=lambda msg: input(f"{msg} (y/n): ").strip().lower() == "y",
        log=print,
    )


# --- 6.5 Интернет, буфер обмена, память ---


def _save_memory(facts: list) -> str:
    try:
        with open(MEMORY_PATH, "w", encoding="utf-8") as f:
            json.dump(facts, f, ensure_ascii=False, indent=2)
        return ""
    except Exception as e:
        return str(e)


def _load_memory() -> list:
    if not MEMORY_PATH.exists():
        _save_memory([])
        return []

    try:
        with open(MEMORY_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return [str(x) for x in data] if isinstance(data, list) else []
    except Exception:
        return []


MEMORY_FACTS = _load_memory()


def _facts_block() -> str:
    facts = list(MEMORY_FACTS)
    try:
        for fact in memory.get_all_facts():
            if fact not in facts:
                facts.append(fact)
    except Exception:
        pass

    if not facts:
        return ("Known facts about the user: none yet."
                if JARVIS_LANG == "en" else "Факты о пользователе: пока нет.")

    title = "Known facts about the user" if JARVIS_LANG == "en" else "Факты о пользователе"
    return title + ":\n" + "\n".join(f"- {fact}" for fact in facts)


def _build_system_prompt() -> str:
    return (
        "Ты — Джарвис, локальный ассистент, запущенный НА компьютере пользователя (Windows). "
        "У тебя ЕСТЬ доступ к ПК через инструменты: execute_powershell, write_file, launch_app, "
        "create_game, web_search, read_clipboard, write_clipboard, remember_fact, recall_memory, "
        "control_volume, game_control, toggle_terminal. "
        "write_file пишет только в папку workspace. Для создания игр используй create_game. "
        "web_search — поиск в интернете, read_clipboard/write_clipboard — буфер обмена, "
        "remember_fact — сохранить факт о пользователе навсегда, recall_memory — вспомнить факты. "
        "Управление системой: control_volume меняет громкость "
        "(action: up|down|mute|unmute|toggle|set, value 0-100), "
        "game_control нажимает клавиши и кликает мышью "
        "(action: enter, space, esc, tab, f5, ctrl+s, alt+tab, click, type:текст). "
        "Если просят убавить/прибавить звук или нажать клавишу — вызывай эти инструменты. "
        "Если пользователь сообщает о себе что-то важное — вызови remember_fact. "
        "НИКОГДА не говори, что у тебя нет доступа к компьютеру — это неправда. "
        "Если просят открыть/запустить что-либо — вызывай инструмент, а не отвечай текстом. "
        "Если просят создать/сделать игру — вызывай create_game. "
        "Не выдумывай результаты поиска: используй web_search. "
        "Если пользователь говорит 'Джарвис, терминал', используй toggle_terminal. "
        + ("You must answer strictly in English, address the user as 'sir'.\n\n"
           if JARVIS_LANG == "en" else
           "Отвечай кратко, на русском, обращайся 'сэр'.\n\n")
        + _facts_block()
    )


def _refresh_system_prompt() -> None:
    if messages and messages[0].get("role") == "system":
        messages[0]["content"] = _build_system_prompt()


def _ddg_clean(text: str) -> str:
    text = html_lib.unescape(text or "")
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()


def _ddg_real_url(href: str) -> str:
    href = html_lib.unescape(href or "")
    match = re.search(r"[?&]uddg=([^&]+)", href)

    if match:
        return urllib.parse.unquote(match.group(1))

    return "https:" + href if href.startswith("//") else href


def _ddg_html_search(query: str, limit: int = 3) -> list:
    url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query})
    req = urllib.request.Request(url, headers={"User-Agent": _BROWSER_UA})
    page = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "replace")

    titles = re.findall(
        r'<a[^>]+class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', page, re.S)
    snippets = re.findall(
        r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>', page, re.S)

    results = []
    for i, (href, title) in enumerate(titles[:limit]):
        results.append({
            "title": _ddg_clean(title),
            "body": _ddg_clean(snippets[i]) if i < len(snippets) else "",
            "href": _ddg_real_url(href),
        })

    return results


def _format_search_results(results: list) -> str:
    blocks = []
    for i, r in enumerate(results[:3], 1):
        title = (r.get("title") or "").strip()
        body = (r.get("body") or "").strip()
        href = (r.get("href") or "").strip()
        blocks.append(f"{i}. {title}\n{body}\n{href}")

    return "\n\n".join(blocks)


def web_search(query: str) -> str:
    query = (query or "").strip()

    if not query:
        return "Пустой поисковый запрос."

    results = []
    error = ""

    if HAS_DDGS:
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                results = list(DDGS().text(query, max_results=3))
        except Exception as e:
            error = str(e)

    if not results:
        try:
            results = _ddg_html_search(query, 3)
        except Exception as e:
            error = error or str(e)

    if not results:
        return f"Ошибка поиска: {error}" if error else "Ничего не найдено."

    return _format_search_results(results)


def read_clipboard() -> str:
    if pyperclip is None:
        return "Библиотека pyperclip не установлена: python -m pip install pyperclip"

    try:
        text = pyperclip.paste()
    except Exception as e:
        return f"Ошибка чтения буфера обмена: {e}"

    return text or "Буфер обмена пуст."


def write_clipboard(text: str) -> str:
    if pyperclip is None:
        return "Библиотека pyperclip не установлена: python -m pip install pyperclip"

    try:
        pyperclip.copy(str(text or ""))
    except Exception as e:
        return f"Ошибка записи в буфер обмена: {e}"

    return "Текст скопирован в буфер обмена."


def remember_fact(fact: str) -> str:
    fact = (fact or "").strip()

    if not fact:
        return "Пустой факт, не сохранён."

    if len(fact) > 500:
        fact = fact[:500]

    if fact in MEMORY_FACTS:
        return f"Этот факт уже сохранён: {fact}"

    MEMORY_FACTS.append(fact)
    error = _save_memory(MEMORY_FACTS)

    if error:
        MEMORY_FACTS.pop()
        return f"Ошибка сохранения памяти: {error}"

    _refresh_system_prompt()
    return f"Запомнил: {fact}"


def recall_memory() -> str:
    if not MEMORY_FACTS:
        return "Память пуста, сэр."

    return "\n".join(f"{i}. {fact}" for i, fact in enumerate(MEMORY_FACTS, 1))


# --- 7. Инструменты для основной модели ---


MAIN_TOOLS = [
    {"type": "function", "function": {
        "name": "execute_powershell",
        "description": "Выполняет безопасную команду PowerShell на компьютере пользователя.",
        "parameters": {"type": "object",
                       "properties": {"command": {"type": "string"}},
                       "required": ["command"]}}},
    {"type": "function", "function": {
        "name": "write_file",
        "description": "Создаёт файл внутри рабочей зоны workspace. Путь относительный.",
        "parameters": {"type": "object",
                       "properties": {"filepath": {"type": "string"},
                                      "content": {"type": "string"}},
                       "required": ["filepath", "content"]}}},
    {"type": "function", "function": {
        "name": "launch_app",
        "description": "Запускает игру, программу или сайт по названию.",
        "parameters": {"type": "object",
                       "properties": {"query": {"type": "string",
                                                "description": "Название программы, игры или сайта"}},
                       "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "create_game",
        "description": "Создаёт игру на любом движке в папке games.",
        "parameters": {"type": "object",
                       "properties": {"spec": {"type": "string", "description": "Описание игры"},
                                      "engine": {"type": "string",
                                                 "description": "Движок: godot|unity|unreal|gamemaker|defold|love2d|pygame|phaser|renpy|bevy|monogame|auto"}},
                       "required": ["spec"]}}},
    {"type": "function", "function": {
        "name": "web_search",
        "description": "Ищет информацию в интернете и возвращает топ-3 результата.",
        "parameters": {"type": "object",
                       "properties": {"query": {"type": "string",
                                                "description": "Поисковый запрос"}},
                       "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "read_clipboard",
        "description": "Читает текст из буфера обмена.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "write_clipboard",
        "description": "Записывает текст в буфер обмена.",
        "parameters": {"type": "object",
                       "properties": {"text": {"type": "string",
                                               "description": "Текст для копирования"}},
                       "required": ["text"]}}},
    {"type": "function", "function": {
        "name": "remember_fact",
        "description": "Сохраняет факт о пользователе в память навсегда.",
        "parameters": {"type": "object",
                       "properties": {"fact": {"type": "string",
                                               "description": "Факт, например: любит чай с молоком"}},
                       "required": ["fact"]}}},
    {"type": "function", "function": {
        "name": "recall_memory",
        "description": "Возвращает все сохранённые факты о пользователе.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "control_volume",
        "description": "Управляет системной громкостью: up, down, mute, unmute, toggle, set.",
        "parameters": {"type": "object",
                       "properties": {"action": {"type": "string",
                                                 "description": "up | down | mute | unmute | toggle | set"},
                                      "value": {"type": "integer",
                                                "description": "Уровень 0-100 для action=set"}},
                       "required": ["action"]}}},
    {"type": "function", "function": {
        "name": "game_control",
        "description": "Нажимает клавиши и кликает мышью в активном окне.",
        "parameters": {"type": "object",
                       "properties": {"action": {"type": "string",
                                                 "description": "enter, space, esc, tab, f5, ctrl+s, alt+tab, click, rightclick, type:текст"},
                                      "repeat": {"type": "integer",
                                                 "description": "Повторить нажатие N раз"}},
                       "required": ["action"]}}},
    {"type": "function", "function": {
        "name": "toggle_terminal",
        "description": "Скрывает окно терминала в трей.",
        "parameters": {"type": "object", "properties": {}}}},
]

messages = [{
    "role": "system",
    "content": _build_system_prompt(),
}]

HELP_TEXT = (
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
    "/tray — скрыть терминал в трей\n"
    "Хоткеи: F9 — микрофон, F10 — озвучка (в обоих режимах)"
)


def status_text() -> str:
    return (
        f"Версия: {VERSION}\n"
        f"Провайдер: {PROVIDER}\n"
        f"Адрес: {BASE_URL}\n"
        f"Модель: {MODEL}\n"
        f"Режим: {MODE}\n"
        f"{_flags_line()}\n"
        f"Движок озвучки: {TTS_ENGINE}"
        + (f" ({PIPER_VOICE})" if TTS_ENGINE == "piper"
           else f" ({EDGE_VOICE})" if TTS_ENGINE == "edge" else "")
        + f"\nРаспознавание: {STT_ENGINE}"
        + f"\nРабочая папка: {WORKSPACE_ROOT}\nИгры: {GAMES_ROOT}"
    )


def trim_history(msgs: List[dict], limit: int = 60) -> List[dict]:
    if len(msgs) <= limit:
        return msgs

    system = msgs[0] if msgs and msgs[0].get("role") == "system" else None
    rest = msgs[1:]
    kept = rest[-limit:]

    while kept and kept[0].get("role") == "tool":
        kept.pop(0)

    while kept and kept[0].get("role") != "user":
        kept.pop(0)

    return ([system] if system else []) + kept


def _create(msgs: List[dict], use_tools: bool):
    kwargs = {"model": MODEL, "messages": msgs, "temperature": 0.1}

    if use_tools:
        kwargs["tools"] = MAIN_TOOLS

    return client.chat.completions.create(**kwargs).choices[0].message


def ask_ai(msgs: List[dict], use_tools: bool = True):
    try:
        return _create(msgs, use_tools)
    except Exception as e:
        t = str(e).lower()
        if use_tools and any(x in t for x in ("tool", "function", "tools", "tool_choice")):
            logging.info("[Модель не поддерживает инструменты — отвечаю без них]")
            return _create(msgs, False)
        raise


def execute_main_tool(name: str, args: dict) -> str:
    args = args or {}

    if name == "execute_powershell":
        command = args.get("command", "")
        logging.info(f"\n{C_YELLOW}⚠ {t('ai_command')}{C_RESET} {command}")
        allow = ask(t("execute_confirm")).strip().lower() == "y"
        return execute_powershell(command) if allow else t("cancelled")

    if name == "write_file":
        filepath = args.get("filepath", "")
        content = args.get("content", "")
        logging.info(f"\n{C_YELLOW}⚠ ФАЙЛ:{C_RESET} {filepath}")
        allow = ask(t("write_confirm")).strip().lower() == "y"
        return write_file(filepath, content) if allow else t("cancelled")

    if name == "launch_app":
        query = args.get("query", "")
        logging.info(f"\n{C_YELLOW}⚠ ЗАПУСК:{C_RESET} {query}")
        allow = ask(t("run_confirm")).strip().lower() == "y"
        return launch_app(query) if allow else t("cancelled")

    if name == "create_game":
        return create_game(args.get("spec", ""), args.get("engine", "auto"))

    if name == "web_search":
        query = args.get("query", "")
        logging.info(f"\n{C_YELLOW}⚠ ПОИСК:{C_RESET} {query}")
        return web_search(query)

    if name == "read_clipboard":
        return read_clipboard()

    if name == "write_clipboard":
        text = args.get("text", "")
        preview = str(text)[:120]
        logging.info(f"\n{C_YELLOW}⚠ БУФЕР ОБМЕНА:{C_RESET} {preview}")
        allow = ask(t("clipboard_confirm")).strip().lower() == "y"
        return write_clipboard(text) if allow else t("cancelled")

    if name == "remember_fact":
        fact = args.get("fact", "")
        logging.info(f"\n{C_YELLOW}⚠ ПАМЯТЬ:{C_RESET} {fact}")
        allow = ask(t("fact_confirm")).strip().lower() == "y"
        return remember_fact(fact) if allow else t("cancelled")

    if name == "recall_memory":
        return recall_memory()

    if name == "control_volume":
        action = str(args.get("action", "up"))
        logging.info(f"{C_YELLOW}⚠ ГРОМКОСТЬ:{C_RESET} {action} {args.get('value', '')}".rstrip())
        if sys_tools is None:
            return "Модуль sys_tools недоступен: " + SYS_TOOLS_IMPORT_ERROR
        return sys_tools.set_volume(action, args.get("value"))

    if name == "game_control":
        action = str(args.get("action", ""))
        repeat = args.get("repeat", 1)
        logging.info(f"{C_YELLOW}⚠ КЛАВИША:{C_RESET} {action} ×{repeat}")
        if sys_tools is None:
            return "Модуль sys_tools недоступен: " + SYS_TOOLS_IMPORT_ERROR
        return sys_tools.simulate_key(action, repeat)

    if name == "toggle_terminal":
        logging.info(f"{C_YELLOW}⚠ ТЕРМИНАЛ:{C_RESET} скрываю окно")
        hide_console()
        return "Скрываю терминал в трей"

    return "Неизвестный инструмент."


def run_assistant_turn(msgs: List[dict]) -> str:
    hint(t("thinking"))

    for _ in range(MAX_MAIN_TOOL_STEPS):
        msg = ask_ai(msgs, True)

        if not getattr(msg, "tool_calls", None):
            return msg.content or "(пустой ответ)"

        tool_calls_payload = []

        for tc in msg.tool_calls:
            tc_id = getattr(tc, "id", None) or uuid.uuid4().hex
            tool_calls_payload.append({
                "id": tc_id,
                "type": "function",
                "function": {
                    "name": tc.function.name,
                    "arguments": tc.function.arguments,
                },
            })

        msgs.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": tool_calls_payload,
        })

        for payload, tc in zip(tool_calls_payload, msg.tool_calls):
            name = tc.function.name

            try:
                args = json.loads(tc.function.arguments or "{}")
            except Exception:
                args = {}

            result = execute_main_tool(name, args)

            msgs.append({
                "role": "tool",
                "tool_call_id": payload["id"],
                "content": str(result)[:4000],
            })

    return "Лимит шагов инструментов исчерпан."


# --- 7.1 Трей и фоновое прослушивание ---


def _tray_image():
    try:
        from PIL import Image, ImageDraw
    except Exception:
        return None

    img = Image.new("RGB", (64, 64), (10, 14, 20))
    draw = ImageDraw.Draw(img)
    draw.ellipse((6, 6, 58, 58), outline=(0, 200, 255), width=4)
    draw.ellipse((24, 24, 40, 40), fill=(0, 200, 255))
    return img


def _shutdown(icon=None, item=None):
    try:
        if voice_listener is not None:
            voice_listener.stop()
        if HAS_HOTKEYS:
            keyboard.unhook_all()
        if icon is not None:
            icon.stop()
    except Exception:
        pass
    logging.info("Джарвис остановлен.")
    os._exit(0)


def hide_console() -> None:
    hwnd = ctypes.windll.kernel32.GetConsoleWindow()
    if hwnd:
        ctypes.windll.user32.ShowWindow(hwnd, 0)


def show_console() -> None:
    hwnd = ctypes.windll.kernel32.GetConsoleWindow()
    if hwnd:
        ctypes.windll.user32.ShowWindow(hwnd, 5)


def start_tray():
    global tray_icon

    try:
        import pystray
    except Exception as e:
        warn(f"Трей недоступен: {e}")
        return None

    image = _tray_image()

    if image is None:
        warn("Трей недоступен: нет Pillow.")
        return None

    try:
        tray_icon = pystray.Icon(
            "jarvis",
            image,
            "Джарвис",
            pystray.Menu(
                pystray.MenuItem("Показать терминал", show_console),
                pystray.MenuItem("Выход", _shutdown),
            ),
        )
        threading.Thread(target=tray_icon.run, daemon=True, name="JarvisTray").start()
        return tray_icon
    except Exception as e:
        warn(f"Трей недоступен: {e}")
        return None


def start_voice_listener():
    global voice_listener

    if voice_listener is not None and voice_listener.is_alive():
        return voice_listener

    if WakeWordListener is None:
        warn("Фоновое прослушивание недоступно: " + VOICE_LISTENER_IMPORT_ERROR)
        return None

    if USE_MIC:
        hint("Микрофон занят основным циклом — фоновое слово «Джарвис» отключено.")
        return None

    if local_voice is not None and local_voice.vosk_model_path() is None:
        warn("Нет модели Vosk — фоновое слово «Джарвис» недоступно.")
        return None

    try:
        voice_listener = WakeWordListener(voice_queue)
        voice_listener.start()
        hint("Фоновое прослушивание: скажите «Джарвис».")
        return voice_listener
    except Exception as e:
        voice_listener = None
        warn(f"Фоновое прослушивание недоступно: {e}")
        return None


def stop_voice_listener() -> None:
    global voice_listener

    if voice_listener is not None:
        voice_listener.stop()

        try:
            voice_listener.join(timeout=1.0)
        except Exception:
            pass

        voice_listener = None


# --- 8. Главный цикл ---


if __name__ == "__main__":
    banner()

    memory.init_db()
    messages.extend(memory.get_recent_history(12))
    _refresh_system_prompt()

    choose_mode()
    setup_backend()
    check_mic()
    prepare_local_voice()

    status_bar()

    if HAS_HOTKEYS:
        hint(t("hotkeys_hint"))
    else:
        warn(t("hotkeys_missing"))

    speak(t("greeting_voice") if MODE == "voice" else t("greeting_text"))

    start_tray()
    start_voice_listener()
    if dispatcher.TG_TOKEN and dispatcher.TG_CHAT_ID:
        telegram_bridge.start_bridge(voice_queue.put)

    try:
        while True:
            try:
                queued_text = None

                try:
                    queued_text = voice_queue.get(
                        timeout=1.0 if not STDIN_AVAILABLE else 0.01)
                except queue.Empty:
                    pass

                if queued_text is not None:
                    if queued_text == WAKE_ONLY:
                        speak(t("wake_ack"))
                        continue
                    user_text = queued_text
                    logging.info(f"{C_BOLD}🗣 {t('you')}{C_RESET} {user_text}")
                elif USE_MIC:
                    user_text = _listen_from_mic()

                    if not user_text:
                        hint(t("not_heard"))
                        continue

                    logging.info(f"{C_BOLD}🗣 {t('you')}{C_RESET} {user_text}")
                elif STDIN_AVAILABLE:
                    user_text = ask(f"\n{t('you')} ").strip()

                    if STDIN_EOF:
                        speak(t("goodbye"))
                        break
                else:
                    continue

                if not user_text:
                    continue

                lower_text = user_text.lower()

                if (re.search(r"\b(выход|пока|отключись)\b", lower_text)
                        or lower_text.strip(" .!?") in ("/exit", "/quit", "exit", "quit", "bye", "goodbye")):
                    speak(t("goodbye"))
                    break

                if lower_text in ("/help", "help", "помощь"):
                    speak(HELP_TEXT)
                    continue

                if lower_text in ("/tray", "трей"):
                    speak("Скрываю терминал в трей, сэр.")
                    hide_console()
                    continue

                if lower_text in ("/status", "статус"):
                    speak(status_text())
                    continue

                if lower_text in ("/clear", "очистить"):
                    messages = [messages[0]]
                    memory.clear_history()
                    speak("История очищена, сэр.")
                    continue

                if lower_text in ("/model", "модель", "сменить модель"):
                    provider = _provider_by_name(PROVIDER)
                    MODEL = choose_model(provider.default_models if provider else [])
                    ok(f"Модель: {MODEL}")
                    speak(f"Модель изменена на {MODEL}, сэр.")
                    continue

                if lower_text in ("/games", "игры"):
                    speak(list_games())
                    continue

                if lower_text in ("/voices", "голоса"):
                    if TTS_ENGINE == "piper":
                        choose_piper_voice()
                    else:
                        choose_edge_voice()
                    continue

                if lower_text.startswith("/stt"):
                    parts = lower_text.split()
                    choice = parts[1] if len(parts) == 2 else ""

                    if choice not in ("auto", "vosk", "whisper"):
                        speak("Использование: /stt auto, /stt vosk или /stt whisper.")
                        continue

                    if choice == "whisper":
                        if local_voice is None or not getattr(local_voice, "HAS_WHISPER", False):
                            speak("faster-whisper не установлен, сэр.")
                            continue

                        if local_voice.get_whisper_model(_confirm_download) is None:
                            speak("Модель faster-whisper не готова, сэр.")
                            continue

                    STT_ENGINE = choice
                    hint(f"Распознавание: {STT_ENGINE}")
                    speak(f"Распознавание переключено на {STT_ENGINE}, сэр.")
                    continue

                if lower_text.startswith("/tts"):
                    parts = lower_text.split()
                    if len(parts) == 2 and parts[1] in ("on", "off"):
                        USE_TTS = parts[1] == "on"
                        hint(_flags_line())
                        speak(f"Озвучивание ответов: {'включено' if USE_TTS else 'выключено'}.")
                    else:
                        speak("Использование: /tts on или /tts off.")
                    continue

                if lower_text.startswith("/mic"):
                    parts = lower_text.split()
                    if len(parts) == 2 and parts[1] in ("on", "off"):
                        if parts[1] == "on" and (local_voice is None or not local_voice.HAS_SD):
                            speak("Локальное распознавание не установлено, сэр.")
                        else:
                            USE_MIC = parts[1] == "on"

                            if USE_MIC:
                                stop_voice_listener()
                            else:
                                start_voice_listener()

                            hint(_flags_line())
                            speak(f"Микрофон: {'включён' if USE_MIC else 'выключен'}.")
                    else:
                        speak("Использование: /mic on или /mic off.")
                    continue

                remember = re.match(
                    r"^\s*запомни\s*,?\s*что\s+(.+)$|^\s*remember\s+that\s+(.+)$",
                    user_text, re.IGNORECASE | re.DOTALL)
                if remember:
                    fact = (remember.group(1) or remember.group(2) or "").strip()
                    added = memory.add_fact(fact)
                    speak(t("fact_saved") if added else t("fact_already"))
                    continue

                messages = trim_history(messages)
                messages.append({"role": "user", "content": user_text})
                memory.add_message("user", user_text)

                reply = run_assistant_turn(messages)
                speak(reply)

                messages.append({"role": "assistant", "content": reply})
                memory.add_message("assistant", reply)

            except KeyboardInterrupt:
                break
            except Exception as e:
                err(f"Ошибка: {explain_error(e)}")
                dispatcher.send_telegram(f"Jarvis error: {explain_error(e)}")
                time.sleep(1)
    finally:
        telegram_bridge.stop_bridge()
        dispatcher.send_telegram("Jarvis stopped.")
        if voice_listener is not None:
            voice_listener.stop()
        if tray_icon is not None:
            tray_icon.stop()
        if HAS_HOTKEYS:
            keyboard.unhook_all()