"""Deterministic 48 kHz voices and mixing primitives. Times are seconds and pan is −1 to +1."""

from math import tau
import numpy as np
from scipy.signal import butter, sosfilt

SR = 48000


def put(bus, when, wave, level, pan=0):
    """Add a mono voice to a stereo bus with equal-power pan, clipping at its ends."""
    off = round(when * SR)
    start = max(0, -off)
    size = min(len(bus) - off, len(wave)) - start
    if size <= 0:
        return
    theta = (pan + 1) * np.pi / 4
    bus[off + start : off + start + size] += wave[start : start + size, None] * (
        level * np.array([np.cos(theta), np.sin(theta)])
    )


def tone(midi, seconds, voice):
    """Render pad, bass, felt key or FM tine to a mono waveform."""
    if voice not in ("pad", "bass", "felt", "tine"):
        raise ValueError(voice)
    freq = 440 * 2 ** ((midi - 69) / 12)
    t = np.arange(max(1, round(seconds * SR))) / SR
    p = tau * freq * t
    if voice == "pad":
        wave = (
            sum(np.sin(p * ratio + 0.10 * np.sin(t * 2.6 + i)) for i, ratio in enumerate([0.998, 1.002, 1]))
            / 3
        )
        wave += 0.19 * np.sin(2 * p) + 0.08 * np.sin(3 * p)
        env = (1 - np.exp(-t / 0.13)) * np.minimum(1, (t[-1] - t) / 0.23) ** 2
    elif voice == "bass":
        wave = np.sin(p) + 0.32 * np.sin(2 * p) * np.exp(-t / 0.14) + 0.14 * np.sin(3 * p) * np.exp(-t / 0.09)
        env = (1 - np.exp(-t / 0.012)) * np.exp(-t / 0.58) * np.minimum(1, (t[-1] - t) / 0.085) ** 2
    else:
        # FM tine over a second, beating resonator, with a softer upper octave at night.
        colour = 0.95 if voice == "tine" else 0.32
        wave = np.sin(p + colour * np.sin(2 * p) * np.exp(-t / 0.12)) + 0.22 * np.sin(p * 2.005) * np.exp(
            -t / 0.38
        )
        env = (
            (1 - np.exp(-t / 0.006))
            * np.exp(-t / (0.33 if voice == "tine" else 0.57))
            * np.minimum(1, (t[-1] - t) / 0.12) ** 2
        )
    wave *= env
    return wave


def drum(kind, rng):
    """Render a kick, tom, brush or hat using the supplied noise generator."""
    dur = dict(kick=0.30, brush=0.17, hat=0.09, tom=0.22)[kind]
    t = np.arange(round(SR * dur)) / SR
    if kind == "kick":
        wave = np.sin(tau * (47 * t + 4.6 * (1 - np.exp(-t / 0.040)))) * np.exp(-t / 0.080)
    elif kind == "tom":
        wave = np.sin(tau * (125 * t + 2.3 * (1 - np.exp(-t / 0.036)))) * np.exp(-t / 0.062)
    else:
        bands = [1400, 5900] if kind == "brush" else [3700, 6750]
        noise = sosfilt(butter(2, bands, fs=SR, btype="bandpass", output="sos"), rng.standard_normal(len(t)))
        wave = (
            noise + 0.28 * np.sin(tau * 186 * t) * np.exp(-t / 0.023) if kind == "brush" else noise
        ) * np.exp(-t / (0.035 if kind == "brush" else 0.021))
    wave *= np.minimum(1, t / 0.002) * np.minimum(1, (t[-1] - t) / 0.012)
    return wave


def effect(kind, duration, rng):
    """Render a wipe, slide, whoosh, tick, key, send, clock, shutter, cursor or switch."""
    t = np.arange(max(2, round(duration * SR))) / SR
    noise = rng.standard_normal(len(t))
    if kind in ("whoosh", "wipe", "slide"):
        lo, hi = {"whoosh": (180, 4650), "wipe": (300, 4900), "slide": (145, 3500)}[kind]
        filtered = sosfilt(butter(3, [lo, hi], btype="bandpass", fs=SR, output="sos"), noise)
        wave = filtered * np.clip(np.sin(np.pi * t / t[-1]), 0, 1) ** 1.65
        if kind == "slide":
            wave += (
                0.20
                * np.sin(tau * (118 * t + 33 * t * t))
                * np.clip(np.sin(np.pi * t / t[-1]), 0, 1) ** 1.6
                * (0.55 + 0.45 * np.cos(tau * 18 * t))
            )
    else:
        pitch = {
            "tick": 675,
            "key": 588,
            "send": 675,
            "clock": 820,
            "shutter": 185,
            "cursor": 890,
            "switch": 342,
        }[kind] * rng.uniform(0.92, 1.07)
        wave = np.zeros(len(t))
        contacts = {"shutter": [0, 0.036, 0.072], "switch": [0, 0.012, 0.037], "key": [0, 0.009]}.get(
            kind, [0]
        )
        body = sosfilt(
            butter(2, [170, 3600 if kind != "clock" else 2200], btype="bandpass", fs=SR, output="sos"), noise
        )
        for i, start in enumerate(contacts):
            u = np.maximum(0, t - start)
            mix = 0.58 if kind in ("shutter", "switch", "key", "cursor") else 0.12
            wave += (
                (t >= start)
                * np.minimum(1, u / 0.0035)
                * np.exp(-u / (0.015 if kind in ("tick", "clock") else 0.009))
                * (np.sin(tau * pitch * u) + 0.28 * np.sin(tau * pitch * 2.36 * u) + mix * body)
                / (i * 0.45 + 1)
            )
        wave *= np.minimum(1, (t[-1] - t) / 0.008)
    wave = sosfilt(butter(8, 5700, fs=SR, output="sos"), wave)
    return wave


