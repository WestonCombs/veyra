@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv
".venv\Scripts\python.exe" -m pip install -r requirements-sender.txt pyinstaller
if errorlevel 1 exit /b 1
set "VEYRA_BUILD_MODEL=work\caption-model\vosk-model-small-en-us-0.15"
if /i "%~1"=="--captions" goto captions
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --onefile --windowed --name Veyra --icon assets\veyra.ico --collect-submodules pystray --workpath work\veyra-build desktop_app.py
exit /b %errorlevel%

:captions
if not exist "%VEYRA_BUILD_MODEL%\am\final.mdl" (
    echo Extract the Vosk model to "%VEYRA_BUILD_MODEL%" first. See README.md.
    exit /b 1
)
".venv\Scripts\python.exe" -m pip install vosk==0.3.45
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --onefile --windowed --name Veyra --icon assets\veyra.ico --hidden-import michub.room_tools --collect-submodules pystray --collect-all vosk --add-data "%VEYRA_BUILD_MODEL%;speech-model" --workpath work\veyra-build desktop_app.py
exit /b %errorlevel%
