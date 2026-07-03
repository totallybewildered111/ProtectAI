@echo off
setlocal

cd /d "%~dp0"

set "QT_ROOT=G:\Qt"
set "QT_BIN=%QT_ROOT%\6.11.1\mingw_64\bin"

if exist "%QT_BIN%\Qt6Core.dll" (
    echo [ProtectAI] Using Qt SDK: %QT_BIN%
    set "PATH=%QT_BIN%;%PATH%"
    set "QT_PLUGIN_PATH=%QT_ROOT%\6.11.1\mingw_64\plugins"
) else (
    echo [ProtectAI] Qt SDK was not found at %QT_BIN%
    echo [ProtectAI] PySide6 bundled Qt will be used if available.
)

if not exist "venv\Scripts\python.exe" (
    echo [ProtectAI] Missing venv\Scripts\python.exe
    echo Please create a virtual environment first.
    exit /b 1
)

tasklist /FI "IMAGENAME eq ProtectAI.exe" | find /I "ProtectAI.exe" >nul
if not errorlevel 1 (
    echo [ProtectAI] ProtectAI.exe is running.
    echo Please close the desktop app before rebuilding.
    exit /b 1
)

echo [ProtectAI] Installing desktop dependencies...
"venv\Scripts\python.exe" -m pip install -r requirements-desktop.txt
if errorlevel 1 exit /b 1

echo [ProtectAI] Building desktop executable...
"venv\Scripts\python.exe" -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --name ProtectAI ^
    --icon assets\ProtectAI.ico ^
    --add-data "assets\ProtectAI.icon.png;assets" ^
    --hidden-import PySide6.QtCore ^
    --hidden-import PySide6.QtGui ^
    --hidden-import PySide6.QtWidgets ^
    --exclude-module PySide6.Qt3DCore ^
    --exclude-module PySide6.Qt3DRender ^
    --exclude-module PySide6.QtCharts ^
    --exclude-module PySide6.QtDataVisualization ^
    --exclude-module PySide6.QtMultimedia ^
    --exclude-module PySide6.QtNetwork ^
    --exclude-module PySide6.QtOpenGL ^
    --exclude-module PySide6.QtPositioning ^
    --exclude-module PySide6.QtQml ^
    --exclude-module PySide6.QtQuick ^
    --exclude-module PySide6.QtQuick3D ^
    --exclude-module PySide6.QtWebEngineCore ^
    --exclude-module PySide6.QtWebEngineWidgets ^
    --hidden-import app.image_processor ^
    desktop_gui.py

if errorlevel 1 exit /b 1

echo.
echo [ProtectAI] Build finished:
echo %cd%\dist\ProtectAI\ProtectAI.exe
endlocal
