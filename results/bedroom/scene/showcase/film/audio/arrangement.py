"""The 128 BPM music bed, picture cues and effects mix. Phrase positions and durations use beats."""

import math
import numpy as np
from scipy.signal import butter, sosfilt
from unrender.film import audio as synth
from unrender.film.audio import SR, put


def music_bed(plan, rng):
    """Arrange the pitched voices and percussion from the first downbeat to the final chord."""
    FPS, BPM = plan["fps"], plan["bpm"]
    BEAT = 60 / BPM
    trim = plan["opening_trim_frames"]
    samples = (plan["frames"] + trim) * SR // FPS
    music = np.zeros((samples, 2))
    drums = np.zeros_like(music)
    send = np.zeros_like(music)

    def tone(b, midi, dur, voice, gain, pan=0):
        wave = synth.tone(midi, dur * BEAT, voice)
        put(music, b * BEAT, wave, gain, pan)
        if voice != "bass":
            put(send, b * BEAT, wave, gain, pan)

    def drum(b, kind, gain, pan=0):
        put(drums, b * BEAT, synth.drum(kind, rng), gain, pan)

    # Root, close-position inner voices and ninths. All pitch material is diatonic to E.
    chords = {
        "E": (40, [56, 59, 63, 66]),
        "A": (33, [52, 56, 59, 61]),
        "C#m": (37, [52, 56, 59, 63]),
        "Bs": (35, [54, 57 + 2, 61, 64]),
        "B": (35, [51, 54, 59, 61]),
        "F#m": (42, [52, 57, 61, 68]),
    }
    # Unbroken opening pulse, gradually opening the filter on the send.
    phrases = [
        (0, 4, "E", "photo"),
        (4, 4, "A", "photo"),
        (8, 4, "Bs", "intro"),
        (12, 4, "C#m", "drive"),
        (16, 4, "A", "drive"),
        (20, 1, "Bs", "drive"),
        (21, 3, "E", "drop"),
        (24, 4, "A", "drop"),
        (28, 4, "F#m", "groove"),
        (32, 4, "B", "groove"),
        (36, 4, "E", "groove"),
        (40, 4, "A", "groove"),
        (44, 4, "C#m", "groove"),
        (48, 2, "Bs", "groove"),
        (50, 2, "C#m", "dusk"),
        (52, 4, "C#m", "night"),
        (56, 4, "A", "bloom"),
        (60, 4, "B", "dawn"),
        (64, 7, "E", "peak"),
        (71, 7, "A", "peak"),
        (78, 4, "C#m", "peak"),
        (82, 3, "Bs", "coast"),
        (85, 2, "A", "settle"),
    ]
    for at, count, chord, role in phrases:
        root, voices = chords[chord]
        wide = role in ("drop", "peak", "coast", "bloom")
        sparse = role in ("photo", "intro", "dusk", "night", "settle")
        if wide or role in ("dusk", "night", "dawn", "settle"):
            for i, note in enumerate(voices):
                note -= 12 if role == "night" else 0
                tone(
                    at + i * 0.021,
                    note,
                    count + 0.08,
                    "pad",
                    0.105 if wide else 0.063,
                    ((i - 1.5) / 1.6) * (0.88 if wide else 0.52),
                )
        notes = (
            [0]
            if role == "night"
            else [0, 1.5]
            if role in ("dusk", "settle")
            else [0, 0.75, 2, 3.25]
            if role == "photo"
            else np.arange(0, count, 0.5)
        )
        for i, t in enumerate(notes):
            if t >= count:
                continue
            pattern = [1, 3, 0, 2, 3, 1, 0, 2]
            n = voices[pattern[(i + at // 4) % 8]]
            tone(
                at + t,
                n + (0 if role == "night" else 12),
                1.2,
                "felt" if sparse or role == "bloom" else "tine",
                (0.19 if i % 4 == 0 else 0.115),
                [-0.51, 0.31, -0.23, 0.48][i % 4],
            )
        if not sparse:
            for i, t in enumerate([0, 1.5, 2, 3.5, 4, 5.5, 6]):
                if t < count:
                    tone(at + t, root + (12 if i == 3 else 0), 0.86, "bass", 0.37 if wide else 0.30)
            for t in range(count):
                if t % 2 == 0 or role in ("peak", "drop"):
                    drum(at + t, "kick", 0.70 if wide else 0.51)
                if t % 2:
                    drum(at + t, "brush", 0.26 if wide else 0.19, -0.17)
            for i, t in enumerate(np.arange(0.5, count, 0.5)):
                drum(
                    at + t, "hat", (0.122 if i % 2 == 0 else 0.075) * (0.70 if role == "groove" else 1), 0.36
                )
        if role == "peak":
            for i, t in enumerate(np.arange(0.25, count, 0.5)):
                tone(
                    at + t,
                    voices[(i + 1) % 4] + 24,
                    0.52,
                    "tine",
                    0.087 if i % 2 else 0.056,
                    (-1) ** i * 0.68,
                )
                if i % 2:
                    drum(at + t, "hat", 0.082, -0.38)
        if role == "night":
            for t in (0, 2):
                tone(at + t, 37, 0.65, "felt", 0.075, -0.08)
        if role == "bloom":
            for i, n in enumerate([45, 52, 56, 59, 64, 69, 71]):
                tone(at + i * 0.036, n, 3.5, "felt", 0.255 - i * 0.014, (i - 3) * 0.23)
    # This accent in the pre-roll contributes to integrated loudness.
    motion = 21 / (BEAT * FPS)
    drum(motion, "kick", 0.73)
    drum(motion, "tom", 0.27, -0.2)
    for i, n in enumerate([40, 52, 59, 66]):
        tone(motion + i * 0.015, n, 1.1, "felt", 0.215 - i * 0.018, (i - 1.5) * 0.43)
    for at in (12, 21, 28, 36, 44, 50, 64, 71, 78, 82):
        for i, lead in enumerate([0.75, 0.5, 0.25]):
            drum(
                at - lead,
                "tom" if i == 2 else "brush",
                (0.08 + 0.042 * i) * (0.55 if at == 50 else 1),
                [-0.25, 0.10, 0.27][i],
            )
    resolve_beat = (plan["cues"]["resolve"] + trim) / (FPS * BEAT)
    ring = (plan["frames"] - plan["cues"]["resolve"]) / (FPS * BEAT) - 0.14
    for i, n in enumerate([40, 52, 56, 59, 64, 66, 71]):
        tone(resolve_beat + i * 0.017, n, ring, "felt", 0.29 if i < 3 else 0.17, (i - 3) * 0.24)
        if i in (1, 2, 3, 4):
            tone(resolve_beat + i * 0.018, n, ring - 0.08, "pad", 0.097, (i - 2.5) * 0.36)
    # Shared small room and opening filter. The noise riser is played by the score.
    for delay, level in [(0.096, 0.135), (0.165, 0.103), (0.236, 0.079), (0.353, 0.052), (0.473, 0.034)]:
        n = round(delay * SR)
        music[n:] += sosfilt(butter(2, 4400, fs=SR, output="sos"), send[:-n, ::-1], axis=0) * level
    put(music, 10.5 * BEAT, synth.riser(1.5 * BEAT, 340, 3500, rng), 0.09)
    beats = np.arange(samples) / (SR * BEAT)
    op = round(12 * BEAT * SR)
    filtered = sosfilt(butter(3, 1050, fs=SR, output="sos"), music[:op], axis=0)
    w = np.clip((beats[:op] - 5) / 7, 0, 1) ** 2
    music[:op] = filtered * (1 - w[:, None]) + music[:op] * w[:, None]
    knots = [
        (0, 0.60),
        (1.42, 0.60),
        (1.5, 0.92),
        (2.65, 0.62),
        (8, 0.62),
        (11.7, 0.76),
        (12, 1.02),
        (16, 1.10),
        (20.86, 1.12),
        (21, 1.60),
        (27.75, 1.47),
        (28, 0.91),
        (44, 0.94),
        (49.7, 0.87),
        (50, 0.62),
        (52, 0.28),
        (55.86, 0.25),
        (56, 1.16),
        (58, 1.03),
        (63.8, 1.21),
        (64, 1.66),
        (78, 1.72),
        (81.85, 1.76),
        (82, 1.32),
        (84.9, 1.10),
        (85, 0.80),
        (resolve_beat - 0.2, 0.60),
        (resolve_beat, 1.04),
        (resolve_beat + ring, 0.78),
    ]
    gain = np.interp(beats, *zip(*knots))[:, None]
    drums *= gain
    music = np.tanh(1.23 * (music * gain + drums))
    music = sosfilt(butter(8, 7000, fs=SR, output="sos"), music, axis=0)
    # Shorten the quiet opening pickup. Crossfade the two key tails immediately before
    # the next attack. The reveal, drop, relight and style arrangements retain their phrasing.
    remove = trim * SR // FPS
    join = round(8 * BEAT * SR) - remove
    overlap = round(0.075 * SR)
    weight = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, overlap)))[:, None]

    def shorten(bus):
        middle = (
            bus[join - overlap : join] * (1 - weight) + bus[join + remove - overlap : join + remove] * weight
        )
        return np.concatenate((bus[: join - overlap], middle, bus[join + remove :]))

    music = shorten(music)
    drums = shorten(drums)
    return music, drums


