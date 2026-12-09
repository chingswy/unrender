"""Build public/score.wav and the frame-accurate Foley cue sheet from prepared shot events."""

import argparse
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from scipy.io import wavfile

FILM = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FILM))
from prepare import DATA, PUBLIC, REPO, read, write

sys.path.insert(0, str(REPO))
from unrender.film.audio import SR
from unrender.film.mastering import mastered_pcm
from arrangement import arrange
from opening import opening


def build(destination):
    clock = read(DATA / "clock.json")
    assembly = read(DATA / "assembly-events.json")
    shift = read(DATA / "conform.json")["shift"]
    bed, effects = arrange(clock)
    mix, cues = opening(assembly, clock["bpm"], shift, mastered_pcm(bed))
    expected = (clock["frames"] + shift) * SR // clock["fps"]
    assert mix.shape == (expected, 2) and np.max(np.abs(mix)) < 1
    join = assembly["shutter"] + 6 - shift
    for row in effects:
        if row["last"] >= join:
            cues.append({**row, "frame": max(join, row["frame"]) + shift, "last": row["last"] + shift})
    cues.sort(key=lambda r: r["frame"])
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=destination.parent, suffix=".wav", delete=False) as stream:
        wavfile.write(stream, SR, mix.astype("float32"))
    Path(stream.name).replace(destination)
    write(DATA / "sfx.json", dict(fps=clock["fps"], count=len(cues), events=cues))
    print(f"{destination}: {len(mix)} stereo samples, {len(cues)} sound cues")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", type=Path, default=PUBLIC / "score.wav", help="Output float WAV (default public/score.wav)"
    )
    build(parser.parse_args().out)
