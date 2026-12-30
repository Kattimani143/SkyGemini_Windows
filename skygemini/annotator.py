"""Transparent click-through full-screen annotation overlay (Skydive visual guidance)."""

from __future__ import annotations

import sys
import tkinter as tk
from typing import Optional

TRANSPARENT_KEY = "#010203"


def _make_click_through_windows(hwnd: int) -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        GWL_EXSTYLE = -20
        WS_EX_LAYERED = 0x00080000
        WS_EX_TRANSPARENT = 0x00000020
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_NOACTIVATE = 0x08000000

        user32 = ctypes.windll.user32
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(
            hwnd,
            GWL_EXSTYLE,
            style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
        )
    except Exception:
        pass


class ScreenAnnotator:
    """Draws glowing target circles and hint callouts directly over Windows apps."""

    def __init__(self, master: tk.Tk) -> None:
        self.master = master
        self.win: Optional[tk.Toplevel] = None
        self.canvas: Optional[tk.Canvas] = None
        self._clear_job: Optional[str] = None
        self._setup()

    def _setup(self) -> None:
        w = self.master.winfo_screenwidth()
        h = self.master.winfo_screenheight()

        win = tk.Toplevel(self.master)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.geometry(f"{w}x{h}+0+0")
        win.config(bg=TRANSPARENT_KEY)
        if sys.platform == "win32":
            win.wm_attributes("-transparentcolor", TRANSPARENT_KEY)
        else:
            win.wm_attributes("-alpha", 0.35)

        canvas = tk.Canvas(
            win,
            width=w,
            height=h,
            bg=TRANSPARENT_KEY,
            highlightthickness=0,
            bd=0,
        )
        canvas.pack(fill="both", expand=True)

        win.update_idletasks()
        if sys.platform == "win32":
            _make_click_through_windows(win.winfo_id())

        self.win = win
        self.canvas = canvas

    def show_ring(
        self,
        px: int,
        py: int,
        radius: int = 44,
        label: str = "",
        color: str = "#00e5ff",
        duration: float = 1.6,
    ) -> None:
        """Thread-safe draw of a glowing circle + floating pill callout."""
        self.master.after(0, lambda: self._draw_ring(px, py, radius, label, color, duration))

    def _draw_ring(
        self,
        px: int,
        py: int,
        radius: int,
        label: str,
        color: str,
        duration: float,
    ) -> None:
        if not self.win or not self.canvas:
            return
        if self._clear_job is not None:
            try:
                self.master.after_cancel(self._clear_job)
            except Exception:
                pass
            self._clear_job = None

        self.canvas.delete("all")
        r = max(18, int(radius))

        # Outer soft ring + sharp inner target ring
        self.canvas.create_oval(px - r - 6, py - r - 6, px + r + 6, py + r + 6, outline=color, width=2)
        self.canvas.create_oval(px - r, py - r, px + r, py + r, outline="#ffffff", width=3)
        self.canvas.create_oval(px - 4, py - 4, px + 4, py + 4, fill=color, outline="")

        # Floating callout pill
        clean_label = (label or "").strip()[:72]
        if clean_label:
            sw = self.master.winfo_screenwidth()
            lx = max(120, min(sw - 120, px))
            ly = py - r - 28 if py - r - 54 > 0 else py + r + 28
            tw = max(90, len(clean_label) * 7 + 28)
            self.canvas.create_rectangle(
                lx - tw // 2,
                ly - 15,
                lx + tw // 2,
                ly + 15,
                fill="#111827",
                outline=color,
                width=2,
            )
            self.canvas.create_text(
                lx,
                ly,
                text=clean_label,
                fill="#f9fafb",
                font=("Segoe UI", 10, "bold"),
            )

        self.win.deiconify()
        self.win.lift()
        self._clear_job = self.master.after(int(max(0.3, duration) * 1000), self._clear_now)

    def clear(self) -> None:
        self.master.after(0, self._clear_now)

    def _clear_now(self) -> None:
        if self._clear_job is not None:
            try:
                self.master.after_cancel(self._clear_job)
            except Exception:
                pass
            self._clear_job = None
        if self.canvas:
            self.canvas.delete("all")
        if self.win:
            self.win.withdraw()
