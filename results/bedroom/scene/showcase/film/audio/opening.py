"""Score the assembly from its published shot events and splice into the mastered bed."""

import numpy as np
from unrender.film import audio as synth
from unrender.film.audio import SR, time


def opening(events, bpm, shift, body):
    FPS = events["fps"]
    SPF = SR // FPS
    shutter = events["shutter"]
    end = shutter + 16
    rng = np.random.default_rng(328215)
    music = np.zeros((end * SPF, 2))
    foley = np.zeros_like(music)
    records = []

    def stereo(track, at, sound, peak, pan=0):
        offset = round(at * SPF)
        theta = (pan + 1) * np.pi / 4
        voice = sound * (peak / max(np.max(np.abs(sound)), 0.00001))
        start, stop = max(0, offset), min(len(track), offset + len(voice))
        if stop > start:
            track[start:stop] += voice[start - offset : stop - offset, None] * [np.cos(theta), np.sin(theta)]

    def note(frame, midi, length, peak, pan=0, pad=False):
        stereo(music, frame, synth.pluck(midi, length, pad), peak, pan)

    # The shutter is beat one. The same 128 BPM phase continues into Structure.
    beat = FPS * 60 / bpm
    for i, (midi, length, level, pan) in enumerate(
        [
            (59, 0.75, 0.052, -0.36),
            (66, 0.76, 0.058, 0.27),
            (63, 0.59, 0.063, -0.13),
            (68, 0.70, 0.077, 0.28),
            (64, 0.77, 0.090, -0.33),
            (71, 0.74, 0.092, 0.26),
            (68, 0.69, 0.101, -0.08),
            (66, 0.58, 0.108, 0.32),
        ]
    ):
        note(shutter - (8 - i) * beat, midi, length, level, pan)
    for i, midi in enumerate((52, 56, 59, 64)):
        note(shutter - 4 * beat + 0.8 * i, midi, 1.85, 0.036 + i * 0.005, -0.56 + i * 0.34, True)
    for i, midi in enumerate((47, 54, 59, 64, 66)):
        note(shutter + i * 0.14, midi, 0.74, 0.15 if i == 0 else 0.091 - i * 0.006, -0.42 + i * 0.21)
    t = time(0.25)
    stereo(
        music,
        shutter,
        np.sin(2 * np.pi * (52 * t + 2.7 * (1 - np.exp(-t / 0.035))))
        * (1 - np.exp(-t / 0.005))
        * np.exp(-t / 0.068),
        0.22,
    )
    stereo(music, shutter - 27, synth.riser(0.9, 180, 1500, rng), 0.047, 0.10)
    el = events["elements"]

    def lay(name, first, last, wave, peak, pan):
        stereo(foley, first, wave, peak, pan)
        records.append(dict(cue=name, frame=first, last=last, effect="Assembly Foley"))

    def fabric(name, first, last, pan, color, flaps):
        wave = synth.cloth((last - first + 1) / FPS, color, flaps, rng)
        lay(name, first, last, wave, 0.062, pan)

    for key, pan, color in [("cardigan", -0.57, 2100), ("overshirt", -0.38, 2650)]:
        a = el[key]
        fabric(key + " flight", a["start"], a["impact"], pan, color, 1.1)
        fabric(key + " catch", a["impact"], min(a["settle"], a["impact"] + 9), pan, color * 0.72, 1.8)
    sheet = el["duvet"]
    fabric("Duvet flutter", sheet["start"], sheet["impact"] + 2, 0.57, 1950, 3.0)
    wave = synth.impact(rng)
    lay("Duvet landing", sheet["impact"], sheet["impact"] + 11, wave, 0.097, 0.41)
    chair = el["office"]
    first, hit, settle = (chair[k] for k in ("start", "impact", "settle"))
    roll = synth.caster((settle - first + 1) / FPS, (hit - first) / FPS, rng)
    lay("Caster roll", first, settle, roll, 0.091, 0.12)
    stop = synth.caster_stop(rng)
    lay("Caster soft stop", hit, hit + len(stop) // SPF, stop, 0.050, -0.02)
    click = synth.blade_shutter(rng)
    lay("Blade shutter", shutter, shutter + 5, click, 0.205, -0.09)

    opening = music + foley
    opening[:480] *= np.linspace(0, 1, 480)[:, None]
    # Crossfade the clean musical tail after its last pre-roll contact and before the first typed key.
    begin = (shutter + 6) * SPF
    alpha = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, end * SPF - begin)))[:, None]
    opening[begin:] = opening[begin:] * (1 - alpha) + body[begin - shift * SPF : (end - shift) * SPF] * alpha
    mix = np.concatenate((opening, body[(end - shift) * SPF :]))
    return mix, records
