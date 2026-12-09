"""Publish finished frames atomically for readers staging an ongoing render."""
import errno
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory


def publish_still(draw, scene, path):
    """Readers may consume individual PNGs while the rest of the shot is rendering."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.frame-', dir=path.parent) as temp:
        staged = Path(temp)/path.name
        draw(scene, staged)
        staged.replace(path)
        # The temporary directory also owns the phone's linear EXR.


def link_frame(source, dest):
    """Link a frame atomically, copying only when source and destination span volumes."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.samefile(source):
        return
    with TemporaryDirectory(dir=dest.parent) as temp:
        staged = Path(temp)/dest.name
        try:
            os.link(source.resolve(), staged)
        except OSError as error:
            if error.errno != errno.EXDEV:
                raise
            shutil.copyfile(source, staged)
        staged.replace(dest)
