# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

root = Path(SPECPATH)
analysis = Analysis(
    [str(root / "desktop_app.py")],
    pathex=[str(root)],
    hiddenimports=collect_submodules("pystray"),
    hookspath=[str(root / "build-hooks")],
    excludes=["vosk"],
)
# Windows 10 and later provide these system libraries. Do not package copies
# from other applications that happen to be on the build machine's PATH.
analysis.binaries = [
    entry for entry in analysis.binaries
    if Path(entry[0]).name.lower() != "ucrtbase.dll"
    and not Path(entry[0]).name.lower().startswith("api-ms-win-")
]
exe = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    name="Veyra",
    console=False,
    icon=str(root / "assets" / "veyra.ico"),
    version=str(root / "assets" / "veyra-version.txt"),
)
