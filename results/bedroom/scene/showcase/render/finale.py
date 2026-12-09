"""Continuous 30 fps finale. --out is the shot root, frame ranges are inclusive.

Pass --style watercolour, painted or golden. Each look publishes its raw and finished PNGs.
"""
import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shots
import stage
import styles
from frames import publish_still
from notebook import Notebook
from unrender.pipeline import render
from unrender.shots.motion import bezier, smooth_stop_controls, span

TRAVEL = 171
HOLD = 334
FRAMES = HOLD + 52
WINDOWS = {'watercolour': [0, 109], 'painted': [95, 210], 'golden': [196, FRAMES-1]}
COVER = (276, 316)
GOLDEN_REFINEMENT = 270


def camera_ease(f, first, last):
    """Seventh-degree smoothstep with zero velocity, acceleration and jerk at both ends."""
    t = min(1.0, max(0.0, (f-first)/(last-first)))
    return t**4*(35+t*(-84+t*(70-20*t)))


def travel_controls(start, pivot, omega, target, finish):
    """World-space Bézier polygon. Boundary differences prescribe the first three derivatives."""
    guides = np.array([(0.715, 1.507, .700), (.675, 1.231, .786), (.470, .950, .562),
                       (.186, .294, .470), (.102, .363, 1.179)]) + target
    radius = start - pivot
    tangent = np.array([-radius[1], radius[0], 0.0])
    return smooth_stop_controls(start, omega*tangent, -omega**2*radius, -omega**3*tangent,
                                guides, finish, HOLD-TRAVEL)


class Finale:
    def __init__(self, scene, groups):
        self.cam = scene.camera
        self.eye0, self.euler0, self.lens = shots.relight_end_pose(self.cam)
        self.p1 = self.cam.matrix_world.copy()
        self.p1.translation = self.eye0
        self.scale0 = self.cam.scale.copy()
        self.gate = self.cam.data.sensor_width
        self.focus = self.cam.data.dof.focus_distance
        relight = shots.RelightShot(scene, groups)
        relight.pose(relight.frames-1)
        bpy.context.view_layer.update()
        self.book = Notebook(groups)
        self.forward = -self.p1.col[2].to_3d()
        self.walk_dir = Vector((*self.forward.xy, 0)).normalized()
        self.pivot = Vector((1.45, 1.15, self.p1.translation.z))
        self.omega = math.radians(15)/102
        self.arm = self.walk(102) - self.pivot
        self.target = self.book.target
        self.height = .275
        self.arrival = self.target + Vector((0, 0, self.height))
        self.controls = travel_controls(np.array(self.orbit(TRAVEL), dtype=float),
                                        np.array(self.pivot, dtype=float), self.omega,
                                        np.array(self.target, dtype=float), np.array(self.arrival, dtype=float))
        self.cover_t = None

    def walk(self, f):
        # Integral of a smoothstep speed ramp; speed and acceleration start at zero.
        ramp = 35
        u = min(1, max(0, f/ramp))
        distance = .0071*(ramp*(u**3-.5*u**4) + max(0, f-ramp))
        return self.p1.translation + self.walk_dir*distance

    def orbit(self, f):
        return self.pivot + Matrix.Rotation(self.omega*(f-102), 3, 'Z') @ self.arm

    def pose(self, f):
        # Integrate the orbit speed ramp across the first wipe. As the radial
        # walk slows, the orbit takes over without the overshoot of blending poses.
        begin, end = 89, 115
        u = max(0, min(1, (f-begin)/(end-begin)))
        arc_frames = (end-begin)*u**4*(u*u-3*u+2.5) + max(0, f-end)
        yaw = self.omega*arc_frames
        if f <= TRAVEL:
            if f <= begin:
                eye = self.walk(f)
            elif f < end:
                walk = self.walk(f-arc_frames)
                eye = self.pivot + Matrix.Rotation(yaw, 3, 'Z') @ (walk-self.pivot)
            else:
                eye = self.orbit(f)
        elif f < HOLD:
            eye = Vector(bezier(self.controls, (f-TRAVEL)/(HOLD-TRAVEL)))
        else:
            eye = self.arrival.copy()

        # Introduce the binding only as the cover opens. Keep the incoming room
        # camera and the overlapping look windows registered to their original poses.
        reveal = camera_ease(f, COVER[0], HOLD)
        aim = self.target.lerp(self.book.print_target, reveal)
        eye += reveal * (self.book.print_target-self.target +
                         self.book.basis.to_3x3() @ Vector((.010,-.022,0)))
        sway = math.radians(.52)*math.sin(math.tau*f/101)*span(f, 0, 32)*(1-span(f, begin, end))
        room_rot = Matrix.Rotation(yaw+sway, 4, 'Z') @ self.p1
        room_rot.translation = eye
        if f <= TRAVEL:
            matrix = self.p1.copy() if f == 0 else room_rot
        else:
            arm = eye-aim
            # Track the centre of the sheet. Level its printed baseline gradually,
            # well before the logo fills the frame. The projected long edge stays
            # well-defined at the zenith, where a world-up look-at is singular.
            normal = arm.normalized()
            page_right = self.book.basis.col[0].to_3d()
            right = (page_right-normal*page_right.dot(normal)).normalized()
            page_rot = Matrix((right, normal.cross(right), normal)).transposed().to_quaternion()
            page_rot = page_rot @ Matrix.Rotation(math.radians(1.05)*reveal, 3, 'Z').to_quaternion()
            level = camera_ease(f, 223, 290)
            if level < 1:
                track = (-arm).to_track_quat('-Z', 'Y')
                page_rot = track.slerp(page_rot, level)
            turn = camera_ease(f, TRAVEL, 251)
            matrix = room_rot.to_quaternion().slerp(page_rot, turn).to_matrix().to_4x4()
            matrix.translation = eye
        if f == 0:
            self.cam.location = self.eye0
            self.cam.rotation_euler = self.euler0
            self.cam.scale = self.scale0
        else:
            self.cam.matrix_world = matrix
        # Zoom the horizontal gate along with the physical push. Keep the registered
        # entrance pupil and rack focus onto the actual sheet as it opens.
        finish_gate = self.lens*shots.lerp(self.book.width*.91, self.book.frame_width, reveal)/self.height
        zoom = camera_ease(f, 232, HOLD)
        self.cam.data.sensor_width = self.gate*(finish_gate/self.gate)**zoom
        self.cam.data.dof.focus_distance = shots.lerp(self.focus, (eye-aim).length,
                                                      camera_ease(f, TRAVEL, 263))
        t = span(f, *COVER)
        if t != self.cover_t:
            self.book.open(t)
            self.cover_t = t


