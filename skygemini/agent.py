"""Threaded SkyGemini agent loop with pause, stop, confirm, and mouse-takeover safety."""

from __future__ import annotations

import threading
import time
from typing import Any, Callable, Optional, Tuple

from .config import AppConfig
from .executor import ActionExecutor
from .gemini_brain import GeminiBrain
from .screen import capture_screen_jpeg, screen_to_norm
from .voice import Speaker


class SkyGeminiAgent:
    """Runs observe -> Gemini think -> act/annotate loop safely in a background thread."""

    def __init__(
        self,
        config: AppConfig,
        brain: GeminiBrain,
        executor: ActionExecutor,
        speaker: Optional[Speaker] = None,
        on_status: Optional[Callable[[str, str], None]] = None,
        on_log: Optional[Callable[[str], None]] = None,
        on_confirm: Optional[Callable[[str], bool]] = None,
        on_finish: Optional[Callable[[str], None]] = None,
        capture_fn: Callable[..., Tuple[bytes, Tuple[int, int], Tuple[int, int]]] = capture_screen_jpeg,
    ) -> None:
        self.config = config
        self.brain = brain
        self.executor = executor
        self.speaker = speaker
        self.on_status = on_status
        self.on_log = on_log
        self.on_confirm = on_confirm
        self.on_finish = on_finish
        self.capture_fn = capture_fn

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.running = False

    def _status(self, state: str, msg: str) -> None:
        if self.on_status:
            self.on_status(state, msg)

    def _log(self, msg: str) -> None:
        if self.on_log:
            self.on_log(msg)

    def start(self, goal: str) -> bool:
        clean_goal = (goal or "").strip()
        if not clean_goal or self.running:
            return False
        self._stop_event.clear()
        self.running = True
        self._thread = threading.Thread(target=self._run_loop, args=(clean_goal,), daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        self._stop_event.set()
        self._status("idle", "Stopped.")

    def _user_moved_mouse(self) -> bool:
        if not self.config.pause_on_mouse_move or self.executor.last_agent_cursor is None:
            return False
        try:
            cx, cy = self.executor.get_cursor_pos()
            ax, ay = self.executor.last_agent_cursor
            return abs(cx - ax) > 65 or abs(cy - ay) > 65
        except Exception:
            return False

    def _run_loop(self, goal: str) -> None:
        history: list[dict[str, Any]] = []
        self.executor.last_agent_cursor = None
        summary = "Task finished."

        try:
            self._status("thinking", f"Working on: {goal[:48]}")
            self._log(f"Goal ({self.config.mode.upper()}): {goal}")

            max_steps = max(1, min(60, int(self.config.max_steps)))
            for step in range(1, max_steps + 1):
                if self._stop_event.is_set():
                    summary = "Stopped by user."
                    break

                # Detect manual mouse takeover (just like ChatGPT Skydive!)
                if step > 1 and self.config.mode == "act" and self._user_moved_mouse():
                    summary = "Paused — you moved the mouse."
                    self._log(summary)
                    break

                self._status("thinking", f"Step {step}/{max_steps}: seeing screen…")
                jpeg_bytes, (sw, sh), (ox, oy) = self.capture_fn(
                    max_width=self.config.screenshot_max_width,
                    jpeg_quality=self.config.jpeg_quality,
                )

                try:
                    cx, cy = self.executor.get_cursor_pos()
                except Exception:
                    cx, cy = sw // 2, sh // 2
                cursor_norm = screen_to_norm(cx, cy, sw, sh, ox, oy)

                action = self.brain.decide_next_action(
                    goal=goal,
                    screenshot_jpeg=jpeg_bytes,
                    screen_size=(sw, sh),
                    cursor_norm=cursor_norm,
                    history=history,
                    mode=self.config.mode,
                )

                if self._stop_event.is_set():
                    summary = "Stopped by user."
                    break

                kind = action["action"]
                thought = action.get("thought", "")
                speak_msg = action.get("speak", "")
                self._status("acting", f"Step {step}: {kind} — {thought[:44]}")

                if speak_msg and self.speaker:
                    self.speaker.speak(speak_msg)

                if kind == "ask_confirm" and self.config.confirm_destructive:
                    prompt = action.get("message", "Proceed with this action?")
                    self._log(f"Confirm requested: {prompt}")
                    approved = self.on_confirm(prompt) if self.on_confirm else False
                    if not approved:
                        summary = "Cancelled at confirmation prompt."
                        break
                    history.append({"action": kind, "thought": thought, "result": "user approved"})
                    continue

                if kind == "done":
                    summary = action.get("summary") or "Task completed!"
                    self._log(f"Done: {summary}")
                    if not speak_msg and self.speaker:
                        self.speaker.speak(summary)
                    break

                result = self.executor.execute(
                    action=action,
                    screen_size=(sw, sh),
                    origin=(ox, oy),
                    mode=self.config.mode,
                )
                history.append({"action": kind, "thought": thought, "result": result})
                self._log(f"[{step}] {result} — {thought}")

                # In Guide mode, pause gently after circling something so the user can read it
                delay = 2.0 if self.config.mode == "guide" and kind == "annotate" else self.config.step_delay
                end_wait = time.time() + max(0.15, delay)
                while time.time() < end_wait:
                    if self._stop_event.is_set():
                        break
                    time.sleep(0.05)
            else:
                summary = f"Reached max steps ({max_steps})."
                self._log(summary)

        except Exception as exc:
            err = str(exc)
            summary = f"Error: {err[:140]}"
            self._log(summary)
            self._status("error", summary)
        finally:
            self.running = False
            self._status("idle", summary)
            if self.on_finish:
                self.on_finish(summary)
