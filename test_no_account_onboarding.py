
import ast
import html
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock
from urllib.parse import quote

import pytest

import desktop_app as desktop
from michub import native_sender
from michub.invites import invite_page

LINK = "http://192.0.2.10:8787/setup#code=012345&tls=8788"
ADDRESS = "https://192.0.2.10:8788"
CERT = "fixture-public.crt"


def app_for_join():
    app = desktop.App.__new__(desktop.App)
    app.role = Mock(**{"get.return_value": "Guest"})
    app.invite = Mock()
    app.ca = Mock(**{"get.return_value": CERT})
    app.name = Mock(**{"get.return_value": "Guest fixture"})
    app.mic = Mock(**{"get.return_value": "Test input"})
    app.inputs = {"Test input": 1}
    app.running = False
    app.join_generation = 0
    app.events = Mock()
    app.status = Mock()
    app.show_certificate_help = Mock()
    app.worker = Mock(muted=False)
    app.mute_button = Mock()
    app.leave_button = Mock()
    app.messages = Mock()
    app.root = Mock()
    app.mic_images = ["open", "muted"]
    return app


def test_guest_dashboard_copy_and_browser_handoff():
    source = Path(desktop.__file__).read_text(encoding="utf-8")
    copy = [node.value for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.Constant) and isinstance(node.value, str)]
    assert any("Join without an account" in s and "same local network" in s
               and "reach the host" in s for s in copy)
    assert any("exported public .crt" in s and "Settings → Advanced audio & connection" in s
               and "channel you trust" in s and "join muted" in s for s in copy)
    page = html.unescape(invite_page(8788))
    for text in ("Windows app", "No account", "full address", "public .crt separately",
                 "Settings → Advanced audio & connection", "join muted", "veyra://join?invite="):
        assert text in page


def test_host_invite_dialog_copy_and_shared_values(monkeypatch):
    app = app_for_join()
    app.host = SimpleNamespace(hub=SimpleNamespace(code="012345", addresses=["192.0.2.10"],
        engine=SimpleNamespace(thread=Mock(**{"is_alive.return_value": False}))))
    app.ensure_host = lambda callback: callback()
    app.copy_image = object()
    app.attach_tooltip = Mock()
    buttons = {}
    labels = []
    def button(parent, text, command):
        widget = Mock()
        buttons[text] = command
        widget.callback = command
        return widget
    def label(parent, text, *args):
        labels.append(text)
        return Mock()
    app.button = button
    app.label = label
    frame = Mock()
    frame.winfo_children.return_value = []
    monkeypatch.setattr(desktop.tk, "Frame", Mock(return_value=frame))
    monkeypatch.setattr(desktop, "Dialog", MagicMock())
    monkeypatch.setattr(desktop, "ScrollPage", Mock(return_value=Mock(body=frame)))
    app.slot_action(0)
    buttons["Microphone from another machine"]()
    assert "012345" in labels and LINK in labels
    assert any("without an account" in s and "same local network" in s for s in labels)
    assert any("public .crt separately" in s and "Export certificate" in s
               and "already trusts" in s for s in labels)
    callbacks = {call.args[1]: call.args[0].callback for call in app.attach_tooltip.call_args_list}
    callbacks["Copy room code"]()
    app.root.clipboard_append.assert_called_with("012345")
    callbacks["Copy invite link"]()
    app.root.clipboard_append.assert_called_with(LINK)


