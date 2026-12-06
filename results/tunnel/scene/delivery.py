"""Tunnel delivery options and same-exposure half-float RGB / full-float Z export."""
import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import subprocess
import sys

import bpy

from unrender.pipeline import render
from unrender.pipeline import common
from unrender.review.inspect.passes import override

import materials


@dataclass
class Options:
    clay: bool = False
    mask: bool = False
    clear_spot: bool = False
    drive: bool = False
    drive_frame: int | None = None
    percent: int | None = None
    orbit: str | None = None
    camera_effects: bool = False
    save_blend: Path | None = None
    save_only: bool = False
    legacy_preview: bool = False
    linear_exr: Path | None = None
    depth_exr: Path | None = None


def prepare_cli():
    """Translate the delivery flags before entering the common outdoor dispatcher."""
    argv = common.argv()
    outputs = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    outputs.add_argument('--out', type=Path)
    outputs.add_argument('--save-blend', type=Path)
    paths, _ = outputs.parse_known_args(argv)
    save_only = paths.save_blend is not None and paths.out is None
    if save_only:
        argv = [*argv, '--out', str(paths.save_blend)]
    p = common.parser(__doc__)
    p.set_defaults(samples=None)
    group = p.add_mutually_exclusive_group()
    group.add_argument('--shot', choices=['drive'])
    group.add_argument('--drive-frame', type=int)
    p.add_argument('--clay', action='store_true')
    p.add_argument('--mask', action='store_true', help='Vehicle coverage in the alpha channel')
    p.add_argument('--camera-effects', action='store_true', help='Explicitly select the calibrated phone')
    p.add_argument('--clear-spot', action='store_true')
    p.add_argument('--save-blend', type=Path)
    p.add_argument('--linear-exr', type=Path)
    p.add_argument('--depth-exr', type=Path)
    a = p.parse_args(argv)
    if a.upto and (a.camera != 'photo' or a.mask or (a.clay and a.upto != 'clay')):
        p.error('--upto requires the photo camera and a matching surface')
    if a.clay and a.camera == 'photo' and not a.mask:
        a.upto = 'clay'
    drive = a.shot is not None or a.drive_frame is not None
    if a.samples is None:
        a.samples = 128 if drive else 112
    if drive and (a.camera != 'photo' or a.clay or a.mask or a.upto not in (None, 'camera')):
        p.error('The drive uses the photographic exposure')
    if a.shot and not save_only and a.out.suffix.lower() != '.mp4':
        p.error('Supply an MP4 for --shot drive')
    if a.camera_effects and (a.clay or a.mask or a.upto not in (None, 'camera')
                             or (a.camera not in ('photo', 'back10', 'raised') and not a.camera.startswith('orbit:'))):
        p.error('--camera-effects requires a registered perspective beauty camera')
    orbit = None
    if a.camera.startswith('orbit:'):
        orbit = a.camera
        a.camera = 'raised'
    percent = None
    if a.scale not in (None, 'native'):
        percent = int(a.scale)
        if not 1 <= percent <= 100:
            p.error('Supply a Blender percentage between 1 and 100, or native')
    forwarded = ['--camera', a.camera, '--samples', str(a.samples), '--out', str(a.out or a.save_blend)]
    for flag, value in [('upto', a.upto), ('scale', a.scale), ('shot', a.shot), ('drive-frame', a.drive_frame)]:
        if value is not None:
            forwarded.extend(['--'+flag, str(value)])
    sys.argv[sys.argv.index('--')+1:] = forwarded
    return Options(clay=a.clay, mask=a.mask, clear_spot=a.clear_spot, drive=drive, drive_frame=a.drive_frame,
                   percent=percent, orbit=orbit, camera_effects=a.camera_effects, save_blend=a.save_blend, save_only=save_only, legacy_preview=True,
                   linear_exr=a.linear_exr, depth_exr=a.depth_exr)


def post(*args):
    python = os.environ.get('PYTHON') or os.environ.get('POST_PYTHON') or shutil.which('python3')
    subprocess.run([python, str(Path(__file__).with_name('post.py')), *map(str, args)], check=True)


