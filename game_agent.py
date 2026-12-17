import os
import re
import json
import shlex
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Callable, Optional

from lang import JARVIS_LANG


# --- Пути и константы ---


if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent

GAMES_ROOT = BASE_DIR / "games"
GAMES_ROOT.mkdir(parents=True, exist_ok=True)

MAX_STEPS = int(os.environ.get("JARVIS_AGENT_STEPS", "24"))
MAX_FILE_BYTES = 200000
CMD_TIMEOUT = int(os.environ.get("JARVIS_CMD_TIMEOUT", "600"))

SHELL_META = re.compile(r"[;&|<>`$]")

DANGEROUS = re.compile(
    r"\b(rm|del|erase|format|shutdown|reg|net|chmod|takeown|icacls|"
    r"invoke-expression|iex|downloadstring|start-process)\b",
    re.I,
)

ALLOWED_COMMANDS = {
    "python",
    "python.exe",
    "py",
    "py.exe",
    "godot",
    "godot.exe",
    "godot4",
    "godot4.exe",
    "love",
    "love.exe",
    "luac",
    "luac.exe",
    "node",
    "node.exe",
    "dotnet",
    "dotnet.exe",
    "cargo",
    "cargo.exe",
}


# --- Реестр движков ---


ENGINES = {
    "godot": {
        "label": "Godot 4 (GDScript)",
        "detect": ["godot", "godot4"],
        "checks": ["godot --headless --path . --import"],
        "guide": """Godot 4: создай project.godot с config_version=5 и секцией [application]
(config/name, run/main_scene="res://main.tscn"); main.tscn формата 3 с
[ext_resource type="Script" path="res://main.gd" id="1"] и
[node name="Main" type="Node2D"] script = ExtResource("1"); main.gd.
Проверка: godot --headless --path . --import""",
    },
    "unity": {
        "label": "Unity (C#)",
        "detect": ["unity", "Unity"],
        "checks": [],
        "guide": """Unity 2022+: Assets/Scripts/*.cs (MonoBehaviour),
Assets/README-SETUP.md с шагами: создать сцену, добавить объект, повесить скрипт.
CLI-проверки нет: после записи файлов перечитай их и проверь синтаксис сам.""",
    },
    "unreal": {
        "label": "Unreal Engine 5 (C++)",
        "detect": ["UnrealBuildTool", "UnrealEditor"],
        "checks": [],
        "guide": """UE5: Source/<Proj>/Public и Private (.h/.cpp), <Proj>.Build.cs, <Proj>.Target.cs,
README-SETUP.md с шагами создания проекта в редакторе.
CLI-проверки нет: самопроверка чтением файлов.""",
    },
    "gamemaker": {
        "label": "GameMaker (GML)",
        "detect": ["GameMaker"],
        "checks": [],
        "guide": """GameMaker 2023+: скрипты *.gml (function имя() {}),
README-SETUP.md: какие объекты и события создать и какие скрипты привязать.
CLI-проверки нет: самопроверка чтением.""",
    },
    "defold": {
        "label": "Defold (Lua)",
        "detect": ["defold"],
        "checks": [],
        "guide": """Defold: game.project, main/main.collection, main/main.script
(init/update/on_input), README-SETUP.md. CLI-проверки нет: самопроверка чтением.""",
    },
    "love2d": {
        "label": "LÖVE / Love2D (Lua)",
        "detect": ["love", "love.exe"],
        "checks": ["luac -p main.lua", "love --version"],
        "guide": """Love2D: main.lua (love.load, love.update, love.draw), conf.lua.
Проверка: luac -p main.lua (если luac есть); запуск: love .""",
    },
    "pygame": {
        "label": "Python / pygame",
        "detect": ["python", "py"],
        "checks": ["python -m py_compile main.py"],
        "guide": """Python+pygame: main.py (цикл событий, update, draw), requirements.txt с pygame.
Проверка: python -m py_compile main.py;
установка зависимостей: python -m pip install -r requirements.txt""",
    },
    "phaser": {
        "label": "Phaser (JavaScript, браузер)",
        "detect": ["node", "node.exe"],
        "checks": ["node --check main.js"],
        "guide": """Phaser 3: index.html с CDN-тегом phaser.min.js и main.js (config, preload/create/update).
Проверка: node --check main.js; запуск: открыть index.html или python -m http.server""",
    },
    "renpy": {
        "label": "Ren'Py (визуальная новелла)",
        "detect": ["renpy", "renpy.exe"],
        "checks": [],
        "guide": """Ren'Py: game/script.rpy (label start, menu, jump),
game/README-SETUP.md с шагами установки SDK.
CLI-проверки нет: самопроверка чтением.""",
    },
    "bevy": {
        "label": "Bevy (Rust)",
        "detect": ["cargo", "cargo.exe"],
        "checks": ["cargo check"],
        "guide": """Bevy: Cargo.toml (bevy = "0.14"), src/main.rs (App, системы, компоненты).
Проверка: cargo check (может быть долгой, таймаут увеличен).""",
    },
    "monogame": {
        "label": "MonoGame (C#)",
        "detect": ["dotnet", "dotnet.exe", "mgcb"],
        "checks": ["dotnet build"],
        "guide": """MonoGame: Game1.cs (Initialize/LoadContent/Update/Draw),
Project.csproj (net8.0, MonoGame.Framework), Program.cs.
Проверка: dotnet build""",
    },
}

