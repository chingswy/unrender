"""Decode the master, check the frame grid and audio levels, and make a contact sheet.

Optional reference media enable exact comparisons of every frame and the score.
"""

import argparse
import csv
import hashlib
import json
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path

import av
import numpy as np
from PIL import Image, ImageDraw
from scipy.io import wavfile

from prepare import DATA, PUBLIC, REPO, read
from render import CHECK_SECONDS, streams

sys.path.insert(0, str(REPO))
from unrender.film.audio import SR
from unrender.film.mastering import decode, loudness_curve, measure


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def compare_audio(left, right):
    if left.shape != right.shape:
        raise ValueError(f"Channel/sample count mismatch: {left.shape} vs {right.shape}")
    diff = np.subtract(left, right, dtype=np.float64)
    return dict(
        max_sample_difference=float(np.abs(diff).max()), rms_difference=float(np.sqrt(np.mean(diff**2)))
    )


def audio_checks(master, reference, previous_wav, count, out):
    wav = PUBLIC / "score.wav"
    rate, score = wavfile.read(wav)
    assert rate == SR and score.shape == (count, 2)
    pcm = decode(master)
    assert count <= len(pcm) < count + 1024 and np.isfinite(pcm).all()
    ends, (short, detail) = loudness_curve(pcm[:count])
    np.savetxt(
        out / "loudness.csv",
        np.column_stack((ends, short, detail)),
        delimiter=",",
        fmt="%.5f",
        header="window_end_seconds,short_term_3s_lufs,detail_500ms_lufs",
        comments="",
    )
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axis = plt.subplots(figsize=(9, 3.5), layout="constrained")
    axis.plot(ends, detail, color="#a8b7ba", linewidth=0.9, label="500 ms")
    axis.plot(ends, short, color="#176372", linewidth=1.7, label="3 seconds")
    axis.axhline(-14, color="#b9562b", linestyle="--", linewidth=1, label="Integrated target")
    axis.set(xlabel="Seconds", ylabel="LUFS", xlim=(0, count / SR))
    axis.legend(loc="lower left", ncol=3)
    fig.savefig(out / "loudness.png", dpi=150)
    plt.close(fig)
    result = dict(
        wav=measure(wav),
        encoded=measure(master),
        wav_sha256=digest(wav),
        stereo_sample_frames=count,
        decoded_aac_padding=len(pcm) - count,
        short_term_lufs=[float(np.nanmin(short)), float(np.nanmax(short))],
    )
    if reference:
        other = decode(reference)
        result["reference_aac"] = measure(reference)
        result["encoded_vs_reference_aac"] = compare_audio(pcm, other)
        result["wav_vs_reference_aac"] = compare_audio(score, other[:count])
    if previous_wav:
        rate, previous = wavfile.read(previous_wav)
        assert rate == SR
        result["wav_vs_reference_wav"] = compare_audio(score, previous)
        result["reference_wav_sha256"] = digest(previous_wav)
        result["reference_wav"] = measure(previous_wav)
    return result


def difference(first, second):
    delta = np.abs(np.subtract(first, second, dtype=np.int16))
    return int(delta.max()), float(delta.mean())


def still_check(path, native, old):
    """Measure the uncompressed PNG in both display RGB and the master's native 4:2:0 representation."""
    with Image.open(path) as image:
        still = np.asarray(image.convert("RGB"))
    size = "1920x1080"

    def ffmpeg_raw(args, data=None):
        return subprocess.run(
            ["ffmpeg", "-v", "error", *args, "-frames:v", "1", "-f", "rawvideo", "-"],
            input=data,
            capture_output=True,
            check=True,
        ).stdout

    # Retain full-resolution CPU decode and the declared BT.709 matrix/range.
    decoded = ffmpeg_raw(
        [
            "-f",
            "rawvideo",
            "-pix_fmt",
            "yuv420p",
            "-s",
            size,
            "-i",
            "-",
            "-vf",
            "zscale=matrixin=709:rangein=limited:chromalin=left:range=full:filter=bicubic,format=gbrp",
            "-pix_fmt",
            "rgb24",
        ],
        native.tobytes(),
    )
    rgb_peak, rgb_mae = difference(still, np.frombuffer(decoded, np.uint8).reshape(still.shape))
    # The Remotion master ingests PNGs with this zscale conversion before x264.
    source = ffmpeg_raw(
        [
            "-i",
            str(path),
            "-vf",
            "zscale=matrix=709:range=limited:primariesin=709:primaries=709:transferin=709:transfer=709",
            "-pix_fmt",
            "yuv420p",
        ]
    )
    yuv_peak, yuv_mae = difference(native, np.frombuffer(source, np.uint8).reshape(native.shape))
    row = dict(rgb_mae=rgb_mae, rgb_max=rgb_peak, native_yuv_mae=yuv_mae, native_yuv_max=yuv_peak)
    if old:
        with Image.open(old / path.name) as image:
            peak, mean = difference(still, np.asarray(image.convert("RGB")))
        row.update(original_composition_rgb_max=peak, original_composition_rgb_mae=mean)
    return row


