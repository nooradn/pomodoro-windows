# Pomodoro Kontrol Windows

Aplikasi Pomodoro desktop untuk Windows berbasis **Python 3 + CustomTkinter + Win32 API** dengan tema gelap obsidian, title bar Windows hitam, dan kontrol otomasi Windows bawaan.

## Fitur Utama

### Timer & UI
- Mode **Fokus** (default 25 menit), **Istirahat Pendek** (5 menit), dan **Istirahat Panjang** (15 menit).
- Progress ring melingkar, indikator titik siklus, dan statistik harian otomatis.
- Tema gelap **CustomTkinter** dengan tombol *rounded*, *switch* modern, dan native **dark/black title bar** (`dwmapi.DwmSetWindowAttribute`).
- **Mode Mini** mengambang (*always-on-top*) dan tombol **Pin**.
- **Overlay istirahat layar penuh** dengan tombol kunci layar atau tutup.

### Kontrol Windows Otomatis
- **Saat Mulai Fokus:**
  - Cegah Windows tidur / layar mati (`SetThreadExecutionState`).
  - Perkecil jendela aplikasi pengganggu berdasarkan kata kunci judul/proses (aman: hanya *minimize*, tidak menutup paksa).
  - Toggle Play/Pause media (`VK_MEDIA_PLAY_PAUSE`).
- **Saat Mulai Istirahat:**
  - Notifikasi **Windows Toast** (dengan fallback balloon notification).
  - Suara pengingat (*chime*) non-blocking via `winsound`.
  - Overlay istirahat layar penuh.
  - Perkecil semua jendela (`Win+D` via `Shell.Application`).
  - Kunci layar Windows otomatis (`Win+L` via `LockWorkStation`).
  - Toggle Play/Pause media.
- **Setelah Target Sesi Tercapai:**
  - Tidak ada, **Tidurkan PC (Sleep)**, atau **Matikan PC (Shutdown dengan jeda aman 30 detik & tombol Batal)**.
- **Aksi Cepat Windows:** Kunci layar, Min All, Mute/Unmute audio, dan Play/Pause media langsung dari tab **Timer**.

## Pintasan Keyboard

| Tombol | Fungsi |
| :--- | :--- |
| `Spasi` | Mulai / Jeda timer |
| `R` | Reset sesi saat ini |
| `S` | Lewati ke sesi berikutnya |
| `M` | Ubah ke / dari Mode Mini |
| `Esc` | Tutup overlay istirahat |

## Persyaratan & Instalasi

- **OS:** Windows 10 / 11
- **Python:** 3.10+ (direkomendasikan 3.12)

```powershell
git clone https://github.com/nooradn/pomodoro-windows.git
cd pomodoro-windows
pip install -r requirements.txt
```

## Cara Menjalankan

1. Klik dua kali `run.bat`, **atau**
2. Jalankan lewat PowerShell:
   ```powershell
   python main.py
   ```

## Struktur Proyek

```text
pomodoro-windows/
├── main.py             # Antarmuka CustomTkinter, logika timer, konfigurasi, & statistik
├── win_control.py      # Modul kontrol Windows (Win32 ctypes, winsound, PowerShell)
├── run.bat             # Launcher Windows (klik dua kali)
├── requirements.txt    # Dependensi Python (customtkinter)
├── docs/
│   └── ARCHITECTURE.md # Dokumentasi arsitektur & API Win32 yang digunakan
└── README.md
```

## Dokumentasi Tambahan

Lihat [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) untuk detail arsitektur, daftar Win32 API, dan skema `config.json`.
