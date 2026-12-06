"""Render a studio orbit to PNG passes and MP4 clips. Blender world metres, lens in mm, elevation in degrees."""
from contextlib import nullcontext
from tempfile import TemporaryDirectory
import math
import shutil
import subprocess
from pathlib import Path

import bpy
from mathutils import Vector

from unrender.core.resolution import WORKING_SHORT_EDGE
from unrender.review.inspect.scene import meshes as visible_meshes
from unrender.pipeline.common import from_args

BACKGROUND = "0xd0d0d0"


def bounds(objects):
    pts = [o.matrix_world @ Vector(c) for o in objects for c in o.bound_box]
    lo = Vector(min(p[i] for p in pts) for i in range(3))
    hi = Vector(max(p[i] for p in pts) for i in range(3))
    return lo, hi


def emission_material(name, build):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(emit.outputs[0], out.inputs["Surface"])
    nt.links.new(build(nt), emit.inputs["Color"])
    return mat


def normal_color(nt):
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    tf = nt.nodes.new("ShaderNodeVectorTransform")
    tf.vector_type, tf.convert_from, tf.convert_to = "NORMAL", "WORLD", "CAMERA"
    nt.links.new(geo.outputs["Normal"], tf.inputs[0])
    ma = nt.nodes.new("ShaderNodeVectorMath")
    ma.operation = "MULTIPLY_ADD"
    ma.inputs[1].default_value = (0.5, 0.5, -0.5)  # Blender camera looks down -Z; facing normals -> blue
    ma.inputs[2].default_value = (0.5, 0.5, 0.5)
    nt.links.new(tf.outputs[0], ma.inputs[0])
    return ma.outputs[0]


def clay_color(nt):
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    clay = nt.nodes.new("ShaderNodeMapRange")
    clay.inputs["To Min"].default_value, clay.inputs["To Max"].default_value = 0.85, 0.35
    nt.links.new(lw.outputs["Facing"], clay.inputs["Value"])
    return clay.outputs[0]


def mark_cage_edges(scene, objects, width):
    """Freestyle strokes on every authored edge (quads stay quads; no render-time diagonals)."""
    for mesh in {o.data for o in objects}:
        marks = mesh.attributes.get("freestyle_edge") or mesh.attributes.new("freestyle_edge", "BOOLEAN", "EDGE")
        marks.data.foreach_set("value", [True] * len(mesh.edges))
        mesh.update()
    settings = scene.view_layers[0].freestyle_settings
    for old in list(settings.linesets):
        settings.linesets.remove(old)
    lines = settings.linesets.new("cage edges")
    for feature in ("silhouette", "border", "crease", "ridge_valley", "suggestive_contour",
                    "material_boundary", "contour", "external_contour"):
        setattr(lines, "select_" + feature, False)
    lines.select_edge_mark = True
    lines.select_by_visibility = True
    lines.visibility = "VISIBLE"
    lines.linestyle = bpy.data.linestyles.new("cage")
    lines.linestyle.color = (0.04, 0.04, 0.05)
    lines.linestyle.thickness = width


def encode(out, name, fps, res, frames):
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "lavfi", "-i", f"color=c={BACKGROUND}:s={res}x{res}:r={fps}",
           "-framerate", str(fps), "-i", str(out / name / "%04d.png"),
           "-filter_complex", "[0][1]overlay=shortest=1,format=yuv420p",
           "-frames:v", str(frames), "-c:v", "libx264", "-crf", "18", str(out / f"{name}.mp4")]
    subprocess.run(cmd, check=True)


