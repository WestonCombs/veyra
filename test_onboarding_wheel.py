from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from michub.matrix_theme import ScrollPage, scroll_page_wheel


def page(parent=None):
    view = ScrollPage.__new__(ScrollPage)
    view.master = parent
    view.wheel_remainder = 0
    view.winfo_ismapped = Mock(return_value=True)
    view.canvas = Mock()
    return view


def send(widget, *deltas):
    return [scroll_page_wheel(SimpleNamespace(widget=widget, delta=delta)) for delta in deltas]


@pytest.mark.parametrize("sign", [1, -1])
def test_partial_notches_accumulate_and_retain_overshoot(sign):
    view = page()
    control = SimpleNamespace(master=view)
    assert send(control, *(sign * delta for delta in (1, 39, 79))) == ["break"] * 3
    assert view.wheel_remainder == sign * 119
    view.canvas.yview_scroll.assert_not_called()
    send(control, sign, sign * 300, sign * 60)
    assert view.canvas.yview_scroll.call_args_list == [
        call(-sign, "units"), call(-2 * sign, "units"), call(-sign, "units")
    ]
    assert view.wheel_remainder == 0


def test_reversals_cancel_unspent_motion_and_then_scroll_in_new_direction():
    view = page()
    send(view, -90, 70, 80)
    assert view.wheel_remainder == 60
    view.canvas.yview_scroll.assert_not_called()
    send(view, 60, -30, -90)
    assert view.canvas.yview_scroll.call_args_list == [call(-1, "units"), call(1, "units")]


def test_nested_pages_keep_independent_remainders_across_child_widgets():
    outside = page()
    inside = page(outside)
    inner_label = SimpleNamespace(master=inside)
    inner_button = SimpleNamespace(master=SimpleNamespace(master=inside))
    outer_button = SimpleNamespace(master=outside)
    send(inner_label, -60)
    send(outer_button, -60, -60)
    assert inside.wheel_remainder == -60
    inside.canvas.yview_scroll.assert_not_called()
    send(inner_button, -60)
    assert inside.wheel_remainder == 0 == outside.wheel_remainder
    inside.canvas.yview_scroll.assert_called_once_with(1, "units")
    outside.canvas.yview_scroll.assert_called_once_with(1, "units")


def test_unmapped_or_unrelated_controls_do_not_accumulate():
    hidden = page(page())
    hidden.winfo_ismapped.return_value = False
    assert send(hidden, 60, 60) == [None, None]
    assert send(SimpleNamespace(master=None), 60) == [None]
    assert hidden.wheel_remainder == 0 == hidden.master.wheel_remainder
