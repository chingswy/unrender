"""Lay out labelled rows of upright RGB panels with a common half-open native crop per row."""

from PIL import Image, ImageDraw, ImageFont

from .crop import checked_box
from unrender.core.reference import align_rgb, as_rgb
from unrender.core.resolution import WORKING_SHORT_EDGE, working_size


def plate(rows, *, labels=None, crop=None, panel_long_edge=None, zoom=None, short_edge=WORKING_SHORT_EDGE, notes=None):
    """Rows contain aligned same-view images. Cap panel length in pixels and preserve its aspect."""
    if (panel_long_edge is not None and panel_long_edge < 1) or (zoom is not None and zoom <= 0):
        raise ValueError("panel_long_edge and zoom must be positive")
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 22)
        caption = font.font_variant(size=11)
    except OSError:
        font = ImageFont.load_default(size=22)
        caption = ImageFont.load_default(size=11)
    paper, ink = (246, 244, 240), (46, 41, 37)
    strips = []
    reference_size = None
    for row_index, row in enumerate(rows, 1):
        images = [as_rgb(item) for item in row]
        if not images:
            raise ValueError("need at least one image per row")
        if reference_size is None:
            reference_size = images[0].size
        headings = labels if labels is not None else [""] * len(images)
        if len(headings) != len(images):
            raise ValueError("supply one label per column")
        x, y, r, b = checked_box(crop, reference_size)
        if panel_long_edge is None and zoom is None:
            w, h = working_size((r-x, b-y), short_edge)
        else:
            ratio = zoom if zoom is not None else (2 if crop else 1)
            if panel_long_edge is not None:
                ratio = min(ratio, panel_long_edge / max(r-x, b-y))
            w, h = max(1, round((r-x)*ratio)), max(1, round((b-y)*ratio))
        grid_size = reference_size if crop is not None else (w, h)
        strip = Image.new("RGB", (len(images)*(w+16), h+64), paper)
        draw = ImageDraw.Draw(strip)
        for i, (im, title) in enumerate(zip(images, headings)):
            left = 8+i*(w+16)
            draw.text((left, 9), title, font=font, fill=ink)
            panel = align_rgb(im, reference_size, grid_size, f"row {row_index} column {i+1}", notes)
            if crop is not None:
                panel = panel.crop((x, y, r, b))
            if panel.size != (w, h):
                panel = panel.resize((w, h), Image.Resampling.LANCZOS)
            strip.paste(panel, (left, 48))
            if im.size != reference_size and im.size != grid_size:
                note = f"{im.width}×{im.height} → {grid_size[0]}×{grid_size[1]} (Lanczos)"
                if draw.textlength(note, font=caption) <= w:
                    draw.text((left, h+48), note, font=caption, fill=ink)
        strips.append(strip)
    if not strips:
        raise ValueError("need at least one row")
    sheet = Image.new("RGB", (max(im.width for im in strips), sum(im.height for im in strips)), paper)
    y = 0
    for strip in strips:
        sheet.paste(strip, (0, y))
        y += strip.height
    return sheet


def pair(reference, render, *, crop=None, labels=("Reference", "Render"), panel_long_edge=None, zoom=None, short_edge=WORKING_SHORT_EDGE, notes=None):
    return plate([[reference, render]], labels=labels, crop=crop, panel_long_edge=panel_long_edge, zoom=zoom, short_edge=short_edge, notes=notes)