def time(seconds):
    """Sample times for a voice with a positive-duration envelope."""
    samples = round(SR * seconds)
    if samples < 2:
        raise ValueError("An envelope requires at least two samples")
    return np.arange(samples) / SR


def band(signal, lo, hi):
    """Apply a third-order Butterworth bandpass in Hz."""
    return sosfilt(butter(3, [lo, hi], fs=SR, btype="bandpass", output="sos"), signal)


def riser(seconds, low, high, rng):
    """Rising filtered noise with a 45 ms release."""
    t = time(seconds)
    noise = band(rng.normal(size=len(t)), low, high) * np.sin(np.pi * t / (2 * t[-1])) ** 2
    return noise * np.minimum(1, (t[-1] - t) / 0.045)


def pluck(midi, length, pad=False):
    """Render the soft two-oscillator pluck or its sustained pad variation."""
    t = time(length)
    f = 440 * 2 ** ((midi - 69) / 12)
    p = 2 * np.pi * f * t
    phase = 0.5 * np.sin(2 * p) * np.exp(-t / 0.09)
    if pad:
        wave = (np.sin(0.999 * p) + np.sin(1.002 * p)) * 0.5 + 0.13 * np.sin(2 * p)
        env = (1 - np.exp(-t / 0.10)) * np.minimum(1, (t[-1] - t) / 0.22) ** 2
    else:
        wave = np.sin(p + phase) + 0.18 * np.sin(2.004 * p)
        env = (1 - np.exp(-t / 0.008)) * np.exp(-t / 0.40) * np.minimum(1, (t[-1] - t) / 0.09) ** 2
    return wave * env


def cloth(seconds, color, flaps, rng):
    """Synthesize a swish with a specified noise cutoff and number of flaps."""
    t = time(seconds)
    u = t / t[-1]
    fibers = band(rng.normal(size=len(t)), 185, color)
    env = np.sin(np.pi * u) ** 1.2 * (0.68 + 0.32 * np.cos(2 * np.pi * (flaps * u + u * u * 0.6)))
    return fibers * env


def impact(rng):
    """Muffled low-frequency fabric landing."""
    t = time(0.38)
    wave = (
        (
            0.67 * np.sin(2 * np.pi * (72 * t + 1.1 * (1 - np.exp(-t / 0.045))))
            + band(rng.normal(size=len(t)), 80, 650)
        )
        * (1 - np.exp(-t / 0.014))
        * np.exp(-t / 0.077)
    )
    return wave


def caster(seconds, impact_seconds, rng):
    """Wheel tread rolling to a stop at the specified impact time."""
    t = time(seconds)
    speed = np.interp(t, [0, 0.20, impact_seconds, t[-1]], [0, 1, 0.54, 0])
    tread = band(rng.normal(size=len(t)), 75, 800)
    rotation = np.cumsum(15 * speed + 3) / SR
    roll = (
        tread * (0.38 + 0.62 * np.cos(2 * np.pi * rotation) ** 4) + 0.14 * np.sin(2 * np.pi * rotation * 5)
    ) * speed**0.9
    return roll


def caster_stop(rng):
    """Damped wheel-stop contact."""
    t = time(0.145)
    stop = (
        (band(rng.normal(size=len(t)), 100, 730) + 0.4 * np.sin(2 * np.pi * 118 * t))
        * (1 - np.exp(-t / 0.004))
        * np.exp(-t / 0.027)
    )
    return stop


def blade_shutter(rng):
    """Three filtered blade contacts on two short resonances."""
    t = time(0.17)
    click = np.zeros_like(t)
    for onset, strength, decay in [(0, 1, 0.010), (0.034, 0.67, 0.012), (0.081, 0.31, 0.012)]:
        u = np.maximum(0, t - onset)
        body = band(rng.normal(size=len(t)), 350, 3300)
        click += (
            (t >= onset)
            * strength
            * (1 - np.exp(-u / 0.0018))
            * np.exp(-u / decay)
            * (0.69 * body + 0.44 * np.sin(2 * np.pi * 480 * u) + 0.32 * np.sin(2 * np.pi * 198 * u))
        )
    return click
