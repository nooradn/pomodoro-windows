"""Windows OS control utilities using pure Python stdlib (ctypes, winsound, subprocess)."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import subprocess
import threading
import winsound
from typing import Callable, List

# Windows virtual key codes
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_PLAY_PAUSE = 0xB3
KEYEVENTF_KEYUP = 0x0002

# ShowWindow commands
SW_MINIMIZE = 6
SW_RESTORE = 9

# SetThreadExecutionState flags
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
powrprof = ctypes.windll.powrprof
dwmapi = ctypes.windll.dwmapi

# Configure callback type for EnumWindows
EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def _send_vk(vk_code: int) -> None:
    """Send a virtual key press and release."""
    user32.keybd_event(vk_code, 0, 0, 0)
    user32.keybd_event(vk_code, 0, KEYEVENTF_KEYUP, 0)


def toggle_mute() -> bool:
    """Toggle Windows system audio mute."""
    try:
        _send_vk(VK_VOLUME_MUTE)
        return True
    except Exception:
        return False


def media_play_pause() -> bool:
    """Send global media Play/Pause key."""
    try:
        _send_vk(VK_MEDIA_PLAY_PAUSE)
        return True
    except Exception:
        return False


def lock_workstation() -> bool:
    """Lock the Windows workstation (equivalent to Win+L)."""
    try:
        return bool(user32.LockWorkStation())
    except Exception:
        return False


def minimize_all_windows() -> bool:
    """Minimize all open windows using Shell.Application COM via PowerShell."""
    try:
        cmd = "(New-Object -ComObject Shell.Application).MinimizeAll()"
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", cmd],
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return True
    except Exception:
        return False


def prevent_sleep(enable: bool) -> bool:
    """Prevent or allow Windows sleep/display turn-off while running."""
    try:
        if enable:
            flags = ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
        else:
            flags = ES_CONTINUOUS
        return bool(kernel32.SetThreadExecutionState(flags))
    except Exception:
        return False


def sleep_pc() -> bool:
    """Put the Windows PC to sleep."""
    try:
        return bool(powrprof.SetSuspendState(0, 1, 0))
    except Exception:
        return False


def shutdown_pc(delay_sec: int = 30) -> bool:
    """Schedule a Windows shutdown with a safe countdown delay."""
    try:
        delay = max(10, int(delay_sec))
        subprocess.Popen(
            [
                "shutdown",
                "/s",
                "/t",
                str(delay),
                "/c",
                f"Pomodoro complete! PC will shut down in {delay} seconds. Cancel it in the app if you want to continue.",
            ],
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return True
    except Exception:
        return False


def cancel_shutdown() -> bool:
    """Cancel a previously scheduled Windows shutdown."""
    try:
        result = subprocess.run(
            ["shutdown", "/a"],
            creationflags=subprocess.CREATE_NO_WINDOW,
            capture_output=True,
            text=True,
        )
        return result.returncode == 0
    except Exception:
        return False


def get_active_window_title() -> str:
    """Return the title of the currently focused Windows window."""
    try:
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ""
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        return buffer.value.strip()
    except Exception:
        return ""


def _get_process_name_from_hwnd(hwnd: int) -> str:
    """Best-effort lowercase executable basename for a window handle."""
    try:
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return ""
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if not handle:
            return ""
        try:
            buf_len = wintypes.DWORD(260)
            buf = ctypes.create_unicode_buffer(260)
            if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(buf_len)):
                path = buf.value
                return path.rsplit("\\", 1)[-1].lower()
        finally:
            kernel32.CloseHandle(handle)
    except Exception:
        pass
    return ""


def minimize_distracting_apps(keywords: List[str], own_hwnd: int | None = None) -> int:
    """Minimize visible windows whose title or process name matches any keyword.

    Returns the number of windows minimized.
    """
    cleaned = [k.strip().lower() for k in keywords if k and k.strip()]
    if not cleaned:
        return 0

    minimized_count = 0

    def callback(hwnd: int, _lparam: int) -> bool:
        nonlocal minimized_count
        if own_hwnd and hwnd == own_hwnd:
            return True
        if not user32.IsWindowVisible(hwnd):
            return True
        if user32.IsIconic(hwnd):
            return True

        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.lower()
        proc_name = _get_process_name_from_hwnd(hwnd)

        # Avoid minimizing our own app even if title matches a keyword
        if "pomodoro windows control" in title:
            return True

        if any(kw in title or kw in proc_name for kw in cleaned):
            user32.ShowWindow(hwnd, SW_MINIMIZE)
            minimized_count += 1
        return True

    user32.EnumWindows(EnumWindowsProc(callback), 0)
    return minimized_count


def list_visible_window_titles() -> List[str]:
    """Return a deduplicated list of currently visible top-level window titles."""
    titles: List[str] = []

    def callback(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.strip()
        if title and title not in titles:
            titles.append(title)
        return True

    user32.EnumWindows(EnumWindowsProc(callback), 0)
    return titles


def send_toast(title: str, message: str) -> None:
    """Send a native Windows notification asynchronously (toast with balloon fallback)."""
    safe_title = title.replace("'", "''")
    safe_msg = message.replace("'", "''")

    ps_script = f"""
