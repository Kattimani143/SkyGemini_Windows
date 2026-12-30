"""Gemini API multimodal computer-use brain (using official google-genai SDK)."""

from __future__ import annotations

import json
import re
from typing import Any

from .config import AppConfig

SYSTEM_PROMPT = """You are SkyGemini, a fast, careful Windows desktop AI assistant similar to ChatGPT Skydive.
You see a live screenshot of the user's Windows screen and return EXACTLY ONE JSON object describing the single best next action.

COORDINATE SYSTEM:
- All x, y coordinates are NORMALIZED integers from 0 to 1000 (0,0 = top-left; 1000,1000 = bottom-right of the screenshot).
- Aim at the EXACT center of buttons, links, inputs, or icons.

SUPPORTED ACTIONS (return ONE JSON object only, no markdown):
1. Click:         {"action":"click","x":500,"y":500,"button":"left","thought":"brief reason","speak":""}
   (button can be "left", "right", or "middle")
2. Double click:  {"action":"double_click","x":500,"y":500,"thought":"...","speak":""}
3. Move mouse:    {"action":"move","x":500,"y":500,"thought":"...","speak":""}
4. Drag:          {"action":"drag","x":200,"y":300,"end_x":600,"end_y":300,"thought":"...","speak":""}
5. Type text:     {"action":"type","text":"hello world","press_enter":true,"thought":"...","speak":""}
6. Hotkey combo:  {"action":"hotkey","keys":["ctrl","l"],"thought":"...","speak":""}
7. Single key:    {"action":"key","key":"enter","thought":"...","speak":""}
8. Scroll:        {"action":"scroll","x":500,"y":500,"amount":-5,"thought":"...","speak":""}
   (negative = scroll down, positive = scroll up)
9. Open app/URL:  {"action":"open_app","target":"https://youtube.com","thought":"...","speak":""}
   (target can be a URL, "notepad", "calc", "mspaint", "explorer", "chrome", "msedge", "cmd", "powershell", "settings", "taskmgr")
10. Annotate:     {"action":"annotate","x":500,"y":500,"radius":48,"label":"Click here","color":"#00e5ff","thought":"...","speak":"Short hint"}
11. Wait:         {"action":"wait","seconds":1.0,"thought":"waiting for page load","speak":""}
12. Confirm risk: {"action":"ask_confirm","message":"About to delete file X. Proceed?","thought":"needs confirmation","speak":"Please confirm."}
13. Done:         {"action":"done","summary":"Task finished!","thought":"...","speak":"Done!"}

RULES:
- Understand commands in English, Telugu, Hindi, or Tanglish (Telugu/Hindi written in English letters).
- Always reply cleanly and keep "thought" under 12 words and "speak" short and natural.
- If mode is "guide": DO NOT click or type automatically! Only use "annotate" (to circle/highlight where the user should click) or "done" when explained.
- If mode is "act": prefer "open_app" for launching apps/websites (faster and cleaner than searching Start menu).
- Before deleting files, emptying trash, sending emails/messages, making payments, or changing security settings, ALWAYS return "ask_confirm".
- If the screenshot already shows the user's goal is achieved, immediately return "done".
- Output VALID JSON ONLY.
"""


def parse_action_json(raw_text: str) -> dict[str, Any]:
    """Robustly parse a single action JSON dict from Gemini output."""
    text = (raw_text or "").strip()
    if not text:
        return {"action": "done", "summary": "Empty response from Gemini."}

    # Strip optional markdown code fences
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE)
    if fence_match:
        text = fence_match.group(1).strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # Fallback: extract first {...} JSON object
        brace_match = re.search(r"\{[\s\S]*\}", text)
        if not brace_match:
            return {"action": "done", "summary": text[:200]}
        data = json.loads(brace_match.group(0))

    if not isinstance(data, dict):
        return {"action": "done", "summary": str(data)[:200]}

    data.setdefault("action", "wait")
    data.setdefault("thought", "")
    data.setdefault("speak", "")
    return data


def _clamp_norm(val: Any, default: int = 500) -> int:
    try:
        return max(0, min(1000, int(round(float(val)))))
    except (TypeError, ValueError):
        return default


