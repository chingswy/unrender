"""Rectify a photographed plane and write RGBA with source coverage in alpha."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from unrender.review.image.rectify import rectify_plane
from unrender.core.io import read_json, save_image, write_json


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("photo")
    p.add_argument("--plane", type=read_json, required=True, help="JSON {size:[w,h], quad:[TL,TR,BR,BL]} or size and rect_pixel_to_native_source_pixel")
    p.add_argument("--transform", help="write replayable plane metadata")
    p.add_argument("--mask", help="also write coverage as a grayscale file")
    p.add_argument("--out", required=True, help="RGBA PNG")
    a = p.parse_args()
    rgba, transform = rectify_plane(a.photo, a.plane)
    save_image(a.out, rgba)
    if a.mask:
        save_image(a.mask, rgba[:, :, 3])
    if a.transform:
        write_json(a.transform, transform)


if __name__ == "__main__":
    main()
