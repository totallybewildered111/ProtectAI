@echo off
setlocal

cd /d "%~dp0"

set "QT_ROOT=G:\Qt"
set "QT_BIN=%QT_ROOT%\6.11.1\mingw_64\bin"

if exist "%QT_BIN%\Qt6Core.dll" (
    set "PATH=%QT_BIN%;%PATH%"
    set "QT_PLUGIN_PATH=%QT_ROOT%\6.11.1\mingw_64\plugins"
)

if not exist "venv\Scripts\python.exe" (
    echo [ProtectAI] Missing venv\Scripts\python.exe
    exit /b 1
)

"venv\Scripts\python.exe" desktop_gui.py
endlocal
