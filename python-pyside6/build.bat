@echo off
:: ============================================================
::  Downloads Organizer v2 (Python / PySide6-Essentials)
::  Uses --onedir for instant startup and fewer AV false positives
:: ============================================================

echo.
echo =============================================
echo   Downloads Organizer v2 - Python Build
echo =============================================
echo.

echo [1/4] Installing dependencies...
pip install -r requirements.txt
pip install pyinstaller

echo.
echo [2/4] Cleaning previous build artifacts...
if exist build rmdir /s /q build
if exist dist  rmdir /s /q dist
if exist DownloadsOrganizer.spec del /q DownloadsOrganizer.spec

echo.
echo [3/4] Running PyInstaller (--onedir + custom icon)...
pyinstaller ^
  --onedir ^
  --windowed ^
  --name "DownloadsOrganizer" ^
  --icon "assets\icon.ico" ^
  --add-data "assets;assets" ^
  --clean ^
  --noconfirm ^
  organizer.py

echo.
echo [4/4] Done!
if exist dist\DownloadsOrganizer\DownloadsOrganizer.exe (
    echo   SUCCESS: dist\DownloadsOrganizer\DownloadsOrganizer.exe created.
) else (
    echo   ERROR: Build failed. Check output above.
)
echo.
pause