def metadata(shot, root):
    frames = {}
    page_fill = None
    scene = bpy.context.scene
    graph = bpy.context.evaluated_depsgraph_get()
    for f in range(FRAMES):
        shot.pose(f)
        bpy.context.view_layer.update()
        cam = shot.cam
        frames[str(f)] = dict(shots.camera_record(cam), focus_distance_m=cam.data.dof.focus_distance)
        if page_fill is None and f >= COVER[1]:
            directions = (cam.matrix_world.to_3x3() @ v for v in cam.data.view_frame(scene=scene))
            if all(scene.ray_cast(graph, cam.matrix_world.translation, d.normalized())[4] == shot.book.leaf
                   for d in directions):
                page_fill = f
    files = {'camera': dict(fps=30, frames=frames), 'windows': WINDOWS,
             'events': dict(fps=30, desk_travel=[TRAVEL, HOLD], cover_open=list(COVER), page_fill=page_fill,
                            logo_fill=HOLD, hold=[HOLD, FRAMES-1])}
    for name, obj in files.items():
        path = root/f'{name}.json'
        data = json.dumps(obj, indent=1)+'\n'
        if not path.exists() or path.read_text() != data:
            path.write_text(data)


def lantern_rect(scene, cam, vertices, width, height):
    """Set an off-axis camera at the native pixel footprint of the visible shade."""
    camera = np.asarray(cam.matrix_world)
    local = (vertices-camera[:3,3]) @ camera[:3,:3]
    focal = width*cam.data.lens/cam.data.sensor_width
    x = width/2-focal*local[:,0]/local[:,2]
    y = height/2+focal*local[:,1]/local[:,2]
    if x.min() > width+4 or x.max() < -4:
        return None
    pad = max(2,round(32*width/1920))
    left, top = max(0,int(x.min())-pad), max(0,int(y.min())-pad)
    right, bottom = min(width,int(x.max())+pad+2), min(height,int(y.max())+pad+2)
    w, h = right-left, bottom-top
    if w <= 0 or h <= 0:
        return None
    # The physical gate clamps at 1 mm. Extend the focal length to preserve
    # native pixel spacing even in the last few pixels at the screen edge.
    cam.data.lens *= width/w
    cam.data.shift_x = ((left+right)/2-width/2)/w
    cam.data.shift_y = (height/2-(top+bottom)/2)/w
    scene.render.resolution_x, scene.render.resolution_y = w,h
    return [left,top,right,bottom]


