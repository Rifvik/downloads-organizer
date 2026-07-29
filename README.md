# 📂 Downloads Organizer

A lightweight, modern Windows GUI application built with **Python** and **PySide6** that automatically organizes your `Downloads` directory into clean, categorized subfolders.

---

## 🎨 Features & Color Theme
- **Color Palette**: Custom theme utilizing `#F4F2F2` (Background), `#1D2128` (Dark Accent), `#215E61` (Teal), and `#FF9E20` (Orange).
- **Automatic Organization**: Sorts files into categories:
  - ⚙ **Apps & Installers**: `.exe`, `.msi`, `.bat`, `.cmd`, `.ps1`, `.apk`
  - 🖼 **Images**: `.jpg`, `.jpeg`, `.png`, `.gif`, `.webp`, `.svg`, `.ico`, `.bmp`, `.tiff`, `.psd`, `.ai`
  - 🎬 **Videos & Media**: `.mp4`, `.mkv`, `.mov`, `.avi`, `.wmv`, `.flv`, `.webm`, `.mp3`, `.wav`, `.flac`, `.aac`, `.m4a`
  - 📄 **Documents**: `.pdf`, `.docx`, `.doc`, `.xlsx`, `.xls`, `.pptx`, `.ppt`, `.txt`, `.csv`, `.md`, `.epub`
  - 📦 **Zips & Archives**: `.zip`, `.rar`, `.7z`, `.tar`, `.gz`, `.iso`, `.bz2`
  - 📁 **Folders**: Moves unorganized folders into a dedicated `Folders/` directory
  - 📎 **Other**: Any unmatched extension
- **File Conflict Resolution**: Automatically appends incremental numbers (e.g. `file_(1).pdf`) to prevent overwrites.
- **Safety Checks**: Skips locked/in-use files and protects application binary/scripts from being moved.
- **Windows Startup**: Optional toggle to launch automatically on Windows boot.

---

## 🚀 Getting Started

### Prerequisites
- Python 3.10+

### Installation & Run

```bash
# Clone the repository
git clone https://github.com/Rifvik/downloads-organizer.git
cd downloads-organizer

# Install dependencies
pip install -r requirements.txt

# Run the app
python organizer.py
```

### Building Standalone `.exe`

Run the included build script:
```cmd
build.bat
```

Or run PyInstaller manually:
```cmd
pyinstaller --onefile --windowed --name "DownloadsOrganizer" --clean --noconfirm organizer.py
```
The compiled executable will be saved in `dist/DownloadsOrganizer.exe`.

---

## 📜 License
MIT License
