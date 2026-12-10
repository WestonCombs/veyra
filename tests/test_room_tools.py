import numpy as np
import pytest

from michub.audio import BLOCK, Mixer
from michub.room_media import RoomMedia


def test_host_unmute_restores_priority_without_overriding_personal_mute():
    mixer = Mixer()
    quiet, loud = '01' * 8, '02' * 8
    mixer.add(quiet, 'Quiet')
    mixer.add(loud, 'Loud')
    def render(now):
        for key, volume in ((quiet, .025), (loud, .3)):
            mixer.devices[key].push(now-mixer.delay_ms, np.full(BLOCK, volume, dtype=np.float32), now)
        mixer.render(now)
    mixer.set_mute(loud, True)
    render(1000)
    assert mixer.output_source == quiet
    mixer.set_mute(loud, True, personal=True)
    mixer.set_mute(loud, False)
    render(1020)
    assert mixer.output_source == quiet
    assert mixer.devices[loud].self_muted and not mixer.devices[loud].host_muted
    mixer.set_mute(loud, False, personal=True)
    for tick in range(1040, 1240, 20):
        render(tick)
    assert mixer.output_source == loud


def test_caption_subscription_receives_only_selected_mix_frames():
    broker = RoomMedia()
    a, b = '01' * 8, '02' * 8
    broker.subscribe('viewer', [a], [a,b])
    block = np.ones(BLOCK, dtype=np.float32)*.1
    broker.publish(b'L', b, block)
    broker.publish(b'T', None, block)
    broker.publish(b'T', b, block)
    broker.publish(b'L', a, block)
    packets = broker.drain('viewer')
    assert [p[:9] for p in packets] == [b'T'+bytes.fromhex(b), b'L'+bytes.fromhex(a)]
    assert all(len(p)==1929 for p in packets)
    assert not broker.drain('viewer')
