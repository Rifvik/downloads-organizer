# Downloads Organizer v2

Two complete, upgraded editions of **Downloads Organizer** — fixing all bugs from v1 and adding a redesigned modern UI, Dry-Run Preview, One-Click Undo History, Customizable Rules, Real-Time Auto-Watch, Windows System Tray, and Light/Dark themes:

1. **`rust-tauri/`** — **Flagship Rust + Tauri v2 Rewrite** (zero Node.js required; pure Rust backend + vanilla HTML/CSS/JS UI served via Windows WebView2; tiny native `.exe` & minimal background RAM).
2. **`python-pyside6/`** — **Refactored & Modernized Python + PySide6-Essentials Edition** (modular `core/` + `ui/`, fixed Qt `Property` toggle animation, fixed startup registry, safe file handling, Undo, Preview, Watcher, and `--onedir` build).

---

## Quick Start: Rust + Tauri v2 (`rust-tauri/`)

No Node.js or npm is needed — just Rust (`cargo`):

```powershell
cd rust-tauri\src-tauri

# Run unit tests
cargo test

# Run in debug mode
cargo run

# Build optimized standalone Windows executable
cargo build --release
```

The standalone native executable is created at:
`rust-tauri\src-tauri\target\release\downloads-organizer.exe`

---

## Quick Start: Python + PySide6 (`python-pyside6/`)

```powershell
cd python-pyside6
pip install -r requirements.txt
python organizer.py
```

To package into a fast-launching Windows folder distribution with custom icon:
```cmd
build.bat
```
