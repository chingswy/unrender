"""Compare upright reference/render files on the reference pixel grid. Write JPEG panels and unit-range MAE/MSE/IoU JSON."""

from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .crop import checked_box
from .grid import draw_grid
from unrender.core.io import write_json
from unrender.core.resolution import WORKING_SHORT_EDGE, check_alignment, working_size
from .silhouette import align_labels
from unrender.core.labels import mask_plane


def _read(path):
    # Keep the legacy OpenCV decode and white alpha matte for comparable metrics.
    raw = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if raw is None:
        raise ValueError(f"cannot read image: {path}")
    with Image.open(path) as header:
        orientation = header.getexif().get(274, 1)
    transforms = {2: Image.Transpose.FLIP_LEFT_RIGHT, 3: Image.Transpose.ROTATE_180,
                  4: Image.Transpose.FLIP_TOP_BOTTOM, 5: Image.Transpose.TRANSPOSE,
                  6: Image.Transpose.ROTATE_270, 7: Image.Transpose.TRANSVERSE, 8: Image.Transpose.ROTATE_90}
    if raw.dtype == np.uint16:
        raw = (raw // 257).astype(np.uint8)
    if orientation in transforms:
        raw = np.asarray(Image.fromarray(raw).transpose(transforms[orientation]))
    return raw


def _rgb(raw):
    if raw.ndim == 2:
        return cv2.cvtColor(raw, cv2.COLOR_GRAY2RGB)
    if raw.shape[2] == 4:
        alpha = raw[:, :, 3:4].astype(np.float32) / 255
        raw = (raw[:, :, :3]*alpha + 255*(1-alpha)).astype(np.uint8)
    return cv2.cvtColor(raw, cv2.COLOR_BGR2RGB)


def compare(reference, render, out, *, ref_mask=None, render_mask=None, step=None, width=None,
            box=None, marks=(), short_edge=WORKING_SHORT_EDGE, native=False, notes=None):
    """Default metrics use the working grid. An explicit legacy width retains source-grid scoring."""
    ref = _rgb(_read(reference))
    h, w = ref.shape[:2]
    raw = _read(render)
    alpha = raw[:, :, 3] if raw.ndim == 3 and raw.shape[2] == 4 else None
    roi = checked_box(box, (w, h))
    x, y, r, b = roi
    crop_size = r-x, b-y
    if width is not None and width < 1:
        raise ValueError("width must be positive")
    if step is None:
        step = max(10, round(max(crop_size)/200)*10)
    if step < 1:
        raise ValueError("grid step must be positive")
    working = width is None and not native
    if working:
        panel_size = working_size(crop_size, short_edge)
        scale = min(1., short_edge/min(crop_size))
    else:
        scale = 1. if width is None else min(1., width/crop_size[0])
        panel_size = tuple(max(1, round(v*scale)) for v in crop_size)

    def resized(image, size):
        if image.shape[1::-1] == size:
            return image
        return cv2.resize(image, size, interpolation=cv2.INTER_AREA)

    full_grid = panel_size if box is None and working else (w, h)
    check_alignment((w, h), (w, h), full_grid, "area", "reference", notes)
    check_alignment(raw.shape[1::-1], (w, h), full_grid, "area", "render", notes)
    if raw.shape[:2] != (h, w) and box is None and working:
        # Both full frames can go directly to the common review grid.
        ren = _rgb(resized(raw, panel_size))
    else:
        ren = _rgb(resized(raw, (w, h))[y:b, x:r])
    ref = ref[y:b, x:r]
    if working:
        ref, ren = resized(ref, panel_size), resized(ren, panel_size)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)

    def panel(im):
        return draw_grid(resized(im, panel_size), roi, step, scale, marks=marks, gutters=box is not None)

    def save(name, rgb):
        if not cv2.imwrite(str(out/name), cv2.cvtColor(np.asarray(rgb), cv2.COLOR_RGB2BGR)):
            raise OSError(f"could not write {out/name}")

    metrics = {}
    ren_mask = render_mask if render_mask is not None else alpha
    if ref_mask is not None and ren_mask is not None:
        def region(mask, name):
            source = mask_plane(mask)
            aligned = align_labels(source, full_grid[::-1], reference_size=(w, h), name=name, notes=notes)
            if box is None:
                return aligned
            return align_labels(aligned[y:b, x:r], ref.shape[:2])

        m1, m2 = region(ref_mask, "reference mask"), region(ren_mask, "render mask")
        over = (ref*.4).astype(np.uint8)
        over[m1 & ~m2] = (255, 0, 0)
        over[~m1 & m2] = (0, 255, 255)
        over[m1 & m2] = (ref[m1 & m2]*.5 + 127).astype(np.uint8)
        iou = np.count_nonzero(m1 & m2)/max(1, np.count_nonzero(m1 | m2))
        text_scale = 1. if working else scale
        cv2.putText(over, f'IoU {iou:.3f}  red=ref only  cyan=render only', (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, .8/text_scale, (255, 255, 255), max(1, round(2/text_scale)))
        metrics["iou"] = round(iou, 4)
    else:
        over = cv2.addWeighted(ref, .5, ren, .5, 0)
    save("grid.jpg", np.hstack([panel(ref), panel(ren)]))
    save("overlay.jpg", panel(over))
    diff = cv2.absdiff(ref, ren)
    delta = diff.astype(np.float32)/255
    metrics.update(mse=round(float(np.square(delta).mean(dtype="d")), 5),
                   mae=round(float(delta.mean(dtype="d")), 4))
    heat = cv2.applyColorMap(diff.max(axis=2), cv2.COLORMAP_INFERNO)
    save("diff.jpg", panel(cv2.cvtColor(heat, cv2.COLOR_BGR2RGB)))
    write_json(out/"metrics.json", metrics)
    return metrics
