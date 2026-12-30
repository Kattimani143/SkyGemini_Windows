"""Automated unit and end-to-end mock tests for SkyGemini Windows Agent."""

from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from skygemini.agent import SkyGeminiAgent
from skygemini.config import AppConfig
from skygemini.executor import ActionExecutor, launch_safe_target, normalize_key
from skygemini.gemini_brain import GeminiBrain, parse_action_json, validate_action
from skygemini.screen import norm_to_screen, screen_to_norm


class FakePyAutoGUI:
    def __init__(self) -> None:
        self.events: list[tuple] = []
        self.pos = (960, 540)

    def position(self) -> tuple[int, int]:
        return self.pos

    def moveTo(self, x: int, y: int, duration: float = 0.0) -> None:
        self.pos = (x, y)
        self.events.append(("moveTo", x, y))

    def click(self, x: int, y: int, button: str = "left") -> None:
        self.pos = (x, y)
        self.events.append(("click", x, y, button))

    def doubleClick(self, x: int, y: int) -> None:
        self.pos = (x, y)
        self.events.append(("doubleClick", x, y))

    def dragTo(self, x: int, y: int, duration: float = 0.0, button: str = "left") -> None:
        self.pos = (x, y)
        self.events.append(("dragTo", x, y, button))

    def scroll(self, amount: int, x: int = 0, y: int = 0) -> None:
        self.events.append(("scroll", amount, x, y))

    def write(self, text: str, interval: float = 0.0) -> None:
        self.events.append(("write", text))

    def press(self, key: str) -> None:
        self.events.append(("press", key))

    def hotkey(self, *keys: str) -> None:
        self.events.append(("hotkey", keys))


class FakeGeminiClient:
    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.calls: list[dict] = []
        self.models = self

    def generate_content(self, model: str, contents, config=None):  # noqa: ANN001
        self.calls.append({"model": model, "contents": contents, "config": config})
        text = self._responses.pop(0) if self._responses else '{"action":"done","summary":"finished"}'
        return SimpleNamespace(text=text)


