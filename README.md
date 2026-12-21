# ◈ J.A.R.V.I.S. AI — Dynamic Island Edition
### Lightweight, Morphing Desktop Dynamic Island with Voice, Vision, Hand Gestures, Notifications & 33 Autonomous Tools
**Made by — Soumya shrichandani**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-00f3ff.svg?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![UI](https://img.shields.io/badge/UI-Dynamic%20Island%20(PyQt6%2060%20FPS)-00ff88.svg?style=for-the-badge&logo=qt&logoColor=white)](gui/dynamic_island.py)
[![Themes](https://img.shields.io/badge/Themes-10%20Live%20Palettes%20%2B%20Transparency-bd00ff.svg?style=for-the-badge)](gui/theme_engine.py)
[![Voice](https://img.shields.io/badge/Voice-Edge--TTS%20Buddy%20Tone-ffb700.svg?style=for-the-badge)](core/voice_engine.py)
[![Tools](https://img.shields.io/badge/Tools-33%20Autonomous%20Actions-0077b6.svg?style=for-the-badge)](actions/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)

---

## ✨ Screenshots

| Compact Pill | Expanded Command Island | Inline Customize & Settings |
| :---: | :---: | :---: |
| ![Compact Dynamic Island](assets/screenshots/island_compact.png) | ![Expanded Dynamic Island](assets/screenshots/island_expanded.png) | ![Dynamic Island Settings](assets/screenshots/island_settings.png) |

> *Lightweight top-center morphing glass pill — zero bulky main windows, zero taskbar clutter.*

---

## 🚀 Why Dynamic Island Edition?

Instead of opening a heavy full-screen app window, **J.A.R.V.I.S. AI — Dynamic Island Edition** lives smoothly as a single, ultra-lightweight **obsidian glass pill** anchored at the top-center of your screen:

- **Zero Separate Windows:** Scrollable multi-turn **Chat Deck**, **Research Lab**, **Live Telemetry**, **Neural Memory**, **Settings & Customizer** (with 1-click **Create Desktop Shortcut**), and **First-Run Setup** all open smoothly **inside the morphing Dynamic Island itself**.
- **60 FPS Spring Physics Morphing:** Smoothly transitions between `Compact` → `Listening` → `Thinking` → `Speaking` → `Alert` → `Live HUD Pill` → `Expanded` / `Settings` / `Memory`.
- **Friendly Buddy Voice & Tone:** Tuned neural Edge-TTS defaults (`en-US-AndrewNeural`, warm rate/pitch cadence, natural timestamp reading) paired with a close-friend conversational personality in both English and Hinglish.
- **Native Windows Live Detection (Lightweight):**
  - **Windows Action Center Notifications:** Reads popups across installed desktop & Phone Link apps (`wpndatabase.db` read-only in `< 5 ms`), summarizes *who sent what* on launch, masks OTPs aloud by default, and drafts smart replies with safety confirmation.
  - **Volume / Mute Pill:** Detects keyboard/system volume changes live with a smooth animated progress bar.
  - **Battery & Charger Pill:** Flashes when charging is plugged in/unplugged and warns on low battery.
  - **Clipboard Copy Pill:** Instant zero-polling toast preview when you copy text.
- **10 Live Themes & Transparency Control:**
  - Switch colors & adjust **glass transparency (`45%` – `100%`)**, **island size (`Compact` / `Normal` / `Wide`)**, **border glow**, **clock**, **waveform**, and **top offset** with instant live preview.
- **All 33 Autonomous JARVIS Tools Retained:**
  - System control & power, unrestricted PowerShell/CMD/Python (`system_shell`), live screen vision & clicks (`screen_vision`, `screen_interact`), MediaPipe Hand Gesture & Air-Canvas (`gesture_v3`), file commander, deep research, browser automation, reminders, telemetry, undo stack, safety confirmation gate, and FastAPI wireless phone dashboard.

---

## 🎨 Built-In Dynamic Island Themes

`Cyber Arc Cyan` • `Pure Obsidian Glass` • `Frost Titanium Silver` • `Apex Titanium Gold` • `Deep Ocean Cobalt` • `Sunset Amber Coral` • `Neon Crimson` • `Quantum Realm Violet` • `Sakura Rose Nebula` • `Cyber Matrix Emerald`

---

## ⚡ Quickstart

### 1. Clone & Install
```bash
git clone https://github.com/soumya-shrichandani/DYNAMIC_ISLAND_JARVIS-AI.git
cd DYNAMIC_ISLAND_JARVIS-AI
pip install -r requirements.txt
```

### 2. Run JARVIS Dynamic Island
```bash
python main.py
```
On first launch, a clean **15-second inline Setup** opens right inside the Dynamic Island where you set your name, pick your theme & transparency, test your voice, and optionally add a Gemini API key.

### 3. Create 1-Click Desktop Icon (Recommended)
```bash
python create_shortcut.py
```
Click the **JARVIS** icon on your Desktop — **only the Dynamic Island** launches silently (`pythonw.exe`).

---

## 🗣️ Example Voice & Text Commands

| Category | Examples |
| :--- | :--- |
| **Notifications & Replies** | *"Check notifications"*, *"read my notifications"*, *"what did Rahul send?"*, *"reply to Rahul saying I'll call in 10 mins"*, *"yes, send it"* |
| **System & Power** | *"Volume 40"*, *"mute"*, *"brightness 70"*, *"take a screenshot"*, *"lock screen"* |
| **Apps & Files** | *"Open Chrome"*, *"find resume.pdf"*, *"open downloads"* |
| **Hand Gesture** | *"Activate hand gesture"*, *"stop hand gesture"* |
| **Memory** | *"Remember my favorite editor is VS Code"*, *"what do you remember about me?"* |
| **Research & Diagnostics** | *"Run diagnostics"*, *"weather in Mumbai"*, *"deep research on solid state batteries"* |

---

## 📁 Key Structure

```text
JARVIS/
├── main.py                  # Launches standalone Dynamic Island + Engine + Mobile Bridge
├── create_shortcut.py       # 1-Click Windows Desktop .lnk creator (pythonw.exe)
├── gui/dynamic_island.py    # Morphing 60 FPS Dynamic Island (Deck, Settings, Memory, Setup, Live Pills)
├── gui/theme_engine.py      # 10 live cyber & obsidian glass theme palettes
├── actions/                 # 33 autonomous tools (incl. notifications.py, system_shell.py)
├── core/                    # Engine, LLM Matrix, Local Commander, Voice, STT, Safety Gate, Undo, Memory
├── gesture_v3/              # MediaPipe Hand Gesture & Air-Canvas Workstation
├── dashboard/               # FastAPI + WebSocket Mobile Remote Bridge
├── config/                  # config.json.example & config loader (secrets stay gitignored)
└── assets/screenshots/      # README Dynamic Island screenshots
```

---

## 🔒 Privacy & Git Safety
- Local secrets (`config/config.json`, `config/api_keys.json`, `.env`) and runtime state (`memory/notifications_state.json`, `memory/routines.json`) are excluded by `.gitignore`.
- Windows notifications are read **locally and read-only** — zero external web-login scraping or saved passwords.

---

## 📜 Author & License
Engineered by **Soumya shrichandani**.  
Licensed under the **MIT License** — see [LICENSE](LICENSE) for details.
