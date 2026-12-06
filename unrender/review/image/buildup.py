"""Compose labelled stills, a scene move and synchronized turntables into H.264. Width is pixels, holds and wipes are seconds."""
import math
import re
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

from unrender.core.resolution import WORKING_SHORT_EDGE, working_size


def fit(img, w, h, *, allow_upscale=True):
    s = min(w / img.shape[1], h / img.shape[0])
    if not allow_upscale:
        s = min(1., s)
    small = cv2.resize(img, (round(img.shape[1] * s), round(img.shape[0] * s)), interpolation=cv2.INTER_AREA)
    out = np.zeros((h, w, 3), np.uint8)
    y, x = (h - small.shape[0]) // 2, (w - small.shape[1]) // 2
    out[y:y + small.shape[0], x:x + small.shape[1]] = small
    return out


def label(img, text):
    img = img.copy()
    scale = img.shape[0] / 900
    font, thick = cv2.FONT_HERSHEY_SIMPLEX, max(1, round(2 * scale))
    (tw, th), base = cv2.getTextSize(text, font, scale, thick)
    pad = round(14 * scale)
    box = img[pad:pad + th + base + 2 * pad, pad:pad + tw + 2 * pad]
    box[:] = (box * 0.45).astype(np.uint8)
    cv2.putText(img, text, (2 * pad, 2 * pad + th), font, scale, (255, 255, 255), thick, cv2.LINE_AA)
    return img


def diagonal_wipe(a, b, t, soft=0.02):
    """t=0 shows a, t=1 shows b; b enters from the bottom-right corner."""
    h, w = a.shape[:2]
    d = (np.arange(w)[None, :] / w + np.arange(h)[:, None] / h) / 2  # 0 top-left .. 1 bottom-right
    m = np.clip((d - (1 - t * (1 + soft))) / soft, 0, 1)[..., None]
    return (a * (1 - m) + b * m).astype(np.uint8)


def background(frame):
    # Sample the perimeter so a passing detail in one corner cannot set the matte.
    edges = np.concatenate((frame[0, ::8, :3], frame[-1, ::8, :3],
                            frame[::8, 0, :3], frame[::8, -1, :3]))
    return np.median(edges, axis=0).astype(np.uint8)


def transparent(frame):
    return frame.shape[2] == 4 and frame[:, :, 3].min() < 255


def foreground(frame, bg):
    if transparent(frame):
        return frame[:, :, 3]
    # Allow for rounding and ringing in compressed video on a solid background.
    low = np.maximum(bg.astype(int) - 6, 0)
    high = np.minimum(bg.astype(int) + 6, 255)
    return cv2.bitwise_not(cv2.inRange(frame[:, :, :3], low, high))


