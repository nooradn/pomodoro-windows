"""Aplikasi Pomodoro Desktop dengan Kontrol Windows (Python + CustomTkinter + Win32 API)."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import tkinter as tk
from tkinter import messagebox
from typing import Any, Dict

import customtkinter as ctk

import win_control

APP_TITLE = "Pomodoro Kontrol Windows"
BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"

# Sleek obsidian dark palette
THEME = {
    "bg": "#0d0f14",
    "surface": "#161922",
    "surface_alt": "#1f2432",
    "surface_hover": "#282e40",
    "border": "#272c3c",
    "text": "#eef1f8",
    "muted": "#8b93ab",
    "focus": "#f46b6b",
    "focus_hover": "#e05656",
    "short_break": "#38d9a9",
    "short_break_hover": "#2bc496",
    "long_break": "#6c8cff",
    "long_break_hover": "#5576f0",
    "success": "#38d9a9",
    "danger": "#ff6b81",
    "danger_hover": "#e8546a",
}

DEFAULT_CONFIG: Dict[str, Any] = {
    "focus_minutes": 25,
    "short_break_minutes": 5,
    "long_break_minutes": 15,
    "sessions_before_long_break": 4,
    "target_sessions": 4,
    "auto_start_next": False,
    "always_on_top": False,
    # Actions when focus starts
    "on_focus_keep_awake": True,
    "on_focus_minimize_distractions": False,
    "on_focus_pause_media": False,
    "distraction_keywords": "steam, discord, netflix, tiktok, instagram, twitter, reddit",
    # Actions when break starts
    "on_break_toast": True,
    "on_break_sound": True,
    "on_break_overlay": True,
    "on_break_minimize_all": False,
    "on_break_lock_windows": False,
    "on_break_pause_media": False,
    # Action after target sessions reached
    "after_target_action": "none",  # "none" | "sleep" | "shutdown"
    "shutdown_delay_seconds": 30,
    # Stats
    "stats_date": dt.date.today().isoformat(),
    "completed_focus_today": 0,
    "total_focus_minutes_today": 0,
}

MODE_LABELS = {
    "focus": "FOKUS",
    "short_break": "ISTIRAHAT PENDEK",
    "long_break": "ISTIRAHAT PANJANG",
}

MODE_DISPLAY_TO_KEY = {
    "Fokus": "focus",
    "Istirahat": "short_break",
    "Panjang": "long_break",
}
KEY_TO_MODE_DISPLAY = {v: k for k, v in MODE_DISPLAY_TO_KEY.items()}


def load_config() -> Dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        try:
            loaded = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                cfg.update(loaded)
        except Exception:
            pass
    today = dt.date.today().isoformat()
    if cfg.get("stats_date") != today:
        cfg["stats_date"] = today
        cfg["completed_focus_today"] = 0
        cfg["total_focus_minutes_today"] = 0
    return cfg


def save_config(cfg: Dict[str, Any]) -> None:
    try:
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def format_seconds(total_seconds: int) -> str:
    secs = max(0, int(total_seconds))
    mins, rem = divmod(secs, 60)
    return f"{mins:02d}:{rem:02d}"


class PomodoroApp:
    def __init__(self, root: ctk.CTk) -> None:
        self.root = root
        self.config = load_config()

        self.mode: str = "focus"
        self.running: bool = False
        self.is_mini: bool = False
        self.active_tab: str = "Timer"
        self.cycle_count: int = 0
        self.remaining_seconds: int = self._mode_duration_seconds(self.mode)
        self.total_seconds: int = self.remaining_seconds
        self._tick_job: str | None = None
        self._monitor_job: str | None = None
        self._overlay: ctk.CTkToplevel | None = None

        self._setup_window()
        self._build_ui()
        self._build_mini_ui()
        self._bind_shortcuts()
        self._refresh_display()
        self._schedule_window_monitor()

    def _setup_window(self) -> None:
        ctk.set_appearance_mode("dark")
        self.root.title(APP_TITLE)
        self.root.configure(fg_color=THEME["bg"])
        self.root.geometry("480x700")
        self.root.minsize(430, 620)
        self.root.attributes("-topmost", bool(self.config.get("always_on_top", False)))
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.update_idletasks()
        win_control.set_dark_title_bar(self.root.winfo_id(), bg_hex="#000000", text_hex=THEME["text"])

    def _mode_color(self, mode: str | None = None) -> str:
        return THEME.get(mode or self.mode, THEME["focus"])

    def _mode_hover_color(self, mode: str | None = None) -> str:
        m = mode or self.mode
        return THEME.get(f"{m}_hover", THEME["focus_hover"])

    def _mode_duration_seconds(self, mode: str) -> int:
        if mode == "short_break":
            mins = int(self.config.get("short_break_minutes", 5))
        elif mode == "long_break":
            mins = int(self.config.get("long_break_minutes", 15))
        else:
            mins = int(self.config.get("focus_minutes", 25))
        return max(1, mins) * 60

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self.main_frame = ctk.CTkFrame(self.root, fg_color=THEME["bg"], corner_radius=0)
        self.main_frame.pack(fill="both", expand=True, padx=18, pady=(14, 14))

        # Top header
        header = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        header.pack(fill="x", pady=(0, 12))

        title_col = ctk.CTkFrame(header, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            title_col,
            text="Pomodoro",
            text_color=THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
        ).pack(anchor="w")

        self.active_win_label = ctk.CTkLabel(
            title_col,
            text="Aktif: -",
            text_color=THEME["muted"],
            font=ctk.CTkFont(family="Segoe UI", size=11),
        )
        self.active_win_label.pack(anchor="w")

        btn_row = ctk.CTkFrame(header, fg_color="transparent")
        btn_row.pack(side="right")

        self.topmost_btn = ctk.CTkButton(
            btn_row,
            text="📌 Pin",
            width=64,
            height=30,
            corner_radius=10,
            fg_color=THEME["long_break"] if self.config.get("always_on_top") else THEME["surface_alt"],
            hover_color=THEME["surface_hover"],
            text_color="#0d0f14" if self.config.get("always_on_top") else THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self._toggle_always_on_top,
        )
        self.topmost_btn.pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            btn_row,
            text="Mini",
            width=56,
            height=30,
            corner_radius=10,
            fg_color=THEME["surface_alt"],
            hover_color=THEME["surface_hover"],
            text_color=THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self.toggle_mini_mode,
        ).pack(side="left")

        # Sleek segmented navigation (replaces classic Notebook tabs)
        self.nav = ctk.CTkSegmentedButton(
            self.main_frame,
            values=["Timer", "Kontrol", "Pengaturan"],
            command=self._switch_tab,
            height=36,
            corner_radius=12,
            fg_color=THEME["surface"],
            selected_color=THEME["surface_alt"],
            selected_hover_color=THEME["surface_hover"],
            unselected_color=THEME["surface"],
            unselected_hover_color=THEME["surface_alt"],
            text_color=THEME["text"],
            text_color_disabled=THEME["muted"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            border_width=0,
        )
        self.nav.set("Timer")
        self.nav.pack(fill="x", pady=(0, 12))

        # Container for tab views
        self.content_area = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.content_area.pack(fill="both", expand=True)

        self.tab_timer = ctk.CTkFrame(self.content_area, fg_color="transparent")
        self.tab_control = ctk.CTkScrollableFrame(
            self.content_area,
            fg_color="transparent",
            scrollbar_button_color=THEME["surface_alt"],
            scrollbar_button_hover_color=THEME["surface_hover"],
        )
        self.tab_settings = ctk.CTkScrollableFrame(
            self.content_area,
            fg_color="transparent",
            scrollbar_button_color=THEME["surface_alt"],
            scrollbar_button_hover_color=THEME["surface_hover"],
        )

        self._build_timer_tab()
        self._build_control_tab()
        self._build_settings_tab()
        self._switch_tab("Timer")

        # Footer status pill
        self.status_bar = ctk.CTkLabel(
            self.main_frame,
            text="Siap memulai sesi fokus • Spasi: Mulai/Jeda",
            fg_color=THEME["surface"],
            text_color=THEME["muted"],
            corner_radius=10,
            height=30,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            anchor="w",
            padx=12,
        )
        self.status_bar.pack(fill="x", pady=(10, 0))

    def _switch_tab(self, name: str) -> None:
        self.active_tab = name
        for frame in (self.tab_timer, self.tab_control, self.tab_settings):
            frame.pack_forget()
        if name == "Timer":
            self.tab_timer.pack(fill="both", expand=True)
        elif name == "Kontrol":
            self.tab_control.pack(fill="both", expand=True)
        else:
            self.tab_settings.pack(fill="both", expand=True)

    def _build_timer_tab(self) -> None:
        # Mode selector
        self.mode_seg = ctk.CTkSegmentedButton(
            self.tab_timer,
            values=["Fokus", "Istirahat", "Panjang"],
            command=lambda val: self.switch_mode(MODE_DISPLAY_TO_KEY.get(val, "focus")),
            height=34,
            corner_radius=17,
            fg_color=THEME["surface"],
            selected_color=THEME["focus"],
            selected_hover_color=THEME["focus_hover"],
            unselected_color=THEME["surface"],
            unselected_hover_color=THEME["surface_alt"],
            text_color=THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            border_width=0,
        )
        self.mode_seg.set("Fokus")
        self.mode_seg.pack(fill="x", pady=(4, 6))

        # Circular progress ring (matching obsidian bg, borderless)
        self.canvas = tk.Canvas(
            self.tab_timer,
            width=260,
            height=260,
            bg=THEME["bg"],
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(pady=(6, 0))

        # Cycle dots
        self.dots_frame = ctk.CTkFrame(self.tab_timer, fg_color="transparent", height=18)
        self.dots_frame.pack(pady=(0, 14))

        # Primary timer controls
        ctrl = ctk.CTkFrame(self.tab_timer, fg_color="transparent")
        ctrl.pack(pady=(0, 16))

        self.reset_btn = ctk.CTkButton(
            ctrl,
            text="↺",
            width=46,
            height=46,
            corner_radius=23,
            fg_color=THEME["surface_alt"],
            hover_color=THEME["surface_hover"],
            text_color=THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=18),
            command=self.reset_timer,
        )
        self.reset_btn.pack(side="left", padx=8)

        self.start_btn = ctk.CTkButton(
            ctrl,
            text="▶  Mulai",
            width=150,
            height=48,
            corner_radius=24,
            fg_color=THEME["focus"],
            hover_color=THEME["focus_hover"],
            text_color="#0d0f14",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            command=self.toggle_timer,
        )
        self.start_btn.pack(side="left", padx=8)

        self.skip_btn = ctk.CTkButton(
            ctrl,
            text="⏭",
            width=46,
            height=46,
            corner_radius=23,
            fg_color=THEME["surface_alt"],
            hover_color=THEME["surface_hover"],
            text_color=THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=16),
            command=self.skip_session,
        )
        self.skip_btn.pack(side="left", padx=8)

        # Stats row
        stats_row = ctk.CTkFrame(self.tab_timer, fg_color="transparent")
        stats_row.pack(fill="x", pady=(0, 12))
        stats_row.grid_columnconfigure((0, 1, 2), weight=1, uniform="stat")

        self.stat_sessions_val = self._stat_card(stats_row, "SESI HARI INI", "0", 0)
        self.stat_minutes_val = self._stat_card(stats_row, "MENIT FOKUS", "0 m", 1)
        self.stat_target_val = self._stat_card(stats_row, "TARGET", "0 / 4", 2)

        # Quick Windows actions card
        quick_card = ctk.CTkFrame(self.tab_timer, fg_color=THEME["surface"], corner_radius=16)
        quick_card.pack(fill="x")

        ctk.CTkLabel(
            quick_card,
            text="AKSI CEPAT WINDOWS",
            text_color=THEME["muted"],
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
        ).pack(anchor="w", padx=14, pady=(10, 6))

        qrow = ctk.CTkFrame(quick_card, fg_color="transparent")
        qrow.pack(fill="x", padx=10, pady=(0, 12))
        qrow.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="qa")

        quick_actions = [
            ("🔒 Kunci", self._action_lock),
            ("🗗 Min All", self._action_minimize_all),
            ("🔇 Mute", self._action_mute),
            ("⏯ Media", self._action_media),
        ]
        for idx, (label, cmd) in enumerate(quick_actions):
            ctk.CTkButton(
                qrow,
                text=label,
                height=34,
                corner_radius=10,
                fg_color=THEME["surface_alt"],
                hover_color=THEME["surface_hover"],
                text_color=THEME["text"],
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                command=cmd,
            ).grid(row=0, column=idx, padx=3, sticky="ew")

    def _build_control_tab(self) -> None:
        # Section: Saat Fokus
        sec_focus = self._section_card(self.tab_control, "Saat Sesi Fokus Dimulai")
        self.var_focus_keep_awake = ctk.BooleanVar(value=bool(self.config.get("on_focus_keep_awake", True)))
        self.var_focus_min_dist = ctk.BooleanVar(value=bool(self.config.get("on_focus_minimize_distractions", False)))
        self.var_focus_pause_media = ctk.BooleanVar(value=bool(self.config.get("on_focus_pause_media", False)))

        self._switch(sec_focus, "Cegah Windows tidur / layar mati", self.var_focus_keep_awake)
        self._switch(sec_focus, "Perkecil aplikasi pengganggu otomatis", self.var_focus_min_dist)
        self._switch(sec_focus, "Toggle Play/Pause media saat mulai", self.var_focus_pause_media)

        ctk.CTkLabel(
            sec_focus,
            text="Kata kunci aplikasi pengganggu (pisah koma):",
            text_color=THEME["muted"],
            font=ctk.CTkFont(family="Segoe UI", size=11),
        ).pack(anchor="w", padx=14, pady=(10, 4))

        self.distraction_entry = ctk.CTkEntry(
            sec_focus,
            height=34,
            corner_radius=10,
            fg_color=THEME["surface_alt"],
            border_color=THEME["border"],
            border_width=1,
            text_color=THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=12),
        )
        self.distraction_entry.insert(0, str(self.config.get("distraction_keywords", "")))
        self.distraction_entry.pack(fill="x", padx=14, pady=(0, 8))

        ctk.CTkButton(
            sec_focus,
            text="Perkecil Pengganggu Sekarang",
            height=32,
            corner_radius=10,
            fg_color=THEME["surface_alt"],
            hover_color=THEME["surface_hover"],
            text_color=THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self._action_minimize_distractions,
        ).pack(anchor="w", padx=14, pady=(0, 14))

        # Section: Saat Istirahat
        sec_break = self._section_card(self.tab_control, "Saat Sesi Istirahat Dimulai")
        self.var_break_toast = ctk.BooleanVar(value=bool(self.config.get("on_break_toast", True)))
        self.var_break_sound = ctk.BooleanVar(value=bool(self.config.get("on_break_sound", True)))
        self.var_break_overlay = ctk.BooleanVar(value=bool(self.config.get("on_break_overlay", True)))
        self.var_break_min_all = ctk.BooleanVar(value=bool(self.config.get("on_break_minimize_all", False)))
        self.var_break_lock = ctk.BooleanVar(value=bool(self.config.get("on_break_lock_windows", False)))
        self.var_break_pause_media = ctk.BooleanVar(value=bool(self.config.get("on_break_pause_media", False)))

        self._switch(sec_break, "Notifikasi Windows Toast", self.var_break_toast)
        self._switch(sec_break, "Suara pengingat (Chime)", self.var_break_sound)
        self._switch(sec_break, "Overlay istirahat layar penuh", self.var_break_overlay)
        self._switch(sec_break, "Perkecil semua jendela (Win+D)", self.var_break_min_all)
        self._switch(sec_break, "Kunci layar otomatis (Win+L)", self.var_break_lock)
        self._switch(sec_break, "Toggle Play/Pause media", self.var_break_pause_media, bottom_pad=12)

        # Section: Power after target
        sec_power = self._section_card(self.tab_control, "Setelah Target Sesi Tercapai")
        self.var_after_target = ctk.StringVar(value=str(self.config.get("after_target_action", "none")))

        rb_row = ctk.CTkFrame(sec_power, fg_color="transparent")
        rb_row.pack(fill="x", padx=14, pady=(2, 10))
        for val, lbl in [
            ("none", "Tidak ada"),
            ("sleep", "Sleep PC"),
            ("shutdown", "Shutdown (30s)"),
        ]:
            ctk.CTkRadioButton(
                rb_row,
                text=lbl,
                variable=self.var_after_target,
                value=val,
                fg_color=THEME["long_break"],
                hover_color=THEME["long_break_hover"],
                text_color=THEME["text"],
                border_color=THEME["muted"],
                font=ctk.CTkFont(family="Segoe UI", size=12),
                command=self._save_control_prefs,
            ).pack(side="left", padx=(0, 14))

        ctk.CTkButton(
            sec_power,
            text="Batalkan Shutdown Terjadwal",
            height=32,
            corner_radius=10,
            fg_color=THEME["danger"],
            hover_color=THEME["danger_hover"],
            text_color="#0d0f14",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self._action_cancel_shutdown,
        ).pack(anchor="w", padx=14, pady=(0, 14))

        ctk.CTkButton(
            self.tab_control,
            text="Simpan Pengaturan Kontrol",
            height=38,
            corner_radius=12,
            fg_color=THEME["success"],
            hover_color=THEME["short_break_hover"],
            text_color="#0d0f14",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self._save_control_prefs,
        ).pack(fill="x", pady=(4, 6))

    def _build_settings_tab(self) -> None:
        card = self._section_card(self.tab_settings, "Durasi Timer (Menit)")
        self.entry_focus = self._number_row(card, "Sesi Fokus", int(self.config.get("focus_minutes", 25)))
        self.entry_short = self._number_row(card, "Istirahat Pendek", int(self.config.get("short_break_minutes", 5)))
        self.entry_long = self._number_row(card, "Istirahat Panjang", int(self.config.get("long_break_minutes", 15)))
        self.entry_cycle = self._number_row(
            card, "Fokus sebelum istirahat panjang", int(self.config.get("sessions_before_long_break", 4))
        )
        self.entry_target = self._number_row(
            card, "Target sesi fokus harian", int(self.config.get("target_sessions", 4))
        )

        self.var_auto_next = ctk.BooleanVar(value=bool(self.config.get("auto_start_next", False)))
        self._switch(card, "Otomatis mulai sesi berikutnya", self.var_auto_next, bottom_pad=12)

        ctk.CTkButton(
            self.tab_settings,
            text="Terapkan & Simpan Durasi",
            height=38,
            corner_radius=12,
            fg_color=THEME["long_break"],
            hover_color=THEME["long_break_hover"],
            text_color="#0d0f14",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self._save_timer_settings,
        ).pack(fill="x", pady=(2, 12))

        sc_card = self._section_card(self.tab_settings, "Pintasan Keyboard")
        shortcuts = [
            ("Spasi", "Mulai / Jeda timer"),
            ("R", "Reset sesi saat ini"),
            ("S", "Lewati ke sesi berikutnya"),
            ("M", "Ubah ke / dari Mode Mini"),
            ("Esc", "Tutup overlay istirahat"),
        ]
        for idx, (key, desc) in enumerate(shortcuts):
            row = ctk.CTkFrame(sc_card, fg_color="transparent")
            row.pack(fill="x", padx=14, pady=(2, 12 if idx == len(shortcuts) - 1 else 2))
            ctk.CTkLabel(
                row,
                text=key,
                width=58,
                height=24,
                corner_radius=7,
                fg_color=THEME["surface_alt"],
                text_color=THEME["text"],
                font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            ).pack(side="left")
            ctk.CTkLabel(
                row,
                text=f"  {desc}",
                text_color=THEME["muted"],
                font=ctk.CTkFont(family="Segoe UI", size=12),
            ).pack(side="left")

        ctk.CTkButton(
            self.tab_settings,
            text="Reset Statistik Hari Ini",
            height=34,
            corner_radius=12,
            fg_color=THEME["surface_alt"],
            hover_color=THEME["surface_hover"],
            text_color=THEME["danger"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._reset_today_stats,
        ).pack(fill="x", pady=(2, 6))

    def _build_mini_ui(self) -> None:
        self.mini_frame = ctk.CTkFrame(self.root, fg_color=THEME["bg"], corner_radius=0)

        top = ctk.CTkFrame(self.mini_frame, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(10, 0))

        self.mini_mode_lbl = ctk.CTkLabel(
            top,
            text="FOKUS",
            text_color=THEME["focus"],
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
        )
        self.mini_mode_lbl.pack(side="left")

        ctk.CTkButton(
            top,
            text="⤢",
            width=28,
            height=24,
            corner_radius=8,
            fg_color=THEME["surface_alt"],
            hover_color=THEME["surface_hover"],
            text_color=THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=12),
            command=self.toggle_mini_mode,
        ).pack(side="right")

        self.mini_time_lbl = ctk.CTkLabel(
            self.mini_frame,
            text="25:00",
            text_color=THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=34, weight="bold"),
        )
        self.mini_time_lbl.pack(pady=(0, 6))

        row = ctk.CTkFrame(self.mini_frame, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(0, 12))

        self.mini_start_btn = ctk.CTkButton(
            row,
            text="▶ Mulai",
            height=30,
            corner_radius=12,
            fg_color=THEME["focus"],
            hover_color=THEME["focus_hover"],
            text_color="#0d0f14",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.toggle_timer,
        )
        self.mini_start_btn.pack(side="left", expand=True, fill="x", padx=(0, 5))

        ctk.CTkButton(
            row,
            text="🔒",
            width=34,
            height=30,
            corner_radius=12,
            fg_color=THEME["surface_alt"],
            hover_color=THEME["surface_hover"],
            text_color=THEME["text"],
            command=self._action_lock,
        ).pack(side="left", padx=(0, 5))

        ctk.CTkButton(
            row,
            text="⏭",
            width=34,
            height=30,
            corner_radius=12,
            fg_color=THEME["surface_alt"],
            hover_color=THEME["surface_hover"],
            text_color=THEME["text"],
            command=self.skip_session,
        ).pack(side="left")

    # ------------------------------------------------------------------
    # Reusable Widget Helpers
    # ------------------------------------------------------------------
    def _stat_card(self, parent: ctk.CTkFrame, label: str, value: str, col: int) -> ctk.CTkLabel:
        card = ctk.CTkFrame(parent, fg_color=THEME["surface"], corner_radius=14)
        card.grid(row=0, column=col, padx=4, sticky="ew")
        val_lbl = ctk.CTkLabel(
            card,
            text=value,
            text_color=THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
        )
        val_lbl.pack(pady=(10, 0))
        ctk.CTkLabel(
            card,
            text=label,
            text_color=THEME["muted"],
            font=ctk.CTkFont(family="Segoe UI", size=9, weight="bold"),
        ).pack(pady=(0, 10))
        return val_lbl

    def _section_card(self, parent: ctk.CTkBaseClass, title: str) -> ctk.CTkFrame:
        card = ctk.CTkFrame(parent, fg_color=THEME["surface"], corner_radius=16)
        card.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(
            card,
            text=title.upper(),
            text_color=THEME["muted"],
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
        ).pack(anchor="w", padx=14, pady=(12, 6))
        return card

    def _switch(
        self, parent: ctk.CTkFrame, text: str, var: ctk.BooleanVar, bottom_pad: int = 4
    ) -> ctk.CTkSwitch:
        sw = ctk.CTkSwitch(
            parent,
            text=text,
            variable=var,
            progress_color=THEME["short_break"],
            fg_color=THEME["surface_alt"],
            button_color=THEME["text"],
            button_hover_color="#ffffff",
            text_color=THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=12),
            command=self._save_control_prefs,
        )
        sw.pack(anchor="w", padx=14, pady=(3, bottom_pad))
        return sw

    def _number_row(self, parent: ctk.CTkFrame, label: str, initial: int) -> ctk.CTkEntry:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=4)
        ctk.CTkLabel(
            row,
            text=label,
            text_color=THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=12),
        ).pack(side="left")
        entry = ctk.CTkEntry(
            row,
            width=64,
            height=30,
            corner_radius=8,
            fg_color=THEME["surface_alt"],
            border_color=THEME["border"],
            border_width=1,
            text_color=THEME["text"],
            justify="center",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
        )
        entry.insert(0, str(initial))
        entry.pack(side="right")
        return entry

    # ------------------------------------------------------------------
    # Shortcuts
    # ------------------------------------------------------------------
    def _bind_shortcuts(self) -> None:
        self.root.bind("<space>", self._on_space)
        self.root.bind("r", self._on_key_reset)
        self.root.bind("R", self._on_key_reset)
        self.root.bind("s", self._on_key_skip)
        self.root.bind("S", self._on_key_skip)
        self.root.bind("m", self._on_key_mini)
        self.root.bind("M", self._on_key_mini)
        self.root.bind("<Escape>", lambda _e: self._close_overlay())

    def _typing_in_entry(self) -> bool:
        focus = self.root.focus_get()
        return isinstance(focus, (tk.Entry, tk.Text))

    def _on_space(self, _event) -> None:
        if not self._typing_in_entry():
            self.toggle_timer()

    def _on_key_reset(self, _event) -> None:
        if not self._typing_in_entry():
            self.reset_timer()

    def _on_key_skip(self, _event) -> None:
        if not self._typing_in_entry():
            self.skip_session()

    def _on_key_mini(self, _event) -> None:
        if not self._typing_in_entry():
            self.toggle_mini_mode()

    def _set_status(self, text: str) -> None:
        self.status_bar.configure(text=text)

    # ------------------------------------------------------------------
    # Timer Logic
    # ------------------------------------------------------------------
    def toggle_timer(self) -> None:
        if self.running:
            self.pause_timer()
        else:
            self.start_timer()

    def start_timer(self) -> None:
        if self.running:
            return
        self.running = True
        self._apply_session_start_actions()
        self._schedule_tick()
        self._refresh_display()

    def pause_timer(self) -> None:
        self.running = False
        if self._tick_job is not None:
            self.root.after_cancel(self._tick_job)
            self._tick_job = None
        win_control.prevent_sleep(False)
        self._set_status("Timer dijeda.")
        self._refresh_display()

    def reset_timer(self) -> None:
        self.pause_timer()
        self.remaining_seconds = self._mode_duration_seconds(self.mode)
        self.total_seconds = self.remaining_seconds
        self._set_status("Timer direset.")
        self._refresh_display()

    def switch_mode(self, mode: str, auto_start: bool = False) -> None:
        self.pause_timer()
        self.mode = mode
        self.remaining_seconds = self._mode_duration_seconds(mode)
        self.total_seconds = self.remaining_seconds
        self._refresh_display()
        if auto_start:
            self.start_timer()

    def skip_session(self) -> None:
        self._complete_current_session(counted=False)

    def _schedule_tick(self) -> None:
        if not self.running:
            return
        self._tick_job = self.root.after(1000, self._tick)

    def _tick(self) -> None:
        if not self.running:
            return
        self.remaining_seconds -= 1
        if self.remaining_seconds <= 0:
            self.remaining_seconds = 0
            self._refresh_display()
            self._complete_current_session(counted=True)
            return
        self._refresh_display()
        self._schedule_tick()

    def _complete_current_session(self, counted: bool = True) -> None:
        self.running = False
        if self._tick_job is not None:
            self.root.after_cancel(self._tick_job)
            self._tick_job = None
        win_control.prevent_sleep(False)

        cycle_target = max(2, int(self.config.get("sessions_before_long_break", 4)))
        target_sessions = max(1, int(self.config.get("target_sessions", 4)))

        if self.mode == "focus":
            if counted:
                self.cycle_count += 1
                self.config["completed_focus_today"] = int(self.config.get("completed_focus_today", 0)) + 1
                self.config["total_focus_minutes_today"] = int(
                    self.config.get("total_focus_minutes_today", 0)
                ) + int(self.config.get("focus_minutes", 25))
                save_config(self.config)

                if self.config["completed_focus_today"] >= target_sessions:
                    self._handle_target_reached()

            next_mode = "long_break" if (self.cycle_count % cycle_target == 0 and self.cycle_count > 0) else "short_break"
            self._trigger_break_actions(next_mode)
            self.switch_mode(next_mode, auto_start=bool(self.config.get("auto_start_next", False)))
        else:
            self._close_overlay()
            if self.config.get("on_break_sound", True):
                win_control.play_chime("focus")
            if self.config.get("on_break_toast", True):
                win_control.send_toast("Waktu Fokus!", "Istirahat selesai. Saatnya kembali fokus.")
            self._set_status("Istirahat selesai. Siap untuk sesi fokus berikutnya!")
            self.switch_mode("focus", auto_start=bool(self.config.get("auto_start_next", False)))

    # ------------------------------------------------------------------
    # Windows Automation Hooks
    # ------------------------------------------------------------------
    def _apply_session_start_actions(self) -> None:
        if self.mode == "focus":
            notes = ["Sesi fokus dimulai."]
            if self.config.get("on_focus_keep_awake", True):
                win_control.prevent_sleep(True)
                notes.append("Keep-awake aktif.")
            if self.config.get("on_focus_minimize_distractions", False):
                keywords = [k.strip() for k in str(self.config.get("distraction_keywords", "")).split(",")]
                count = win_control.minimize_distracting_apps(keywords)
                if count:
                    notes.append(f"{count} pengganggu diperkecil.")
            if self.config.get("on_focus_pause_media", False):
                win_control.media_play_pause()
                notes.append("Media di-toggle.")
            self._set_status(" ".join(notes))
        else:
            self._set_status("Sesi istirahat dimulai. Rilekskan mata dan bahu Anda.")

    def _trigger_break_actions(self, next_mode: str) -> None:
        label = "Istirahat Panjang" if next_mode == "long_break" else "Istirahat Pendek"
        if self.config.get("on_break_sound", True):
            win_control.play_chime("break")
        if self.config.get("on_break_toast", True):
            win_control.send_toast("Waktunya Istirahat!", f"Sesi fokus selesai. Mulai {label}.")
        if self.config.get("on_break_pause_media", False):
            win_control.media_play_pause()
        if self.config.get("on_break_minimize_all", False):
            win_control.minimize_all_windows()
        if self.config.get("on_break_lock_windows", False):
            win_control.lock_workstation()
        if self.config.get("on_break_overlay", True):
            self._show_break_overlay(label)
        self._set_status(f"Sesi fokus selesai! Memasuki {label}.")

    def _handle_target_reached(self) -> None:
        action = str(self.config.get("after_target_action", "none"))
        if self.config.get("on_break_sound", True):
            win_control.play_chime("complete")
        if action == "sleep":
            win_control.send_toast("Target Sesi Tercapai!", "PC akan masuk mode Sleep.")
            self.root.after(2000, win_control.sleep_pc)
        elif action == "shutdown":
            delay = int(self.config.get("shutdown_delay_seconds", 30))
            win_control.shutdown_pc(delay)
            win_control.send_toast(
                "Target Sesi Tercapai!",
                f"PC akan mati dalam {delay} detik. Klik 'Batalkan Shutdown' jika ingin lanjut.",
            )
            self._set_status(f"Shutdown dijadwalkan dalam {delay} detik!")

    def _show_break_overlay(self, label: str) -> None:
        self._close_overlay()
        ov = ctk.CTkToplevel(self.root)
        ov.title("Waktunya Istirahat")
        ov.configure(fg_color="#090b10")
        ov.attributes("-fullscreen", True)
        ov.attributes("-topmost", True)
        ov.attributes("-alpha", 0.94)
        self._overlay = ov

        box = ctk.CTkFrame(ov, fg_color="transparent")
        box.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            box,
            text=f"☕  {label}",
            text_color=THEME["short_break"],
            font=ctk.CTkFont(family="Segoe UI", size=38, weight="bold"),
        ).pack(pady=(0, 12))

        ctk.CTkLabel(
            box,
            text="Berdiri sejenak, lihat jauh ke luar jendela, dan minum air putih.",
            text_color=THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=16),
        ).pack(pady=(0, 28))

        btns = ctk.CTkFrame(box, fg_color="transparent")
        btns.pack()

        ctk.CTkButton(
            btns,
            text="🔒 Kunci Windows",
            height=42,
            corner_radius=21,
            fg_color=THEME["surface_alt"],
            hover_color=THEME["surface_hover"],
            text_color=THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=lambda: [win_control.lock_workstation(), self._close_overlay()],
        ).pack(side="left", padx=8)

        ctk.CTkButton(
            btns,
            text="Tutup Overlay (Esc)",
            height=42,
            corner_radius=21,
            fg_color=THEME["short_break"],
            hover_color=THEME["short_break_hover"],
            text_color="#0d0f14",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self._close_overlay,
        ).pack(side="left", padx=8)

    def _close_overlay(self) -> None:
        if self._overlay is not None and self._overlay.winfo_exists():
            self._overlay.destroy()
        self._overlay = None

    # ------------------------------------------------------------------
    # Quick Manual Actions
    # ------------------------------------------------------------------
    def _action_lock(self) -> None:
        ok = win_control.lock_workstation()
        self._set_status("Layar Windows dikunci." if ok else "Gagal mengunci layar.")

    def _action_minimize_all(self) -> None:
        ok = win_control.minimize_all_windows()
        self._set_status("Semua jendela diperkecil." if ok else "Gagal memperkecil jendela.")

    def _action_mute(self) -> None:
        ok = win_control.toggle_mute()
        self._set_status("Audio Windows Mute/Unmute di-toggle." if ok else "Gagal mengatur audio.")

    def _action_media(self) -> None:
        ok = win_control.media_play_pause()
        self._set_status("Perintah Play/Pause media dikirim." if ok else "Gagal mengirim perintah media.")

    def _action_minimize_distractions(self) -> None:
        raw = self.distraction_entry.get()
        keywords = [k.strip() for k in raw.split(",")]
        count = win_control.minimize_distracting_apps(keywords)
        self._set_status(f"{count} jendela pengganggu berhasil diperkecil.")

    def _action_cancel_shutdown(self) -> None:
        ok = win_control.cancel_shutdown()
        self._set_status(
            "Shutdown terjadwal berhasil dibatalkan."
            if ok
            else "Tidak ada shutdown terjadwal yang aktif."
        )

    # ------------------------------------------------------------------
    # Mode & Display Rendering
    # ------------------------------------------------------------------
    def _toggle_always_on_top(self) -> None:
        new_val = not bool(self.config.get("always_on_top", False))
        self.config["always_on_top"] = new_val
        self.root.attributes("-topmost", new_val)
        self.topmost_btn.configure(
            fg_color=THEME["long_break"] if new_val else THEME["surface_alt"],
            text_color="#0d0f14" if new_val else THEME["text"],
        )
        save_config(self.config)
        self._set_status("Mode selalu di atas AKTIF." if new_val else "Mode selalu di atas nonaktif.")

    def toggle_mini_mode(self) -> None:
        self.is_mini = not self.is_mini
        if self.is_mini:
            self.main_frame.pack_forget()
            self.mini_frame.pack(fill="both", expand=True)
            self.root.geometry("250x136")
            self.root.minsize(220, 124)
            self.root.attributes("-topmost", True)
        else:
            self.mini_frame.pack_forget()
            self.main_frame.pack(fill="both", expand=True, padx=18, pady=(14, 14))
            self.root.geometry("480x700")
            self.root.minsize(430, 620)
            self.root.attributes("-topmost", bool(self.config.get("always_on_top", False)))
        self.root.update_idletasks()
        win_control.set_dark_title_bar(self.root.winfo_id(), bg_hex="#000000", text_hex=THEME["text"])
        self._refresh_display()

    def _refresh_display(self) -> None:
        color = self._mode_color()
        hover_color = self._mode_hover_color()
        time_str = format_seconds(self.remaining_seconds)
        progress = 0.0
        if self.total_seconds > 0:
            progress = max(0.0, min(1.0, self.remaining_seconds / self.total_seconds))

        # Sync mode segmented button
        self.mode_seg.set(KEY_TO_MODE_DISPLAY.get(self.mode, "Fokus"))
        self.mode_seg.configure(selected_color=color, selected_hover_color=hover_color)

        # Circular progress ring
        self.canvas.delete("all")
        pad = 22
        x0, y0, x1, y1 = pad, pad, 260 - pad, 260 - pad
        self.canvas.create_oval(x0, y0, x1, y1, outline=THEME["surface_alt"], width=12)
        extent = -360.0 * progress
        if extent != 0:
            self.canvas.create_arc(
                x0,
                y0,
                x1,
                y1,
                start=90,
                extent=extent,
                style="arc",
                outline=color,
                width=12,
            )
        self.canvas.create_text(
            130,
            106,
            text=MODE_LABELS.get(self.mode, "FOKUS"),
            fill=color,
            font=("Segoe UI", 9, "bold"),
        )
        self.canvas.create_text(
            130,
            142,
            text=time_str,
            fill=THEME["text"],
            font=("Segoe UI", 38, "bold"),
        )

        # Cycle dots
        for child in self.dots_frame.winfo_children():
            child.destroy()
        cycle_total = max(2, int(self.config.get("sessions_before_long_break", 4)))
        filled = self.cycle_count % cycle_total
        for i in range(cycle_total):
            dot_color = THEME["focus"] if i < filled else THEME["surface_alt"]
            dot = ctk.CTkFrame(
                self.dots_frame, width=10, height=10, corner_radius=5, fg_color=dot_color
            )
            dot.pack(side="left", padx=4)

        # Buttons
        btn_label = "⏸  Jeda" if self.running else "▶  Mulai"
        self.start_btn.configure(text=btn_label, fg_color=color, hover_color=hover_color)
        self.mini_start_btn.configure(
            text="⏸ Jeda" if self.running else "▶ Mulai",
            fg_color=color,
            hover_color=hover_color,
        )
        self.mini_mode_lbl.configure(text=MODE_LABELS.get(self.mode, "FOKUS"), text_color=color)
        self.mini_time_lbl.configure(text=time_str)

        # Stats
        completed = int(self.config.get("completed_focus_today", 0))
        mins_today = int(self.config.get("total_focus_minutes_today", 0))
        target = int(self.config.get("target_sessions", 4))
        self.stat_sessions_val.configure(text=str(completed))
        self.stat_minutes_val.configure(text=f"{mins_today} m")
        self.stat_target_val.configure(text=f"{completed} / {target}")

        self.root.title(f"{time_str} • {MODE_LABELS.get(self.mode, 'FOKUS')} - {APP_TITLE}")

    def _schedule_window_monitor(self) -> None:
        title = win_control.get_active_window_title()
        if title:
            short = (title[:38] + "…") if len(title) > 39 else title
            self.active_win_label.configure(text=f"Aktif: {short}")
        self._monitor_job = self.root.after(2000, self._schedule_window_monitor)

    # ------------------------------------------------------------------
    # Save / Load Settings
    # ------------------------------------------------------------------
    def _save_control_prefs(self) -> None:
        self.config["on_focus_keep_awake"] = self.var_focus_keep_awake.get()
        self.config["on_focus_minimize_distractions"] = self.var_focus_min_dist.get()
        self.config["on_focus_pause_media"] = self.var_focus_pause_media.get()
        self.config["distraction_keywords"] = self.distraction_entry.get().strip()

        self.config["on_break_toast"] = self.var_break_toast.get()
        self.config["on_break_sound"] = self.var_break_sound.get()
        self.config["on_break_overlay"] = self.var_break_overlay.get()
        self.config["on_break_minimize_all"] = self.var_break_min_all.get()
        self.config["on_break_lock_windows"] = self.var_break_lock.get()
        self.config["on_break_pause_media"] = self.var_break_pause_media.get()

        self.config["after_target_action"] = self.var_after_target.get()
        save_config(self.config)
        self._set_status("Pengaturan kontrol Windows disimpan.")

    def _save_timer_settings(self) -> None:
        try:
            self.config["focus_minutes"] = max(1, min(120, int(self.entry_focus.get())))
            self.config["short_break_minutes"] = max(1, min(60, int(self.entry_short.get())))
            self.config["long_break_minutes"] = max(1, min(90, int(self.entry_long.get())))
            self.config["sessions_before_long_break"] = max(2, min(10, int(self.entry_cycle.get())))
            self.config["target_sessions"] = max(1, min(20, int(self.entry_target.get())))
            self.config["auto_start_next"] = self.var_auto_next.get()
        except ValueError:
            messagebox.showwarning("Input Tidak Valid", "Pastikan semua durasi berupa angka.")
            return

        save_config(self.config)
        if not self.running:
            self.remaining_seconds = self._mode_duration_seconds(self.mode)
            self.total_seconds = self.remaining_seconds
        self._refresh_display()
        self._set_status("Durasi timer berhasil disimpan.")

    def _reset_today_stats(self) -> None:
        self.config["completed_focus_today"] = 0
        self.config["total_focus_minutes_today"] = 0
        self.cycle_count = 0
        save_config(self.config)
        self._refresh_display()
        self._set_status("Statistik hari ini telah direset.")

    def _on_close(self) -> None:
        win_control.prevent_sleep(False)
        if self._tick_job is not None:
            self.root.after_cancel(self._tick_job)
        if self._monitor_job is not None:
            self.root.after_cancel(self._monitor_job)
        self._close_overlay()
        save_config(self.config)
        self.root.destroy()


def main() -> None:
    root = ctk.CTk()
    PomodoroApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