def arrange(plan):
    """Mix the cue tracks against the bed, preserving the noise sequence across both."""
    rng = np.random.default_rng(1283282)
    music, drums = music_bed(plan, rng)
    samples = len(music)
    FPS = plan["fps"]
    BEAT = 60 / plan["bpm"]
    trim = plan["opening_trim_frames"]
    # Effects use modeled resonators, filtered mechanical noise and overlapping spring contacts.
    events = []
    fx = np.zeros_like(music)
    switch = np.zeros_like(music)
    drum_ceiling = np.abs(np.tanh(1.23 * drums)).max() * 0.68

    def effect(kind, frame, duration, label, pan=0):
        f = int(frame)
        wave = synth.effect(kind, duration, rng)
        start = round(f * SR / FPS)
        loc = music[start : min(samples, start + len(wave))]
        rms = math.sqrt(np.mean(loc**2))
        target = {
            "tick": -13,
            "key": -14,
            "send": -11,
            "whoosh": -13,
            "wipe": -14,
            "slide": -11,
            "shutter": -9,
            "cursor": -10,
            "clock": -15,
            "switch": -1,
        }[kind]
        scale = min(
            rms * 10 ** (target / 20) * math.sqrt(2) / max(1e-7, np.sqrt(np.mean(wave**2))),
            drum_ceiling / max(1e-7, np.abs(wave).max()),
        )
        put(switch if kind == "switch" else fx, f / FPS, wave, scale, pan)
        events.append(
            dict(
                frame=f,
                last=min(plan["frames"] - 1, f + math.ceil(duration * FPS) - 1),
                effect=kind,
                cue=label,
            )
        )

    def sweep(kind, x, y, label, pan=0):
        effect(kind, x, (y - x + 1) / FPS, label, pan)

    c = plan["cues"]
    s = plan["sections"]
    st = s["structure"]["start"]
    # The four pre-roll cues affect the gain measurement and the RNG state at the splice.
    effect("shutter", 3, 0.17, "iPhone shutter", -0.12)
    sweep("whoosh", 21, 77, "Lounge chair · full turn", -0.38)
    sweep("slide", 23, 51, "Hook · desk opens", 0.28)
    sweep("slide", 59, 81, "Hook · desk closes", 0.17)
    sweep("whoosh", st, st + 29, "Photo shrinks to the inset", -0.32)
    for k, ends in plan["structure_phases"].items():
        if k in ("drift", "approach", "return_to_photo", "explode", "assemble"):
            sweep(
                "slide" if k in ("explode", "assemble") else "whoosh",
                st + ends[0],
                st + ends[1],
                "Structure · " + k.replace("_", " "),
                0.16,
            )
    for row in plan["structure_reveals"].values():
        effect("tick", st + row["end"], 0.095, "Reveal · " + row["label"], -0.20 + 0.40 * rng.random())
    for i, start in enumerate((13, 29, 45, 61, 77)):
        f = s["materials"]["start"] + start
        sweep("wipe", f, f + 9, "Materials · " + ["base colour", "light", "gloss", "wear", "photo"][i], 0.15)
    for pr in plan["prompts"]:
        start = s[pr["section"]]["start"]
        for i, f in enumerate(pr["keys"]):
            effect(
                "key", start + f, 0.042, "Type · " + pr["section"] + " · " + str(i + 1), 0.09 * math.sin(i)
            )
        effect("send", start + pr["send"], 0.072, "Send · " + pr["section"], 0.08)
    effect("tick", s["add"]["start"] + 69, 0.095, "Completed floor lamp", 0.25)
    start = s["relight"]["start"]
    sweep("whoosh", start + 2, start + 67, "Relight · drift into night", -0.20)
    sweep("whoosh", start + 101, start + 186, "Relight · daylight return", 0.16)
    for beat in (52, 54):
        effect("clock", round(beat * BEAT * FPS) - trim, 0.07, "Night · half-time clock", -0.31)
    effect("cursor", c["click"], 0.077, "Cursor presses the lantern", 0.27)
    effect("switch", c["lamp"], 0.115, "Lantern · physical switch spring", 0.29)
    fi = s["finale"]["start"]
    windows = plan["finale_windows"]
    event = plan["finale_events"]
    for a, b, name in [
        (0, 16, "Watercolour"),
        (windows["painted"][0], windows["watercolour"][1], "Hand-painted"),
        (windows["golden"][0], windows["painted"][1], "Golden hour"),
    ]:
        sweep("wipe", fi + a, fi + b, "Styles · " + name, 0.23)
    travel = event["desk_travel"][0]
    opening = event["cover_open"][0]
    for a, b, label in [
        (0, windows["painted"][0] - 1, "walk into room"),
        (windows["painted"][0], travel - 1, "room orbit"),
        (travel, opening - 1, "approach desk"),
        (opening, event["logo_fill"], "notebook push"),
    ]:
        sweep("whoosh", fi + a, fi + b, "Styles · " + label, -0.21)
    # These two recorded automation windows belong to the mastered music bed.
    # They predate the final cursor choreography.
    offset = s["select"]["start"]
    sweep("whoosh", offset + 9, offset + 57, "Select · chair swivel", -0.28)
    sweep("whoosh", offset + 69, offset + 102, "Select · rack glide", -0.42)

    # Limit combined effects against the score over 0.5 s, including overlapping key strikes.
    def ratio(a, b):
        return 10 * np.log10(max(1e-20, np.mean(a * a)) / max(1e-20, np.mean(b * b)))

    def window_max(a, b):
        return max(
            ratio(a[i : i + SR // 2], b[i : i + SR // 2]) for i in range(0, samples - SR // 2, SR // 10)
        )

    before = window_max(fx, music)
    fx *= min(1, 10 ** ((-7 - before) / 20), drum_ceiling / max(1e-10, np.abs(fx).max()))
    mix = music + fx + switch
    mix[:480] *= np.linspace(0, 1, 480)[:, None]
    mix[-int(SR * 0.26) :] *= np.linspace(1, 0, int(SR * 0.26))[:, None] ** 2
    return mix, events
