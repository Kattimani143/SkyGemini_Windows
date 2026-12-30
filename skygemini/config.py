"""Configuration persistence and safe defaults for SkyGemini."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

CONFIG_DIR = Path.home() / ".skygemini"
CONFIG_PATH = CONFIG_DIR / "config.json"

AVAILABLE_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.1-flash-lite",
]


@dataclass
class AppConfig:
    api_key: str = ""
    model: str = "gemini-3.8-flash"
    mode: str = "act"  # "act" | "guide"
    max_steps: int = 20
    step_delay: float = 0.65
    screenshot_max_width: int = 1280
    jpeg_quality: int = 80
    tts_enabled: bool = True
    hotkey: str = "<ctrl>+<space>"
    confirm_destructive: bool = True
    pause_on_mouse_move: bool = True
    thinking_level: str = "low"  # "low" | "medium" | "high"

    def effective_api_key(self) -> str:
        """Prefer explicit saved key, fallback to GEMINI_API_KEY / GOOGLE_API_KEY."""
        return (
            self.api_key.strip()
            or os.environ.get("GEMINI_API_KEY", "").strip()
            or os.environ.get("GOOGLE_API_KEY", "").strip()
        )

    def save(self, path: Path = CONFIG_PATH) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path = CONFIG_PATH) -> "AppConfig":
        if not path.exists():
            return cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            valid_fields = {f for f in cls.__dataclass_fields__}
            filtered = {k: v for k, v in raw.items() if k in valid_fields}
            return cls(**filtered)
        except Exception:
            return cls()
