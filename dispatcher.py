"""Outgoing notification dispatcher (Telegram via urllib, no extra deps)."""

import json
import logging
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

log = logging.getLogger("jarvis.dispatcher")


def _config_paths():
    paths = []
    if getattr(sys, "frozen", False):
        paths.append(Path(sys.executable).resolve().parent / "jarvis_config.json")
    paths.append(Path(__file__).resolve().parent / "jarvis_config.json")
    paths.append(Path.cwd() / "jarvis_config.json")
    return paths


def _config_value(key: str) -> str:
    for path in _config_paths():
        try:
            with open(path, "r", encoding="utf-8") as f:
                value = str(json.load(f).get(key, "") or "").strip()
            if value:
                return value
        except Exception:
            continue
    return ""


TG_TOKEN = os.environ.get("TG_TOKEN", "").strip() or _config_value("tg_token") or _config_value("TG_TOKEN")
TG_CHAT_ID = os.environ.get("TG_CHAT_ID", "").strip() or _config_value("tg_chat_id") or _config_value("TG_CHAT_ID")


def send_telegram(text: str) -> bool:
    """Send text to the configured Telegram chat. Returns True on success."""
    if not TG_TOKEN or not TG_CHAT_ID:
        log.info("Telegram is not configured (TG_TOKEN/TG_CHAT_ID empty); message skipped.")
        return False

    url = f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage"
    payload = urllib.parse.urlencode({
        "chat_id": TG_CHAT_ID,
        "text": str(text)[:4096],
    }).encode("utf-8")
    request = urllib.request.Request(url, data=payload, method="POST")

    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status == 200
    except urllib.error.HTTPError as e:
        log.warning("Telegram send HTTP error: %s", e.code)
        return False
    except Exception as e:
        log.warning("Telegram send failed: %s", type(e).__name__)
        return False


def notify(text: str) -> None:
    """Send via Telegram if configured, otherwise print/log."""
    if TG_TOKEN and TG_CHAT_ID:
        send_telegram(text)
    else:
        log.info(text)
        print(text)
