"""Headless Tk geometry wiring checks. Supplied dimensions are mock pixels."""
import inspect
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import desktop_app
from michub import dialogs, matrix_theme as theme


@pytest.mark.parametrize("surface,scale,width", [
    ("certificate settings at 940x860", 1.33, 760),
    ("host modal", 2.0, 529),
    ("guest dashboard and microphone prompt", 2.67, 484),
])
def test_help_wrap_tracks_allocated_width(surface, scale, width):
    widget = Mock()
    widget.cget.return_value = 360
    assert theme.wrap_to_width(widget) is widget
    event, resize = widget.bind.call_args.args
    assert event == "<Configure>"
    resize(SimpleNamespace(width=width))
    widget.configure.assert_called_with(wraplength=width-4)
    resize(SimpleNamespace(width=width-100))
    widget.configure.assert_called_with(wraplength=width-104)


def test_viewport_accepts_overflow_and_keeps_its_body_at_canvas_width(monkeypatch):
    canvas, frame, bar = Mock(), Mock(), Mock()
    monkeypatch.setattr(theme.ttk.Frame, "__init__", lambda self, parent: None)
    monkeypatch.setattr(theme.tk, "Canvas", Mock(return_value=canvas))
    monkeypatch.setattr(theme.tk, "Frame", Mock(return_value=frame))
    monkeypatch.setattr(theme.ttk, "Scrollbar", Mock(return_value=bar))
    page = theme.ScrollPage.__new__(theme.ScrollPage)
    top=SimpleNamespace(bind=Mock())
    page.winfo_toplevel=Mock(return_value=top)
    page.__init__(object())
    page.__init__(object())
    top.bind.assert_called_once_with("<MouseWheel>",theme.scroll_page_wheel,add="+")
    bar.pack.assert_called_with(side="right", fill="y")
    resize = next(call.args[1] for call in canvas.bind.call_args_list if call.args[0]=="<Configure>")
    resize(SimpleNamespace(width=529))
    canvas.itemconfigure.assert_called_once_with(canvas.create_window.return_value,width=529)
    frame.bind.call_args_list[0].args[1](None)
    canvas.configure.assert_called_with(scrollregion=canvas.bbox.return_value)


def test_keyboard_focusing_action_reveals_it_below_viewport():
    viewport = SimpleNamespace(canvas=Mock(), body=Mock())
    canvas = viewport.canvas
    canvas.winfo_height.return_value = 450
    canvas.winfo_rooty.return_value = 100
    canvas.canvasy.return_value = 0
    viewport.body.winfo_height.return_value = 970
    action = Mock()
    action.winfo_ismapped.return_value = True
    action.winfo_rooty.return_value = 740
    action.winfo_height.return_value = 56
    theme.ScrollPage.reveal(viewport,action)
    canvas.yview_moveto.assert_called_once_with(246/970)


def test_dialog_keeps_yes_no_outside_scrolling_text(monkeypatch):
    order = []
    row, viewport = Mock(), Mock(body=Mock())
    row.pack.side_effect = lambda **kw: order.append(("actions",kw))
    viewport.pack.side_effect = lambda **kw: order.append(("scroll",kw))
    monkeypatch.setattr(dialogs,"Dialog",Mock())
    monkeypatch.setattr(dialogs,"ScrollPage",Mock(return_value=viewport))
    monkeypatch.setattr(dialogs.tk,"Frame",Mock(return_value=row))
    monkeypatch.setattr(dialogs.tk,"Label",Mock())
    buttons = {}
    def button(parent, text, **kwargs):
        assert parent is row
        buttons[text]=kwargs["command"]
        return Mock()
    monkeypatch.setattr(dialogs.tk,"Button",button)
    root = Mock()
    root.wait_window.side_effect = lambda dialog: buttons["No"]()
    result = dialogs.Messages(root).askyesno("Connected to room","Your mic is muted. " * 100)
    assert result is False and set(buttons)=={"Yes","No"}
    assert order[0][0]=="actions" and order[0][1]["side"]=="bottom"
    assert order[1][0]=="scroll"
    assert dialogs.tk.Label.call_args.args[0] is viewport.body


def test_reported_screens_use_responsive_viewports_and_reachable_controls():
    dashboard = inspect.getsource(desktop_app.App.__init__)
    settings = inspect.getsource(desktop_app.App.build_settings)
    invite = inspect.getsource(desktop_app.App.slot_action)
    select = inspect.getsource(desktop_app.App.confirm_microphone)
    assert "self.dash=self.dashboard_page.body" in dashboard
    assert "reveal_on_focus(self.invite_entry,self.combo,self.big,self.mute_button,self.leave_button)" in dashboard
    assert "wrap_to_width(join_help).pack(fill='x'" in dashboard
    assert "wrap_to_width(cert_help).pack(anchor='w',fill='x'" in settings
    assert "reveal_on_focus(self.certificate_button,self.export_button,self.delete_certificate_button)" in settings
    assert "frame=viewport.body" in invite and "wrap_to_width(certificate_help)" in invite
    assert "reveal_on_focus(copy_code,copy_link)" in invite
    assert "reveal_on_focus(selector,start)" in invite
    assert "reveal_on_focus(b,b.personal,region=f)" in dashboard
    assert select.index("actions.pack(side='bottom'") < select.index("viewport.pack")
    assert "self.mute_button.pack(side='left')" in inspect.getsource(desktop_app.App.tick)


def test_wheel_uses_nearest_ancestor_viewport():
    outer=theme.ScrollPage.__new__(theme.ScrollPage)
    inner=theme.ScrollPage.__new__(theme.ScrollPage)
    outer.canvas,inner.canvas=Mock(),Mock()
    inner.winfo_ismapped=Mock(return_value=True)
    inner.wheel_remainder=0
    inner.master=outer
    button=SimpleNamespace(master=SimpleNamespace(master=inner))
    assert theme.scroll_page_wheel(SimpleNamespace(widget=button,delta=-120))=="break"
    inner.canvas.yview_scroll.assert_called_once_with(1,"units")
    outer.canvas.yview_scroll.assert_not_called()