@pytest.mark.parametrize("value,kind", [
    (" 012345 ", "code"),
    (LINK, "link"),
    ("veyra://join?invite=" + quote(LINK, safe=""), "handoff"),
    ("http://192.0.2.10/setup#code=bad", "bad"),
])
def test_join_resolves_code_or_link_with_cert_gate(monkeypatch, value, kind):
    from michub import discovery
    app = app_for_join()
    app.invite.get.return_value = value
    discover = Mock(return_value=ADDRESS)
    monkeypatch.setattr(discovery, "discover", discover)
    thread = Mock(side_effect=lambda **kw: SimpleNamespace(start=kw["target"]))
    monkeypatch.setattr(desktop.threading, "Thread", thread)
    monkeypatch.setattr(desktop, "certificate_problem", Mock(return_value="No host certificate selected."))
    app.toggle()
    app.show_certificate_help.assert_called_once()
    thread.assert_not_called()
    monkeypatch.setattr(desktop, "certificate_problem", Mock(return_value=None))
    app.toggle()
    if kind == "bad":
        assert app.events.put.call_args.args[0][0] == "join_error"
    else:
        app.events.put.assert_called_once_with(("resolved", (1, ADDRESS, "012345")))
    if kind == "code":
        discover.assert_called_once_with("012345")
    else:
        discover.assert_not_called()


@pytest.mark.parametrize("unmute", [False, True, None])
def test_guest_starts_muted_and_prompt_controls_unmute(monkeypatch, unmute):
    app = app_for_join()
    monkeypatch.setattr(desktop, "certificate_problem", Mock(return_value="No host certificate selected."))
    app.start_guest(ADDRESS, "012345")
    app.worker.start.assert_not_called()
    monkeypatch.setattr(desktop, "certificate_problem", Mock(return_value=None))
    app.worker.start.side_effect = lambda *args: assert_muted(app)
    app.start_guest(ADDRESS, "012345")
    app.worker.start.assert_called_once_with(ADDRESS, "012345", "Guest fixture", 1, CERT)
    app.messages.askyesno.return_value = unmute
    app.room_devices = [object()]
    app.welcome_room()
    app.messages.askyesno.assert_not_called()
    app.session_connected = True
    app.welcome_room()
    assert "Your mic is muted" in app.messages.askyesno.call_args.args[1]
    assert "012345" in app.messages.askyesno.call_args.args[1]
    assert app.worker.muted is not bool(unmute)
    app.welcome_room()
    app.messages.askyesno.assert_called_once()


def assert_muted(app):
    assert app.worker.muted is True


def test_sender_passes_verified_tls_context_without_connecting(monkeypatch):
    sender = native_sender.NativeSender(Mock())
    context = native_sender.ssl.create_default_context()
    create = Mock(return_value=context)
    monkeypatch.setattr(native_sender.ssl, "create_default_context", create)
    monkeypatch.setattr(native_sender, "certificate_problem", Mock(return_value=None))
    thread = Mock()
    monkeypatch.setattr(native_sender.threading, "Thread", thread)
    sender.start(ADDRESS, "012345", "Fixture", 1, CERT)
    create.assert_called_once_with(cafile=CERT)
    assert thread.call_args.kwargs["args"][0] == "wss://192.0.2.10:8788/ws"
    assert thread.call_args.kwargs["args"][-1] is context
    assert context.check_hostname and context.verify_mode == native_sender.ssl.CERT_REQUIRED


def test_microphone_confirmation_has_enter_action_and_muted_copy(monkeypatch):
    app = app_for_join()
    app.remember_mic = Mock()
    app.start_guest = Mock()
    labels = []
    actions = {}
    app.label = lambda parent, text, *args: labels.append(text) or Mock()
    def button(parent, title, callback):
        actions[title] = callback
        return Mock()
    app.button = button
    monkeypatch.setattr(desktop, "Dialog", MagicMock())
    monkeypatch.setattr(desktop, "ScrollPage", Mock())
    monkeypatch.setattr(desktop.tk, "Frame", Mock())
    monkeypatch.setattr(desktop.tk, "StringVar", Mock(return_value=app.mic))
    monkeypatch.setattr(desktop.ttk, "Combobox", Mock())
    app.confirm_microphone(ADDRESS, "012345")
    assert any("join muted" in label for label in labels)
    app.start_guest.assert_not_called()
    actions["Enter room"]()
    app.start_guest.assert_called_once_with(ADDRESS, "012345")