GENERIC_GUIDE = (
    "Движок не из встроенного реестра или не распознан: опирайся на собственные знания. "
    "Создай минимально играбельный набор файлов проекта, добавь README-SETUP.md с точными шагами "
    "установки и запуска. CLI-проверки нет: сделай самопроверку, перечитав файлы."
)

AGENT_SYSTEM = (
    "Ты — агент-разработчик игр под любой движок. Работаешь ТОЛЬКО через инструменты и только внутри папки проекта. "
    "Цель: минимально играбельная игра по заданию, проверенная доступными средствами. "
    "Порядок: 1) следуй ГАЙДУ ДВИЖКА из задания; 2) создай файлы; 3) если у движка есть команды проверки — выполни их "
    "через run_command; 4) исправь ошибки и повтори проверку; 5) если проверки нет — перечитай ключевые файлы, "
    "найди и исправь ошибки сам; 6) вызови finish с кратким итогом и инструкцией запуска. "
    "Не создавай файлов вне проекта, не используй удаление и опасные сетевые команды. "
    + ("You must answer strictly in English."
       if JARVIS_LANG == "en" else "Отвечай кратко, по-русски.")
)


# --- Служебные функции ---


def _decode_bytes(data: bytes) -> str:
    if not data:
        return ""
    for enc in ("utf-8", "cp866", "windows-1251"):
        try:
            return data.decode(enc)
        except Exception:
            pass
    return data.decode("utf-8", errors="replace")


def _split_cmd(command: str) -> list:
    """Кросс-платформенный разбор команды без потери бэкслешей на Windows."""
    if os.name == "nt":
        parts = shlex.split(command, posix=False)
        # posix=False сохраняет кавычки в токенах (в т.ч. --path="C:\My Game") — убираем их
        return [p.replace('"', "").replace("'", "") for p in parts]
    return shlex.split(command)


def _is_within(path: Path, root: Path) -> bool:
    try:
        return path.is_relative_to(root)
    except AttributeError:
        try:
            return os.path.commonpath([str(path), str(root)]) == str(root)
        except ValueError:
            return False


def _safe(project: Path, rel: str) -> Path:
    rel = str(rel).replace("\\", "/").lstrip("/")

    if not rel:
        raise ValueError("Пустой путь.")

    if ".." in Path(rel).parts:
        raise ValueError("Выход за пределы проекта запрещён.")

    p = (project / rel).resolve()
    root = project.resolve()

    if not _is_within(p, root):
        raise ValueError("Путь вне проекта запрещён.")

    return p


def _slug(spec: str) -> str:
    s = re.sub(r"[^a-z0-9а-яё]+", "_", spec.lower()).strip("_")
    return f"{(s[:32] or 'game')}_{uuid.uuid4().hex[:6]}"


def _detect_engine(engine_key: str) -> list:
    found = []
    for exe in ENGINES.get(engine_key, {}).get("detect", []):
        if shutil.which(exe):
            found.append(exe)
    return found


