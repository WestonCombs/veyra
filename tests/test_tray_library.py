import subprocess
import sys


def test_user_can_load_interface_compatible_tray_source(monkeypatch, tmp_path):
    package = tmp_path / "pystray"
    package.mkdir()
    (package / "__init__.py").write_text(
        "from .menu import Menu, MenuItem, Icon\n", encoding="utf-8"
    )
    (package / "menu.py").write_text(
        "class Menu: pass\nclass MenuItem: pass\nclass Icon: modified = True\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("VEYRA_PYSTRAY_PATH", str(tmp_path))
    subprocess.run(
        [sys.executable, "-c", "from michub.tray_library import load_tray_library;"
         "assert load_tray_library().Icon.modified"],
        check=True,
    )
