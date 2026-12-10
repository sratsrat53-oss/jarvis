import os
import subprocess

import pytest

import game_agent
import Jarvis


def _make_dir_link(link, target) -> bool:
    """Симлинк на каталог, а на Windows без прав — junction (mklink /J)."""
    try:
        link.symlink_to(target, target_is_directory=True)
        return True
    except (OSError, NotImplementedError):
        pass

    if os.name == "nt":
        result = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True,
            text=True,
        )
        return result.returncode == 0 and link.exists()

    return False


def _remove_dir_link(link) -> None:
    try:
        if os.path.islink(link):
            os.unlink(link)
        else:
            os.rmdir(link)
    except OSError:
        pass


# --- Песочница game_agent._safe ---


def test_safe_allows_nested_relative(tmp_path):
    path = game_agent._safe(tmp_path, "src/main.gd")
    assert path == (tmp_path / "src" / "main.gd").resolve()


@pytest.mark.parametrize("bad", [
    "../secret.txt",
    "..\\secret.txt",
    "a/../../b",
    "C:/Windows/win.ini",
    "C:\\Windows\\win.ini",
])
def test_safe_rejects_escape(tmp_path, bad):
    with pytest.raises(ValueError):
        game_agent._safe(tmp_path, bad)


def test_safe_rejects_empty(tmp_path):
    with pytest.raises(ValueError):
        game_agent._safe(tmp_path, "")


def test_safe_rejects_symlink_escape(tmp_path):
    root = tmp_path / "project"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (outside / "secret.txt").write_text("x", encoding="utf-8")

    if not _make_dir_link(root / "link", outside):
        pytest.skip("symlink и junction недоступны")

    try:
        with pytest.raises(ValueError):
            game_agent._safe(root, "link/secret.txt")
    finally:
        _remove_dir_link(root / "link")


# --- Песочница Jarvis._safe_workspace_path ---


def test_workspace_allows_nested(tmp_path, monkeypatch):
    monkeypatch.setattr(Jarvis, "WORKSPACE_ROOT", tmp_path)
    path = Jarvis._safe_workspace_path("notes/todo.txt")
    assert path == (tmp_path / "notes" / "todo.txt").resolve()


@pytest.mark.parametrize("bad", [
    "../x.txt",
    "..\\x.txt",
    "a/../../x.txt",
    "C:/Windows/win.ini",
])
def test_workspace_rejects_escape(tmp_path, monkeypatch, bad):
    monkeypatch.setattr(Jarvis, "WORKSPACE_ROOT", tmp_path)
    with pytest.raises(ValueError):
        Jarvis._safe_workspace_path(bad)


def test_workspace_rejects_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(Jarvis, "WORKSPACE_ROOT", tmp_path)
    with pytest.raises(ValueError):
        Jarvis._safe_workspace_path("")


def test_workspace_rejects_symlink_escape(tmp_path, monkeypatch):
    root = tmp_path / "workspace"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (outside / "secret.txt").write_text("x", encoding="utf-8")

    if not _make_dir_link(root / "link", outside):
        pytest.skip("symlink и junction недоступны")

    monkeypatch.setattr(Jarvis, "WORKSPACE_ROOT", root)

    try:
        with pytest.raises(ValueError):
            Jarvis._safe_workspace_path("link/secret.txt")
    finally:
        _remove_dir_link(root / "link")


# --- Разбор команд с windows-путями ---


@pytest.mark.skipif(os.name != "nt", reason="ветка Windows")
def test_split_cmd_keeps_windows_path_with_spaces():
    parts = game_agent._split_cmd('godot --headless --path "C:\\My Game" --import')
    assert parts == ["godot", "--headless", "--path", "C:\\My Game", "--import"]


@pytest.mark.skipif(os.name != "nt", reason="ветка Windows")
def test_split_cmd_keeps_backslashes():
    parts = game_agent._split_cmd(r"python -m py_compile scripts\main.py")
    assert parts == ["python", "-m", "py_compile", r"scripts\main.py"]


@pytest.mark.skipif(os.name == "nt", reason="ветка POSIX")
def test_split_cmd_posix():
    parts = game_agent._split_cmd('python -m py_compile "my game/main.py"')
    assert parts == ["python", "-m", "py_compile", "my game/main.py"]
