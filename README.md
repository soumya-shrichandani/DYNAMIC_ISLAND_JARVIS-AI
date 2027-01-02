# ◈ J.A.R.V.I.S. AI — Dynamic Island Edition
### Morphing Desktop Dynamic Island with Visual Guide Mode, Live Voice Dictation, Multi-Step Autonomy, Focus Shield, RAM-Only Web Image Popup & AI Hand-Gesture Canvas
**Made by — Soumya shrichandani**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-00f3ff.svg?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![UI](https://img.shields.io/badge/UI-Dynamic%20Island%20(PyQt6)-00ff88.svg?style=for-the-badge&logo=qt&logoColor=white)](gui/dynamic_island.py)
[![Tools](https://img.shields.io/badge/Autonomous%20Tools-32%20Modules-00d4ff.svg?style=for-the-badge)](core/action_registry.py)
[![Gestures](https://img.shields.io/badge/Gestures-MediaPipe%20Air--Mouse%20%26%20Canvas-ff4da6.svg?style=for-the-badge)](gesture_v3/core/system.py)
[![Themes](https://img.shields.io/badge/Themes-10%20Live%20Palettes%20%2B%20Transparency-bd00ff.svg?style=for-the-badge)](gui/theme_engine.py)
[![Voice](https://img.shields.io/badge/Voice-Edge--TTS%20%2B%2016kHz%20Hybrid%20STT-ffb700.svg?style=for-the-badge)](core/stt_engine.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)

---

## 🎬 DEMO VIDEO OF JARVIS

**I asked JARVIS to build a Car Racing Game — and it built, structured, and launched a playable 2D game completely live!** *(Full uncut 49s auto-playing preview below • Click for 1080p MP4 with audio)*

<p align="center">
  <a href="https://github.com/soumya-shrichandani/DYNAMIC_ISLAND_JARVIS-AI/raw/main/assets/demo/jarvis_car_racing_demo.mp4">
    <img src="https://raw.githubusercontent.com/soumya-shrichandani/DYNAMIC_ISLAND_JARVIS-AI/main/assets/demo/jarvis_car_racing_demo.gif?v=2" alt="DEMO VIDEO OF JARVIS — Car Racing Game Built Live" width="95%" />
  </a>
</p>

<p align="center">
  🔊 <b><a href="https://github.com/soumya-shrichandani/DYNAMIC_ISLAND_JARVIS-AI/raw/main/assets/demo/jarvis_car_racing_demo.mp4">Watch / Download Full 1080p MP4 Demo with Audio (6.7 MB)</a></b>
</p>

---

## ✨ Screenshots

| Compact Dynamic Island | Expanded Command Island |
| :---: | :---: |
| ![Compact Dynamic Island](assets/screenshots/island_compact.png) | ![Expanded Dynamic Island](assets/screenshots/island_expanded.png) |
| **Inline Customize & Settings (10 Live Themes)** | **Voice-Driven AI Canvas + Hand Gestures** |
| ![Dynamic Island Settings](assets/screenshots/island_settings.png) | ![Voice-Driven AI Canvas](assets/screenshots/gesture_canvas.png) |

---

## 🚀 Core Highlights

- **AI Brain First (Online) + Hardcoded Fast Fallback (Offline) (`core/engine.py`, `core/llm_matrix.py`):** When online with an API key, **every** command goes straight to the AI Brain first (up to **12 tool-chaining steps**) so natural language, Hinglish, and compound multi-task requests work without rigid regex hijacking. If offline or unreachable (and zero tools ran), JARVIS falls back cleanly to hardcoded offline basic tasks (`volume`, `brightness`, `lock`, `sleep`, `screenshot`, `time`, `date`, `open/close app`, `hand gesture`, basic math shapes).
- **Honest Multi-Step Verification:** Every tool reports `done`, `failed`, or `unverified` explicitly. The orchestrator grounds real OS user paths (`Home`, `OneDrive\Desktop`, `Pictures`, `Downloads`, `Documents`) and forbids claiming `"all done"` when an executed step actually failed or remained unverified.
- **Standalone Morphing Dynamic Island (`gui/dynamic_island.py`):** Lives cleanly at top-center — Chat Deck, Deep Research Lab, Live Telemetry, Neural Memory, Settings, `LIVE TYPING` dictation pill, and Windows toast alerts all live inside one obsidian pill.
- **Visual Guide Mode (`gui/guide_overlay.py`):** Transparent, click-through PyQt6 overlay that draws an animated glowing bounding box, corner brackets, directional arrow, and step callout directly on top of any app **without clicking or stealing focus** — ideal for learning new software or walking through risky settings step by step.
- **Live Voice Dictation (`core/dictation.py`):** Streams finalized speech chunks straight into whatever text box you have focused as you talk, with smart spacing/capitalization, spoken punctuation & editing commands, password-field refusal, Dynamic Island self-focus protection, and instant `Esc × 2` stop.
- **Single-Command Multi-Step Autonomy (`core/auto_driver.py`):** Completes complex UI tasks in one instruction (`Observe → Plan → Act → Verify`, default `max_steps=8`, cap `12`) preferring exact Windows UI Automation elements before falling back to masked DPI-aware vision grounding, with stuck-loop abort and `pyautogui.FAILSAFE = True`.
- **Global `Alt + Q` Speech Kill Switch + `Esc × 2` Emergency Abort (`core/kill_switch.py`):** Press **`Alt + Q`** (or `Pause/Break`, or say `"stop speaking"` / `"chup"`) anytime to instantly silence JARVIS mid-sentence without disturbing your timers or workspace. Double-tap **`Escape`** (`Esc × 2` within `0.45s`) to immediately abort autonomous tasks, live dictation, visual guide highlights, image popups, and active speech from anywhere on Windows.
- **Zero-API-Key Web Image & Structure Popup (`actions/image_popup.py`, `gui/image_popup.py`):** Streams any molecular structure (e.g. `"XeO2F2 ka structure dikha"`), study diagram, or photo straight from the web into RAM (zero disk downloads, zero extra API key) inside a draggable, zoomable, browsable JARVIS glass card.
- **Focus Shield & Live Dynamic Island Countdown (`core/focus_shield.py`, `actions/focus_shield.py`):** Start timed focus/study blocks (`"50 minute study mode"`) with a live `⏱ MM:SS` countdown pill and progress underline right inside the compact Dynamic Island, gentle distraction window minimizing, quieted non-urgent popups, and session summary at completion.
- **One-Word Custom Workflows (`core/workflows.py`, `actions/workflows.py`):** Say `"study mode"`, `"coding mode"`, `"gaming mode"`, or `"chill mode"` — or teach JARVIS your own multi-step routine once (*"Whenever I say morning prep, open Chrome, set volume 40%, start focus"*) and trigger every step with one phrase online or offline.
- **Startup News & Morning Briefing Opt-Out:** Toggle automatic startup world-news briefings off/on anytime via **Settings → `Startup news briefing`** (off by default) or voice (`"turn off startup news"` / `"subah ki khabre band kar"`).
- **AI Hand Gesture Workstation + Voice-Driven Canvas Drawing (`gesture_v3/`, `actions/canvas_draw.py`):** Isolated MediaPipe optical air-mouse and transparent desktop overlay canvas. Open the canvas by voice, ask JARVIS to sketch math shapes (0 ms instant!) or custom AI vector drawings, and keep drawing/erasing right over them with your hand.
- **16 kHz DSP Hybrid STT (`core/stt_engine.py`):** DC offset removal, 85 Hz Butterworth high-pass filter, silence gate, capped 8× auto-gain, HTTP keep-alive Google STT with `show_all` confidence selection, plus optional Gemini Flash-Lite rescue for Hinglish and quiet Bluetooth headsets (`stt_mode`: `"auto"`, `"google"`, `"gemini"`).
- **Element-First Screen Clicking (`actions/screen_vision.py`, `core/screenview.py`, `core/screenact.py`):** Matches real Windows UIA controls first (skipping disabled, off-screen, or covered widgets and refusing password boxes), with DPI-aware, HUD-masked Gemini `box_2d` grounding fallback.
- **10 Live Themes & Glass Transparency:** Switch themes and adjust opacity (`45%`–`100%`) live without restarting.
- **Native Windows Notifications & Live Pills:** Read-only WAL-aware Action Center SQLite reader, OTP masking across titles/senders/bodies/clipboard, and live volume/mute/battery/clipboard pills.
- **Authenticated Mobile Dashboard (`dashboard/server.py`):** FastAPI + WebSocket bridge bound to `127.0.0.1:8080` by default with auto-generated CSPRNG token and strict origin/CORS checks.

---

## 🖐️ Hand Gesture Workstation — Complete Guide

JARVIS includes a dedicated, low-latency optical hand-tracking workstation (`gesture_v3/`) powered by **MediaPipe Hands**, a `OneEuroFilter` + `dt`-aware `PhysicsCursor`, palm-size scale-invariant thresholds, and a 64-bit safe transparent Win32 drawing overlay. It runs in an isolated child process (`gesture_runner.py`) with a local authenticated loopback IPC bridge (`gesture_v3/ipc.py`) so JARVIS voice commands can control it live.

### How to Activate

| Method | Command / Action | Result |
| :--- | :--- | :--- |
| **Voice / Text (Air-Mouse)** | `"Activate hand gesture"` / `"Start hand gesture"` / `"Turn on hand gesture"` | Launches webcam tracking in **Mouse Mode** |
| **Voice / Text (Direct Canvas)** | `"Open canvas"` / `"Canvas mode"` / `"Hand gesture canvas"` / `"Canvas chalu kar"` | Auto-starts tracker (if needed) and opens **Canvas Overlay** |
| **Voice / Text (Canvas + Sketch)** | `"Draw a benzene ring on canvas"` / `"Hand gesture mein canvas chalu karke star draw kar"` | Opens Canvas Overlay, sketches neon vector strokes live, keeps hand tracking active |
| **Voice / Text (Switch / Stop)** | `"Toggle hand gesture"` / `"Hand gesture status"` / `"Stop hand gesture"` | Switches, inspects current mode, or cleanly exits |
| **Dynamic Island UI** | Click the **Hand Gesture** quick action button inside the expanded island | Toggles the Hand Gesture Workstation |
| **Standalone CLI** | `python gesture_runner.py` | Runs the workstation directly without the main Dynamic Island UI |

**Camera & Active Zone Specs:**
- Opens webcam index `0` automatically and falls back to index `1` if unavailable.
- Captures at **1280 × 720 MJPG**, target **30 FPS**, 1-frame buffer for minimal latency.
- Uses **10% edge margins** (`CANVAS_MARGIN_X = 0.10`, `CANVAS_MARGIN_Y = 0.10`) so moving your hand inside the central **80%** of the frame reaches every corner of your monitor comfortably.

### Mode Flow

```mermaid
flowchart LR
    M["MOUSE MODE (Default)"] -- "Rock Sign (0.8s hold) OR Voice: 'Open canvas'" --> C["CANVAS OVERLAY MODE"]
    C -- "Rock Sign (0.8s hold) OR Voice: 'Mouse mode'" --> M
    M -- "Thumbs-Up (0.45s hold)" --> S["SLEEP MODE"]
    C -- "Thumbs-Up (0.45s hold)" --> S
    S -- "Thumbs-Up (0.45s hold) OR Voice command" --> M
```

### Global Controls (Work in Mouse & Canvas Modes)

| Gesture | Hand Pose | Timing / Cooldown | Action |
| :--- | :--- | :--- | :--- |
| **Thumbs-Up** | Thumb extended upward; index, middle, ring curled; pinky down | Hold `0.45s` • Cooldown `0.80s` | Toggle **Sleep / Wake** (pauses all clicks, drags & drawing safely) |
| **Rock Sign** 🤘 | Index + pinky extended; middle & ring curled | Hold `0.80s` • Cooldown `1.50s` | Toggle **Desktop Canvas Overlay ON/OFF** *(disabled while Color Wheel is open)* |

### Air-Mouse Mode Gestures (Default)

| Gesture | Hand Pose | Notes / Protection | Action |
| :--- | :--- | :--- | :--- |
| **Open Palm** 🖐️ | All 5 fingers extended | Smoothed by `OneEuroFilter` + `PhysicsCursor` | Move mouse cursor |
| **Index + Thumb Pinch** 🤏 | Thumb tip touches index tip | Confidence hysteresis `>= 0.80`, velocity-gated, cooldown `0.40s` | **Left Click** |
| **Middle + Thumb Pinch** | Thumb tip touches middle tip | Confidence hysteresis `>= 0.80`, velocity-gated, cooldown `0.40s` | **Right Click** |
| **Peace Sign** ✌️ | Index + middle extended; ring & pinky curled | Move hand up or down vertically | **Vertical Scroll** |
| **Closed Fist** ✊ | All 4 fingers curled, thumb tucked | Latched toggle, cooldown `1.00s` (auto-releases on hand loss / mode switch / exit) | **Toggle Left-Click Drag ON/OFF** |

### Transparent Canvas Overlay Mode Gestures

Everything draws onto a transparent, topmost, click-through desktop layer directly over your open apps!

| Gesture | Hand Pose | Precision / Timing | Action |
| :--- | :--- | :--- | :--- |
| **1 Finger** ☝️ | Index extended only | 2-frame hysteresis, neon spline (`LINE_WIDTH = 6`, default `#00FFFF`) | **Draw** continuous smooth curve |
| **2 Fingers (Peace)** ✌️ | Index + middle extended | Pen lifted, gold-accented crosshair | **Hover** reticle (reposition without drawing) |
| **3 Fingers** | Index + middle + ring extended; pinky curled | Eraser ring `30 px` radius (works on both hand strokes & JARVIS strokes!) | **Erase** strokes underneath |
| **Call Sign** 🤙 | Thumb up + pinky extended; index/middle/ring curled | Hold `0.35s` to open; hover slice for `0.30s` to lock (`55 px`–`185 px` ring); Fist or Rock closes | Open **Radial Color Wheel** |
| **Closed Fist** ✊ | All 4 fingers curled, thumb tucked | `8` confirmation frames + continuous `0.80s` hold (progress bar shown) | **Clear Entire Canvas** |

### Radial Color Wheel & Keyboard Shortcuts *(when the OpenCV preview window is focused)*

| Key | Color / Action | Hex / Output |
| :---: | :--- | :--- |
| `1` | **JARVIS Cyan** *(default)* | `#00FFFF` |
| `2` | **Stark Red** | `#FF2A2A` |
| `3` | **Iron Gold** | `#FFD700` |
| `4` | **Matrix Green** | `#00FF66` |
| `5` | **Hologram Purple** | `#BF00FF` |
| `C` | Clear entire canvas *(Canvas mode)* | Removes all drawn strokes |
| `S` | Save canvas screenshot *(Canvas mode)* | `drawings/gesture_canvas_YYYYMMDD_HHMMSS.png` |
| `Esc` | Close Color Wheel *(if open)*, otherwise quit | Releases drag, camera & tracker cleanly |
| `Q` | Quit workstation | Releases drag, camera & tracker cleanly |

### Hand-Gesture Safety & Troubleshooting

- **Emergency Exit:** Slamming the cursor into a screen corner triggers `pyautogui.FAILSAFE = True`, immediately releasing any active drag and stopping the workstation.
- **Hand Loss / Disconnect:** Losing your hand automatically releases active drags and resets smoothing buffers. After `30` consecutive camera read errors, the loop exits cleanly via `try/finally`.
- **Lighting & Framing Tips:** Keep your face/chest evenly lit (avoid strong backlighting behind your hand), stay ~50–80 cm from the webcam, and keep your hand inside the central 80% zone.
- **Pinch Not Clicking?** Hold your wrist steady for ~0.2s while pinching — the velocity gate intentionally ignores accidental pinches during fast hand sweeps.
- **No Webcam Found?** Ensure no other app (Zoom/Meet/Camera app) holds the webcam; JARVIS tries index `0` then `1`.

---

## 🎨 Voice-Driven Canvas Drawing (`actions/canvas_draw.py`)

Tell JARVIS to draw anything straight onto the transparent hand-gesture canvas — it automatically launches the overlay (if closed), switches into Canvas mode, and renders glowing vector strokes in real time. Because every JARVIS-drawn stroke uses the same `"drawing"` tag and stroke tracker as manual drawing, **you can annotate or erase over JARVIS's drawing with your hand immediately afterward**.

- **Hybrid Canvas Drawing (Instant Math + Live AI Art):**
  - **20 Instant 0 ms Math Primitives** *(exact geometric formulas, works offline too):* `circle` / `ring` / `ball`, `square` / `box`, `rectangle`, `triangle`, `diamond` / `rhombus`, `pentagon`, `hexagon`, `benzene`, `star`, `heart`, `arrow`, `infinity`, `spiral`, `house` / `home`, `smiley` / `smile` / `happy face`, `axes` / `graph` / `coordinate` / `xy`, `grid`, `check` / `tick`, `sun`, and `line`.
  - **Custom AI Vector Sketches** *(generated live by Gemini, no hardcoding!):* Ask for anything custom (e.g., `"Draw a rocket on canvas"`, `"Draw an Iron Man helmet"`, `"Sketch a cat"`). Fast `gemini-3.5-flash-lite` runs first with `thinking_budget=0` fallback, clamping normalized `[0..1000]` strokes to `[40..960, 60..940]` (max 30 strokes, 80 points per stroke).
  - **True 1:1 Proportions:** `DesktopOverlay.draw_normalized_strokes()` uses uniform centered square scaling (`min(width, height) * 0.80`) with crisp corners (`smooth=False` by default) so circles, hexagons, and benzene rings never stretch into ovals on 16:9 screens.
- **Color Words Supported:** `cyan`, `blue`, `red`, `gold`, `yellow`, `green`, `emerald`, `purple`, `violet`, `pink`, `orange`, `white`, or any `#RRGGBB` hex code.
- **Example Commands:**
  - `"Open canvas"` / `"Canvas chalu kar"`
  - `"Draw a golden star on canvas"`
  - `"Hand gesture mein canvas chalu karke benzene ring draw kar"`
  - `"Clear canvas"` / `"Canvas saaf kar"`
  - `"Save canvas"` / `"Save drawing"`
  - `"Switch to mouse mode"` *(via LLM tool call `hand_gesture(action='mouse')`)*

---

## 🧭 Visual Guide Mode (Highlight Without Clicking)

When you want to learn a new app or check where a risky setting lives, JARVIS draws an animated glowing box, corner brackets, curved directional arrow, and obsidian callout label right on your screen — **without ever clicking or stealing focus**.

- **Single Element Highlight:**
  - `"Show me where the Export button is"`
  - `"Highlight the Wi-Fi icon"`
  - `"Guide me to Settings"`
  - `"Kaha click karu Downloads"` / `"Dikha Save button kaha hai"`
- **Multi-Step Visual Walkthrough:**
  - Ask naturally, e.g., `"Walk me through turning on Night Light step by step without clicking"` (triggers `screen_interact(action='guide_steps')`). After highlighting each step, JARVIS waits up to `14s` for you to advance the screen before moving to the next step.
- **Dismiss Anytime:** `"Clear guide"`, `"Hide highlight"`, `"Guide hatao"`, or tap **`Esc × 2`**.

---

## 🎙️ Live Voice Dictation (Real-Time Typing)

Turn any text box (VS Code, Notepad, Word, WhatsApp Web, email composer) into a live voice pad. While active, `STTEngine` switches to tight chunking (`pause_threshold = 0.35s`, `phrase_time_limit = 3.2s`) and the Dynamic Island shows a persistent **`LIVE TYPING`** pill with a quick **Stop** button.

- **Start Phrases:** `"Start dictation"`, `"Dictation mode"`, `"Live typing"`, `"Start typing"`, `"Voice typing"`, `"Jo bolu likh de"`, `"Likhna shuru kar"`
- **Stop Phrases:** `"Stop dictation"`, `"Stop typing"`, `"Dictation off"`, `"Exit dictation"`, `"Dictation band karo"`, `"Likhna band karo"`, `"Bas itna hi"` *(or tap **`Esc × 2`** / click **Stop** on the island)*
- **Built-In Safety:** Refuses to type into OS-protected password fields and refuses to type into the Dynamic Island itself.

### Voice Punctuation & Editing Commands

| Say This | What Happens |
| :--- | :--- |
| `"comma"` / `"full stop"` / `"period"` / `"question mark"` / `"exclamation mark"` | Types `,` / `.` / `.` / `?` / `!` *(also works inline inside sentences!)* |
| `"colon"` / `"semicolon"` / `"dash"` / `"hyphen"` / `"open bracket"` / `"close bracket"` | Types `:` / `;` / ` -` / `-` / ` (` / `)` |
| `"new line"` / `"next line"` / `"enter"` / `"new paragraph"` | Presses Enter once (or twice for paragraph) & capitalizes next sentence |
| `"backspace"` / `"delete last word"` / `"scratch that"` | Deletes last character or word (`Ctrl+Backspace`) |
| `"undo"` / `"select all"` / `"clear line"` / `"tab"` / `"space"` | Runs `Ctrl+Z` / `Ctrl+A` / clears current line / `Tab` / `Space` |

---

## 🤖 Single-Command Multi-Step Autonomy & Global `Esc × 2` Kill Switch

Give JARVIS one high-level UI goal instead of micro-managing every click:
- e.g., `"Open Notepad, write my meeting checklist, and save it on Desktop"` (invokes `screen_interact(action='auto_task')` or chains up to 8 tool steps in `llm_matrix.py`).
- **How it stays safe & reliable:**
  - Bounded `Observe → Plan → Act → Verify` loop (`max_steps = 8` default, hard cap `12`).
  - Prefers exact Windows UI Automation `element_id` over vision `box_2d` coordinates.
  - Detects unchanged repeated actions (stuck-loop protection) and stops cleanly instead of clicking forever.
  - `pyautogui.FAILSAFE = True` stays enabled at all times.
- **Instant Global Abort — Tap `Escape` Twice (`Esc × 2`):**
  Polls `GetAsyncKeyState(VK_ESCAPE)` at 40 Hz (`0.45s` double-tap window, `0.60s` cooldown). One double-tap immediately stops:
  1. Active multi-step autonomous tasks (`auto_driver`)
  2. Live voice dictation (`GLOBAL_DICTATION`)
  3. Any active Visual Guide overlay (`GuideOverlay`)
  4. Active speech synthesis (`GLOBAL_VOICE`)
  — and flashes a `"Stopped (Esc×2)"` toast alert on the Dynamic Island. You can also say `"stop task"`, `"cancel task"`, or `"abort"`.

---

## 🎛️ Expanded Dynamic Island Command Deck (`3 × 6` Quick Grid)

Click the Compact Island pill (or press **`Alt + Space`** / right-click menu) to morph into the **Expanded Command Island**, featuring **Explain Screen**, **Snip & Explain**, and **18 one-click quick actions**:

| Row | Actions & Controls |
| :--- | :--- |
| **System & Vision** | **`🔔 Alerts`** • **`🖐 Gesture`** *(Air-Mouse / Canvas)* • **`👁 Screen`** *(UIA + Vision)* • **`📷 Cam`** • **`⚡ Diag`** • **`↩ Undo`** |
| **Workstation & Config** | **`📰 Brief`** • **`🔬 Lab`** *(Deep Research)* • **`📊 Stats`** *(Telemetry)* • **`🧠 Memory`** • **`⚙ Settings`** • **`📌 Shortcut`** |
| **Focus, Modes & Media** | **`⏱ Focus`** *(15m / 25m / 50m / 90m / Custom timer)* • **`🎯 Modes`** *(Study, Coding, Gaming, Chill & saved workflows)* • **`🖼 Image`** *(RAM-only photo/molecule popup)* • **`📖 Guide`** *(Visual Guide pointer)* • **`✍ Dictate`** *(Live voice typing)* • **`🔇 Quiet`** *(Instant speech kill switch)* |

---

## 🖼️ Web Image & Molecular Structure Popup (RAM-Only • Zero API Key)

Instead of trying to draw complex molecules or photos freehand, ask JARVIS for any photo, diagram, car, landmark, or chemical structure:
- **Voice / Hinglish Examples:**
  - `"Show structure of XeO2F2"` / `"XeO2F2 ka structure dikha"`
  - `"Show me photo of Lamborghini"` / `"Iron Man ki photo dikha"`
  - `"Human heart diagram dikhao"`
- **How It Works (`actions/image_popup.py`, `gui/image_popup.py`):**
  - Searches the web without any extra image API key, filters out `.svg`/`.ico`/`.tiff`, verifies magic header bytes, and streams bytes **strictly in RAM** via SSRF-safe HTTP (`core/safe_http.py`, `5 MB` cap) — **zero clutter files saved to your disk**.
  - Renders inside a draggable obsidian glass popup with **previous/next arrows (`←` / `→`)**, clickable source label, zoom-safe preview, and instant **`Esc`** / **`Esc × 2`** close.

---

## 🛡️ Focus Shield, Countdown Pill & Quiet Startup

- **Focus Shield (`core/focus_shield.py`, `actions/focus_shield.py`):**
  - Start via the **`⏱ Focus`** menu (`15m`, `25m`, `50m Study`, `90m Coding`, or **Custom 1–240m**) or naturally by voice (`"50 minute padhai mode"`, `"start 30 min focus"`, `"extend focus 10 min"`, `"stop focus"`).
  - Compact Dynamic Island morphs into a live glowing **`⏱ MM:SS • Focus`** badge with a real-time progress bar, gently minimizes non-active distractor windows, quiets non-critical alerts during the block, and announces your session summary when done.
- **Quiet Startup Option (`routines.startup_briefing`):**
  - Automatic startup world-news briefings are **OFF by default** so JARVIS starts quietly. Toggle anytime from **Settings → `Startup news briefing`** or say `"turn off startup news"` / `"enable morning briefing"`.

---

## ⚡ One-Word Custom Workflows & Persistent Routines

Chain multiple tools under one memorable trigger phrase — works both **online** and in **offline fallback**:
- **Built-in Modes (`core/workflows.py`):**
  - **`Study Mode` (`padhai mode`)**: Sets volume to `35%` + starts a `45m` Study Focus Shield.
  - **`Coding Mode`**: Opens VS Code + sets volume to `30%` + starts a `60m` Coding Focus Shield.
  - **`Gaming Mode`**: Sets volume `75%` + brightness `90%`.
  - **`Chill Mode`**: Stops Focus Shield + sets brightness `65%`, volume `45%`.
- **Teach Your Own Forever:** Click **`🎯 Modes → ➕ Teach New Custom Mode...`** or simply tell JARVIS:
  > *"Whenever I say exam mode, open Chrome and start 45 minute focus mode."*
  Saved persistently to `memory/workflows.json` (git-ignored) and runnable anytime with one click or one word!

---

## 🔇 Instant Speech Kill Switch (`Alt + Q`)

- Press **`Alt + Q`** (or **`Pause/Break`**), click **`🔇 Quiet`**, click **`🔇 Stop`** on the speaking banner, or say **`"chup"`** / **`"stop speaking"`** to cut JARVIS TTS off mid-sentence immediately — without cancelling running Focus Shield timers or background work.

---

## 💻 System Requirements & Footprint

| Metric | Details |
| :--- | :--- |
| **Repo Footprint (excl. `.git`)** | **`16.69 MB`** Python source & UI assets (`93` Python files, `32` autonomous tools) + **`11.83 MB`** demo GIF/MP4 (**`28.52 MB`** total) |
| **RAM Usage Strategy** | Web image previews stream strictly into RAM (`5 MB` safety cap) with zero disk downloads; audio/TTS playback cleans up automatically |
| **Minimum Hardware** | Windows 10/11 (64-bit), Python 3.10–3.13, Dual-Core CPU, `4 GB` RAM, Microphone *(Webcam optional for gestures)* |
| **Recommended Hardware** | Intel i5 / Ryzen 5+, `8 GB+` RAM, `720p` Webcam *(smooth 30 FPS MediaPipe Air-Mouse & Canvas)* |

---

## ⚡ Quickstart

### 1. Clone & Install
```bash
git clone https://github.com/soumya-shrichandani/DYNAMIC_ISLAND_JARVIS-AI.git
cd DYNAMIC_ISLAND_JARVIS-AI
pip install -r requirements.txt
```
*(Optional Playwright browser automation: `pip install playwright && playwright install chromium`)*

### 2. Launch
```bash
python main.py
```
On Windows you can also:
- Double-click **`run.bat`** or run **`.\run.ps1`** (venv-aware, CWD-safe)
- Launch the interactive diagnostics & architecture CLI hub: **`python readme.py`**
- Pin a silent desktop icon: **`python create_shortcut.py`**
- Launch only the hand gesture workstation: **`python gesture_runner.py`**

### 3. First-Run API Setup
Open the **Dynamic Island → Settings** tab to enter your Gemini API key (and optional OpenAI / Groq / DeepSeek / Anthropic fallback keys). Your settings save atomically to `config/config.json` (git-ignored).

---

## ⚙️ Configuration Reference (`config/config.json`)

```json
{
  "voice": {
    "audio_input_device": "Microphone Array",
    "stt_mode": "auto",
    "stt_language": "en-IN",
    "stt_gemini_fallback": true
  },
  "island": {
    "opacity": 0.94,
    "size_preset": "normal",
    "border_glow": true,
    "show_clock": true,
    "show_waveform": true,
    "detect_volume": true,
    "detect_battery": true,
    "detect_clipboard": true
  },
  "notifications": {
    "enabled": true,
    "announce_on_startup": true,
    "live_toast_alerts": true,
    "live_voice_alerts": false,
    "privacy_hide_otp": true
  },
  "routines": {
    "startup_briefing": false
  },
  "dashboard": {
    "host": "127.0.0.1",
    "port": 8080
  },
  "system": {
    "require_confirmations": false
  }
}
```
> **Note:** Set `dashboard.host` to `"0.0.0.0"` only if you intentionally want mobile control over your trusted local Wi-Fi, then open the tokenized URL printed in the startup console.

---

## 📁 Project Architecture

```text
DYNAMIC_ISLAND_JARVIS-AI/
├── main.py                      # Dynamic Island entrypoint + dashboard + clean shutdown
├── readme.py                    # CLI diagnostics, mic probe & architecture hub
├── create_shortcut.py           # Env-var-safe Windows Desktop shortcut creator
├── gesture_runner.py            # Isolated MediaPipe hand-gesture launcher
├── run.bat / run.ps1            # Venv-aware Windows launchers
├── pyproject.toml               # Canonical PEP 621 packaging & dependencies
├── requirements.txt             # Runtime Python requirements
├── assets/
│   ├── demo/                    # Live Car Racing Game demo video & poster
│   └── screenshots/             # README & UI showcase screenshots
├── gui/
│   ├── dynamic_island.py        # Morphing obsidian Dynamic Island (all inline views & pills)
│   ├── guide_overlay.py         # Click-through animated Visual Guide box + arrow overlay
│   ├── image_popup.py           # Floating obsidian glass web image & structure popup (RAM-only)
│   ├── snip_overlay.py          # Interactive region snip-to-explain overlay
│   └── theme_engine.py          # 10 live color palettes & color helpers
├── core/
│   ├── engine.py                # Central orchestrator (AI-first dispatch, focus, kill-switch)
│   ├── auto_driver.py           # Single-command multi-step Observe→Plan→Act→Verify loop
│   ├── dictation.py             # Real-time chunked live voice typing & edit commands
│   ├── focus_shield.py          # Timed distraction shield + Dynamic Island countdown engine
│   ├── workflows.py             # Built-in & user-taught one-word multi-step workflows
│   ├── kill_switch.py           # Global 40 Hz Alt+Q speech kill & Esc×2 abort switches
│   ├── llm_matrix.py            # Gemini ladder + OpenAI/Groq/DeepSeek/Ollama/LM Studio
│   ├── local_commander.py       # Zero-latency offline command fallback
│   ├── stt_engine.py            # 16 kHz DSP hybrid Google + Gemini Flash-Lite STT
│   ├── voice_engine.py          # Edge-TTS playback & lip/viseme level callbacks
│   ├── wake_word.py             # Standby / awake gating ('Hey Jarvis')
│   ├── screenview.py            # Windows UIA element tree + DPI-aware capture
│   ├── screenact.py             # Protected-field-safe SendInput/click/type/scroll executor
│   ├── action_registry.py       # Dynamic tool discovery & schema registry (32 tools)
│   ├── atomic_io.py / safe_http.py / safety_gate.py / undo_system.py
│   ├── memory_matrix.py / audio_manager.py / appidentity.py / code_checks.py
│   └── routines/                # Scheduled reminders & check-in engine
├── actions/
│   ├── canvas_draw.py           # 0 ms math primitives + Gemini AI vector polyline generator
│   ├── focus_shield.py          # Focus Shield timer & distraction guard tool
│   ├── hand_gesture.py          # Supervisor + IPC bridge for gesture_runner.py
│   ├── image_popup.py           # Zero-API-key in-memory web image & structure streamer
│   ├── screen_vision.py         # UIA + masked Vision clicking, guide, auto_task & dictation
│   ├── workflows.py             # Save, list, run & delete one-word custom workflows
│   └── ... (25 more focused OS, web, dev, file, media, notification & telemetry modules)
├── gesture_v3/
│   ├── config.py                # All gesture timings, colors, margins & physics constants
│   ├── ipc.py                   # Authenticated 127.0.0.1 ephemeral JSON-line IPC server/client
│   ├── core/system.py           # Main webcam loop, state machine & live IPC command pump
│   ├── intent/classifier.py     # Palm-scaled, hysteresis-gated gesture classifier
│   ├── control/mouse_physics.py # dt-aware accelerated air-mouse cursor
│   ├── perception/              # MediaPipe tracker, OneEuroFilter, AdaptiveSmoother
│   ├── drawing/desktop_overlay.py # Transparent Win32 neon spline + AI vector canvas
│   └── ui/hud.py                # Cyber-skeleton preview HUD
├── dashboard/                   # Authenticated FastAPI + WebSocket mobile bridge
├── config/                      # config.json.example & locked atomic config loader
├── memory/                      # Thread-safe bridges to GLOBAL_MEMORY
└── plugins/                     # Drop-in user plugin directory
```

---

## 🔒 Security & Privacy

- `config/config.json`, `config/api_keys.json`, `.env`, `config/temp/`, `drawings/`, `intruders/`, `reports/*.md`, `memory/routines.json`, `memory/workflows.json`, and `memory/notifications_state.json` are excluded via `.gitignore`.
- Web fetches & streamed RAM image previews (`actions/image_popup.py`) run through `core/safe_http.py`, blocking `file://`, loopback (`localhost`, `127.0.0.1`), link-local metadata IPs, and unsafe redirects.
- Both `dashboard/server.py` and `gesture_v3/ipc.py` bind to `127.0.0.1` with auto-generated CSPRNG tokens verified via constant-time comparison (`secrets.compare_digest`).
- Config, memory, and IPC descriptor files are written atomically (`fsync` + `os.replace`) under thread locks.
- Notifications, web snippets, screen text, and shell outputs are isolated as untrusted data (`<<<UNTRUSTED>>>`).
- Password fields and the Dynamic Island window are explicitly protected from automated typing and live dictation.

---

## 📜 Author & License

Engineered by **Soumya shrichandani**.  
Licensed under the **MIT License** — see [LICENSE](LICENSE) for details.
