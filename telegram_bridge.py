"""Incoming Telegram bridge: daemon long-polling thread feeding the main loop."""

import json
import logging
import threading
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable, Optional

import dispatcher

log = logging.getLogger("jarvis.telegram")

_API = "https://api.telegram.org/bot{token}/{method}"

_thread: Optional[threading.Thread] = None
_on_text: Optional[Callable[[str], None]] = None
_stop = threading.Event()
_pending_reply = threading.Event()
_offset = 0


def _api(token: str, method: str, params: dict, timeout: int = 10):
    url = _API.format(token=token, method=method)
    data = urllib.parse.urlencode(params).encode("utf-8")
    request = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        log.warning("Telegram %s HTTP error: %s", method, e.code)
    except Exception as e:
        log.warning("Telegram %s failed: %s", method, type(e).__name__)
    return None


def _poll_loop() -> None:
    global _offset
    token = dispatcher.TG_TOKEN
    allowed = str(dispatcher.TG_CHAT_ID)

    # Skip backlog: only react to messages that arrive after startup.
    initial = _api(token, "getUpdates", {"offset": -1, "timeout": 0})
    if initial and initial.get("ok") and initial.get("result"):
        _offset = initial["result"][-1].get("update_id", 0) + 1

    while not _stop.is_set():
        result = _api(token, "getUpdates", {"offset": _offset, "timeout": 25}, timeout=35)
        if not result or not result.get("ok"):
            _stop.wait(2)
            continue

        for update in result.get("result", []):
            _offset = max(_offset, update.get("update_id", 0) + 1)
            message = update.get("message") or {}
            chat_id = str((message.get("chat") or {}).get("id", ""))
            sender_id = str((message.get("from") or {}).get("id", ""))
            if chat_id != allowed or sender_id != allowed:
                continue

            text = (message.get("text") or "").strip()
            if not text or _on_text is None:
                continue

            _pending_reply.set()
            try:
                _on_text(text)
            except Exception as e:
                _pending_reply.clear()
                log.warning("on_text callback failed: %s", type(e).__name__)


def start_bridge(on_text: Callable[[str], None]) -> Optional[threading.Thread]:
    """Start long polling; incoming authorized text is passed to on_text."""
    global _thread, _on_text
    if not dispatcher.TG_TOKEN or not dispatcher.TG_CHAT_ID:
        log.info("Telegram bridge disabled: TG_TOKEN/TG_CHAT_ID empty.")
        return None
    if _thread is not None and _thread.is_alive():
        return _thread

    _on_text = on_text
    _stop.clear()
    _thread = threading.Thread(target=_poll_loop, name="telegram-bridge", daemon=True)
    _thread.start()
    log.info("Telegram bridge started.")
    return _thread


def stop_bridge() -> None:
    _stop.set()
    if _thread is not None and _thread is not threading.current_thread():
        _thread.join(timeout=2.0)


def mirror(text: str) -> None:
    """If the current turn came from Telegram, echo the reply back there."""
    if not _pending_reply.is_set():
        return

    # Always clear the flag, even for an empty reply, so it cannot stay stuck.
    _pending_reply.clear()

    if text:
        dispatcher.send_telegram(text)
