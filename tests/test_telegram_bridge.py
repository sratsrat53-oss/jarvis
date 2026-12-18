"""Reply mirroring: the pending flag must never stay stuck."""

import threading

import telegram_bridge


def _fresh_pending(monkeypatch):
    pending = threading.Event()
    monkeypatch.setattr(telegram_bridge, "_pending_reply", pending)
    return pending


def test_mirror_sends_reply_and_clears_pending(monkeypatch):
    pending = _fresh_pending(monkeypatch)
    pending.set()
    sent = []
    monkeypatch.setattr(telegram_bridge.dispatcher, "send_telegram", sent.append)

    telegram_bridge.mirror("hello, sir")

    assert sent == ["hello, sir"]
    assert not pending.is_set()


def test_mirror_empty_reply_clears_pending(monkeypatch):
    pending = _fresh_pending(monkeypatch)
    pending.set()
    sent = []
    monkeypatch.setattr(telegram_bridge.dispatcher, "send_telegram", sent.append)

    telegram_bridge.mirror("")

    assert sent == []
    assert not pending.is_set(), "empty reply left the pending flag stuck"


def test_mirror_without_pending_does_not_send(monkeypatch):
    pending = _fresh_pending(monkeypatch)
    sent = []
    monkeypatch.setattr(telegram_bridge.dispatcher, "send_telegram", sent.append)

    telegram_bridge.mirror("spontaneous reply")

    assert sent == []
    assert not pending.is_set()