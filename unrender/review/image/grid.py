"""Draw a source-pixel lattice, ticks and named points/boxes on an upright RGB crop."""

import cv2
import numpy as np
from PIL import Image

from .crop import checked_box
from unrender.core.reference import as_rgb
from unrender.core.resolution import WORKING_SHORT_EDGE, working_size


def grid(image, step, scale=None, *, box=None, marks=(), short_edge=WORKING_SHORT_EDGE):
    """Return a Pillow image. Marks are dicts with label and point [x,y] or half-open box."""
    if step < 1 or (scale is not None and scale <= 0):
        raise ValueError("step and scale must be positive")
    source = as_rgb(image)
    left, top, right, bottom = checked_box(box, source.size)
    crop = np.asarray(source.crop((left, top, right, bottom)))
    if scale is None:
        w, h = working_size((right-left, bottom-top), short_edge)
        scale = min(1., short_edge / min(right-left, bottom-top))
    else:
        w, h = max(1, round((right-left)*scale)), max(1, round((bottom-top)*scale))
    out = cv2.resize(crop, (w, h), interpolation=cv2.INTER_AREA)
    return draw_grid(out, (left, top, right, bottom), step, scale, marks=marks, gutters=box is not None)


def draw_grid(pixels, source_box, step, scale, *, marks=(), gutters=False):
    """Annotate a scaled RGB panel in the coordinates of its original top-left source box."""
    left, top, right, bottom = source_box
    h, w = pixels.shape[:2]
    out = pixels.copy()
    # Put crop coordinates in gutters so the first and last ticks remain legible.
    pad_x = 10 + cv2.getTextSize(str(bottom-1), cv2.FONT_HERSHEY_SIMPLEX, .35, 1)[0][0] if gutters else 0
    pad_y = 24 if gutters else 0
    if gutters:
        out = cv2.copyMakeBorder(out, pad_y, 0, pad_x, 0, cv2.BORDER_CONSTANT, value=(25, 25, 25))
    red, gold, ink = (255, 0, 0), (255, 200, 0), (64, 250, 245)

    def pixel(x, y):
        return pad_x + round((x-left)*scale), pad_y + round((y-top)*scale)

    def label(value, xy, colour):
        cv2.putText(out, str(value), xy, cv2.FONT_HERSHEY_SIMPLEX, 0.35, colour, 1)

    for x in range(left + (-left % step), right, step):
        u, _ = pixel(x, top)
        cv2.line(out, (u, max(0, pad_y-4)), (u, pad_y+h), red if x % (step*5) == 0 else gold, 1)
        if not gutters:
            label(x, (u+2, 12), red)
        else:
            tw = cv2.getTextSize(str(x), cv2.FONT_HERSHEY_SIMPLEX, .35, 1)[0][0]
            label(x, (max(0, min(out.shape[1]-tw, u-tw//2)), pad_y-8), gold)
    for y in range(top + (-top % step), bottom, step):
        _, v = pixel(left, y)
        cv2.line(out, (max(0, pad_x-4), v), (w+pad_x, v), red if y % (step*5) == 0 else gold, 1)
        label(y, (2, v-2), gold if gutters else red)
    # Draw on the image viewport so marks near/outside the crop never cover its tick labels.
    viewport = out[pad_y:, pad_x:]
    for mark in marks:
        if "point" in mark:
            x, y = mark["point"]
            if not (left <= x < right and top <= y < bottom):
                continue
            u, v = pixel(x, y)
            cv2.drawMarker(viewport, (u-pad_x, v-pad_y), ink, cv2.MARKER_CROSS, 9, 1)
        else:
            x, y, r, b = mark["box"]
            if r <= left or x >= right or b <= top or y >= bottom:
                continue
            u, v = pixel(x, y)
            end_x, end_y = pixel(r, b)
            cv2.rectangle(viewport, (u-pad_x, v-pad_y), (end_x-pad_x-1, end_y-pad_y-1), ink, 1)
        cv2.putText(viewport, mark.get("label", ""), (max(0, u-pad_x)+4, max(10, v-pad_y-3)),
                    cv2.FONT_HERSHEY_SIMPLEX, .35, ink, 1)
    return Image.fromarray(out)
