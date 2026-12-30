"""Skydive-style floating dark-glass desktop pill UI for Windows (Tkinter)."""

from __future__ import annotations

import threading
import time
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk
from typing import Optional

from . import __app_name__, __version__
from .agent import SkyGeminiAgent
from .annotator import ScreenAnnotator
from .config import AVAILABLE_MODELS, AppConfig
from .executor import ActionExecutor
from .gemini_brain import GeminiBrain
from .voice import Speaker, VoiceRecorder

BG = "#0f172a"
BG_ALT = "#1e293b"
BORDER = "#334155"
FG = "#f8fafc"
FG_MUTED = "#94a3b8"
ACCENT = "#00d4ff"
GREEN = "#22c55e"
AMBER = "#f59e0b"
RED = "#ef4444"


class SkyGeminiApp:
    def __init__(self) -> None:
        self.config = AppConfig.load()
        self.brain = GeminiBrain(self.config)
        self.speaker = Speaker(enabled=self.config.tts_enabled)
        self.recorder = VoiceRecorder(sample_rate=16000)

        self.root = tk.Tk()
        self.root.title(f"{__app_name__} v{__version__}")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=BORDER)
        try:
            self.root.attributes("-alpha", 0.96)
        except Exception:
            pass

        self.annotator = ScreenAnnotator(self.root)
        self.executor = ActionExecutor(on_annotate=self.annotator.show_ring)
        self.agent = SkyGeminiAgent(
            config=self.config,
            brain=self.brain,
            executor=self.executor,
            speaker=self.speaker,
            on_status=self._on_status,
            on_log=self._on_log,
            on_confirm=self._on_confirm_sync,
            on_finish=self._on_finish,
        )

        self._drag_x = 0
        self._drag_y = 0
        self._log_open = False
        self._last_esc = 0.0
        self._settings_win: Optional[tk.Toplevel] = None
        self._hotkey_listener = None

        self._build_ui()
        self._place_top_center()
        self._start_global_hotkeys()

        if not self.config.effective_api_key():
            self._set_status_ui("idle", "Click ⚙ to add your Gemini API key")
        else:
            self._set_status_ui("idle", f"Ready • {self.config.model} • Ctrl+Space")

    def _build_ui(self) -> None:
        shell = tk.Frame(self.root, bg=BG, padx=10, pady=8)
        shell.pack(fill="both", expand=True, padx=1, pady=1)

        # Top pill row
        row = tk.Frame(shell, bg=BG)
        row.pack(fill="x")

        # Drag grip + app dot
        grip = tk.Label(
            row,
            text="⋮⋮",
            bg=BG,
            fg=FG_MUTED,
            font=("Segoe UI", 11, "bold"),
            cursor="fleur",
            padx=3,
        )
        grip.pack(side="left")

        self.status_dot = tk.Canvas(row, width=12, height=12, bg=BG, highlightthickness=0)
        self.status_dot.pack(side="left", padx=(2, 6))
        self.dot_id = self.status_dot.create_oval(2, 2, 10, 10, fill=GREEN, outline="")

        brand = tk.Label(
            row,
            text="SkyGemini",
            bg=BG,
            fg=ACCENT,
            font=("Segoe UI", 10, "bold"),
            cursor="fleur",
        )
        brand.pack(side="left", padx=(0, 8))

        for w in (grip, brand):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._on_drag)

        # Mode pill (ACT / GUIDE)
        self.mode_btn = tk.Button(
            row,
            text="ACT" if self.config.mode == "act" else "GUIDE",
            command=self._toggle_mode,
            bg="#0c4a6e" if self.config.mode == "act" else "#713f12",
            fg=FG,
            activebackground="#0369a1",
            activeforeground=FG,
            relief="flat",
            bd=0,
            font=("Segoe UI", 8, "bold"),
            padx=8,
            pady=4,
            cursor="hand2",
        )
        self.mode_btn.pack(side="left", padx=(0, 6))

        # Command entry
        self.entry = tk.Entry(
            row,
            width=38,
            bg=BG_ALT,
            fg=FG,
            insertbackground=ACCENT,
            relief="flat",
            font=("Segoe UI", 10),
            bd=4,
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.entry.bind("<Return>", lambda _e: self._on_run_clicked())
        self.entry.insert(0, "")

        # Mic button
        self.mic_btn = tk.Button(
            row,
            text="🎤",
            command=self._toggle_voice,
            bg=BG_ALT,
            fg=FG,
            activebackground="#334155",
            relief="flat",
            bd=0,
            font=("Segoe UI", 10),
            width=3,
            pady=3,
            cursor="hand2",
        )
        self.mic_btn.pack(side="left", padx=2)

        # Run / Stop button
        self.run_btn = tk.Button(
            row,
            text="▶",
            command=self._on_run_clicked,
            bg="#0284c7",
            fg=FG,
            activebackground="#0369a1",
            relief="flat",
            bd=0,
            font=("Segoe UI", 10, "bold"),
            width=3,
            pady=3,
            cursor="hand2",
        )
        self.run_btn.pack(side="left", padx=2)

        # Log toggle
        self.log_btn = tk.Button(
            row,
            text="▼",
            command=self._toggle_log,
            bg=BG_ALT,
            fg=FG_MUTED,
            activebackground="#334155",
            relief="flat",
            bd=0,
            font=("Segoe UI", 8, "bold"),
            width=3,
            pady=4,
            cursor="hand2",
        )
        self.log_btn.pack(side="left", padx=2)

        # Settings button
        tk.Button(
            row,
            text="⚙",
            command=self._open_settings,
            bg=BG_ALT,
            fg=FG,
            activebackground="#334155",
            relief="flat",
            bd=0,
            font=("Segoe UI", 10),
            width=3,
            pady=3,
            cursor="hand2",
        ).pack(side="left", padx=2)

        # Close button
        tk.Button(
            row,
            text="✕",
            command=self._quit,
            bg=BG,
            fg=FG_MUTED,
            activebackground=RED,
            activeforeground=FG,
            relief="flat",
            bd=0,
            font=("Segoe UI", 10, "bold"),
            width=2,
            pady=3,
            cursor="hand2",
        ).pack(side="left", padx=(2, 0))

        # Status line
        self.status_var = tk.StringVar(value="Ready")
        status_lbl = tk.Label(
            shell,
            textvariable=self.status_var,
            bg=BG,
            fg=FG_MUTED,
            anchor="w",
            font=("Segoe UI", 8),
        )
        status_lbl.pack(fill="x", pady=(4, 0))

        # Collapsible action log drawer
        self.log_frame = tk.Frame(shell, bg=BG)
        self.log_box = scrolledtext.ScrolledText(
            self.log_frame,
            height=8,
            bg="#020617",
            fg="#cbd5e1",
            font=("Consolas", 8),
            relief="flat",
            wrap="word",
            state="disabled",
        )
        self.log_box.pack(fill="both", expand=True, pady=(6, 0))

    def _place_top_center(self) -> None:
        self.root.update_idletasks()
        w = max(690, self.root.winfo_reqwidth())
        sw = self.root.winfo_screenwidth()
        x = max(20, (sw - w) // 2)
        self.root.geometry(f"{w}x{self.root.winfo_reqheight()}+{x}+14")

    def _start_drag(self, event: tk.Event) -> None:
        self._drag_x = event.x_root - self.root.winfo_x()
        self._drag_y = event.y_root - self.root.winfo_y()

    def _on_drag(self, event: tk.Event) -> None:
        nx = event.x_root - self._drag_x
        ny = event.y_root - self._drag_y
        self.root.geometry(f"+{nx}+{ny}")

    def _toggle_mode(self) -> None:
        self.config.mode = "guide" if self.config.mode == "act" else "act"
        self.config.save()
        if self.config.mode == "act":
            self.mode_btn.configure(text="ACT", bg="#0c4a6e")
            self._set_status_ui("idle", "ACT mode: SkyGemini can click & type for you.")
        else:
            self.mode_btn.configure(text="GUIDE", bg="#713f12")
            self._set_status_ui("idle", "GUIDE mode: circles & teaches without clicking.")

    def _toggle_log(self) -> None:
        self._log_open = not self._log_open
        if self._log_open:
            self.log_frame.pack(fill="both", expand=True)
            self.log_btn.configure(text="▲")
        else:
            self.log_frame.pack_forget()
            self.log_btn.configure(text="▼")
        self.root.update_idletasks()
        self.root.geometry(f"{self.root.winfo_width()}x{self.root.winfo_reqheight()}")

    def _on_run_clicked(self) -> None:
        if self.agent.running:
            self.agent.stop()
            self.annotator.clear()
            self.run_btn.configure(text="▶", bg="#0284c7")
            return

        goal = self.entry.get().strip()
        if not goal:
            self._set_status_ui("idle", "Type a command or tap 🎤 to speak!")
            self.entry.focus_force()
            return

        if not self.config.effective_api_key():
            self._open_settings()
            return

        self.run_btn.configure(text="■", bg=RED)
        self.agent.start(goal)

    def _toggle_voice(self) -> None:
        if self.agent.running:
            return
        if not self.recorder.is_recording:
            try:
                self.recorder.start()
                self.mic_btn.configure(bg=RED, text="⏹")
                self._set_status_ui("listening", "Listening… speak your command, click ⏹ when done.")
            except Exception as exc:
                self._set_status_ui("error", f"Mic error: {exc}")
            return

        # Stop recording & transcribe with Gemini native audio
        self.mic_btn.configure(bg=BG_ALT, text="🎤")
        self._set_status_ui("thinking", "Transcribing voice with Gemini…")

        def _transcribe_and_run() -> None:
            try:
                wav = self.recorder.stop()
                if not wav:
                    self._on_status("idle", "No audio captured.")
                    return
                text = self.brain.transcribe_audio(wav)
                if not text:
                    self._on_status("idle", "Could not hear a command. Try again.")
                    return
                self.root.after(0, lambda: self._apply_voice_command(text))
            except Exception as exc:
                self._on_status("error", f"Voice error: {str(exc)[:120]}")

        threading.Thread(target=_transcribe_and_run, daemon=True).start()

    def _apply_voice_command(self, text: str) -> None:
        self.entry.delete(0, "end")
        self.entry.insert(0, text)
        self._append_log(f"Voice: {text}")
        self._on_run_clicked()

    def _set_status_ui(self, state: str, msg: str) -> None:
        colors = {
            "idle": GREEN,
            "thinking": AMBER,
            "acting": ACCENT,
            "listening": RED,
            "error": RED,
        }
        self.status_dot.itemconfig(self.dot_id, fill=colors.get(state, GREEN))
        self.status_var.set(msg)

    def _on_status(self, state: str, msg: str) -> None:
        self.root.after(0, lambda: self._set_status_ui(state, msg))

    def _append_log(self, msg: str) -> None:
        ts = time.strftime("%H:%M:%S")
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"[{ts}] {msg}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _on_log(self, msg: str) -> None:
        self.root.after(0, lambda: self._append_log(msg))

    def _on_confirm_sync(self, message: str) -> bool:
        evt = threading.Event()
        result = {"ok": False}

        def _ask() -> None:
            result["ok"] = bool(
                messagebox.askyesno(
                    "SkyGemini Safety Confirmation",
                    message,
                    parent=self.root,
                )
            )
            evt.set()

        self.root.after(0, _ask)
        evt.wait()
        return result["ok"]

    def _on_finish(self, _summary: str) -> None:
        self.root.after(0, lambda: self.run_btn.configure(text="▶", bg="#0284c7"))

    def _start_global_hotkeys(self) -> None:
        try:
            from pynput import keyboard

            def _focus_pill() -> None:
                def _show() -> None:
                    self.root.deiconify()
                    self.root.lift()
                    self.entry.focus_force()

                self.root.after(0, _show)

            def _on_press(key) -> None:  # noqa: ANN001
                try:
                    if key == keyboard.Key.esc and self.agent.running:
                        now = time.time()
                        if now - self._last_esc < 1.0:
                            self.root.after(0, self.agent.stop)
                            self.annotator.clear()
                        self._last_esc = now
                except Exception:
                    pass

            hk = keyboard.GlobalHotKeys({self.config.hotkey: _focus_pill})
            hk.start()
            esc_listener = keyboard.Listener(on_press=_on_press)
            esc_listener.start()
            self._hotkey_listener = (hk, esc_listener)
        except Exception:
            self._hotkey_listener = None

    def _open_settings(self) -> None:
        if self._settings_win is not None and self._settings_win.winfo_exists():
            self._settings_win.lift()
            return

        win = tk.Toplevel(self.root)
        win.title("SkyGemini Settings")
        win.configure(bg=BG)
        win.attributes("-topmost", True)
        win.geometry("450x470")
        win.resizable(False, False)
        self._settings_win = win

        pad = {"padx": 16, "pady": 6}
        tk.Label(
            win,
            text="SkyGemini Settings",
            bg=BG,
            fg=ACCENT,
            font=("Segoe UI", 13, "bold"),
        ).pack(anchor="w", padx=16, pady=(14, 4))

        tk.Label(win, text="Gemini API Key (from Google AI Studio):", bg=BG, fg=FG, font=("Segoe UI", 9, "bold")).pack(
            anchor="w", padx=16, pady=(6, 2)
        )
        key_row = tk.Frame(win, bg=BG)
        key_row.pack(fill="x", padx=16)
        key_var = tk.StringVar(value=self.config.api_key)
        key_entry = tk.Entry(key_row, textvariable=key_var, show="*", bg=BG_ALT, fg=FG, insertbackground=ACCENT, relief="flat")
        key_entry.pack(side="left", fill="x", expand=True, ipady=4)

        def _toggle_show() -> None:
            key_entry.configure(show="" if key_entry.cget("show") == "*" else "*")

        tk.Button(key_row, text="👁", command=_toggle_show, bg=BG_ALT, fg=FG, relief="flat", width=3).pack(side="left", padx=(6, 0))

        tk.Label(win, text="Model:", bg=BG, fg=FG, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=16, pady=(10, 2))
        model_var = tk.StringVar(value=self.config.model)
        ttk.Combobox(win, textvariable=model_var, values=AVAILABLE_MODELS).pack(fill="x", padx=16)

        tk.Label(win, text="Thinking Speed:", bg=BG, fg=FG, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=16, pady=(10, 2))
        think_var = tk.StringVar(value=self.config.thinking_level)
        ttk.Combobox(win, textvariable=think_var, values=["low", "medium", "high"], state="readonly").pack(fill="x", padx=16)

        tk.Label(win, text="Max Steps per Command:", bg=BG, fg=FG, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=16, pady=(10, 2))
        steps_var = tk.IntVar(value=self.config.max_steps)
        tk.Spinbox(win, from_=1, to=60, textvariable=steps_var, bg=BG_ALT, fg=FG, relief="flat").pack(fill="x", padx=16, ipady=3)

        tts_var = tk.BooleanVar(value=self.config.tts_enabled)
        confirm_var = tk.BooleanVar(value=self.config.confirm_destructive)
        takeover_var = tk.BooleanVar(value=self.config.pause_on_mouse_move)

        for text, var in [
            ("Speak short voice replies (offline Windows TTS)", tts_var),
            ("Ask confirmation before risky actions (delete/send)", confirm_var),
            ("Auto-pause if I move the mouse myself", takeover_var),
        ]:
            tk.Checkbutton(
                win,
                text=text,
                variable=var,
                bg=BG,
                fg=FG,
                selectcolor=BG_ALT,
                activebackground=BG,
                activeforeground=FG,
                font=("Segoe UI", 9),
            ).pack(anchor="w", padx=14, pady=2)

        test_status = tk.Label(win, text="", bg=BG, fg=FG_MUTED, font=("Segoe UI", 8))
        test_status.pack(anchor="w", **pad)

        def _save_apply() -> None:
            self.config.api_key = key_var.get().strip()
            self.config.model = model_var.get().strip() or AVAILABLE_MODELS[0]
            self.config.thinking_level = think_var.get().strip() or "low"
            self.config.max_steps = max(1, min(60, int(steps_var.get())))
            self.config.tts_enabled = bool(tts_var.get())
            self.config.confirm_destructive = bool(confirm_var.get())
            self.config.pause_on_mouse_move = bool(takeover_var.get())
            self.config.save()
            self.speaker.enabled = self.config.tts_enabled
            self.brain.reset_client()
            self._set_status_ui("idle", f"Saved • {self.config.model}")

        def _test_key() -> None:
            _save_apply()
            test_status.configure(text="Testing Gemini API key…", fg=AMBER)

            def _run() -> None:
                try:
                    client = self.brain._get_client()
                    resp = client.models.generate_content(model=self.config.model, contents="Say OK")
                    ok_msg = (getattr(resp, "text", "") or "OK").strip()[:30]
                    win.after(0, lambda: test_status.configure(text=f"Connected! Reply: {ok_msg}", fg=GREEN))
                except Exception as exc:
                    win.after(0, lambda: test_status.configure(text=f"Failed: {str(exc)[:80]}", fg=RED))

            threading.Thread(target=_run, daemon=True).start()

        btn_row = tk.Frame(win, bg=BG)
        btn_row.pack(fill="x", padx=16, pady=(8, 14))
        tk.Button(btn_row, text="Test API Key", command=_test_key, bg=BG_ALT, fg=FG, relief="flat", padx=12, pady=6).pack(side="left")
        tk.Button(
            btn_row,
            text="Save & Close",
            command=lambda: (_save_apply(), win.destroy()),
            bg="#0284c7",
            fg=FG,
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            padx=14,
            pady=6,
        ).pack(side="right")

    def _quit(self) -> None:
        self.agent.stop()
        self.annotator.clear()
        if self._hotkey_listener:
            for lst in self._hotkey_listener:
                try:
                    lst.stop()
                except Exception:
                    pass
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()
