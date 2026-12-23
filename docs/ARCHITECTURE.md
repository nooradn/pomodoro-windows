# Arsitektur & Dokumentasi Teknis

## Gambaran Umum

Aplikasi ini dibagi menjadi dua modul utama:

- **`main.py`** — Mengelola siklus timer Pomodoro, antarmuka desktop berbasis **CustomTkinter**, mode mini, overlay istirahat layar penuh, pintasan keyboard, serta persistensi konfigurasi dan statistik harian di `config.json`.
- **`win_control.py`** — Membungkus seluruh interaksi sistem operasi Windows menggunakan standard library Python (`ctypes`, `winsound`, `subprocess`) sehingga tidak memerlukan `pywin32` atau library native eksternal.

## Win32 API & Mekanisme Kontrol

| Fungsi (`win_control.py`) | API / Mekanisme Windows |
| :--- | :--- |
| `lock_workstation()` | `user32.LockWorkStation()` |
| `minimize_all_windows()` | COM `Shell.Application.MinimizeAll()` via PowerShell |
| `prevent_sleep(enable)` | `kernel32.SetThreadExecutionState()` (`ES_CONTINUOUS`, `ES_SYSTEM_REQUIRED`, `ES_DISPLAY_REQUIRED`) |
| `sleep_pc()` | `powrprof.SetSuspendState(0, 1, 0)` |
| `shutdown_pc(delay_sec)` | `shutdown /s /t <delay>` |
| `cancel_shutdown()` | `shutdown /a` |
| `toggle_mute()` | `user32.keybd_event(VK_VOLUME_MUTE)` |
| `media_play_pause()` | `user32.keybd_event(VK_MEDIA_PLAY_PAUSE)` |
| `minimize_distracting_apps(keywords)` | `user32.EnumWindows` + `QueryFullProcessImageNameW` + `ShowWindow(SW_MINIMIZE)` |
| `get_active_window_title()` | `user32.GetForegroundWindow` + `GetWindowTextW` |
| `set_dark_title_bar(hwnd, bg, text)` | `dwmapi.DwmSetWindowAttribute` (attr `20`/`19` dark mode, `35` caption color, `36` text color) |
| `send_toast(title, message)` | WinRT `ToastNotificationManager` via PowerShell (fallback `NotifyIcon` balloon tip) |
| `play_chime(kind)` | `winsound.Beep()` pada background daemon thread |

## Skema `config.json`

File `config.json` dibuat otomatis saat aplikasi menyimpan pengaturan atau statistik dan diabaikan oleh `.gitignore`.

```json
{
  "focus_minutes": 25,
  "short_break_minutes": 5,
  "long_break_minutes": 15,
  "sessions_before_long_break": 4,
  "target_sessions": 4,
  "auto_start_next": false,
  "always_on_top": false,
  "on_focus_keep_awake": true,
  "on_focus_minimize_distractions": false,
  "on_focus_pause_media": false,
  "distraction_keywords": "steam, discord, netflix, tiktok, instagram, twitter, reddit",
  "on_break_toast": true,
  "on_break_sound": true,
  "on_break_overlay": true,
  "on_break_minimize_all": false,
  "on_break_lock_windows": false,
  "on_break_pause_media": false,
  "after_target_action": "none",
  "shutdown_delay_seconds": 30,
  "stats_date": "YYYY-MM-DD",
  "completed_focus_today": 0,
  "total_focus_minutes_today": 0
}
```
