# Pomodoro Windows Control

A desktop Pomodoro timer for Windows built with **Python 3 + CustomTkinter + Win32 API**, featuring an obsidian dark theme, a black native Windows title bar, and built-in Windows automation controls.

## Features

### Timer & UI
- **Focus** (default 25 min), **Short Break** (5 min), and **Long Break** (15 min) modes.
- Circular progress ring, cycle indicator dots, and automatic daily statistics.
- **CustomTkinter** dark theme with rounded buttons, modern toggle switches, and a native **black title bar** (`dwmapi.DwmSetWindowAttribute`).
- Floating **Mini Mode** (*always-on-top*) and **Pin** toggle.
- Full-screen **break overlay** with quick Lock Windows and Dismiss buttons.

### Windows Automation Controls
- **When Focus Starts:**
  - Keep Windows awake / prevent screen sleep (`SetThreadExecutionState`).
  - Automatically minimize distracting apps by window title or process keyword (safe: minimizes only, never force-closes).
  - Toggle Play/Pause media (`VK_MEDIA_PLAY_PAUSE`).
- **When Break Starts:**
  - Native **Windows Toast** notification (with balloon tip fallback).
  - Non-blocking chime sound via `winsound`.
  - Full-screen break overlay.
  - Minimize all windows (`Win+D` via `Shell.Application`).
  - Automatically lock Windows (`Win+L` via `LockWorkStation`).
  - Toggle Play/Pause media.
- **After Target Sessions Reached:**
  - None, **Sleep PC**, or **Shutdown PC** (safe 30-second countdown with a **Cancel Shutdown** button).
- **Quick Windows Actions:** Lock screen, Min All, Mute/Unmute audio, and Play/Pause media right from the **Timer** tab.

## Keyboard Shortcuts

| Key | Action |
| :--- | :--- |
| `Space` | Start / Pause timer |
| `R` | Reset current session |
| `S` | Skip to next session |
| `M` | Toggle Mini Mode |
| `Esc` | Dismiss break overlay |

## Requirements & Installation

- **OS:** Windows 10 / 11
- **Python:** 3.10+ (3.12 recommended)

```powershell
git clone https://github.com/nooradn/pomodoro-windows.git
cd pomodoro-windows
pip install -r requirements.txt
```

## How to Run

1. Double-click `run.bat`, **or**
2. Run from PowerShell:
   ```powershell
   python main.py
   ```

## Project Structure

```text
pomodoro-windows/
├── main.py             # CustomTkinter UI, timer engine, config, and daily stats
├── win_control.py      # Windows control module (Win32 ctypes, winsound, PowerShell)
├── run.bat             # Windows launcher (double-click)
├── requirements.txt    # Python dependencies (customtkinter)
├── docs/
│   └── ARCHITECTURE.md # Architecture overview & Win32 API reference
└── README.md
```

## Documentation

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the architecture overview, Win32 APIs used, and the `config.json` schema.
