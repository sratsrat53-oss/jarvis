"""Системные инструменты: громкость Windows и эмуляция клавиатуры/мыши."""

import time

try:
    import pyautogui

    pyautogui.FAILSAFE = False
    pyautogui.PAUSE = 0.05
    HAS_PYAUTOGUI = True
except Exception:
    pyautogui = None
    HAS_PYAUTOGUI = False

try:
    import keyboard
    HAS_KEYBOARD = True
except Exception:
    keyboard = None
    HAS_KEYBOARD = False

try:
    from ctypes import POINTER, cast

    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

    HAS_PYCAW = True
except Exception:
    HAS_PYCAW = False


KEY_ALIASES = {
    "энтер": "enter",
    "интер": "enter",
    "пробел": "space",
    "эскейп": "escape",
    "эск": "escape",
    "бэкспейс": "backspace",
    "удалить": "delete",
    "шифт": "shift",
    "контрол": "ctrl",
    "контрл": "ctrl",
    "альт": "alt",
    "виндовс": "win",
    "вин": "win",
    "таб": "tab",
    "вверх": "up",
    "вниз": "down",
    "влево": "left",
    "вправо": "right",
    "пейдж ап": "pageup",
    "пейдж даун": "pagedown",
}

MOUSE_ALIASES = {
    "click": "click", "клик": "click", "лкм": "click",
    "rightclick": "rightclick", "правый клик": "rightclick", "пкм": "rightclick",
    "doubleclick": "doubleclick", "двойной клик": "doubleclick",
    "scrollup": "scrollup", "колесо вверх": "scrollup",
    "scrolldown": "scrolldown", "колесо вниз": "scrolldown",
}

_FALLBACK_KEYS = {
    "up": "volume up", "вверх": "volume up", "громче": "volume up",
    "down": "volume down", "вниз": "volume down", "тише": "volume down",
    "mute": "volume mute", "unmute": "volume mute", "toggle": "volume mute",
    "выключи звук": "volume mute", "включи звук": "volume mute",
}


def _volume_interface():
    devices = AudioUtilities.GetSpeakers()

    endpoint = getattr(devices, "EndpointVolume", None)
    if endpoint is not None:
        return endpoint

    interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return cast(interface, POINTER(IAudioEndpointVolume))


def _get_volume(iface) -> int:
    return int(round(iface.GetMasterVolumeLevelScalar() * 100))


