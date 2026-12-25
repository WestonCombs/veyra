"""Load Veyra's tray library, including a user-supplied compatible replacement."""

from importlib import util
import os
from pathlib import Path
import sys


def load_tray_library():
    # Only a deliberate launch-time override can load external Python code.
    location = os.environ.get("VEYRA_PYSTRAY_PATH")
    if not location:
        import pystray
        return pystray

    folder = Path(location)
    package = folder / "pystray" / "__init__.py"
    if not folder.is_absolute() or not package.is_file():
        raise ImportError("VEYRA_PYSTRAY_PATH must be an absolute directory containing pystray.")
    if "pystray" in sys.modules:
        raise ImportError("The replacement must be selected before PyStray is imported.")
    spec = util.spec_from_file_location("pystray", package)
    library = util.module_from_spec(spec)
    sys.modules["pystray"] = library
    try:
        spec.loader.exec_module(library)
    except BaseException:
        sys.modules.pop("pystray", None)
        raise
    return library
