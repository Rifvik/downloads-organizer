<div align="center">

<img src="rust-tauri/src-tauri/icons/128x128.png" width="84" height="84" alt="Downloads Organizer Icon" />

# Downloads Organizer v2

**A fast, lightweight Windows desktop utility that keeps your Downloads folder spotless — with Dry-Run Preview, One-Click Undo, Real-Time Auto-Watch, and a 3.55 MB native Rust + Tauri v2 binary.**

<p>
  <a href="https://github.com/Rifvik/downloads-organizer/releases/latest">
    <img src="https://img.shields.io/badge/Download_v2.0.0_(.exe)-FF9E20?style=for-the-badge&logo=windows&logoColor=14181F" alt="Download v2.0.0" />
  </a>
  <img src="https://img.shields.io/badge/Rust_+_Tauri_v2-215E61?style=for-the-badge&logo=rust&logoColor=white" alt="Rust + Tauri v2" />
  <img src="https://img.shields.io/badge/Binary_Size-3.55_MB-10B981?style=for-the-badge" alt="3.55 MB Binary" />
  <img src="https://img.shields.io/badge/License-MIT-3B82F6?style=for-the-badge" alt="MIT License" />
</p>

<br />

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/dashboard-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/dashboard-light.png" />
  <img src="docs/screenshots/dashboard-dark.png" alt="Downloads Organizer v2 Dashboard" width="90%" />
</picture>

<sub><i>Adaptive Light &amp; Dark theme — Dry-Run Preview, live Category Breakdown cards, and Real-Time Auto-Watch</i></sub>

</div>

---

## ✨ Features

