"""Permission model for Jarvis tool calls.

Every tool has a policy level in DEFAULT_POLICY: "safe" tools run without
asking, "ask" and "dangerous" tools require confirmation unless the user
allowed them always, denied them always or allowed them for this session.
A write_file call whose path stays inside the workspace can be allowed
automatically when workspace_auto is enabled.
"""

import json
import os
import sys
from pathlib import Path


DEFAULT_POLICY = {
    "web_search": "safe",
    "recall_memory": "safe",
    "read_clipboard": "safe",
    "control_volume": "safe",
    "vision": "safe",
    "write_file": "ask",
    "remember_fact": "ask",
    "write_clipboard": "ask",
    "launch_app": "ask",
    "execute_powershell": "dangerous",
    "game_control": "dangerous",
    "create_game": "dangerous",
    "toggle_terminal": "dangerous",
}


def _default_workspace_root() -> Path:
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent
    return base / "workspace"


class PermissionManager:
    def __init__(self, config_path, ask_fn, lang_t, workspace_root=None):
        self.config_path = Path(config_path)
        self.ask_fn = ask_fn
        self.lang_t = lang_t
        self.workspace_root = Path(workspace_root) if workspace_root else _default_workspace_root()

        self.always = set()
        self.never = set()
        self.workspace_auto = True
        self._session_allow = set()

        self._load()

    def _load(self) -> None:
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            return

        perms = data.get("permissions") if isinstance(data, dict) else None
        if not isinstance(perms, dict):
            return

        always = perms.get("always", [])
        never = perms.get("never", [])
        if isinstance(always, list):
            self.always = {name for name in always if isinstance(name, str)}
        if isinstance(never, list):
            self.never = {name for name in never if isinstance(name, str)}
        self.workspace_auto = bool(perms.get("workspace_auto", True))

    def _save(self) -> None:
        data = {}
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            pass

        data["permissions"] = {
            "always": sorted(self.always),
            "never": sorted(self.never),
            "workspace_auto": self.workspace_auto,
        }

        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _inside_workspace(self, rel_path) -> bool:
        rel_path = str(rel_path or "").replace("\\", "/").lstrip("/")
        if not rel_path:
            return False
        if ".." in Path(rel_path).parts:
            return False

        try:
            root = self.workspace_root.resolve()
            path = (root / rel_path).resolve()
            return os.path.commonpath([str(path), str(root)]) == str(root)
        except Exception:
            return False

    def check(self, tool_name: str, args: dict) -> tuple:
        if tool_name in self.always:
            return True, "allowed"
        if tool_name in self.never:
            return False, "denied_policy"
        if tool_name in self._session_allow:
            return True, "allowed"

        args = args or {}

        if tool_name == "write_file" and self.workspace_auto:
            if self._inside_workspace(args.get("filepath", "")):
                return True, "workspace_auto"

        level = DEFAULT_POLICY.get(tool_name, "dangerous")
        if level == "safe":
            return True, "allowed"

        question = self.lang_t("perm_confirm", tool=tool_name)
        if self.ask_fn(question):
            self._session_allow.add(tool_name)
            return True, "allowed"

        return False, "denied_user"

    def add_to_session(self, tool_name: str) -> None:
        self._session_allow.add(tool_name)

    def clear_session(self) -> None:
        self._session_allow.clear()

    def save_always(self, tool_name: str) -> None:
        self.always.add(tool_name)
        self.never.discard(tool_name)
        self._session_allow.discard(tool_name)
        self._save()

    def save_never(self, tool_name: str) -> None:
        self.never.add(tool_name)
        self.always.discard(tool_name)
        self._session_allow.discard(tool_name)
        self._save()

    def describe(self) -> str:
        lines = [self.lang_t("perm_list_title")]

        for name in sorted(DEFAULT_POLICY):
            if name in self.always:
                status = "always"
            elif name in self.never:
                status = "never"
            elif name in self._session_allow:
                status = "session"
            else:
                status = DEFAULT_POLICY[name]
            lines.append(f"  {name}: {status}")

        lines.append(f"  workspace_auto: {'on' if self.workspace_auto else 'off'}")
        return "\n".join(lines)