class Turntable:
    """Measure one fixed crop on the first pass, then stream it during composition."""

    def __init__(self, source, rgb_panel):
        self.path = Path(source)
        self.rgb_panel = rgb_panel
        self.images = None
        self.fps = None
        if self.path.is_dir():
            files = (p for p in self.path.iterdir() if p.suffix.lower() in {'.png', '.jpg', '.jpeg'})
            self.images = sorted(files, key=lambda p: [int(v) if v.isdigit() else v
                                                        for v in re.split(r'(\d+)', p.name)])
        union = None
        self.count = 0
        self.bg = None
        for frame in self.frames():
            bg = background(frame)
            mask = foreground(frame, bg)
            if self.bg is None and not transparent(frame):
                self.bg = bg
            if union is None:
                union = mask.copy()
            elif union.shape == mask.shape:
                cv2.bitwise_or(union, mask, dst=union)
            else:
                raise ValueError(f'{source}: frame dimensions change during the loop')
            self.count += 1
        if union is None or not union.any():
            raise ValueError(f'{source}: no foreground frames')
        x, y, w, h = cv2.boundingRect(union)
        pad = max(2, round(.01 * h))
        left, top = max(0, x - pad), max(0, y - pad)
        right, bottom = min(union.shape[1], x + w + pad), min(union.shape[0], y + h + pad)
        self.crop = (slice(top, bottom), slice(left, right))
        self.aspect = (right - left) / (bottom - top)

    def frames(self):
        if self.images is None:
            cap = cv2.VideoCapture(str(self.path))
            try:
                if not cap.isOpened():
                    raise ValueError(f'Cannot open {self.path}')
                self.fps = cap.get(cv2.CAP_PROP_FPS)
                while True:
                    ok, frame = cap.read()
                    if not ok:
                        break
                    yield self.panel(frame)
            finally:
                cap.release()
        else:
            for path in self.images:
                frame = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
                if frame is None:
                    raise ValueError(f'Cannot read {path}')
                if frame.dtype == np.uint16:
                    frame = (frame // 257).astype(np.uint8)
                if frame.ndim == 2:
                    frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
                yield self.panel(frame)

    def panel(self, frame):
        if self.rgb_panel:
            h, w = frame.shape[:2]
            if w != 3 * h:
                raise ValueError(f'{self.path}: expected three square panels for --rgb-panel')
            return frame[:, :h]
        return frame

    def tile(self, frame, size, matte):
        crop = frame[self.crop]
        rgb = crop[:, :, :3]
        if transparent(frame):
            alpha = crop[:, :, 3:] / np.float32(255)
            rgb = np.rint(rgb * alpha + matte * (1 - alpha)).astype(np.uint8)
        else:
            bg = background(frame)
            if not np.array_equal(bg, matte):
                rgb = rgb.copy()
                rgb[foreground(crop[:, :, :3], bg) == 0] = matte
        interpolation = cv2.INTER_AREA if size[1] < crop.shape[0] else cv2.INTER_CUBIC
        return cv2.resize(rgb, size, interpolation=interpolation)


def turntable_page(inputs, rgb_panel, w, h, output_fps):
    *sources, title = inputs
    tracks = [Turntable(path, rgb_panel) for path in sources]
    rates = [t.fps for t in tracks if t.fps is not None]
    fps = rates[0] if rates else output_fps
    count = tracks[0].count
    if fps <= 0 or any(not math.isclose(r, fps, rel_tol=1e-5) for r in rates):
        raise ValueError('Turntable videos must have a common positive frame rate')
    if any(t.count != count for t in tracks):
        raise ValueError('Turntable inputs must have the same frame count for one rotation')

    matte = next((t.bg for t in tracks if t.bg is not None), np.full(3, 208, np.uint8))
    header, gap = math.ceil(.095 * h), max(1, round(.008 * h))
    available_width = w - (len(tracks) + 1) * gap
    height = math.floor(min(h - header - gap, available_width / sum(t.aspect for t in tracks)))
    if height < 1:
        raise ValueError('Output too small for the turntable page')
    widths = [max(1, round(t.aspect * height)) for t in tracks]
    left = (w - sum(widths) - gap * (len(tracks) - 1)) // 2
    top = header + (h - header - gap - height) // 2

    def pages():
        for frames in zip(*(t.frames() for t in tracks), strict=True):
            page = np.full((h, w, 3), matte, np.uint8)
            x = left
            for t, frame, width in zip(tracks, frames, widths):
                page[top:top + height, x:x + width] = t.tile(frame, (width, height), matte)
                x += width + gap
            yield label(page, title)

    return resample(pages(), count, fps, output_fps)


def resample(frames, count, src_fps, dst_fps):
    """Sample all tracks on the same output clock, keeping the loop duration."""
    frames = iter(frames)
    index = -1
    for j in range(max(1, round(count * dst_fps / src_fps))):
        target = min(count - 1, int(j * src_fps / dst_fps))
        while index < target:
            frame = next(frames)
            index += 1
        yield frame


def buildup(steps, out, *, video=None, turntables=(), rgb_panel=False, hold=2.0, wipe=0.5, fps=30, width=None, short_edge=WORKING_SHORT_EDGE):
    """Write an H.264 build-up from labelled steps and optional synchronized tracks (seconds, pixels)."""
    if not steps:
        raise ValueError("need at least one labelled still")
    if turntables and len(turntables) not in (3, 4):
        raise ValueError("--turntables takes 2 or 3 sources followed by a label")
    if rgb_panel and not turntables:
        raise ValueError("--rgb-panel requires --turntables")
    if fps < 1 or (width is not None and width < 2) or not 0 <= wipe <= hold:
        raise ValueError("provide a positive fps, width >= 2 and 0 <= wipe <= hold")

    first = cv2.imread(str(steps[0][0]))
    if first is None:
        raise ValueError(f"Cannot read {steps[0][0]}")
    if width is None:
        w, h = working_size(first.shape[1::-1], short_edge)
        w, h = w+w%2, h+h%2
    else:
        w = width // 2 * 2
        h = max(2, round(w * first.shape[0] / first.shape[1]) // 2 * 2)
    stills = []
    for path, title in steps:
        frame = first if not stills else cv2.imread(str(path))
        if frame is None:
            raise ValueError(f"Cannot read {path}")
        stills.append(label(fit(frame, w, h, allow_upscale=width is not None), title))

    clip = []
    if video:
        cap = cv2.VideoCapture(str(video[0]))
        src_fps = cap.get(cv2.CAP_PROP_FPS) or fps
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            clip.append(label(fit(frame, w, h), video[1]))
        cap.release()
        if not clip:
            raise ValueError(f"Cannot read {video[0]}")

    page = iter(())
    if turntables:
        page = turntable_page(turntables, rgb_panel, w, h, fps)
    opening = next(page, None)
    n_hold, n_wipe = round((hold - wipe) * fps), round(wipe * fps)

    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as staging:
        video = Path(staging) / out.name
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
               "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "18",
               "-pix_fmt", "yuv420p", str(video)]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as enc:
            for i, img in enumerate(stills):
                nxt = stills[i + 1] if i + 1 < len(stills) else (clip[0] if clip else opening)
                for _ in range(n_hold if nxt is not None else n_hold + n_wipe):
                    enc.stdin.write(img.tobytes())
                if nxt is not None:
                    for k in range(1, n_wipe + 1):
                        enc.stdin.write(diagonal_wipe(img, nxt, k / n_wipe).tobytes())
            if clip:
                for frame in resample(clip, len(clip), src_fps, fps):
                    enc.stdin.write(frame.tobytes())
            if opening is not None:
                enc.stdin.write(opening.tobytes())
                for frame in page:
                    enc.stdin.write(frame.tobytes())
        if enc.returncode:
            raise subprocess.CalledProcessError(enc.returncode, cmd)
        video.replace(out)
    return out
