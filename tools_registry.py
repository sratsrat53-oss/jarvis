"""OpenAI function-calling registry for the Jarvis tools.

TOOLS_SCHEMA is passed to the model as tools=[...]. DISPATCH maps every tool
name to a callable that runs the existing implementation. Calls are wrapped
so an exception becomes an "Error: ..." string instead of crashing the loop.
"""

import json
import sys


TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "execute_powershell",
            "description": "Run a PowerShell command on the user's Windows computer and return its output.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "PowerShell command to execute.",
                    },
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create or overwrite a text file inside the workspace folder.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filepath": {
                        "type": "string",
                        "description": "Relative path inside the workspace.",
                    },
                    "content": {
                        "type": "string",
                        "description": "Text content to write.",
                    },
                },
                "required": ["filepath", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "launch_app",
            "description": "Launch a game, application or website by name or URL.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Name of the application, game or website to launch.",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_game",
            "description": "Create a game from a text description using the selected engine.",
            "parameters": {
                "type": "object",
                "properties": {
                    "spec": {
                        "type": "string",
                        "description": "Description of the game to create.",
                    },
                    "engine": {
                        "type": "string",
                        "description": (
                            "Game engine: godot, unity, unreal, gamemaker, defold, love2d, "
                            "pygame, phaser, renpy, bevy, monogame or auto. Defaults to auto."
                        ),
                    },
                },
                "required": ["spec"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the internet and return the top three results.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query.",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_clipboard",
            "description": "Read the current text from the clipboard.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_clipboard",
            "description": "Copy the given text to the clipboard.",
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": "Text to copy to the clipboard.",
                    },
                },
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "remember_fact",
            "description": "Save an important fact about the user to long-term memory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "fact": {
                        "type": "string",
                        "description": "Fact about the user to remember.",
                    },
                },
                "required": ["fact"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "recall_memory",
            "description": "Return all saved facts about the user.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "control_volume",
            "description": (
                "Control the system volume: raise it, lower it, mute, unmute, toggle mute "
                "or set an exact level."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "description": "Volume action: up, down, mute, unmute, toggle or set.",
                    },
                    "value": {
                        "type": "integer",
                        "description": "Volume level from 0 to 100 for action=set.",
                    },
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "game_control",
            "description": "Press keys or click the mouse in the active window.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "description": (
                            "Key, key combination, mouse action or type:text "
                            "(for example: enter, space, esc, tab, f5, ctrl+s, alt+tab, "
                            "click, rightclick, type:hello)."
                        ),
                    },
                    "repeat": {
                        "type": "integer",
                        "description": "How many times to repeat the action (1-50).",
                    },
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "toggle_terminal",
            "description": "Hide the Jarvis terminal window to the system tray.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "vision",
            "description": "Take a screenshot and ask the vision model what is on the screen.",
            "parameters": {
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "Question about what is shown on the screen.",
                    },
                },
                "required": ["prompt"],
            },
        },
    },
]


def _jarvis():
    """Return the running Jarvis module without importing a second copy."""
    module = sys.modules.get("Jarvis")
    if module is not None:
        return module

    main = sys.modules.get("__main__")
    if main is not None and hasattr(main, "execute_main_tool"):
        return main

    import Jarvis as module
    return module


def _run_existing(name: str, arguments: dict) -> str:
    """Delegate to Jarvis.execute_main_tool so confirmations and logging stay intact."""
    return _jarvis().execute_main_tool(name, arguments)


def _make_tool(name: str):
    def tool(**arguments) -> str:
        return _run_existing(name, arguments)

    tool.__name__ = name
    return tool


def _vision(prompt: str = "", **_ignored) -> str:
    import vision

    jarvis = _jarvis()
    return vision.analyze_screen(prompt, jarvis.client, jarvis.MODEL)


def _safe(fn):
    def wrapper(*args, **arguments) -> str:
        try:
            result = fn(*args, **arguments)
        except Exception as e:
            return f"Error: {e}"
        return "" if result is None else str(result)

    return wrapper


DISPATCH = {
    "execute_powershell": _safe(_make_tool("execute_powershell")),
    "write_file": _safe(_make_tool("write_file")),
    "launch_app": _safe(_make_tool("launch_app")),
    "create_game": _safe(_make_tool("create_game")),
    "web_search": _safe(_make_tool("web_search")),
    "read_clipboard": _safe(_make_tool("read_clipboard")),
    "write_clipboard": _safe(_make_tool("write_clipboard")),
    "remember_fact": _safe(_make_tool("remember_fact")),
    "recall_memory": _safe(_make_tool("recall_memory")),
    "control_volume": _safe(_make_tool("control_volume")),
    "game_control": _safe(_make_tool("game_control")),
    "toggle_terminal": _safe(_make_tool("toggle_terminal")),
    "vision": _safe(_vision),
}


def run_tool(name: str, arguments_json) -> str:
    """Parse JSON arguments, run the named tool and always return a string."""
    if name not in DISPATCH:
        return f"Unknown tool: {name}"

    try:
        if not arguments_json:
            arguments = {}
        elif isinstance(arguments_json, str):
            arguments = json.loads(arguments_json)
        elif isinstance(arguments_json, dict):
            arguments = arguments_json
        else:
            return "Error: arguments must be a JSON object."
    except Exception as e:
        return f"Error: invalid arguments JSON: {e}"

    if not isinstance(arguments, dict):
        return "Error: arguments must be a JSON object."

    try:
        return DISPATCH[name](**arguments)
    except Exception as e:
        return f"Error: {e}"
