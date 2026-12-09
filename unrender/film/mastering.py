"""FFmpeg integrated loudness and true peak, AAC-calibrated limiting and 48 kHz loudness curves."""

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
from scipy.signal import lfilter

from .audio import SR


def measure(path):
    """Measure a file's first audio stream with FFmpeg's EBU R128 meter."""
    log = subprocess.run(
        [
            "ffmpeg",
            "-nostats",
            "-hide_banner",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-af",
            "loudnorm=I=-14:TP=-1.5:LRA=30:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stderr
    stats = json.loads(log[log.rindex("{") : log.rindex("}") + 1])
    return {
        "integrated_lufs": float(stats["input_i"]),
        "true_peak_dbtp": float(stats["input_tp"]),
        "range_lu": float(stats["input_lra"]),
    }


def mastered_pcm(mix, target=-14.0, peak=-1.0, bitrate="256k"):
    """Calibrate a 24-bit stereo limiter against the delivery codec. Return normalized PCM."""
    with TemporaryDirectory() as directory:
        work = Path(directory)
        raw, wav, aac = (work / name for name in ("mix.wav", "limited.wav", "test.m4a"))
        wavfile.write(raw, SR, mix.astype("float32"))
        gain = target - measure(raw)["integrated_lufs"]
        for _ in range(5):
            chain = f"volume={gain:.4f}dB,alimiter=limit=0.81:attack=5:release=75:level=0:latency=1"
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", chain, "-c:a", "pcm_s24le", str(wav)],
                check=True,
            )
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-c:a", "aac", "-b:a", bitrate, str(aac)],
                check=True,
            )
            stats = measure(aac)
            delta = target - stats["integrated_lufs"]
            if abs(delta) < 0.011:
                break
            gain += delta
        if abs(delta) >= 0.16 or stats["true_peak_dbtp"] > peak:
            raise ValueError(f"AAC calibration missed target: {stats}")
        rate, pcm = wavfile.read(wav)
        assert rate == SR and pcm.dtype == np.int32
        return pcm / (2**31)


def decode(path):
    """Decode stereo float PCM at the 48 kHz measurement rate."""
    samples = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-ac",
            "2",
            "-ar",
            str(SR),
            "-f",
            "f32le",
            "-",
        ]
    )
    return np.frombuffer(samples, "<f4").reshape(-1, 2)


def loudness_curve(stereo, windows=(3.0, 0.5)):
    """Return window ends in seconds and K-weighted LUFS sampled every 100 ms."""
    if stereo.ndim != 2 or stereo.shape[1] != 2:
        raise ValueError("Expected stereo PCM, samples by channels")
    shelf = lfilter(
        [1.53512485958697, -2.69169618940638, 1.19839281085285],
        [1, -1.69065929318241, 0.73248077421585],
        stereo,
        axis=0,
    )
    weighted = lfilter([1, -2, 1], [1, -1.99004745483398, 0.99007225036621], shelf, axis=0)
    energy = np.r_[0.0, np.cumsum(np.square(weighted).sum(axis=1))]
    ends = np.arange(SR // 10, len(stereo) + 1, SR // 10)
    curves = []
    for seconds in windows:
        samples = round(SR * seconds)
        if samples < 1:
            raise ValueError("Windows must be at least one sample")
        valid = ends >= samples
        levels = np.full(len(ends), np.nan)
        levels[valid] = -0.691 + 10 * np.log10(
            (energy[ends[valid]] - energy[ends[valid] - samples]) / samples + 1e-20
        )
        curves.append(levels)
    return ends / SR, curves
