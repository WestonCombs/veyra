from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from desktop_app import App


@pytest.mark.parametrize("profile, expected", [
    ({"mic": "Guest"}, None),
    ({"mic": "Guest", "host_mic": "Guest"}, None),
    ({"mic": "Guest", "host_mic": "Host", "host_mic_confirmed": True}, "Host"),
    ({"host_mic": "Host", "host_mic_confirmed": True, "output": "Unavailable"}, None),
    ({"host_mic": "Host", "host_mic_confirmed": True, "output": ""}, None),
    ({"host_mic": "Missing", "host_mic_confirmed": True}, None),
])
def test_restore_requires_confirmed_host_selection(profile, expected):
    app = App.__new__(App)
    app.cfg = dict(profile, startup=True, startup_restore_mic=True, startup_tray=True, output=profile.get("output", "Cable"))
    original = app.cfg.copy()
    app.running = False
    app.role = Mock()
    app.change_role = Mock()
    app.status = Mock()
    app.inputs = {"Host": 0, "Guest": 1}
    app.outputs = {"Cable": 0}
    app.output = SimpleNamespace(get=lambda: "Cable")
    app.ensure_host = lambda callback: callback()
    app.connect_host_microphone = Mock()
    app.restore_host_microphone()
    if expected:
        app.connect_host_microphone.assert_called_once_with(expected)
    else:
        app.connect_host_microphone.assert_not_called()
        app.status.set.assert_called_once()
    assert app.cfg == original
