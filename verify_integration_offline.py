"""Run the selected suite without loading native PortAudio or opening sockets."""
import socket
import sys
from types import ModuleType

import pytest


def deny(*args, **kwargs):
    raise AssertionError("No real audio devices or socket connections in this rehearsal")


sounddevice = ModuleType("sounddevice")
for name in ("InputStream","OutputStream","query_devices","query_hostapis"):
    setattr(sounddevice,name,deny)
sys.modules["sounddevice"] = sounddevice
sys.modules["pystray"] = ModuleType("pystray")

# Keep the socket type available to asyncio and SSL imports, but deny real I/O.
class OfflineSocket(socket.socket):
    bind = connect = connect_ex = listen = sendto = deny

socket.socket = OfflineSocket
from michub import server
server.lan_addresses = lambda: ["192.0.2.10"]
raise SystemExit(pytest.main([
    "-q","-p","no:cacheprovider","tests/test_audio.py","tests/test_continuity.py",
    "tests/test_local_sender.py","tests/test_local_noise_filter.py","tests/test_room_tools.py",
    "tests/test_certificate_help.py","tests/test_discovery.py","tests/test_invites.py",
    "tests/test_startup_migration.py","tests/test_tray_library.py",
    "test_no_account_onboarding.py","test_onboarding_layout.py","test_onboarding_wheel.py",
    "-k","not running_app_invite_handoff",
]))
