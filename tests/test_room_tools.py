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


def test_guest_can_take_output_after_host_mute_cycles_and_steady_noise():
    mixer = Mixer()
    host, guest = '01' * 8, '02' * 8
    mixer.add(host, 'Host', local=True)
    mixer.add(guest, 'Guest')
    for i in range(110):
        now = 10000 + i * 20
        if i in (2, 5, 8, 10):
            mixer.set_mute(host, i in (2, 8), personal=i < 8)
        for key, amplitude in ((host, .025), (guest, .0001 if i < 95 else .012)):
            mixer.devices[key].push(now - mixer.delay_ms, np.full(BLOCK, amplitude, 'f'), now)
        output = mixer.render(now)
    assert mixer.output_source == guest
    np.testing.assert_allclose(output, .012)


def test_guest_recovers_when_driver_timestamp_misses_playout():
    mixer = Mixer()
    mixer.add('remote', 'Guest')
    mic = mixer.devices['remote']
    for now in range(10000, 11000, 20):
        mic.push_remote(now - 280, np.full(BLOCK, .05, 'f'), now, mixer.delay_ms)
        output = mixer.render(now)
    assert mixer.output_source == 'remote'
    np.testing.assert_allclose(output, .05)


def test_one_on_air_through_guest_silence_and_host_handoff():
    mixer = Mixer()
    mixer.add('host', 'Host', local=True)
    mixer.add('guest', 'Guest')
    mixer.set_mute('host', True, personal=True)

    def on_air():
        return [device['id'] for device in mixer.snapshot()['devices'] if device['active']]

    for now, volume in ((10000, .1), (10020, 0), (11000, 0)):
        mixer.devices['guest'].push(now - mixer.delay_ms, np.full(BLOCK, volume, 'f'), now)
        mixer.render(now)
        assert on_air() == ['guest']
        if not volume:
            assert mixer.output_source is None
    mixer.set_mute('host', False, personal=True)
    mixer.render(11200)
    assert on_air() == ['guest']
    mixer.devices['host'].push(11400 - mixer.delay_ms, np.full(BLOCK, .2, 'f'), 11400)
    mixer.render(11400)
    assert on_air() == ['host']
    mixer.render(12000)
    assert on_air() == ['host']
    mixer.set_mute('host', True)
    assert on_air() == ['guest']
    mixer.set_mute('guest', True)
    assert on_air() == []
