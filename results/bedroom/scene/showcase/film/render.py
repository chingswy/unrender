"""Export the master MP4 or its ten review stills through the shared GPU runner."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from prepare import BUILD, DATA, FILM, PUBLIC, REPO, read

CHECK_SECONDS = (0.5, 3.3, 4.6, 9.0, 17.3, 19.1, 25.8, 33.0, 36.3, 41.0)
COMPOSITION = "UnrenderShowcaseV3"
REMOTION = FILM / "node_modules/.bin/remotion"
FFMPEG = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]


def streams(path):
    return json.loads(
        subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)])
    )["streams"]


def export(destination, stills=False):
    plan, clock = read(DATA / "conform.json"), read(DATA / "clock.json")
    fps = clock["fps"]
    destination.parent.mkdir(parents=True, exist_ok=True)
    command = [str(REMOTION), "render", "src/index.tsx", COMPOSITION]
    flags = ["--image-format=png", "--muted", "--concurrency=3", "--is-production=false"]
    if stills:
        frames = ",".join(str(round(t * fps)) for t in CHECK_SECONDS)
        subprocess.run([*command, str(destination), *flags, f"--frames={frames}"], cwd=FILM, check=True)
        return
    start, end = clock["finale_events"]["hold"]
    hold = end - start + 1
    hold_at = clock["sections"]["finale"]["start"] + plan["shift"] + start
    total = clock["frames"] + plan["shift"]
    assert hold_at + hold == total and hold_at == clock["cues"]["resolve"] + plan["shift"]
    with TemporaryDirectory(dir=destination.parent) as directory:
        work = Path(directory)
        picture = work / "motion.mp4"
        subprocess.run(
            [
                *command,
                str(picture),
                *flags,
                "--codec=h264",
                "--crf=14",
                "--x264-preset=slow",
                "--pixel-format=yuv420p",
                "--color-space=bt709",
                f"--frames=0-{hold_at - 1}",
            ],
            cwd=FILM,
            check=True,
        )
        info = streams(picture)[0]
        timescale = info["time_base"].split("/")[1]
        # Intra-code every exposure of the paper hold with the same quantizer.
        # Re-encoding it as moving footage changes the grain between frames.
        color = (
            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1,"
            "setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709"
        )
        subprocess.run(
            [
                *FFMPEG,
                "-loop",
                "1",
                "-framerate",
                str(fps),
                "-i",
                str(PUBLIC / plan["finale"][start]["front"]),
                "-frames:v",
                str(hold),
                "-vf",
                color,
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "slow",
                "-qp",
                "14",
                "-g",
                "1",
                "-colorspace",
                "bt709",
                "-color_trc",
                "bt709",
                "-color_primaries",
                "bt709",
                "-video_track_timescale",
                timescale,
                str(work / "hold.mp4"),
            ],
            check=True,
        )
        playlist = work / "picture.ffconcat"
        playlist.write_text(f"file 'motion.mp4'\nduration {hold_at / fps:.9f}\nfile 'hold.mp4'\n")
        timing = f"setts=pts=PTS:dts=(N-{info['has_b_frames']})/({fps}*TB):duration=1/({fps}*TB)"
        master = work / "master.mp4"
        subprocess.run(
            [
                *FFMPEG,
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(playlist),
                "-i",
                str(PUBLIC / "score.wav"),
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-c:v",
                "copy",
                "-bsf:v",
                timing,
                "-c:a",
                "aac",
                "-b:a",
                "256k",
                "-movflags",
                "+faststart",
                "-af",
                "volume=0.10dB",
                "-metadata",
                "title=Unrender | One iPhone photo to editable 3D",
                str(master),
            ],
            check=True,
        )
        video, audio = streams(master)
        assert (video["width"], video["height"], video["avg_frame_rate"], int(video["nb_frames"])) == (
            1920,
            1080,
            "30/1",
            total,
        )
        assert audio["channels"] == 2 and audio["sample_rate"] == "48000"
        master.replace(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="Output MP4, or directory when rendering stills")
    parser.add_argument("--stills", action="store_true", help="Render the ten edit checkpoints as RGB PNGs")
    parser.add_argument(
        "--gpu-runner",
        type=Path,
        default=os.environ.get("SHOWCASE_GPU_RUNNER", REPO / "scripts/gpu_lock.py"),
        help="Shared Python lock wrapper accepting -- COMMAND (or SHOWCASE_GPU_RUNNER)",
    )
    args = parser.parse_args()
    runner = args.gpu_runner.resolve()
    if not runner.is_file():
        parser.error("Set --gpu-runner or SHOWCASE_GPU_RUNNER to the shared lock wrapper.")
    subprocess.run(
        [
            sys.executable,
            str(runner),
            "--",
            sys.executable,
            "-c",
            "import sys; from pathlib import Path; from render import export; "
            "export(Path(sys.argv[1]), sys.argv[2]=='stills')",
            str(args.destination.resolve()),
            "stills" if args.stills else "master",
        ],
        cwd=FILM,
        check=True,
    )
