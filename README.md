# ◈ J.A.R.V.I.S. AI — Dynamic Island Edition
### Morphing Desktop Dynamic Island with Hybrid Voice, UIA + Vision Clicking, Hand Gestures, Notifications & Autonomous Tools
**Made by — Soumya shrichandani**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-00f3ff.svg?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![UI](https://img.shields.io/badge/UI-Dynamic%20Island%20(PyQt6)-00ff88.svg?style=for-the-badge&logo=qt&logoColor=white)](gui/dynamic_island.py)
[![Themes](https://img.shields.io/badge/Themes-10%20Live%20Palettes%20%2B%20Transparency-bd00ff.svg?style=for-the-badge)](gui/theme_engine.py)
[![Voice](https://img.shields.io/badge/Voice-Edge--TTS%20%2B%2016kHz%20Hybrid%20STT-ffb700.svg?style=for-the-badge)](core/stt_engine.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)

---

## ✨ Screenshots

| Compact Pill | Expanded Command Island | Inline Customize & Settings |
| :---: | :---: | :---: |
| ![Compact Dynamic Island](assets/screenshots/island_compact.png) | ![Expanded Dynamic Island](assets/screenshots/island_expanded.png) | ![Dynamic Island Settings](assets/screenshots/island_settings.png) |

---

## 🚀 Highlights

- **Standalone Morphing Dynamic Island (`gui/dynamic_island.py`):** Lives smoothly at top-center — Chat Deck, Research Lab, Telemetry, Memory, Setup, Settings, and Live HUD pills all open inside one pill with zero legacy windows.
- **16 kHz DSP Hybrid STT (`core/stt_engine.py`):** DC strip, 85 Hz Butterworth high-pass filter, silence gate, capped 8× auto-gain, HTTP keep-alive Google STT with `show_all` confidence selection, and optional Gemini Flash-Lite rescue for Hinglish / quiet Bluetooth headsets (`stt_mode`: `"auto"`, `"google"`, `"gemini"`).
- **Element-First Screen Clicking (`actions/screen_vision.py`, `core/screenview.py`, `core/screenact.py`):** Resolves real Windows UI Automation elements first (skipping disabled/off-screen/covered controls and refusing OS-flagged password fields), falling back to DPI-aware, HUD-masked Gemini `box_2d` vision grounding with stuck-loop abort and `pyautogui.FAILSAFE = True`.
- **10 Live Themes & Transparency:** Instant theme switching and glass transparency (`45%`–`100%`) across the entire Dynamic Island.
- **Native Windows Detection:** Read-only Action Center notification reader (WAL-aware SQLite), OTP masking (titles, senders, bodies & clipboard toast), live volume/mute/battery/clipboard pills.
- **Hand Gesture Controller (`gesture_v3/`):** Dedicated MediaPipe cursor/click/scroll/drawing process with palm-scaled thresholds, pinch hysteresis, 64-bit safe Win32 overlay, and guaranteed `try/finally` camera/drag cleanup.
- **Authenticated Remote Dashboard (`dashboard/server.py`):** Defaults to `127.0.0.1:8080` with an auto-generated CSPRNG token and strict origin/CORS checks. Set `"host": "0.0.0.0"` in `config/config.json` only if you want phone control on your LAN, then open the tokenized URL printed in the console.

---

## ⚡ Quickstart

### 1. Install
```bash
git clone https://github.com/soumya-shrichandani/DYNAMIC_ISLAND_JARVIS-AI.git
cd DYNAMIC_ISLAND_JARVIS-AI
pip install -r requirements.txt
```
*(Optional browser automation: `pip install playwright && playwright install chromium`)*

### 2. Run
```bash
python main.py
```
On Windows you can also double-click `run.bat`, run `.\run.ps1`, open the CLI hub with `python readme.py`, or create a silent desktop icon:
```bash
python create_shortcut.py
```

### 3. Optional Mic / Hinglish Config (`config/config.json`)
```json
"voice": {
    "audio_input_device": "Microphone Array",
    "stt_mode": "auto",
    "stt_language": "en-IN",
    "stt_gemini_fallback": true
}
```

---

## 📁 Clean Project Structure

```text
DYNAMIC_ISLAND_JARVIS-AI/
├── main.py                  # Dynamic Island entrypoint + authenticated dashboard + clean shutdown
├── readme.py                # CLI diagnostics, voice test, headless bridge & live architecture hub
├── create_shortcut.py       # Safe env-var Windows Desktop shortcut creator
├── gesture_runner.py        # Isolated MediaPipe hand-gesture runner
├── run.bat / run.ps1        # Windows launchers (venv-aware, CWD-safe)
├── pyproject.toml           # Canonical PEP 621 packaging & dependency metadata
├── gui/                     # dynamic_island.py, snip_overlay.py, theme_engine.py
├── core/                    # engine, llm_matrix, local_commander, stt_engine, voice_engine,
│                            # wake_word, action_registry, atomic_io, safe_http, safety_gate,
│                            # undo_system, memory_matrix, screenview, screenact, appidentity, routines/
├── actions/                 # 28 focused, deduplicated action modules
├── gesture_v3/              # MediaPipe hand gesture & transparent overlay engine
├── dashboard/               # Authenticated FastAPI + WebSocket mobile bridge
├── config/                  # config.json.example & locked/atomic config loader
├── memory/                  # Thread-safe bridges to GLOBAL_MEMORY & config helpers
└── plugins/                 # Drop-in user plugin directory
```

---

## 🔒 Security & Privacy
- `config/config.json`, `.env`, `config/temp`, and `memory/notifications_state.json` are excluded in `.gitignore`.
- Remote dashboard requires an auto-generated bearer/query token and defaults to `127.0.0.1`.
- Config and memory files are written atomically (`fsync` + `os.replace`) under locks.
- Notifications, web snippets, screen text, and shell outputs are framed as untrusted data (`<<<UNTRUSTED>>>`).

---

## 📜 Author & License
Engineered by **Soumya shrichandani**.  
Licensed under the **MIT License** — see [LICENSE](LICENSE) for details.