def turntable(scene, out_dir, *, collection=None, frames=72, fps=24, res=WORKING_SHORT_EDGE, engine='eevee',
              samples=16, lens=50, elevation=None, passes=('rgb', 'normal', 'wire'), wire=1.0):
    """Render an orbit on a freshly built scene. The rig and pass overrides consume the scene."""
    out = Path(out_dir).resolve()
    passes = passes.split(',') if isinstance(passes, str) else list(passes)
    if not passes or set(passes) - {'rgb', 'normal', 'wire'} or len(set(passes)) != len(passes):
        raise ValueError('Choose distinct rgb, normal or wire passes')
    if min(frames, fps, res, samples, lens, wire) <= 0 or res % 2:
        raise ValueError('Use positive settings and an even pixel size for H.264')
    meshes = visible_meshes(scene)
    if collection:
        objs = visible_meshes(scene, collection)
    else:
        objs = [o for o in meshes if any(c != scene.collection for c in o.users_collection)] or meshes
    for o in meshes:
        if o not in objs:
            o.hide_render = True
    lo, hi = bounds(objs)
    center = (lo + hi) / 2
    radius = (hi - lo).length / 2  # shadow catcher size

    ref = scene.camera
    v = (ref.matrix_world.translation - center) if ref else Vector((0, -1, 0.3))
    azimuth = math.atan2(v.x, -v.y)
    elevation = math.radians(elevation) if elevation is not None else math.atan2(v.z, v.xy.length)

    rig = bpy.data.objects.new("turntable_rig", None)
    scene.collection.objects.link(rig)
    rig.location = center
    bpy.context.view_layer.update()
    cam_data = bpy.data.cameras.new("turntable")
    cam_data.lens, cam_data.sensor_width = lens, 36.0
    cam = bpy.data.objects.new("turntable", cam_data)
    scene.collection.objects.link(cam)
    fov = 2 * math.atan(18.0 / lens)
    corners = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    rh = max((p - center).xy.length for p in corners)
    half = max(rh, (hi.z - lo.z) / 2 * math.cos(elevation) + rh * math.sin(elevation))
    dist = half * 1.1 / math.tan(fov / 2) + rh
    cam.parent = rig
    cam.location = (0, -dist * math.cos(elevation), dist * math.sin(elevation))
    cam.rotation_euler = (math.pi / 2 - elevation, 0, 0)
    cam_data.clip_start, cam_data.clip_end = dist * 0.01, dist * 10
    for light in [o for o in scene.objects if o.type == "LIGHT"]:
        world = light.matrix_world.copy()
        light.parent = rig
        light.matrix_parent_inverse = rig.matrix_world.inverted()
        light.matrix_world = world
    scene.camera = cam
    if scene.world is None:  # unlit test scenes: neutral grey environment
        scene.world = bpy.data.worlds.new("turntable")
        scene.world.color = (0.6, 0.6, 0.6)

    r = scene.render
    catcher = None
    if engine == "cycles":
        bpy.ops.mesh.primitive_plane_add(size=radius * 8, location=(center.x, center.y, lo.z))
        catcher = bpy.context.active_object
        catcher.is_shadow_catcher = True
    r.engine = "CYCLES" if engine == "cycles" else "BLENDER_EEVEE"
    r.resolution_x = r.resolution_y = res
    r.resolution_percentage = 100
    r.use_border = r.use_crop_to_border = False
    r.film_transparent = True
    r.use_compositing = False
    r.image_settings.file_format = "PNG"
    r.image_settings.color_depth = "8"
    r.image_settings.color_mode = "RGBA"
    overrides = {"normal": emission_material("tt_normal", normal_color),
                 "wire": emission_material("tt_wire", clay_color)}
    if "wire" in passes:
        mark_cage_edges(scene, objs, wire)
    subsurf = [m for o in objs for m in o.modifiers if m.type == "SUBSURF" and m.show_render]
    view = scene.view_settings
    look = (view.view_transform, view.look, view.exposure, view.gamma)

    for name in passes:
        rgb = name == "rgb"
        scene.view_layers[0].material_override = None if rgb else overrides[name]
        r.use_freestyle = name == "wire"
        if catcher:
            catcher.hide_render = not rgb
        for m in subsurf:
            m.show_render = name != "wire"
        scene.cycles.samples = scene.eevee.taa_render_samples = samples if rgb else 8
        if rgb:
            view.view_transform, view.look, view.exposure, view.gamma = look
        else:
            view.view_transform, view.look, view.exposure, view.gamma = "Standard", "None", 0.0, 1.0
        (out / name).mkdir(parents=True, exist_ok=True)
        for i in range(frames):
            rig.rotation_euler.z = azimuth + 2 * math.pi * i / frames
            r.filepath = str(out / name / f"{i:04d}.png")
            bpy.ops.render.render(write_still=True)

    if not shutil.which("ffmpeg"):
        print("ffmpeg not found: frames written, no videos")
        return
    for name in passes:
        encode(out, name, fps, res, frames)
    if len(passes) > 1:
        cmd = ["ffmpeg", "-y", "-loglevel", "error"]
        for name in passes:
            cmd += ["-i", str(out / f"{name}.mp4")]
        cmd += ["-filter_complex", f"hstack=inputs={len(passes)}", "-c:v", "libx264", "-crf", "18",
                str(out / "turntable.mp4")]
        subprocess.run(cmd, check=True)
    print("turntable:", out)


def orbit_output(scene, out, collection, module, **settings):
    """Write passes to a directory, or stage them and deliver a single combined MP4."""
    out = Path(out).resolve()
    res = settings.get('res', WORKING_SHORT_EDGE)
    if isinstance(collection, (list, tuple)) and len(collection) == 1:
        collection = collection[0]
    cutaway = getattr(module, 'cutaway', None)
    with cutaway(scene, collection, res) if cutaway else nullcontext() as defaults:
        if defaults:
            collection = defaults.get('collections', collection)
        if defaults and settings.get('elevation') is None:
            settings['elevation'] = defaults.get('elevation')
        if out.suffix.lower() != '.mp4':
            return turntable(scene, out, collection=collection, **settings)
        if not shutil.which('ffmpeg'):
            raise RuntimeError('Writing a turntable MP4 requires ffmpeg')
        out.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=out.parent) as tmp:
            turntable(scene, tmp, collection=collection, **settings)
            passes = settings.get('passes', 'rgb,normal,wire')
            passes = passes.split(',') if isinstance(passes, str) else list(passes)
            name = 'turntable' if len(passes) > 1 else passes[0]
            (Path(tmp) / f'{name}.mp4').replace(out)
    return out


def run(a):
    if a.case:
        scene, _, module = from_args(a)
    else:
        # Older scene/build.py calls the orbit with runpy after building in memory.
        import sys
        if Path(sys.argv[0]).name != 'turntable.py' or bpy.data.filepath or not bpy.context.scene.camera:
            raise ValueError('Supply a case root containing scene/build.py')
        scene, module = bpy.context.scene, None
    return orbit_output(scene, a.out, a.collection, module, frames=a.frames, fps=a.fps,
                        res=a.res, engine=a.engine, samples=a.samples, lens=a.lens,
                        elevation=a.elevation, passes=a.passes, wire=a.wire)
