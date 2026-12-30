"""Safe Windows mouse, keyboard, and app launcher executor."""

from __future__ import annotations

import os
import subprocess
import sys
import time
import webbrowser
from typing import Any, Callable, Optional, Tuple

from .screen import norm_to_screen

# Safe whitelist of common Windows apps mapped to launch commands / URI schemes
WINDOWS_APP_MAP: dict[str, list[str] | str] = {
    "notepad": ["notepad.exe"],
    "calc": ["calc.exe"],
    "calculator": ["calc.exe"],
    "mspaint": ["mspaint.exe"],
    "paint": ["mspaint.exe"],
    "explorer": ["explorer.exe"],
    "files": ["explorer.exe"],
    "file explorer": ["explorer.exe"],
    "cmd": ["cmd.exe"],
    "terminal": ["wt.exe"],
    "powershell": ["powershell.exe"],
    "taskmgr": ["taskmgr.exe"],
    "task manager": ["taskmgr.exe"],
    "control": ["control.exe"],
    "snippingtool": ["snippingtool.exe"],
    "wordpad": ["write.exe"],
    "settings": "ms-settings:",
    "chrome": ["cmd", "/c", "start", "", "chrome"],
    "msedge": ["cmd", "/c", "start", "", "msedge"],
    "edge": ["cmd", "/c", "start", "", "msedge"],
    "firefox": ["cmd", "/c", "start", "", "firefox"],
    "code": ["cmd", "/c", "start", "", "code"],
    "vscode": ["cmd", "/c", "start", "", "code"],
}

# Map friendly hotkey names to pyautogui key names
KEY_ALIAS = {
    "ctrl": "ctrl",
    "control": "ctrl",
    "alt": "alt",
    "shift": "shift",
    "win": "win",
    "windows": "win",
    "cmd": "win",
    "meta": "win",
    "super": "win",
    "enter": "enter",
    "return": "enter",
    "esc": "esc",
    "escape": "esc",
    "tab": "tab",
    "space": "space",
    "backspace": "backspace",
    "delete": "delete",
    "del": "delete",
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
    "home": "home",
    "end": "end",
    "pageup": "pageup",
    "pagedown": "pagedown",
}


def normalize_key(name: str) -> str:
    k = name.strip().lower()
    return KEY_ALIAS.get(k, k)


def launch_safe_target(target: str) -> str:
    """Launch a safe URL or whitelisted Windows app without shell injection."""
    clean = (target or "").strip()
    if not clean:
        return "empty target"

    low = clean.lower()
    if low.startswith(("http://", "https://")):
        webbrowser.open(clean)
        return f"opened URL {clean}"

    if "." in low and " " not in low and not low.endswith(".exe"):
        url = f"https://{clean}"
        webbrowser.open(url)
        return f"opened URL {url}"

    key = low.removesuffix(".exe").strip()
    entry = WINDOWS_APP_MAP.get(key)
    if entry is None:
        return f"blocked unknown app '{clean}' (use full URL or type via Start menu)"

    if isinstance(entry, str):
        if sys.platform == "win32":
            os.startfile(entry)  # type: ignore[attr-defined]
        else:
            webbrowser.open(entry)
        return f"opened {clean}"

    subprocess.Popen(entry, close_fds=True)
    return f"launched {clean}"


