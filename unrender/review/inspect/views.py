"""Render named cameras on a single build or a native top-left, half-open pixel window on one camera."""
from contextlib import nullcontext
from pathlib import Path

from unrender.camera import intrinsics as camera
from unrender.pipeline import render
from unrender.pipeline.common import build_case, from_args, select_camera, still
from .passes import render_pass
from .scene import meshes, read


def set_camera_border(scene, box):
    """Set a half-open pixel window on the supplied full-frame raster."""
    w, h = scene.render.resolution_x, scene.render.resolution_y
    x0, y0, x1, y1 = box
    if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
        raise ValueError(f'Box {box} falls outside {w}x{h}')
    r = scene.render
    r.resolution_percentage = 100
    r.use_border = r.use_crop_to_border = True
    # Blender truncates normalized float32 endpoints to integer boundaries.
    def boundary(i, n):
        return (i+.25)/n if 0 < i < n else i/n
    r.border_min_x, r.border_max_x = boundary(x0, w), boundary(x1, w)
    r.border_min_y, r.border_max_y = boundary(h-y1, h), boundary(h-y0, h)
    return [x0, y0, x1, y1]


def render_crop(scene, resolution, box_xyxy, out, *, scale=None):
    w, h = resolution
    x0, y0, x1, y1 = box_xyxy
    if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
        raise ValueError(f'Native window {box_xyxy} falls outside {w}x{h}')
    width, height = camera.render_size((w, h), scale, window_size=(x1-x0, y1-y0))
    r = scene.render
    r.resolution_x, r.resolution_y = width, height
    if (r.resolution_x, r.resolution_y) != (width, height):
        raise ValueError('The requested pixel window exceeds the Blender camera raster limit')
    crop_w, crop_h = camera.render_size((x1-x0, y1-y0), scale)
    left = min(round(x0*width/w), width-crop_w)
    top = min(round(y0*height/h), height-crop_h)
    box = set_camera_border(scene, [left, top, left+crop_w, top+crop_h])
    path = render.still(scene, out)
    print(f'Native window {box_xyxy} -> pixel window {box} on {width}x{height}: {path}')
    return path


def run_crop(a):
    scene, specs, _ = from_args(a)
    return render_crop(scene, specs[a.camera]['resolution'], a.box, a.out, scale=a.scale)


def run_views(a):
    views = read(a.views) if a.views else list(a.names or [a.camera])
    views = [dict(camera=v) if isinstance(v, str) else v for v in views]
    if a.names and a.views:
        by_name = {v.get('name', v['camera']): v for v in views}
        views = [by_name[name] for name in a.names]
    if not views:
        raise ValueError('Supply at least one view')
    scene, specs, module = build_case(a.case, views[0]['camera'], samples=a.samples, scale=a.scale, upto=a.upto)
    return render_views(scene, specs, views, a.out, scale=a.scale, module=module)


def render_views(scene, specs, views, out_dir, *, scale=None, module=None):
    """Render view records against a built scene. Each record can scope visibility, pass and destination."""
    result = []
    for view in views:
        if isinstance(view, str):
            view = {'camera': view}
        name = view['camera']
        select_camera(scene, specs, name, scale)
        kind = view.get('pass', 'rgb')
        suffix = '.exr' if kind in ('ids', 'depth') else '.png'
        path = Path(out_dir) / view.get('out', view.get('name', name) + suffix)
        if path in result:
            raise ValueError(f'Duplicate output in view list: {path}')
        hook = getattr(module, 'view', None)
        with hook(scene, specs[name]) if hook else nullcontext():
            hidden = []
            try:
                if view.get('collection'):
                    keep = set(meshes(scene, view['collection']))
                    hidden = [o for o in meshes(scene) if o not in keep]
                    for obj in hidden:
                        obj.hide_render = True
                if kind == 'rgb':
                    still(module, scene, path)
                else:
                    render_pass(scene, path, kind, ids=view.get('labels'))
            finally:
                for obj in hidden:
                    obj.hide_render = False
        result.append(path)
    return result