try {{
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
    $template = '<toast><visual><binding template="ToastGeneric"><text>{safe_title}</text><text>{safe_msg}</text></binding></visual></toast>'
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    $toast = New-Object Windows.UI.Notifications.ToastNotification $xml
    $appId = '{{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}}\\WindowsPowerShell\\v1.0\\powershell.exe'
    [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId).Show($toast)
}} catch {{
    Add-Type -AssemblyName System.Windows.Forms
    $n = New-Object System.Windows.Forms.NotifyIcon
    $n.Icon = [System.Drawing.SystemIcons]::Information
    $n.BalloonTipTitle = '{safe_title}'
    $n.BalloonTipText = '{safe_msg}'
    $n.Visible = $true
    $n.ShowBalloonTip(4000)
    Start-Sleep -Seconds 5
    $n.Dispose()
}}
"""

    def _run() -> None:
        try:
            subprocess.Popen(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()


def _hex_to_colorref(hex_color: str) -> int:
    """Convert '#RRGGBB' hex string to Windows COLORREF (0x00BBGGRR)."""
    h = hex_color.lstrip("#")
    r = int(h[0:2], 16)
    g = int(h[2:4], 16)
    b = int(h[4:6], 16)
    return (b << 16) | (g << 8) | r


def set_dark_title_bar(hwnd: int, bg_hex: str = "#14161f", text_hex: str = "#e6e9f5") -> bool:
    """Apply dark mode and custom caption/text colors to a Windows title bar (Win10/11)."""
    try:
        target = user32.GetParent(hwnd) or hwnd
        dark = ctypes.c_int(1)
        # Enable immersive dark mode (attribute 20 on Win10 20H1+/Win11, 19 on older Win10)
        hr = dwmapi.DwmSetWindowAttribute(target, 20, ctypes.byref(dark), ctypes.sizeof(dark))
        if hr != 0:
            dwmapi.DwmSetWindowAttribute(target, 19, ctypes.byref(dark), ctypes.sizeof(dark))

        # Windows 11 custom caption & text color (safe no-op on Win10)
        caption_color = ctypes.c_int(_hex_to_colorref(bg_hex))
        text_color = ctypes.c_int(_hex_to_colorref(text_hex))
        dwmapi.DwmSetWindowAttribute(target, 35, ctypes.byref(caption_color), ctypes.sizeof(caption_color))
        dwmapi.DwmSetWindowAttribute(target, 36, ctypes.byref(text_color), ctypes.sizeof(text_color))
        return True
    except Exception:
        return False


def play_chime(kind: str = "focus", on_done: Callable[[], None] | None = None) -> None:
    """Play a pleasant non-blocking chime using winsound."""

    def _play() -> None:
        try:
            if kind == "focus":
                notes = [(523, 120), (659, 120), (784, 220)]
            elif kind == "break":
                notes = [(784, 150), (659, 150), (523, 280)]
            elif kind == "complete":
                notes = [(523, 110), (659, 110), (784, 110), (1046, 320)]
            else:
                notes = [(600, 120)]
            for freq, dur in notes:
                winsound.Beep(freq, dur)
        except Exception:
            try:
                winsound.MessageBeep()
            except Exception:
                pass
        if on_done:
            on_done()

    threading.Thread(target=_play, daemon=True).start()
