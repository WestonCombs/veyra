"""Suppress short broadband transients in a 20 ms, 48 kHz mono block."""

import numpy as np

_WINDOW = np.full(15, 1 / 15, dtype=np.float32)
_SUBFRAME = 48  # One millisecond at the mixer sample rate.


def suppress_clicks(samples):
    """Attenuate unusual treble bursts while retaining the low speech band."""
    low = np.convolve(np.pad(samples, (7, 7), mode="edge"), _WINDOW, mode="valid")
    high = samples - low
    treble = high.reshape(-1, _SUBFRAME)
    power = np.mean(treble * treble, axis=1)
    bass = low.reshape(-1, _SUBFRAME)
    bass_power = np.mean(bass * bass, axis=1)
    baseline = max(float(np.median(power)), 0.000009)
    # Require both a rise above nearby treble and energy outside the speech band.
    threshold = np.maximum(6 * baseline, .18 * bass_power)
    gain = np.clip(np.sqrt(threshold / np.maximum(power, baseline)), .16, 1)
    if np.all(gain == 1):
        return samples
    # Extend the attenuation into neighboring milliseconds to cover click tails.
    edges = np.r_[gain[0], np.minimum(gain[:-1], gain[1:]), gain[-1]]
    ramp = np.arange(_SUBFRAME, dtype=np.float32) / _SUBFRAME
    envelope = edges[:-1, None] + (edges[1:] - edges[:-1])[:, None] * ramp
    return low + high * envelope.ravel()
