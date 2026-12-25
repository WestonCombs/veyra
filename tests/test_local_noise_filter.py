import sys
import time
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from michub import audio, local_sender, room_tools
from michub.audio import BLOCK, RATE, Mixer
from michub.local_sender import LocalSender
from michub.noise_filter import suppress_clicks


def fixture_block(rate=RATE, clicks=True):
    t = np.arange(rate // 50) / rate
    voiced = 0.15*np.sin(2*np.pi*190*t) + 0.05*np.sin(2*np.pi*570*t)
    if clicks:
        burst = (t >= .010) & (t < .011)
        voiced += 0.58*np.sin(2*np.pi*8500*t)*burst
    return voiced.astype(np.float32)


def rms(x):
    return float(np.sqrt(np.mean(x*x)))


def test_click_during_voiced_signal_and_clean_bypass():
    clean, noisy = fixture_block(clicks=False), fixture_block()
    original = noisy.copy()
    out = suppress_clicks(noisy)
    window = slice(480,528)
    assert rms((out-clean)[window]) < .70*rms((noisy-clean)[window])
    np.testing.assert_allclose(out[:400],clean[:400],rtol=0,atol=1e-8)
    np.testing.assert_allclose(out[610:],clean[610:],rtol=0,atol=1e-8)
    np.testing.assert_array_equal(noisy,original)
    assert suppress_clicks(clean) is clean
    assert out.shape == (BLOCK,) and out.dtype == np.float32


def test_menu_uses_authoritative_local_state(monkeypatch):
    mixer=Mixer()
    mixer.add("local","Local",local=True)
    mixer.add("guest","Guest")
    app=SimpleNamespace(root=object(),role=Mock(**{"get.return_value":"Host"}),
                        host=SimpleNamespace(hub=SimpleNamespace(mixer=mixer)),
                        card_devices=[{"id":"local","name":"Local"},
                                      {"id":"guest","name":"Guest","local":True},
                                      {"id":"stale","name":"Stale","local":True}])
    tools=room_tools.RoomTools(app)
    menus=[]
    def menu(*args,**options):
        commands={}
        menus.append(commands)
        return SimpleNamespace(add_command=lambda label,command:commands.update({label:command}),
                               add_separator=lambda:None,tk_popup=lambda *_:None,destroy=lambda:None)
    monkeypatch.setattr(room_tools.tk,"Menu",menu)
    event=SimpleNamespace(x_root=0,y_root=0)
    tools.menu(event,0)
    menus[-1]["Enable noise filter (this computer only)"]()
    assert mixer.local_noise_filter("local") is True
    tools.menu(event,0)
    menus[-1]["Disable noise filter (this computer only)"]()
    assert mixer.local_noise_filter("local") is False
    for index in (1,2):
        tools.menu(event,index)
        assert not any("noise filter" in label for label in menus[-1])
    app.role.get.return_value="Guest"
    tools.menu(event,0)
    assert not any("noise filter" in label for label in menus[-1])


def test_mixed_room_filters_only_selected_local_output(monkeypatch):
    noisy=fixture_block()
    mixer=Mixer()
    mixer.add("local","Local",local=True)
    mixer.add("guest","Guest")
    spy=Mock(wraps=suppress_clicks)
    monkeypatch.setattr(audio,"suppress_clicks",spy)
    mixer.toggle_local_noise_filter("guest")
    assert mixer.local_noise_filter("guest") is None
    assert not mixer.devices["guest"].suppress_noise
    now=10000
    def render(winner):
        nonlocal now
        mixer.pinned=winner
        output=None
        for _ in range(2):
            for d in mixer.devices.values():
                d.push(now-mixer.delay_ms,noisy,now)
            output=mixer.render(now)
            now+=20
        return output
    np.testing.assert_array_equal(render("local"),noisy)
    spy.assert_not_called()
    mixer.toggle_local_noise_filter("local")
    np.testing.assert_array_equal(render("local"),suppress_clicks(noisy))
    count=spy.call_count
    np.testing.assert_array_equal(render("guest"),noisy)
    assert spy.call_count==count
    mixer.master_muted=True
    np.testing.assert_array_equal(render("local"),0)
    mixer.master_muted=False
    mixer.set_mute("local",True,personal=True)
    render("local")
    assert spy.call_count==count
    mixer.set_mute("local",False,personal=True)
    mixer.toggle_local_noise_filter("local")
    np.testing.assert_array_equal(render("local"),noisy)
    mixer.remove("local");mixer.add("new","New",local=True)
    assert mixer.local_noise_filter("new") is False


@pytest.mark.parametrize("rate",[48000,96000])
def test_direct_callback_on_off_and_mutes(monkeypatch,rate):
    mixer=Mixer()
    output=SimpleNamespace(feed=Mock())
    sender=LocalSender(SimpleNamespace(mixer=mixer,output=output),lambda *_:None)
    mixer.add(sender.id,"Local",local=True)
    source=fixture_block(rate)
    expected=source if rate==RATE else source[::2]
    spy=Mock(wraps=suppress_clicks)
    monkeypatch.setattr(local_sender,"suppress_clicks",spy)
    class Stream:
        def __init__(self,**kwargs):
            self.callback=kwargs["callback"]
        def __enter__(self):
            t=time.perf_counter()
            def block():
                self.callback(source[:,None],len(source),
                              SimpleNamespace(currentTime=t,inputBufferAdcTime=t-.02),None)
                return output.feed.call_args.args[0]
            np.testing.assert_array_equal(block(),expected)
            spy.assert_not_called()
            mixer.toggle_local_noise_filter(sender.id)
            np.testing.assert_array_equal(block(),suppress_clicks(expected))
            sender.select_device(17)
            assert mixer.local_noise_filter(sender.id) is True
            mixer.set_mute(sender.id,True,personal=True)
            np.testing.assert_array_equal(block(),0)
            mixer.set_mute(sender.id,False,personal=True)
            mixer.master_muted=True
            np.testing.assert_array_equal(block(),0)
            mixer.master_muted=False
            mixer.toggle_local_noise_filter(sender.id)
            np.testing.assert_array_equal(block(),expected)
            assert spy.call_count==1
            sender.done.set()
            return self
        def __exit__(self,*args):
            pass
    monkeypatch.setitem(sys.modules,"sounddevice",SimpleNamespace(
        InputStream=Stream,query_devices=lambda *_:{"default_samplerate":rate}))
    sender.capture(3)
