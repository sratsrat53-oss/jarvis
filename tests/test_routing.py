from pathlib import Path

import Jarvis

SOURCE = Path(Jarvis.__file__).read_text(encoding="utf-8")


def test_launch_shortcut_removed():
    assert 'startswith(("открой"' not in SOURCE
    assert "startswith(('открой'" not in SOURCE


def test_game_shortcut_removed():
    assert r"(?:создай|сделай|напиши|собери)\s+игру" not in SOURCE


def test_wake_pause_removed():
    assert "time.sleep(5)" not in SOURCE


def test_main_guard_present():
    assert 'if __name__ == "__main__":' in SOURCE


def test_launch_app_runs_without_inline_confirmation(monkeypatch):
    launched = []
    monkeypatch.setattr(Jarvis, "launch_app", lambda q: launched.append(q) or "ok")

    result = Jarvis.execute_main_tool("launch_app", {"query": "калькулятор"})

    assert result == "ok"
    assert launched == ["калькулятор"]


def test_powershell_runs_without_inline_confirmation(monkeypatch):
    executed = []
    monkeypatch.setattr(Jarvis, "execute_powershell", lambda c: executed.append(c) or "ok")

    result = Jarvis.execute_main_tool("execute_powershell", {"command": "Get-Date"})

    assert result == "ok"
    assert executed == ["Get-Date"]


def test_write_file_runs_without_inline_confirmation(monkeypatch, tmp_path):
    written = []
    monkeypatch.setattr(Jarvis, "write_file", lambda p, c: written.append(p) or "ok")

    result = Jarvis.execute_main_tool("write_file", {"filepath": "a.txt", "content": "x"})

    assert result == "ok"
    assert written == ["a.txt"]
