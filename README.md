# SkyGemini — Windows AI Desktop Agent (Skydive-style with Gemini API)

Your own real-time **voice + screen-control AI assistant** for **Windows 10 / 11**, powered by the **Gemini API** (`google-genai` SDK).

Just like **ChatGPT Skydive**, SkyGemini floats quietly at the top of your Windows screen, **sees your screen**, **listens to your voice** (English, Telugu, Hindi, Tanglish!), **clicks/types/scrolls/opens apps** in **ACT** mode, or **draws glowing circles & labels** on your screen in **GUIDE** mode to teach you!

---

## Direct Download (Windows 10 / 11 — No Python Needed!)

1. Open **[GitHub Releases](https://github.com/Kattimani143/SkyGemini_Windows/releases/latest)**
2. Download either:
   - **`SkyGemini_Setup.exe`** — Normal Windows installer (creates Desktop & Start Menu shortcuts, clean uninstaller, no Admin needed)
   - **`SkyGemini.exe`** — Portable single-file app (just double-click to run!)
3. Launch **SkyGemini**, click **`⚙` Settings**, paste your **Gemini API key** from <https://aistudio.google.com/apikey>, click **Test API Key → Save & Close**. Done!

*(Note: Because the app isn't commercially code-signed, Windows SmartScreen may show "Windows protected your PC" on first run — click **More info → Run anyway**.)*

---

## Run From Source (Optional — For Developers)

1. Install **Python 3.11 or 3.12** from <https://www.python.org/downloads/>  
   *(Important: tick **"Add python.exe to PATH"** during installation!)*
2. Get the code:
   - **Option A (Git):** `git clone https://github.com/Kattimani143/SkyGemini_Windows.git`
   - **Option B (No Git):** Click **Code → Download ZIP** on GitHub and extract it.
3. Double-click **`SETUP_WINDOWS.bat`**  
   *(Creates `.venv`, installs all packages, and adds a **SkyGemini** shortcut on your Desktop.)*
4. Double-click **`START_SKYGEMINI.bat`** (or the Desktop icon).
5. Click the **`⚙` Settings** button on the floating bar and paste your **Gemini API key** from <https://aistudio.google.com/apikey>.
6. Click **Test API Key**, then **Save & Close**. You're ready!

*(Optional)* Want to build the EXE yourself locally? Double-click **`BUILD_EXE.bat`** — it outputs `dist\SkyGemini.exe`.

---

## Features

- **Floating Always-On-Top Pill Bar** — draggable anywhere, compact dark-glass UI, expandable live action log (`▼`).
- **Two Modes**:
  - **`ACT` mode** — SkyGemini captures your screen and executes mouse clicks, drags, scrolls, hotkeys, typing (including Unicode/Telugu via clipboard!), and launches apps/URLs automatically.
  - **`GUIDE` mode** — Never clicks or moves your mouse! Draws glowing **click-through circles & labels** right over your Windows apps to show you where to click.
- **Voice Commands (Multilingual)** — Tap **`🎤`**, speak in **English, Telugu, Hindi, or Tanglish**, tap **`⏹`**. Audio goes straight to Gemini API for transcription and runs automatically!
- **Latest Gemini Models** — Uses the official **`google-genai`** SDK with **`gemini-3.8-flash`** (default), **`gemini-3.6-flash`**, **`gemini-3.1-flash-lite`**, or any custom model ID. Configurable thinking speed (`low` / `medium` / `high`).
- **Offline Voice Replies** — Speaks short updates using Windows built-in TTS (`pyttsx3`), toggleable in Settings.
- **DPI-Aware Windows Clicks** — Works accurately even on 125% / 150% scaled laptop displays.
- **Built-in Safety Guardrails**:
  - **`Ctrl + Space`** — Summon / focus the pill from anywhere.
  - **Double `Esc`** — Immediately stops the running task.
  - **Mouse corner fail-safe** — Slam mouse to the top-left corner `(0, 0)` to abort.
  - **Human takeover detection** — Move your mouse manually and SkyGemini auto-pauses so it never fights you.
  - **Confirmation prompts** — Asks before deleting files, sending messages/emails, or risky actions.

---

## Example Commands

- `"Open YouTube and search Telugu songs"`
- `"Notepad open chesi today grocery list type cheyi"`
- `"Open Calculator and compute 245 * 18"`
- *(In `GUIDE` mode)* `"Show me where to change dark mode in Windows Settings"`
- `"Scroll down and click the Download button"`

---

## Project Structure

- `main.py` — DPI-aware entrypoint
- `skygemini/config.py` — `~/.skygemini/config.json` settings & `GEMINI_API_KEY` env fallback
- `skygemini/gemini_brain.py` — Official `google-genai` vision action planner & audio transcriber
- `skygemini/screen.py` — Fast `mss` screenshot capture & `0–1000` coordinate normalization
- `skygemini/executor.py` — Safe Windows mouse/keyboard actions & whitelisted app launcher
- `skygemini/annotator.py` — Click-through full-screen transparent annotation overlay
- `skygemini/voice.py` — Microphone WAV recorder & non-blocking Windows TTS
- `skygemini/agent.py` — Threaded observe-think-act loop with safety checks
- `skygemini/ui.py` — Floating dark-glass pill UI, hotkeys, log drawer & Settings dialog
- `SETUP_WINDOWS.bat` / `START_SKYGEMINI.bat` / `BUILD_EXE.bat` — One-click Windows scripts
- `tests/test_skygemini.py` — Automated unit & end-to-end mock tests

---

## Troubleshooting

- **API Key Error:** Click `⚙` and click **Test API Key**. Ensure your key has no extra spaces and billing/free-tier quota is active in Google AI Studio.
- **Clicks slightly off-center:** Keep display scaling unchanged while running; restart SkyGemini if you plug/unplug an external monitor.
- **Mic not recording:** In Windows Settings → Privacy & security → Microphone, allow desktop apps to access the microphone.