* **🔍 Dry-Run Preview Before Moving** — Inspect every file and its target destination folder before anything touches disk. Filter by category card, search by name, uncheck specific items to skip, or reveal any file in Explorer.
* **↩️ Persisted One-Click Undo** — Every organization session (manual, tray, silent, or auto-watch) is logged cleanly. Restore moved files back to their original paths with a single click, automatically removing empty folders left behind.
* **⚡ Real-Time Auto-Watch & System Tray** — Toggle live folder monitoring powered by Rust's `notify` crate with a configurable debounce delay. Minimize to the Windows System Tray so it runs silently in the background using minimal RAM.
* **🛡️ Built-In Safety Guardrails** —
  * Skips active/partial browser downloads (`.crdownload`, `.part`, `.tmp`, `.opdownload`, `.aria2`, `.!ut`) so downloads are never corrupted mid-transfer.
  * Detects active Windows file write-locks and skips symlinks, hidden/system files (`desktop.ini`, `Thumbs.db`), and the app's own executable.
  * Refuses to organize dangerous directories (`C:\`, `C:\Windows`, `Program Files`, or your Home root).
  * Handles compound extensions accurately during conflict renaming (`archive.tar.gz` → `archive_(1).tar.gz`).
* **🎛️ Customizable Rules & Categories** — Create, edit, color-code, toggle, or delete categories and extension sets right from the UI. Toggle subfolder sorting and customize ignored extensions without editing code.
* **🚀 Reliable Windows Startup Integration** — Syncs directly with `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` using properly quoted paths, supporting either **Start in System Tray** (`--background`) or **Silent Organize & Exit** (`--silent`).
* **🌓 System / Light / Dark Themes** — Matches Windows appearance automatically or switches on demand.

---

## 📸 Screenshots

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/dashboard-dark.png" alt="Dashboard Dark Mode" />
      <br /><sub><b>Dashboard (Dark Mode)</b> — Live category cards &amp; dry-run preview</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/dashboard-light.png" alt="Dashboard Light Mode" />
      <br /><sub><b>Dashboard (Light Mode)</b> — Clean daylight surface palette</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/rules-dark.png" alt="Rules and Categories" />
      <br /><sub><b>Rules &amp; Categories</b> — Editable extensions, colors &amp; exclusions</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/history-dark.png" alt="History and Undo" />
      <br /><sub><b>History &amp; Undo</b> — Session timeline with one-click file restoration</sub>
    </td>
  </tr>
</table>

---

## ⚡ Why v2 Rewrote the Core in Rust + Tauri v2

This repository includes **two complete v2 editions**: the flagship **Rust + Tauri v2** rewrite (`rust-tauri/`) and a refactored, bug-fixed **Python + PySide6** edition (`python-pyside6/`).

| Metric | v1 (Python + PyInstaller `--onefile`) | v2 (Rust + Tauri v2) |
| :--- | :---: | :---: |
| **Standalone `.exe` Size** | ~60 – 110 MB | **3.55 MB** |
| **Cold Startup Time** | 2 – 5 s (unpacks to `%TEMP%`) | **< 0.3 s** |
| **Idle RAM (System Tray)** | ~60 – 120 MB | **~5 – 10 MB** |
| **Real-Time Auto-Watch** | Manual button only | **Built-in (`notify` crate)** |
| **Dry-Run Preview & Undo** | None | **Full Preview + One-Click Undo** |
| **Custom Rules & Themes** | Hardcoded | **UI Editor + Light / Dark / System** |

---

## 📂 Default Categories

| Category | Extensions |
| :--- | :--- |
| **Apps & Installers** | `.exe`, `.msi`, `.msix`, `.bat`, `.cmd`, `.ps1`, `.apk`, `.appx`, `.dmg` |
| **Images** | `.jpg`, `.jpeg`, `.png`, `.gif`, `.webp`, `.svg`, `.ico`, `.bmp`, `.tiff`, `.avif`, `.heic`, `.psd`, `.ai`, `.raw` |
| **Videos & Media** | `.mp4`, `.mkv`, `.mov`, `.avi`, `.wmv`, `.flv`, `.webm`, `.m4v`, `.mp3`, `.wav`, `.flac`, `.aac`, `.m4a`, `.ogg`, `.opus` |
| **Documents** | `.pdf`, `.docx`, `.doc`, `.xlsx`, `.xls`, `.pptx`, `.ppt`, `.txt`, `.csv`, `.md`, `.epub`, `.rtf`, `.json`, `.xml`, `.yaml` |
| **Zips & Archives** | `.zip`, `.rar`, `.7z`, `.tar`, `.gz`, `.bz2`, `.xz`, `.zst`, `.iso`, `.tgz`, `.tar.gz`, `.tar.bz2`, `.tar.xz` |
| **Code & Scripts** | `.py`, `.rs`, `.js`, `.ts`, `.jsx`, `.tsx`, `.html`, `.css`, `.sql`, `.sh`, `.c`, `.cpp`, `.go`, `.java`, `.cs`, `.toml` |
| **Folders** *(optional)* | Unorganized subfolders moved into `Folders/` (off by default, symlinks always skipped) |
| **Other** | Any unmatched extension |

---

## 🚀 Getting Started

### Option 1: Download Prebuilt Windows Executable (Recommended)
1. Grab **`downloads-organizer.exe`** from the [**Latest Release (v2.0.0)**](https://github.com/Rifvik/downloads-organizer/releases/latest).
2. Double-click to run — no Python, Node.js, or installer required (uses Windows' built-in WebView2).

### Option 2: Build Rust + Tauri v2 From Source
Zero Node.js or npm is needed — just Rust (`cargo`) and Windows MSVC Build Tools:

```powershell
git clone https://github.com/Rifvik/downloads-organizer.git
cd downloads-organizer\rust-tauri\src-tauri

# Run unit tests (conflict naming, safety guardrails, undo round-trip)
cargo test

# Run in development mode
cargo run

# Build optimized standalone executable (target\release\downloads-organizer.exe)
cargo build --release
```

### Option 3: Run the Upgraded Python + PySide6 Edition
```powershell
cd downloads-organizer\python-pyside6
pip install -r requirements.txt
python organizer.py
```

Package with PyInstaller (`--onedir` + custom icon):
```cmd
build.bat
```

---

## 📜 License

MIT License