def render_lantern(scene, shot, frames, samples, folder):
    """The practical can be upgraded independently of the approved room beauty."""
    folder.mkdir(parents=True,exist_ok=True)
    render.independent_frames(scene)
    c = scene.cycles
    c.samples, c.adaptive_min_samples, c.adaptive_threshold = samples,min(24,samples),.015
    c.filter_width = 2.3
    width,height = scene.render.resolution_x,scene.render.resolution_y
    graph = bpy.context.evaluated_depsgraph_get()
    shade = scene.objects['Paper shade'].evaluated_get(graph)
    vertices = np.array([shade.matrix_world @ v.co for v in shade.data.vertices])
    for f in frames:
        shot.cam.data.lens = shot.lens
        shot.cam.data.shift_x = shot.cam.data.shift_y = 0
        scene.render.resolution_x,scene.render.resolution_y = width,height
        shot.pose(f)
        bpy.context.view_layer.update()
        rect = lantern_rect(scene,shot.cam,vertices,width,height)
        if rect is None:
            continue
        bpy.context.view_layer.update()
        path = folder/f'{f:04d}.png'
        publish_still(render.still,scene,path)
        record = dict(rect=rect,samples=c.samples,seed=c.seed,filter=c.filter_width,
                      denoiser=c.denoiser,guides=c.denoising_input_passes,
                      adaptive_min=c.adaptive_min_samples,threshold=c.adaptive_threshold,
                      persistent=scene.render.use_persistent_data)
        path.with_suffix('.json').write_text(json.dumps(record)+'\n')
        print(f'Practical {f} done',flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--frames', help='A:B inclusive, or a comma-separated list for probes')
    p.add_argument('--res', type=int, default=960)
    p.add_argument('--samples', type=int, help='Override the per-look production sample count')
    p.add_argument('--style', choices=tuple(WINDOWS), required=True)
    p.add_argument('--lantern-crop',action='store_true',help='Render native Golden hour lamp patches into lantern/')
    args = p.parse_args(sys.argv[sys.argv.index('--')+1:])
    samples = args.samples if args.samples is not None else {
        'golden': 32, 'painted': 16, 'watercolour': 16}[args.style]
    if args.lantern_crop:
        if args.style != 'golden':
            p.error('--lantern-crop requires --style golden')
        samples = args.samples or 64
    if args.frames and ':' in args.frames:
        first, last = map(int, args.frames.split(':'))
        frames = range(first, last+1)
    elif args.frames:
        frames = list(map(int, args.frames.split(',')))
    else:
        first, last = WINDOWS[args.style]
        frames = range(first, last+1)
    if not frames or min(frames) < 0 or max(frames) >= FRAMES:
        p.error(f'Frames must be in 0..{FRAMES-1}')
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=True)
    scene, module = stage.build('camera', samples, (args.res, args.res*9//16))
    shot = Finale(scene, module.groups)
    metadata(shot, root)
    shot.pose(0)
    bpy.context.view_layer.update()
    styles.apply(scene, args.style, samples)
    shot.book.finish_style(scene, args.style)
    if args.style == 'golden':
        c = scene.cycles
        c.volume_step_rate, c.volume_max_steps = 4, 96
        render.guided_oidn(scene)
        print('Golden hour', json.dumps(dict(seed=c.seed, denoiser=c.denoiser,
              guides=c.denoising_input_passes, prefilter=c.denoising_prefilter,
              quality=c.denoising_quality, persistent=scene.render.use_persistent_data)), flush=True)
    folder = root/'styles'/args.style/'rgb'
    render.independent_frames(scene)
    if args.lantern_crop:
        render_lantern(scene,shot,frames,samples,root/'lantern')
        return
    folder.mkdir(parents=True, exist_ok=True)
    post_script = Path(styles.__file__).with_name('post_styles.py')
    def finish(_, dst):
        subprocess.run([os.environ.get('PYTHON', 'python3'), post_script, args.style, path, dst], check=True)

    hold_frame = None
    for f in frames:
        if args.style == 'golden':
            c = scene.cycles
            c.samples = args.samples or (32 if f >= GOLDEN_REFINEMENT else 12)
            c.adaptive_min_samples = min(12 if c.samples > 12 else 4,c.samples)
            c.adaptive_threshold = .020 if c.samples > 12 else .035
        shot.pose(f)
        bpy.context.view_layer.update()
        path = folder/f'{f:04d}.png'
        post = folder.parent/'post'/path.name
        if f >= HOLD and hold_frame:
            publish_still(lambda _, dst: os.link(hold_frame, dst), scene, path)
            first_post = post.with_name(hold_frame.name)
            publish_still(lambda _, dst: os.link(first_post, dst), scene, post)
        else:
            publish_still(render.still, scene, path)
            publish_still(finish, scene, post)
            if f >= HOLD:
                hold_frame = path
        print(f'FRAME {f} done', flush=True)


if __name__ == '__main__':
    main()