class ActionExecutor:
    """Executes validated Gemini actions with mouse takeover tracking & annotations."""

    def __init__(
        self,
        pyautogui_module: Any = None,
        on_annotate: Optional[Callable[[int, int, int, str, str, float], None]] = None,
        launcher: Callable[[str], str] = launch_safe_target,
    ) -> None:
        self._pg = pyautogui_module
        self.on_annotate = on_annotate
        self.launcher = launcher
        self.last_agent_cursor: Optional[Tuple[int, int]] = None

    def _get_pg(self) -> Any:
        if self._pg is None:
            import pyautogui

            pyautogui.FAILSAFE = True
            pyautogui.PAUSE = 0.04
            self._pg = pyautogui
        return self._pg

    def get_cursor_pos(self) -> Tuple[int, int]:
        pg = self._get_pg()
        pos = pg.position()
        return int(pos[0]), int(pos[1])

    def _type_text(self, pg: Any, text: str) -> None:
        if not text:
            return
        if text.isascii():
            pg.write(text, interval=0.015)
            return
        # Unicode (e.g., Telugu / Hindi / emoji) via clipboard paste on Windows
        try:
            import tkinter as tk

            r = tk.Tk()
            r.withdraw()
            r.clipboard_clear()
            r.clipboard_append(text)
            r.update()
            r.destroy()
            pg.hotkey("ctrl", "v")
        except Exception:
            pg.write(text.encode("ascii", "ignore").decode("ascii"), interval=0.02)

    def execute(
        self,
        action: dict[str, Any],
        screen_size: Tuple[int, int],
        origin: Tuple[int, int] = (0, 0),
        mode: str = "act",
    ) -> str:
        kind = action["action"]
        sw, sh = screen_size
        ox, oy = origin

        if kind == "annotate":
            px, py = norm_to_screen(action["x"], action["y"], sw, sh, ox, oy)
            if self.on_annotate:
                self.on_annotate(
                    px,
                    py,
                    int(action.get("radius", 48)),
                    str(action.get("label", "Look here")),
                    str(action.get("color", "#00e5ff")),
                    4.0,
                )
            return f"annotated ({px},{py})"

        if kind == "wait":
            time.sleep(float(action.get("seconds", 1.0)))
            return f"waited {action.get('seconds', 1.0)}s"

        if kind == "done":
            return action.get("summary", "Done")

        if kind == "ask_confirm":
            return f"confirmation required: {action.get('message', '')}"

        # Guide mode never moves mouse or presses keys!
        if mode == "guide":
            if "x" in action and "y" in action and self.on_annotate:
                px, py = norm_to_screen(action["x"], action["y"], sw, sh, ox, oy)
                self.on_annotate(
                    px,
                    py,
                    50,
                    action.get("thought") or "Try clicking here",
                    "#ffd447",
                    4.0,
                )
            return f"guide mode skipped {kind}"

        if kind == "open_app":
            return self.launcher(action.get("target", ""))

        pg = self._get_pg()

        if kind in {"click", "double_click", "move", "scroll", "drag"}:
            px, py = norm_to_screen(action["x"], action["y"], sw, sh, ox, oy)
            if self.on_annotate:
                self.on_annotate(px, py, 34, action.get("thought", ""), "#00e5ff", 1.1)

            pg.moveTo(px, py, duration=0.14)
            self.last_agent_cursor = (px, py)

            if kind == "click":
                pg.click(px, py, button=action.get("button", "left"))
                return f"clicked {action.get('button', 'left')} ({px},{py})"
            if kind == "double_click":
                pg.doubleClick(px, py)
                return f"double-clicked ({px},{py})"
            if kind == "move":
                return f"moved cursor ({px},{py})"
            if kind == "scroll":
                amt = int(action.get("amount", -5)) * 120
                pg.scroll(amt, x=px, y=py)
                return f"scrolled {amt} at ({px},{py})"
            if kind == "drag":
                ex, ey = norm_to_screen(action["end_x"], action["end_y"], sw, sh, ox, oy)
                pg.dragTo(ex, ey, duration=0.35, button="left")
                self.last_agent_cursor = (ex, ey)
                return f"dragged ({px},{py}) -> ({ex},{ey})"

        if kind == "type":
            text = action.get("text", "")
            self._type_text(pg, text)
            if action.get("press_enter"):
                pg.press("enter")
            return f"typed {text!r}"

        if kind == "hotkey":
            keys = [normalize_key(k) for k in action.get("keys", [])]
            if not keys:
                return "skipped empty hotkey"
            pg.hotkey(*keys)
            return f"hotkey {'+'.join(keys)}"

        if kind == "key":
            k = normalize_key(action.get("key", "enter"))
            pg.press(k)
            return f"pressed {k}"

        return f"ignored {kind}"