def picture_checks(master, reference, stills, original_stills, clock, plan, out):
    total, fps = clock["frames"] + plan["shift"], clock["fps"]
    checkpoints = {round(t * fps) for t in CHECK_SECONDS}
    tiles = checkpoints | {round(t * fps) for t in np.arange(0, total / fps, 3)} | {total - 1}
    tiles.update(s["start"] + plan["shift"] for name, s in clock["sections"].items() if name != "open")
    sheet = Image.new("RGB", (320 * 5, 204 * ((len(tiles) + 4) // 5)), "#151719")
    draw = ImageDraw.Draw(sheet)
    rows, selected = [], {}
    expected = (1920, 1080)
    with ExitStack() as stack:
        current = stack.enter_context(av.open(str(master))).decode(video=0)
        other = stack.enter_context(av.open(str(reference))).decode(video=0) if reference else None
        for index in range(total):

            def next_frame(iterator):
                f = next(iterator, None)
                if (
                    f is None
                    or (f.width, f.height) != expected
                    or f.pts * f.time_base * fps != index
                    or f.format.name != "yuv420p"
                ):
                    raise ValueError(f"Unexpected frame format or PTS at {index}")
                return f

            frame = next_frame(current)
            ref = next_frame(other) if other is not None else frame
            if other is not None:
                raw = frame.to_ndarray()
                baseline = ref.to_ndarray()
                if np.array_equal(raw, baseline):
                    row = (0, 0.0, 0, 0.0)
                else:
                    row = (
                        *difference(raw, baseline),
                        *difference(frame.to_ndarray(format="rgb24"), ref.to_ndarray(format="rgb24")),
                    )
                rows.append((index, *row))
            if index in checkpoints and stills:
                path = stills / f"element-{index:04}.png"
                selected[index] = still_check(path, ref.to_ndarray(), original_stills)
            if index in tiles:
                tile = sorted(tiles).index(index)
                x, y = 320 * (tile % 5), 204 * (tile // 5)
                image = frame.to_image().resize((320, 180), Image.Resampling.LANCZOS)
                sheet.paste(image, (x, y))
                draw.text((x + 8, y + 185), f"{index / fps:.2f} s   /   f{index}", fill="white")
        if next(current, None) is not None or (other is not None and next(other, None) is not None):
            raise ValueError("Unexpected extra frames")
    sheet.save(out / "contact-sheet.jpg", quality=91, subsampling=0)
    stats = dict(decoded_frames=total, frame_rate=fps, duration=total / fps, stills=selected)
    if selected:
        stats["still_frames_over_one_rgb"] = [i for i, r in selected.items() if r["rgb_mae"] > 1]
        stats["still_frames_over_one_native_yuv"] = [
            i for i, r in selected.items() if r["native_yuv_mae"] > 1
        ]
    if rows:
        with (out / "frames.csv").open("w") as stream:
            writer = csv.writer(stream)
            writer.writerow(["frame", "native_yuv_max", "native_yuv_mae", "rgb_max", "rgb_mae"])
            writer.writerows(rows)
        for k, offset in (("native_yuv", 1), ("rgb", 3)):
            stats[k] = dict(
                max_sample=max(r[offset] for r in rows),
                mean_absolute=float(np.mean([r[offset + 1] for r in rows])),
                worst_frame_mae=max(r[offset + 1] for r in rows),
            )
        stats["changed_frames"] = sum(r[1] > 0 for r in rows)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument(
        "--out", type=Path, required=True, help="Directory for measurements, CSV and contact sheet"
    )
    parser.add_argument("--reference", type=Path, help="Published MP4 for full decode comparison")
    parser.add_argument("--reference-wav", type=Path, help="Published pre-encode float WAV")
    parser.add_argument("--stills", type=Path, help="PNG directory from render.py --stills")
    parser.add_argument(
        "--original-stills", type=Path, help="Optional source-composition PNGs for lossless comparison"
    )
    args = parser.parse_args()
    clock, plan = read(DATA / "clock.json"), read(DATA / "conform.json")
    args.out.mkdir(exist_ok=True, parents=True)
    result = {"master_sha256": digest(args.master)}
    if args.reference:
        result["reference_sha256"] = digest(args.reference)
    video, audio = streams(args.master)
    assert video["codec_name"] == "h264" and video["color_space"] == "bt709" and audio["codec_name"] == "aac"
    assert audio["sample_rate"] == "48000" and audio["channels"] == 2
    result["picture"] = picture_checks(
        args.master, args.reference, args.stills, args.original_stills, clock, plan, args.out
    )
    result["audio"] = audio_checks(
        args.master,
        args.reference,
        args.reference_wav,
        result["picture"]["decoded_frames"] * SR // clock["fps"],
        args.out,
    )
    (args.out / "checks.json").write_text(json.dumps(result, indent=2) + "\n")
    meter = result["audio"]["encoded"]
    if abs(meter["integrated_lufs"] + 14) > 0.05 or meter["true_peak_dbtp"] > -1:
        raise ValueError(f"Delivery loudness outside target: {meter}")
    print(
        f"{result['picture']['decoded_frames']} frames, {meter['integrated_lufs']} LUFS, "
        f"{meter['true_peak_dbtp']} dBTP. Measurements in {args.out}"
    )


if __name__ == "__main__":
    main()
