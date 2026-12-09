"""Calibrated horizontal gate for the iPhone main camera, in a metre-scale room."""
from pathlib import Path
import os
import subprocess


def configure(camera, spec):
    # Keep the registered pixel focal length while using the real entrance pupil.
    camera.data.lens = 5.96
    camera.data.sensor_width = camera.data.lens * spec['resolution'][0] / spec['fx']
    camera.data.dof.use_dof = True
    camera.data.dof.aperture_fstop = 1.6
    camera.data.dof.focus_distance = 2.7


def develop(source, destination):
    script = Path(__file__).with_name('post.py')
    subprocess.run([os.environ.get('PYTHON') or os.environ.get('POST_PYTHON', 'python3'), str(script),
                    str(source), str(destination)], check=True)