def set_volume(action: str = "up", value=None) -> str:
    action = str(action if action is not None else "up").strip().lower()

    if HAS_PYCAW:
        try:
            iface = _volume_interface()

            if action in ("up", "вверх", "громче", "increase", "прибавь"):
                level = min(100, _get_volume(iface) + 10)
                iface.SetMasterVolumeLevelScalar(level / 100.0, None)
                iface.SetMute(0, None)
                return f"Громкость: {level}%."

            if action in ("down", "вниз", "тише", "decrease", "убавь"):
                level = max(0, _get_volume(iface) - 10)
                iface.SetMasterVolumeLevelScalar(level / 100.0, None)
                return f"Громкость: {level}%."

            if action in ("mute", "выключи звук", "без звука"):
                iface.SetMute(1, None)
                return "Звук выключен."

            if action in ("unmute", "включи звук"):
                iface.SetMute(0, None)
                return "Звук включён."

            if action in ("toggle", "переключи"):
                muted = bool(iface.GetMute())
                iface.SetMute(0 if muted else 1, None)
                return "Звук включён." if muted else "Звук выключен."

            if action in ("set", "установи", "level", "громкость") or action.isdigit():
                try:
                    level = int(value if value is not None else action)
                except (TypeError, ValueError):
                    level = 50
                level = max(0, min(100, level))
                iface.SetMasterVolumeLevelScalar(level / 100.0, None)
                iface.SetMute(0, None)
                return f"Громкость: {level}%."

        except Exception:
            pass

    if HAS_KEYBOARD:
        key = _FALLBACK_KEYS.get(action)
        if key:
            keyboard.send(key)
            return f"Команда «{key}» отправлена."

        if action.isdigit():
            level = max(0, min(100, int(action)))
            for _ in range(50):
                keyboard.send("volume down")
                time.sleep(0.01)
            for _ in range(level // 2):
                keyboard.send("volume up")
                time.sleep(0.01)
            return f"Громкость выставлена примерно на {level}%."

    return f"Не удалось изменить громкость (действие: {action})."


def _type_text(text: str) -> bool:
    if not text:
        return False

    if text.isascii():
        if HAS_PYAUTOGUI:
            pyautogui.typewrite(text, interval=0.03)
            return True
        if HAS_KEYBOARD:
            keyboard.write(text, delay=0.03)
            return True
        return False

    try:
        import pyperclip

        old = pyperclip.paste()
        pyperclip.copy(text)
        if HAS_PYAUTOGUI:
            pyautogui.hotkey("ctrl", "v")
        elif HAS_KEYBOARD:
            keyboard.send("ctrl+v")
        else:
            return False
        time.sleep(0.2)
        pyperclip.copy(old)
        return True
    except Exception:
        return False


def simulate_key(action: str = "", repeat: int = 1) -> str:
    raw = str(action or "").strip()
    if not raw:
        return "Не указано, что нажимать."

    if not HAS_PYAUTOGUI and not HAS_KEYBOARD:
        return "Нужны pyautogui / keyboard: pip install pyautogui keyboard"

    try:
        repeat = max(1, min(50, int(repeat or 1)))
    except (TypeError, ValueError):
        repeat = 1

    low = raw.lower().strip()

    for prefix in ("type:", "текст:", "напечатай:", "введи:"):
        if low.startswith(prefix):
            text = raw[len(prefix):].strip()
            if _type_text(text):
                return f"Введён текст: {text[:80]}"
            return "Не удалось ввести текст."

    if low in MOUSE_ALIASES:
        mouse_action = MOUSE_ALIASES[low]
        for _ in range(repeat):
            if mouse_action in ("scrollup", "scrolldown"):
                if HAS_PYAUTOGUI:
                    pyautogui.scroll(300 if mouse_action == "scrollup" else -300)
                else:
                    keyboard.send("page up" if mouse_action == "scrollup" else "page down")
            elif HAS_PYAUTOGUI:
                clicks = 2 if mouse_action == "doubleclick" else 1
                button = "right" if mouse_action == "rightclick" else "left"
                pyautogui.click(button=button, clicks=clicks)
            else:
                keyboard.send("enter")
            time.sleep(0.05)
        return f"Мышь: {mouse_action}" + (f" ×{repeat}" if repeat > 1 else "")

    keys = [k.strip() for k in low.split("+") if k.strip()]
    if not keys:
        return "Не указано, что нажимать."

    keys = [{"control": "ctrl", "windows": "win"}.get(KEY_ALIASES.get(k, k), KEY_ALIASES.get(k, k))
            for k in keys]

    if HAS_PYAUTOGUI:
        allowed = set(pyautogui.KEYBOARD_KEYS)
        unknown = [k for k in keys if k not in allowed]

        if unknown:
            return f"Неизвестная клавиша: {', '.join(unknown)}"

    try:
        for _ in range(repeat):
            if len(keys) == 1:
                if HAS_PYAUTOGUI:
                    pyautogui.press(keys[0])
                else:
                    keyboard.send(keys[0])
            else:
                if HAS_PYAUTOGUI:
                    pyautogui.hotkey(*keys)
                else:
                    keyboard.send("+".join(keys))
            time.sleep(0.05)
    except Exception as e:
        return f"Не удалось нажать «{raw}»: {e}"

    combo = " + ".join(keys)
    return f"Нажато: {combo}" + (f" ×{repeat}" if repeat > 1 else "")