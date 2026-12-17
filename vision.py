"""Захват экрана и анализ изображения через Vision API (OpenAI-совместимый)."""

import base64
import ctypes
import io
import sys

from PIL import Image, ImageGrab

MAX_SIDE = 1024
JPEG_QUALITY = 85

_dpi_ready = False


def _enable_dpi_awareness() -> None:
    global _dpi_ready

    if _dpi_ready or sys.platform != "win32":
        return

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

    _dpi_ready = True


def _active_window_rect():
    if sys.platform != "win32":
        return None

    try:
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()

        if not hwnd:
            return None

        rect = wintypes.RECT()

        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return None

        if rect.right <= rect.left or rect.bottom <= rect.top:
            return None

        return rect.left, rect.top, rect.right, rect.bottom
    except Exception:
        return None


def take_screenshot(full_screen: bool = True) -> str:
    """Снимок экрана (или активного окна) -> base64 JPEG, не больше 1024 px по длинной стороне."""
    _enable_dpi_awareness()

    bbox = None if full_screen else _active_window_rect()

    if bbox is None:
        img = ImageGrab.grab(all_screens=True) if sys.platform == "win32" else ImageGrab.grab()
    else:
        img = ImageGrab.grab(bbox=bbox)

    width, height = img.size
    scale = MAX_SIDE / max(width, height)

    if scale < 1:
        img = img.resize(
            (max(1, round(width * scale)), max(1, round(height * scale))),
            Image.LANCZOS,
        )

    buffer = io.BytesIO()
    img.convert("RGB").save(buffer, format="JPEG", quality=JPEG_QUALITY, optimize=True)

    return base64.b64encode(buffer.getvalue()).decode("ascii")


def analyze_screen(prompt: str, client, model: str) -> str:
    """Отправить скриншот в модель и вернуть её текстовый ответ."""
    prompt = (prompt or "").strip() or "Briefly describe what is happening on the screen."

    try:
        b64_img = take_screenshot()
    except Exception as e:
        return f"Failed to take a screenshot: {e}"

    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{b64_img}"},
                },
            ],
        }
    ]

    try:
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=400,
        )
        answer = (response.choices[0].message.content or "").strip()
        return answer or "The model did not see anything on the screen."
    except Exception as e:
        return f"Failed to analyze the screen: {e}"