class TestSkyGemini(unittest.TestCase):
    def test_coord_roundtrip(self) -> None:
        px, py = norm_to_screen(500, 250, 1920, 1080)
        self.assertEqual((px, py), (960, 270))
        nx, ny = screen_to_norm(px, py, 1920, 1080)
        self.assertEqual((nx, ny), (500, 250))

        # Clamps out-of-range coordinates safely
        self.assertEqual(norm_to_screen(-50, 1500, 1920, 1080), (0, 1079))

    def test_parse_and_validate_action(self) -> None:
        fenced = '```json\n{"action":"click","x":1200,"y":-5,"button":"RIGHT","thought":"hit menu"}\n```'
        act = validate_action(parse_action_json(fenced))
        self.assertEqual(act["action"], "click")
        self.assertEqual(act["x"], 1000)
        self.assertEqual(act["y"], 0)
        self.assertEqual(act["button"], "right")

        fallback = validate_action(parse_action_json("Sure! {\"action\":\"type\",\"text\":\"hi\",\"press_enter\":true}"))
        self.assertEqual(fallback["action"], "type")
        self.assertTrue(fallback["press_enter"])

        unknown = validate_action(parse_action_json('{"action":"hack_planet"}'))
        self.assertEqual(unknown["action"], "done")

    def test_config_persistence_and_env_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "config.json"
            cfg = AppConfig(api_key="", model="gemini-3.6-flash", mode="guide", max_steps=12)
            cfg.save(p)
            loaded = AppConfig.load(p)
            self.assertEqual(loaded.model, "gemini-3.6-flash")
            self.assertEqual(loaded.mode, "guide")
            self.assertEqual(loaded.max_steps, 12)
            with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "env-test-key"}, clear=False):
                self.assertEqual(loaded.effective_api_key(), "env-test-key")

    def test_key_normalization_and_safe_launcher(self) -> None:
        self.assertEqual(normalize_key("Control"), "ctrl")
        self.assertEqual(normalize_key("Windows"), "win")
        with mock.patch("webbrowser.open") as m_open:
            res = launch_safe_target("youtube.com")
            self.assertIn("https://youtube.com", res)
            m_open.assert_called_once_with("https://youtube.com")
        blocked = launch_safe_target("format c:")
        self.assertIn("blocked", blocked)

    def test_executor_actions_and_guide_mode(self) -> None:
        pg = FakePyAutoGUI()
        annos: list[tuple] = []
        ex = ActionExecutor(pyautogui_module=pg, on_annotate=lambda *a: annos.append(a))

        res = ex.execute({"action": "click", "x": 500, "y": 500, "button": "left", "thought": "ok"}, (1001, 1001))
        self.assertIn("clicked left (500,500)", res)
        self.assertEqual(pg.events[-1], ("click", 500, 500, "left"))
        self.assertEqual(len(annos), 1)

        ex.execute({"action": "type", "text": "hello", "press_enter": True}, (1001, 1001))
        self.assertEqual(pg.events[-2:], [("write", "hello"), ("press", "enter")])

        ex.execute({"action": "hotkey", "keys": ["ctrl", "l"]}, (1001, 1001))
        self.assertEqual(pg.events[-1], ("hotkey", ("ctrl", "l")))

        # Guide mode must NOT click!
        before = len(pg.events)
        g_res = ex.execute({"action": "click", "x": 200, "y": 300, "thought": "Click Start"}, (1001, 1001), mode="guide")
        self.assertIn("guide mode skipped", g_res)
        self.assertEqual(len(pg.events), before)

    def test_full_agent_loop_with_mock_gemini(self) -> None:
        cfg = AppConfig(api_key="fake-key", model="gemini-3.8-flash", mode="act", max_steps=5, step_delay=0.05)
        fake_client = FakeGeminiClient(
            [
                json.dumps({"action": "click", "x": 400, "y": 200, "button": "left", "thought": "focus search"}),
                json.dumps({"action": "type", "text": "Telugu songs", "press_enter": True, "thought": "search"}),
                json.dumps({"action": "done", "summary": "Playing search results!"}),
            ]
        )
        brain = GeminiBrain(cfg, client=fake_client)
        pg = FakePyAutoGUI()
        ex = ActionExecutor(pyautogui_module=pg)
        done_msg: list[str] = []

        agent = SkyGeminiAgent(
            config=cfg,
            brain=brain,
            executor=ex,
            capture_fn=lambda **kw: (b"\xff\xd8\xff\xd9", (1920, 1080), (0, 0)),
            on_finish=lambda s: done_msg.append(s),
        )
        self.assertTrue(agent.start("Search Telugu songs"))
        for _ in range(80):
            if not agent.running:
                break
            time.sleep(0.05)
        self.assertFalse(agent.running)
        self.assertEqual(done_msg[-1], "Playing search results!")
        self.assertEqual(len(fake_client.calls), 3)
        self.assertTrue(any(e[0] == "write" and e[1] == "Telugu songs" for e in pg.events))

    def test_human_mouse_takeover_pauses_agent(self) -> None:
        cfg = AppConfig(api_key="fake-key", mode="act", max_steps=5, step_delay=0.05, pause_on_mouse_move=True)
        fake_client = FakeGeminiClient(
            [
                json.dumps({"action": "click", "x": 100, "y": 100, "thought": "first"}),
                json.dumps({"action": "click", "x": 200, "y": 200, "thought": "second"}),
            ]
        )
        class HijackingPyAutoGUI(FakePyAutoGUI):
            def click(self, x: int, y: int, button: str = "left") -> None:
                super().click(x, y, button)
                # Simulate user physically taking over mouse right after step 1 click!
                self.pos = (1600, 900)

        pg = HijackingPyAutoGUI()
        ex = ActionExecutor(pyautogui_module=pg)
        done_msg: list[str] = []

        agent = SkyGeminiAgent(
            config=cfg,
            brain=GeminiBrain(cfg, client=fake_client),
            executor=ex,
            capture_fn=lambda **kw: (b"\xff\xd8\xff\xd9", (1920, 1080), (0, 0)),
            on_finish=lambda s: done_msg.append(s),
        )
        agent.start("Click twice")
        for _ in range(60):
            if not agent.running:
                break
            time.sleep(0.05)
        self.assertIn("you moved the mouse", done_msg[-1])
        self.assertEqual(len(fake_client.calls), 1)

    def test_confirmation_prompt_cancels_risky_action(self) -> None:
        cfg = AppConfig(api_key="fake-key", mode="act", max_steps=4, confirm_destructive=True)
        fake_client = FakeGeminiClient(
            [json.dumps({"action": "ask_confirm", "message": "Delete file?", "thought": "risky"})]
        )
        agent = SkyGeminiAgent(
            config=cfg,
            brain=GeminiBrain(cfg, client=fake_client),
            executor=ActionExecutor(pyautogui_module=FakePyAutoGUI()),
            capture_fn=lambda **kw: (b"\xff\xd8\xff\xd9", (1920, 1080), (0, 0)),
            on_confirm=lambda _msg: False,
            on_finish=lambda s: None,
        )
        agent.start("Delete temp file")
        for _ in range(50):
            if not agent.running:
                break
            time.sleep(0.05)
        self.assertFalse(agent.running)


if __name__ == "__main__":
    unittest.main()