def _pick_engine(client, model: str, spec: str) -> str:
    s = spec.lower()

    # Быстрые очевидные случаи — экономим запрос к LLM
    if any(x in s for x in ("pygame", "питон", "python")):
        return "pygame"
    if any(x in s for x in ("godot", "годот", "gdscript")):
        return "godot"
    if any(x in s for x in ("love2d", "löve", "лав2д")):
        return "love2d"
    if any(x in s for x in ("phaser", "javascript", "браузер")):
        return "phaser"
    if any(x in s for x in ("ren'py", "renpy", "визуальн")):
        return "renpy"

    names = "\n".join(f"{k} — {v['label']}" for k, v in ENGINES.items())

    try:
        msg = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Выбери один движок из списка, наиболее подходящий для задачи. "
                        "Ответь ОДНИМ словом-ключом без пояснений."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Движки:\n{names}\n\nЗадача: {spec}",
                },
            ],
            temperature=0.0,
        ).choices[0].message

        answer = (msg.content or "").strip().lower()

        for key in ENGINES:
            if key in answer:
                return key
    except Exception:
        pass

    return "pygame"


# --- Файловые и командные инструменты агента ---


def _write(project: Path, rel: str, content: str) -> str:
    p = _safe(project, rel)

    if len(content.encode("utf-8")) > MAX_FILE_BYTES:
        return "Файл слишком большой."

    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"Записан {rel}"


def _read(project: Path, rel: str) -> str:
    p = _safe(project, rel)

    if not p.exists():
        return "Файл не найден."

    text = p.read_text(encoding="utf-8", errors="replace")

    if len(text) > 6000:
        return text[:6000] + "\n\n[Файл обрезан до 6000 символов]"

    return text


def _list(project: Path) -> str:
    items = [str(p.relative_to(project)) for p in sorted(project.rglob("*")) if p.is_file()]
    return "\n".join(items[:200]) or "(пусто)"


def _run(project: Path, command: str, confirm: Callable[[str], bool], log: Callable[[str], None]) -> str:
    command = command.strip()

    if SHELL_META.search(command):
        return "Запрещено: метасимволы оболочки."

    if DANGEROUS.search(command):
        return "Запрещено: опасная команда."

    try:
        parts = _split_cmd(command)
    except ValueError as e:
        return f"Не удалось разобрать команду: {e}"

    if not parts:
        return "Пустая команда."

    first_name = Path(parts[0]).name.lower()

    if first_name not in ALLOWED_COMMANDS:
        return "Разрешены только: python, py, godot, godot4, love, luac, node, dotnet, cargo."

    lower_parts = [x.lower() for x in parts]
    lower_command = command.lower()

    if first_name in {"python", "python.exe", "py", "py.exe"}:
        if "pip" in lower_parts and "install" in lower_parts:
            if "requirements.txt" not in lower_command:
                return (
                    "Установка пакетов разрешена только через: "
                    "python -m pip install -r requirements.txt"
                )

    log(f"\n⚠️ КОМАНДА В ПРОЕКТЕ: {command}")

    if not confirm("Разрешить выполнение?"):
        return "Отменено пользователем."

    try:
        r = subprocess.run(
            parts,
            cwd=project,
            shell=False,
            capture_output=True,
            timeout=CMD_TIMEOUT,
        )

        out = _decode_bytes(r.stdout).strip()
        err = _decode_bytes(r.stderr).strip()
        text = (out + "\n" + err).strip()

        if len(text) > 3000:
            text = text[:3000] + "\n[Вывод обрезан]"

        if text:
            return f"код={r.returncode}\n{text}"

        return f"код={r.returncode}"

    except FileNotFoundError:
        return f"Команда не найдена: {parts[0]} — движок или утилита не установлены."

    except Exception as e:
        return f"Ошибка запуска: {e}"


# --- Инструменты для LLM ---


def _tools() -> list:
    return [
        {
            "type": "function",
            "function": {
                "name": "write_file",
                "description": "Создаёт или перезаписывает файл внутри проекта. Путь относительный.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "content": {"type": "string"},
                    },
                    "required": ["path", "content"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": "Читает файл проекта.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"}
                    },
                    "required": ["path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "list_files",
                "description": "Список файлов проекта.",
                "parameters": {
                    "type": "object",
                    "properties": {},
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "run_command",
                "description": "Команда проверки в папке проекта. Требует подтверждения.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "command": {"type": "string"}
                    },
                    "required": ["command"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "finish",
                "description": "Завершение работы, когда игра готова и проверена.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "summary": {"type": "string"},
                        "how_to_run": {"type": "string"},
                    },
                    "required": ["summary", "how_to_run"],
                },
            },
        },
    ]


