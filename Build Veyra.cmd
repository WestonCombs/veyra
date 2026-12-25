@echo off
setlocal
cd /d "%~dp0"
if not defined VEYRA_BUILD_PYTHON set "VEYRA_BUILD_PYTHON=.venv\Scripts\python.exe"
if /i "%~1"=="--captions" goto captions
"%VEYRA_BUILD_PYTHON%" -m PyInstaller --noconfirm --workpath work\veyra-build "Veyra Public.spec"
exit /b %errorlevel%

:captions
set "VEYRA_BUILD_MODEL=work\caption-model\vosk-model-en-us-0.22-lgraph"
if not exist "%VEYRA_BUILD_MODEL%\am\final.mdl" (
    echo The local speech model is missing.
    exit /b 1
)
"%VEYRA_BUILD_PYTHON%" -m PyInstaller --noconfirm --onefile --windowed --name Veyra --version-file assets\veyra-version.txt --icon assets\veyra.ico --collect-submodules pystray --collect-all vosk --add-data "%VEYRA_BUILD_MODEL%;speech-model" --workpath work\veyra-build desktop_app.py
exit /b %errorlevel%
