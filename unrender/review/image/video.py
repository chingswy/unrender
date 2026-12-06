"""Decode video in presentation order. Return stream fps, count and adjacent 8-bit working-grid MAE, optionally save a numbered sheet."""

import json
import math
import subprocess
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from unrender.core.reference import as_rgb
from unrender.core.resolution import WORKING_SHORT_EDGE, working_size


def review_video(path, *, expected=None, still_at=None, sheet=None, still_out=None, reference_still=None,
                 short_edge=WORKING_SHORT_EDGE, mae_width=None):
    """Optional expectation keys: fps, frames, width, height, codec. Still indices start at zero."""
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames,duration", "-of", "json", str(path)
    ]))["streams"][0]
    rate = probe.get("avg_frame_rate", "0/0")
    if rate in ("0/0", "0/1"):
        rate = probe["r_frame_rate"]
    fps = float(Fraction(rate))
    if mae_width is not None and mae_width < 1:
        raise ValueError("mae_width must be positive")
    cap = cv2.VideoCapture(str(path))
    previous, still = None, None
    decoded, deltas, frames = 0, [], []
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            h, w = frame.shape[:2]
            metric_size = (mae_width, max(1, round(mae_width*h/w))) if mae_width else working_size((w, h), short_edge)
            measured = cv2.resize(frame, metric_size, interpolation=cv2.INTER_AREA)
            if decoded == still_at:
                still = frame
            if previous is not None:
                deltas.append(float(cv2.absdiff(measured, previous).mean()))
            if sheet:
                thumb = cv2.resize(frame, (128, max(1, round(128*h/w))), interpolation=cv2.INTER_AREA)
                frames.append(Image.fromarray(thumb[:, :, ::-1]))
            previous = measured
            decoded += 1
    finally:
        cap.release()
    if not decoded:
        raise ValueError(f"no decoded frames in {path}")
    if still_at is not None and still is None:
        raise ValueError(f"frame {still_at} outside decoded length {decoded}")
    if still is None and (still_out or reference_still is not None):
        raise ValueError("supply a still_at index for still export/comparison")
    result = dict(**probe, fps=fps, decoded=decoded, mae_size_px=list(metric_size), adjacent_mae_8bit=deltas,
                  minimum_interframe_MAE_8bit=round(min(deltas), 3) if deltas else None,
                  maximum_interframe_MAE_8bit=round(max(deltas), 3) if deltas else None)
    actual = dict(frames=decoded, fps=fps, width=w, height=h, codec=probe["codec_name"])
    checks = {}
    for key, value in (expected or {}).items():
        if key not in actual:
            raise ValueError(f"unknown video expectation {key!r}")
        checks[key] = math.isclose(actual[key], float(value), rel_tol=1e-5) if key == "fps" else actual[key] == value
    result.update(checks=checks, passed=all(checks.values()))
    if still is not None:
        result["still_at"] = still_at
        if still_out:
            Path(still_out).parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(still[:, :, ::-1]).save(still_out)
        if reference_still is not None:
            ref = cv2.resize(np.asarray(as_rgb(reference_still)), (w, h), interpolation=cv2.INTER_AREA)
            result["still_mae_8bit"] = float(cv2.absdiff(still[:, :, ::-1], ref).mean())
    if sheet:
        cols = min(decoded, 12)
        cw, ch = frames[0].size
        contact = Image.new("RGB", (cols*cw, math.ceil(decoded/cols)*(ch+16)), "#e9e7e2")
        draw = ImageDraw.Draw(contact)
        for i, pic in enumerate(frames):
            x, y = i%cols*cw, i//cols*(ch+16)
            contact.paste(pic, (x, y))
            draw.text((x+4, y+ch+1), str(i), fill="#38464d")
        Path(sheet).parent.mkdir(parents=True, exist_ok=True)
        contact.save(sheet, quality=87)
    return result