# --- Основная функция создания игры ---


def create_game(
    client,
    model: str,
    spec: str,
    engine: str = "auto",
    confirm: Optional[Callable[[str], bool]] = None,
    log: Callable[[str], None] = print,
) -> str:
    if client is None:
        return "Клиент модели не инициализирован."

    confirm = confirm or (lambda msg: input(msg + " (y/n): ").strip().lower() == "y")

    engine = (engine or "auto").strip().lower()

    if engine in ("auto", ""):
        engine = _pick_engine(client, model, spec)

    if engine in ENGINES:
        guide = ENGINES[engine]["guide"]
        label = ENGINES[engine]["label"]
        checks = ENGINES[engine]["checks"]
    else:
        guide = GENERIC_GUIDE
        label = engine or "не указан"
        checks = []

    project = GAMES_ROOT / _slug(spec)
    project.mkdir(parents=True, exist_ok=True)

    found = _detect_engine(engine) if engine in ENGINES else []
    checks_line = "; ".join(checks) if checks else "нет (сделай самопроверку чтением файлов)"

    env = (
        f"Движок: {label}. Установленные инструменты движка: {', '.join(found) or 'не найдены'}. "
        f"Доступные команды проверки: {checks_line}. "
        f"Python: {sys.executable}. Папка проекта: {project}."
    )

    messages = [
        {"role": "system", "content": AGENT_SYSTEM},
        {
            "role": "user",
            "content": f"{env}\nГАЙД ДВИЖКА:\n{guide}\nЗадание: {spec}\nСоздай игру и проверь её.",
        },
    ]

    tools = _tools()

    for step in range(MAX_STEPS):
        log(f"[агент игр: шаг {step + 1}/{MAX_STEPS}]")

        try:
            msg = client.chat.completions.create(
                model=model,
                messages=messages,
                tools=tools,
                temperature=0.2,
            ).choices[0].message
        except Exception as e:
            t = str(e).lower()
            if "tool" in t or "function" in t:
                return "Модель не поддерживает инструменты. Выберите модель с tool calling."
            return f"Ошибка агента: {e}"

        if not getattr(msg, "tool_calls", None):
            messages.append({"role": "assistant", "content": msg.content or ""})
            messages.append(
                {
                    "role": "user",
                    "content": "Продолжай через инструменты; когда готово — вызови finish.",
                }
            )
            continue

        tool_calls_payload = []

        for tc in msg.tool_calls:
            tc_id = getattr(tc, "id", None) or uuid.uuid4().hex
            tool_calls_payload.append(
                {
                    "id": tc_id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
            )

        messages.append(
            {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": tool_calls_payload,
            }
        )

        done = None

        for payload, tc in zip(tool_calls_payload, msg.tool_calls):
            name = tc.function.name

            try:
                args = json.loads(tc.function.arguments or "{}")
            except Exception:
                args = {}

            try:
                if name == "write_file":
                    result = _write(project, args.get("path", ""), args.get("content", ""))
                elif name == "read_file":
                    result = _read(project, args.get("path", ""))
                elif name == "list_files":
                    result = _list(project)
                elif name == "run_command":
                    result = _run(project, args.get("command", ""), confirm, log)
                elif name == "finish":
                    done = args
                    result = "OK"
                else:
                    result = "Неизвестный инструмент."
            except Exception as e:
                result = f"Ошибка: {e}"

            log(f"  [{name}] {str(result)[:120]}")

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": payload["id"],
                    "content": str(result)[:4000],
                }
            )

        if done:
            return (
                f"Сэр, игра создана: {project}. {done.get('summary', '')} "
                f"Запуск: {done.get('how_to_run', '')}"
            )

    files = _list(project)
    return (
        f"Сэр, лимит шагов исчерпан. Проект: {project}.\n"
        f"Созданные файлы:\n{files}\n"
        f"Проверьте вручную или перезапустите с большим JARVIS_AGENT_STEPS."
    )