def save_scene(scene, path):
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                space = area.spaces.active
                space.region_3d.view_perspective = 'CAMERA'
                space.shading.color_type = 'MATERIAL'
                space.overlay.show_overlays = False
    materials.arrange_nodes()
    bpy.ops.file.pack_all()
    scene.render.filepath = '//render.png'
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path.resolve()), compress=True)


def depth_output(scene, path):
    scene.view_layers[0].use_pass_z = True
    tree = scene.compositing_node_group
    if tree is None:
        tree = bpy.data.node_groups.new('Depth export', 'CompositorNodeTree')
        scene.compositing_node_group = tree
        tree.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        layer = tree.nodes.new('CompositorNodeRLayers')
        tree.links.new(layer.outputs['Image'], tree.nodes.new('NodeGroupOutput').inputs['Image'])
    else:
        layer = next(n for n in tree.nodes if n.type == 'R_LAYERS' and n.layer in ('', scene.view_layers[0].name))
    node = tree.nodes.new('CompositorNodeOutputFile')
    node.format.media_type = 'IMAGE'
    node.format.file_format = 'OPEN_EXR'
    node.format.color_depth = '32'
    node.format.exr_codec = 'ZIP'
    node.directory = str(path.resolve().parent)
    node.file_name = ''
    node.file_output_items.new('RGBA', path.stem)
    tree.links.new(layer.outputs['Depth'], node.inputs[0])
    path.parent.mkdir(parents=True, exist_ok=True)
    return node


def still(scene, out, options, *, guard=0):
    out = Path(out)
    phone = scene['phone_exposure'] and scene.camera.data.type == 'PERSP' and out.suffix.lower() != '.exr'
    linear, depth = options.linear_exr, options.depth_exr
    if phone:
        linear = linear or out.with_suffix('.exr')
        depth = depth or out.with_name(out.stem+'_depth.exr')
    if depth:
        scene.view_layers[0].use_pass_z = True
    if options.save_blend:
        save_scene(scene, options.save_blend)
    if options.save_only:
        return
    if options.mask and not (linear or depth):
        # The shared pass supplies coverage. The delivery PNG carries it in alpha on white.
        with override(scene, 'mask'):
            tree = scene.compositing_node_group
            socket = next(n for n in tree.nodes if n.type == 'GROUP_OUTPUT').inputs['Image']
            coverage = socket.links[0].from_socket
            rgba = tree.nodes.new('CompositorNodeSetAlpha')
            rgba.inputs['Type'].default_value = 'Replace Alpha'
            rgba.inputs['Image'].default_value = (1, 1, 1, 1)
            tree.links.new(coverage, rgba.inputs['Alpha'])
            tree.links.new(rgba.outputs['Image'], socket)
            return render.still(scene, out)
    tree_before = scene.compositing_node_group
    node = depth_output(scene, depth) if depth else None
    try:
        preview_name = 'before.png' if options.legacy_preview else out.stem+'_before.png'
        render.still(scene, linear.with_name(preview_name) if phone else out)
        if linear:
            linear.parent.mkdir(parents=True, exist_ok=True)
            fmt = scene.render.image_settings
            fmt.file_format, fmt.color_mode, fmt.color_depth, fmt.exr_codec = 'OPEN_EXR', 'RGB', '16', 'ZIP'
            bpy.data.images['Render Result'].save_render(str(linear.resolve()), scene=scene)
        if phone:
            grain_frame = 0 if options.drive else scene.frame_current - scene.frame_start
            post(linear, out, '--depth', depth, '--frame', grain_frame, '--guard', guard)
        if options.mask:
            # The historical vehicle pass stores antialiased coverage in alpha over white RGB.
            import numpy as np
            image = bpy.data.images.load(str(out.resolve()))
            try:
                rgba = np.empty(len(image.pixels), np.float32)
                image.pixels.foreach_get(rgba)
                rgba.reshape(-1, 4)[:, :3] = 1
                image.pixels.foreach_set(rgba)
                image.save()
            finally:
                bpy.data.images.remove(image)
    finally:
        if node is not None:
            if tree_before is None:
                bpy.data.node_groups.remove(scene.compositing_node_group)
            else:
                tree_before.nodes.remove(node)
    return out
