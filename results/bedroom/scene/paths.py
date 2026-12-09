"""Shared tools live in the nearest project or repository containing unrender/."""
from pathlib import Path


def shared_root():
    for parent in Path(__file__).resolve().parents[1:]:
        if (parent / 'unrender').is_dir():
            return parent
    raise FileNotFoundError('No ancestor of the scene directory contains unrender/')


SHARED_ROOT = shared_root()
