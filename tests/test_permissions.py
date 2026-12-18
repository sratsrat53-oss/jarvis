"""PermissionManager: policy levels, confirmations, workspace auto-allow."""

import json
import types

import Jarvis
import permissions


class _FakeToolCall:
    def __init__(self, name, arguments="{}"):
        self.id = "call_1"
        self.function = types.SimpleNamespace(name=name, arguments=arguments)


class _FakeMessage:
    def __init__(self, tool_calls):
        self.content = ""
        self.tool_calls = tool_calls


def test_denied_tool_is_not_run_in_assistant_turn(monkeypatch):
    calls = []
    monkeypatch.setattr(Jarvis, "ask_ai", lambda *a, **k: _FakeMessage(
        [_FakeToolCall("execute_powershell", '{"command": "Get-Date"}')]))
    monkeypatch.setattr(Jarvis, "PERMS", types.SimpleNamespace(
        check=lambda name, args: (False, "denied_user")))
    monkeypatch.setattr(Jarvis.tools_registry, "run_tool",
                        lambda name, args: calls.append(name) or "ok")

    msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "hi"}]
    Jarvis.run_assistant_turn(msgs)

    assert calls == []
    tool_messages = [m for m in msgs if m.get("role") == "tool"]
    assert tool_messages[0]["content"] == "Tool execute_powershell not run: denied_user"


class _Ask:
    def __init__(self, answer=True):
        self.answer = answer
        self.calls = []

    def __call__(self, question):
        self.calls.append(question)
        return self.answer


def _lang(key, **kw):
    texts = {
        "perm_confirm": "Allow «{tool}» to run? (y/n): ",
        "perm_list_title": "Current permissions:",
    }
    return texts.get(key, key).format(**kw)


def _manager(tmp_path, ask=None, cfg=None, workspace_auto=None):
    config_path = tmp_path / "jarvis_config.json"
    data = {}
    if cfg is not None:
        data["permissions"] = cfg
    elif workspace_auto is not None:
        data["permissions"] = {"always": [], "never": [], "workspace_auto": workspace_auto}
    config_path.write_text(json.dumps(data), encoding="utf-8")

    ask_fn = ask or _Ask(True)
    mgr = permissions.PermissionManager(config_path, ask_fn, _lang,
                                        workspace_root=tmp_path / "workspace")
    return mgr, ask_fn, config_path


def test_safe_tool_allowed_without_ask(tmp_path):
    mgr, ask_fn, _ = _manager(tmp_path)

    assert mgr.check("web_search", {"query": "x"}) == (True, "allowed")
    assert ask_fn.calls == []


def test_ask_tool_denied_by_user(tmp_path):
    mgr, ask_fn, _ = _manager(tmp_path, ask=_Ask(False))

    assert mgr.check("remember_fact", {"fact": "x"}) == (False, "denied_user")
    assert len(ask_fn.calls) == 1


def test_ask_tool_allowed_then_session_remembers(tmp_path):
    mgr, ask_fn, _ = _manager(tmp_path, ask=_Ask(True))

    assert mgr.check("remember_fact", {"fact": "x"}) == (True, "allowed")
    assert len(ask_fn.calls) == 1

    assert mgr.check("remember_fact", {"fact": "y"}) == (True, "allowed")
    assert len(ask_fn.calls) == 1


def test_dangerous_never_denied_without_ask(tmp_path):
    mgr, ask_fn, _ = _manager(
        tmp_path, cfg={"always": [], "never": ["execute_powershell"], "workspace_auto": True})

    assert mgr.check("execute_powershell", {"command": "Get-Date"}) == (False, "denied_policy")
    assert ask_fn.calls == []


def test_dangerous_always_allowed_without_ask(tmp_path):
    mgr, ask_fn, _ = _manager(
        tmp_path, cfg={"always": ["game_control"], "never": [], "workspace_auto": True})

    assert mgr.check("game_control", {"action": "enter"}) == (True, "allowed")
    assert ask_fn.calls == []


def test_write_file_inside_workspace_auto_allowed(tmp_path):
    mgr, ask_fn, _ = _manager(tmp_path, workspace_auto=True)

    assert mgr.check("write_file", {"filepath": "sub/file.txt"}) == (True, "workspace_auto")
    assert ask_fn.calls == []


def test_write_file_outside_workspace_is_not_auto_allowed(tmp_path):
    mgr, ask_fn, _ = _manager(tmp_path, ask=_Ask(False), workspace_auto=True)

    allowed, reason = mgr.check("write_file", {"filepath": "../evil.txt"})

    assert allowed is False
    assert reason != "workspace_auto"
    assert len(ask_fn.calls) == 1


def test_clear_session_resets_session_allow(tmp_path):
    mgr, ask_fn, _ = _manager(tmp_path, ask=_Ask(True))

    assert mgr.check("remember_fact", {"fact": "x"}) == (True, "allowed")
    mgr.clear_session()

    mgr.check("remember_fact", {"fact": "y"})
    assert len(ask_fn.calls) == 2


def test_save_always_and_never_persist(tmp_path):
    mgr, _, config_path = _manager(tmp_path)

    mgr.save_always("launch_app")
    mgr.save_never("create_game")

    data = json.loads(config_path.read_text(encoding="utf-8"))
    perms = data["permissions"]

    assert "launch_app" in perms["always"]
    assert "create_game" in perms["never"]


def test_describe_returns_non_empty_string(tmp_path):
    mgr, _, _ = _manager(tmp_path)

    text = mgr.describe()

    assert isinstance(text, str) and text.strip()
    assert "web_search" in text
