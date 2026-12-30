"""DPI-aware screen capture and coordinate conversion for Windows."""

from __future__ import annotations

import io
import sys
from typing import Tuple

from PIL import Image


def enable_windows_dpi_awareness() -> None:
    """Ensure mouse clicks align 1:1 with real pixels on 125%/150% scaled Windows screens."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PER_MONITOR_DPI_AWARE
    except Exception:
        try:
            import ctypes

            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def norm_to_screen(
    nx: int,
    ny: int,
    screen_width: int,
    screen_height: int,
    origin_x: int = 0,
    origin_y: int = 0,
) -> Tuple[int, int]:
    """Convert normalized (0..1000) coordinates to real monitor pixel coordinates."""
    cx = max(0, min(1000, nx))
    cy = max(0, min(1000, ny))
    px = origin_x + int(round((cx / 1000.0) * max(1, screen_width - 1)))
    py = origin_y + int(round((cy / 1000.0) * max(1, screen_height - 1)))
    return px, py


def screen_to_norm(
    px: int,
    py: int,
    screen_width: int,
    screen_height: int,
    origin_x: int = 0,
    origin_y: int = 0,
) -> Tuple[int, int]:
    """Convert pixel coordinates to normalized (0..1000) coordinates."""
    rx = (px - origin_x) / max(1, screen_width - 1)
    ry = (py - origin_y) / max(1, screen_height - 1)
    return max(0, min(1000, int(round(rx * 1000)))), max(0, min(1000, int(round(ry * 1000))))


def capture_screen_jpeg(
    max_width: int = 1280,
    jpeg_quality: int = 80,
    monitor_index: int = 1,
) -> Tuple[bytes, Tuple[int, int], Tuple[int, int]]:
    """Capture primary monitor and return (jpeg_bytes, (width, height), (origin_x, origin_y))."""
    import mss

    with mss.mss() as sct:
        monitors = sct.monitors
        idx = monitor_index if monitor_index < len(monitors) else 0
        mon = monitors[idx]
        raw = sct.grab(mon)
        img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")

    full_w, full_h = img.size
    if max_width > 0 and full_w > max_width:
        scale = max_width / float(full_w)
        new_h = max(1, int(round(full_h * scale)))
        img = img.resize((max_width, new_h), Image.Resampling.LANCZOS)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=max(40, min(95, jpeg_quality)), optimize=True)
    return buf.getvalue(), (full_w, full_h), (int(mon.get("left", 0)), int(mon.get("top", 0)))
