@echo off
:: ============================================================
::  Downloads Organizer – PyInstaller Build Script
::  Run this from the project folder after activating your venv
:: ============================================================

echo.
echo =============================================
echo   Downloads Organizer - Build Script
echo =============================================
echo.

:: Step 1 – Install dependencies (if not already installed)
echo [1/4] Installing / verifying dependencies...
pip install -r requirements.txt
pip install pyinstaller

echo.
echo [2/4] Cleaning previous build artifacts...
if exist build     rmdir /s /q build
if exist dist      rmdir /s /q dist
if exist organizer.spec del /q organizer.spec

echo.
echo [3/4] Running PyInstaller...
pyinstaller ^
  --onefile ^
  --windowed ^
  --name "DownloadsOrganizer" ^
  --clean ^
  --noconfirm ^
  organizer.py

echo.
echo [4/4] Done!
if exist dist\DownloadsOrganizer.exe (
    echo   SUCCESS: dist\DownloadsOrganizer.exe created.
) else (
    echo   ERROR: Build may have failed. Check output above.
)

echo.
pause
