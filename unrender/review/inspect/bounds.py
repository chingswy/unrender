"""Project evaluated mesh vertices through Blender cameras. Return world bounds in metres and signed frame margins in pixels."""
import bpy
import numpy as np
from mathutils import Matrix, Vector
from unrender.pipeline.common import from_args, select_camera
from .scene import meshes, read, write


def world_vertices(objects, graph):
    chunks = []
    for obj in objects:
        ev = obj.evaluated_get(graph)
        mesh = ev.data
        if not mesh.vertices:
            continue
        xyz = np.empty(len(mesh.vertices)*3, dtype=np.float32)
        mesh.vertices.foreach_get('co', xyz)
        matrix = np.asarray(ev.matrix_world)
        chunks.append(xyz.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3])
    if not chunks:
        raise ValueError('Framing requires at least one evaluated vertex')
    return np.concatenate(chunks)


def projected_margins(points, camera, poses, resolution, graph, pixel_aspect=(1, 1)):
    """Each row describes the unoccluded projected vertex extent; clipped vertices are counted separately."""
    w, h = resolution
    proj = np.asarray(camera.calc_matrix_camera(graph, x=w, y=h, scale_x=pixel_aspect[0], scale_y=pixel_aspect[1]))
    rows = []
    for pose in poses:
        view = np.asarray(Matrix(pose).normalized().inverted())
        local = points @ view[:3, :3].T + view[:3, 3]
        z = -local[:, 2]
        good = z > 0 if camera.data.type == 'PERSP' else np.ones(len(z), dtype=bool)
        clip = local[good] @ proj.T[:3] + proj[:, 3]
        margins = None
        if len(clip):
            xy = (clip[:, :2]/clip[:, 3:4]+1) * [.5*w, .5*h]
            left, bottom = xy.min(axis=0)
            right, top = (w, h)-xy.max(axis=0)
            margins = dict(left=left, right=right, top=top, bottom=bottom)
        outside = (z < camera.data.clip_start) | (z > camera.data.clip_end)
        rows.append(dict(margins_px=margins, minimum_px=min(margins.values()) if margins else None,
                         depth_clipped_vertices=int(outside.sum())))
    return rows


def fit_ortho(camera, pose, margins, resolution, margin_px, graph, aspect):
    """Return an orthographic camera spec fitting the projected subject, preserving an adequate frame."""
    w, h = resolution
    if camera.data.type != 'ORTHO' or not 0 <= 2*margin_px < min(w, h):
        raise ValueError('Fitting requires an orthographic camera and padding below half the short edge')
    pose = Matrix(pose)
    scale = camera.data.ortho_scale
    if min(margins.values()) < margin_px:
        left, right, top, bottom = (margins[k] for k in ('left', 'right', 'top', 'bottom'))
        factor = max((w-left-right)/(w-2*margin_px), (h-top-bottom)/(h-2*margin_px))
        if factor <= 0:
            raise ValueError('Cannot fit a zero-area subject')
        projection = camera.calc_matrix_camera(graph, x=w, y=h, scale_x=aspect[0], scale_y=aspect[1])
        # Preserve the lens shift as the orthographic rectangle changes size.
        dx = ((left-right)/w + (factor-1)*projection[0][3]) / projection[0][0]
        dy = ((bottom-top)/h + (factor-1)*projection[1][3]) / projection[1][1]
        pose.translation += pose.to_quaternion() @ Vector((dx, dy, 0))
        scale *= factor
    return dict(type='ortho', ortho_scale=scale, shift_x=camera.data.shift_x,
                shift_y=camera.data.shift_y, camera_to_world=[list(row) for row in pose])


def run(a):
    scene, specs, _ = from_args(a)
    graph = bpy.context.evaluated_depsgraph_get()
    points = world_vertices(meshes(scene, a.collection), graph)
    output = dict(bounds_m=[points.min(axis=0).tolist(), points.max(axis=0).tolist()], cameras={})
    supplied = read(a.poses) if a.poses else None
    for name in a.names or [a.camera]:
        cam = select_camera(scene, specs, name, a.scale)
        resolution = [scene.render.resolution_x, scene.render.resolution_y]
        poses = supplied if supplied is not None else [cam.matrix_world]
        aspect = (scene.render.pixel_aspect_x, scene.render.pixel_aspect_y)
        rows = projected_margins(points, cam, poses, resolution, graph, aspect)
        if a.fit_margin_px is not None:
            for pose, row in zip(poses, rows):
                fit = fit_ortho(cam, pose, row['margins_px'], resolution, a.fit_margin_px, graph, aspect)
                row['fitted_camera'] = {**specs[name], **fit}
        output['cameras'][name] = dict(resolution=resolution, poses=rows)
    return write(a.out, output)
