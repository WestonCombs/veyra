"""Bundle ordinary Windows PortAudio for the public Veyra build."""
from pathlib import Path
from platform import machine
from struct import calcsize

from PyInstaller.utils.hooks import get_module_file_attribute

destination = "_sounddevice_data/portaudio-binaries"
folder = Path(get_module_file_attribute("sounddevice")).parent / destination
suffix = "arm64" if machine().lower() == "arm64" and calcsize("P") == 8 else f"{8 * calcsize('P')}bit"
library = folder / f"libportaudio{suffix}.dll"
if not library.is_file():
    raise FileNotFoundError(library)
binaries = [(str(library), destination)]