def validate_action(action: dict[str, Any]) -> dict[str, Any]:
    """Normalize coordinates and types so executor never crashes on malformed fields."""
    kind = str(action.get("action", "wait")).strip().lower()
    allowed = {
        "click",
        "double_click",
        "move",
        "drag",
        "type",
        "hotkey",
        "key",
        "scroll",
        "open_app",
        "annotate",
        "wait",
        "ask_confirm",
        "done",
    }
    if kind not in allowed:
        return {"action": "done", "summary": action.get("summary") or f"Completed ({kind}).", "thought": ""}

    out: dict[str, Any] = {
        "action": kind,
        "thought": str(action.get("thought", ""))[:160],
        "speak": str(action.get("speak", ""))[:240],
    }

    if kind in {"click", "double_click", "move", "drag", "scroll", "annotate"}:
        out["x"] = _clamp_norm(action.get("x"), 500)
        out["y"] = _clamp_norm(action.get("y"), 500)
    if kind == "click":
        btn = str(action.get("button", "left")).lower()
        out["button"] = btn if btn in {"left", "right", "middle"} else "left"
    elif kind == "drag":
        out["end_x"] = _clamp_norm(action.get("end_x"), out["x"])
        out["end_y"] = _clamp_norm(action.get("end_y"), out["y"])
    elif kind == "type":
        out["text"] = str(action.get("text", ""))
        out["press_enter"] = bool(action.get("press_enter", False))
    elif kind == "hotkey":
        keys = action.get("keys", [])
        out["keys"] = [str(k).strip().lower() for k in keys if str(k).strip()] if isinstance(keys, list) else []
    elif kind == "key":
        out["key"] = str(action.get("key", "enter")).strip().lower()
    elif kind == "scroll":
        try:
            out["amount"] = max(-20, min(20, int(action.get("amount", -5))))
        except (TypeError, ValueError):
            out["amount"] = -5
    elif kind == "open_app":
        out["target"] = str(action.get("target", "")).strip()
    elif kind == "annotate":
        try:
            out["radius"] = max(18, min(140, int(action.get("radius", 48))))
        except (TypeError, ValueError):
            out["radius"] = 48
        out["label"] = str(action.get("label", "Look here"))[:80]
        color = str(action.get("color", "#00e5ff"))
        out["color"] = color if re.match(r"^#[0-9a-fA-F]{6}$", color) else "#00e5ff"
    elif kind == "wait":
        try:
            out["seconds"] = max(0.2, min(5.0, float(action.get("seconds", 1.0))))
        except (TypeError, ValueError):
            out["seconds"] = 1.0
    elif kind == "ask_confirm":
        out["message"] = str(action.get("message", "Proceed with this action?"))[:300]
    elif kind == "done":
        out["summary"] = str(action.get("summary", "Done!"))[:300]

    return out


class GeminiBrain:
    """Wrapper around google-genai for fast desktop vision loops & audio transcription."""

    def __init__(self, config: AppConfig, client: Any = None) -> None:
        self.config = config
        self._client = client

    def reset_client(self) -> None:
        self._client = None

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        api_key = self.config.effective_api_key()
        if not api_key:
            raise RuntimeError(
                "Gemini API key missing! Open Settings (gear icon) and paste your API key "
                "from https://aistudio.google.com/apikey"
            )
        from google import genai

        self._client = genai.Client(api_key=api_key)
        return self._client

    def decide_next_action(
        self,
        goal: str,
        screenshot_jpeg: bytes,
        screen_size: tuple[int, int],
        cursor_norm: tuple[int, int],
        history: list[dict[str, Any]],
        mode: str = "act",
    ) -> dict[str, Any]:
        from google.genai import types

        client = self._get_client()
        recent = history[-8:]
        history_text = (
            "\n".join(
                f"{i + 1}. {h.get('action')} -> {h.get('result', 'ok')} ({h.get('thought', '')})"
                for i, h in enumerate(recent)
            )
            or "(none yet)"
        )

        prompt = (
            f"MODE: {mode.upper()}\n"
            f"USER GOAL: {goal}\n"
            f"SCREEN RESOLUTION: {screen_size[0]}x{screen_size[1]}\n"
            f"CURRENT CURSOR (0-1000): ({cursor_norm[0]}, {cursor_norm[1]})\n"
            f"RECENT ACTIONS:\n{history_text}\n\n"
            "Look carefully at the screenshot and output the SINGLE next JSON action."
        )

        contents = [
            types.Part.from_bytes(data=screenshot_jpeg, mime_type="image/jpeg"),
            types.Part.from_text(text=prompt),
        ]

        cfg_kwargs: dict[str, Any] = {
            "system_instruction": SYSTEM_PROMPT,
            "response_mime_type": "application/json",
            "temperature": 0.2,
            "max_output_tokens": 300,
        }
        if self.config.thinking_level in {"low", "medium", "high"}:
            cfg_kwargs["thinking_config"] = {"thinking_level": self.config.thinking_level}

        try:
            response = client.models.generate_content(
                model=self.config.model,
                contents=contents,
                config=types.GenerateContentConfig(**cfg_kwargs),
            )
        except Exception as exc:
            # Graceful fallback for models that don't accept thinking_config
            if "thinking" in str(exc).lower():
                cfg_kwargs.pop("thinking_config", None)
                response = client.models.generate_content(
                    model=self.config.model,
                    contents=contents,
                    config=types.GenerateContentConfig(**cfg_kwargs),
                )
            else:
                raise

        raw_text = getattr(response, "text", "") or ""
        return validate_action(parse_action_json(raw_text))

    def transcribe_audio(self, wav_bytes: bytes) -> str:
        """Transcribe recorded voice command using Gemini native audio understanding."""
        from google.genai import types

        client = self._get_client()
        prompt = (
            "Transcribe this spoken computer command verbatim in a single short sentence. "
            "If spoken in Telugu, Hindi, or English/Tanglish, preserve the user's exact meaning clearly. "
            "Return ONLY the transcribed text, no quotes or commentary."
        )
        response = client.models.generate_content(
            model=self.config.model,
            contents=[
                types.Part.from_bytes(data=wav_bytes, mime_type="audio/wav"),
                types.Part.from_text(text=prompt),
            ],
            config=types.GenerateContentConfig(temperature=0.0, max_output_tokens=160),
        )
        return (getattr(response, "text", "") or "").strip()
