"""Opening assembly at the registered P0 camera, zero-based 30 fps.

Use --bake-only to generate the cache. Render --frames 0:99 --ids to publish the sequence.
"""
import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bpy
import numpy as np
from mathutils import Matrix, Vector

import stage
import assemble_cloth as cloth
from frames import link_frame, publish_still
import shots
from unrender.pipeline import render
from unrender.shots.overlay import bounds, project_point

LABELS = {'duvet':'Bed duvet', 'cardigan':'Grey cardigan', 'overshirt':'Cream overshirt', 'office':'Office chair'}
PUSH = 9


def track(s):
    # Surveyed aisle, traversed towards the desk. s is integrated distance along
    # its main axis and the control stations keep the wheels between the desk feet.
    t = 1-s
    return np.array([-.45*t*t*s-1.17*t*s*s-.092*s**3,
                     1.02*t*t*s+2.07*t*s*s+.979*s**3, 0.])


class Chair:
    def __init__(self, office):
        self.root = office.root
        self.start = self.root.location.copy()
        self.seat = []
        self.wheels = []
        self.matrices = {}
        stems = [o for o in office.objects if o.name.startswith('Caster swivel stem')]
        for obj in office.objects:
            self.matrices[obj] = obj.matrix_basis.copy()
            if obj.name.startswith(('Caster fender','Caster tyre')):
                stem = min(stems,key=lambda s:(s.location-obj.location).length)
                self.wheels.append((obj,stem))
            elif obj.name.startswith(('Upholstered seat','One-piece','Rim piping','Flank panel','Inset upholstered')):
                self.seat.append(obj)
        self.frames = []
        s, speed, yaw, angular = 1., 0., math.radians(-10), 0.
        dt = 1/360
        for f in range(cloth.COUNT):
            if f>PUSH:
                for step in range(12):
                    time = (f-1-PUSH+step/12)/30
                    push = -10.2*math.sin(math.pi*time/.20) if time<.20 else 0.
                    accel = push-.60*speed
                    if s<.135:
                        accel -= 86*s+14.5*speed
                    speed += accel*dt
                    s += speed*dt
                    # Off-axis push torques the tub. The return bearing dissipates
                    # angular velocity separately from the rolling base.
                    angular += (-34*(yaw-math.radians(-10)*s)-7.6*angular-.40*push)*dt
                    yaw += angular*dt
            if f>=82:
                s = speed = yaw = 0.
            self.frames.append((s,speed,yaw))
        self.xyz = np.array([track(s) for s,_,_ in self.frames])
        self.make_caster_tracks(stems)

    def make_caster_tracks(self, stems):
        self.casters = {}
        for stem in stems:
            rest = stem.rotation_euler.z
            yaw = angular = roll = 0.
            poses = []
            for f,(_,speed,_) in enumerate(self.frames):
                delta = self.xyz[f]-self.xyz[max(0,f-1)]
                dx,dy = delta[:2]
                # A caster can roll in either direction. Select the closer of the two
                # equivalent axle headings to keep steering continuous at the rebound.
                direction = math.atan2(dy,dx)-self.root.rotation_euler.z-rest
                direction = .5*math.atan2(math.sin(2*direction),math.cos(2*direction))
                target = direction*min(1,abs(speed)/.22)
                for _ in range(8):
                    angular += (165*(target-yaw)-21*angular)/240
                    yaw += angular/240
                heading = rest+self.root.rotation_euler.z+yaw
                roll += (dx*math.cos(heading)+dy*math.sin(heading))/.023833334
                poses.append((yaw if f<82 else 0.,roll))
            self.casters[stem] = [(a,r-roll) for a,r in poses]

    def pose(self, f):
        _,_,yaw = self.frames[f]
        self.root.location = self.start+Vector(self.xyz[f])
        turn = Matrix.Rotation(yaw,4,'Z')
        for obj in self.seat:
            obj.matrix_basis = turn @ self.matrices[obj]
        for obj,stem in self.wheels:
            heading,roll = self.casters[stem][f]
            mount = stem.location
            rot = Matrix.Translation(mount) @ Matrix.Rotation(heading,4,'Z') @ Matrix.Translation(-mount)
            m = rot @ self.matrices[obj]
            if obj.name.startswith('Caster tyre'):
                m = m @ Matrix.Rotation(roll,4,'Z')
            obj.matrix_basis = m


class Assembly:
    def __init__(self, scene, groups, cache):
        self.scene = scene
        self.chair = Chair(groups['office'])
        with np.load(cache) as data:
            self.playback = [(scene.objects[name],cloth.coords(scene.objects[name]),data[name]) for name in data.files]
        self.objects = {k:[scene.objects[n]] for k,n in cloth.OBJECTS.items()}
        for key,name in cloth.ACCESSORIES.items():
            self.objects[key].append(scene.objects[name])
        self.objects['office'] = groups['office'].objects

    def pose(self, f):
        self.scene.frame_set(f)
        self.chair.pose(f)
        for ob,rest,disp in self.playback:
            ob.data.vertices.foreach_set('co', (rest+disp[f]).ravel())
            ob.data.update()
        bpy.context.view_layer.update()

    def events(self):
        tracks = {ob.name:disp for ob,_,disp in self.playback}
        elements = {}
        for key,name in cloth.OBJECTS.items():
            # End the foley when 95% of neutral-ply vertices subsequently travel
            # less than a millimetre per frame. Registration can continue silently.
            vel = np.linalg.norm(np.diff(tracks[name],axis=0),axis=2)
            moving = np.flatnonzero(np.percentile(vel,95,axis=1)>.001)
            start,impact = (0,cloth.DUVET_CONTACT) if key=='duvet' else cloth.FLIGHTS[key][:2]
            elements[key] = dict(start=start,impact=impact,settle=int(moving[-1])+2,
                                 registered=cloth.SETTLE[1] if key=='duvet' else cloth.GARMENT_SETTLE[1],
                                 sound='fabric flutter / muffled landing' if key=='duvet' else 'cloth whoosh / peg catch')
        # The caster forks finish swivelling after the base crosses its socket.
        elements['office'] = dict(start=PUSH,impact=next(f for f,(s,_,_) in enumerate(self.chair.frames) if s<=0),
                                  settle=57,registered=82,sound='caster roll / soft stop')
        return dict(fps=30,frames=cloth.COUNT,first_frame=0,hold=[90,99],shutter=98,elements=elements)

    def anchors(self):
        data = {}
        for key,objects in self.objects.items():
            # Evaluate the shed cloth and swivelling seat before projecting their moving bounds.
            dg = bpy.context.evaluated_depsgraph_get()
            lo,hi = bounds([o.evaluated_get(dg) for o in objects])
            point = (lo+hi)*.5
            p = project_point(self.scene, point)
            data[key] = dict(label=LABELS[key],x=np.clip(p['x'],0,1),y=np.clip(p['y'],0,1),
                             unclipped=[p['x'],p['y']],depth=p['depth'],
                             size_mm=[round(1000*v) for v in hi-lo])
        return data


def add_visible_anchors(anchors, mask_path, catalog):
    """Also give the editor a point on the visible fabric when its 3D centre is off-screen."""
    image = bpy.data.images.load(str(mask_path.resolve()),check_existing=False)
    try:
        image.colorspace_settings.name = 'Non-Color'
        width,height = image.size
        pixels = np.empty(width*height*4,np.float32)
        image.pixels.foreach_get(pixels)
        red = np.rint(pixels.reshape(height,width,4)[::-1,:,0]*255).astype(np.uint8)
        for key,record in anchors.items():
            y,x = np.nonzero(red==catalog[key]['id'])
            record['visible_xy'] = None
            if len(x):
                near = np.argmin((x-np.mean(x))**2+(y-np.mean(y))**2)
                record['visible_xy'] = [(float(x[near])+.5)/width,(float(y[near])+.5)/height]
    finally:
        bpy.data.images.remove(image)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--cache',type=Path,default=stage.INPUT_ROOT/'v3/assemble/cache/production/cloth.npz')
    parser.add_argument('--metadata-out',type=Path,help='Shot root for anchors, labels and sound cues')
    parser.add_argument('--bake-only',action='store_true')
    parser.add_argument('--frames',default='0:99')
    parser.add_argument('--res',type=int,default=1920)
    parser.add_argument('--samples',type=int,default=64)
    parser.add_argument('--ids',action='store_true')
    parser.add_argument('--events-only',action='store_true',help='Update editorial timing from the bake')
    a = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if ':' in a.frames:
        start,end = map(int,a.frames.split(':'))
        frames = list(range(start,end+1))
    else:
        frames = list(map(int,a.frames.split(',')))
    if not frames or min(frames)<0 or max(frames)>=cloth.COUNT:
        parser.error('Frames must be within 0:99')
    if a.res>960 and a.samples<64:
        parser.error('Production requires at least 64 samples')
    scene,case = stage.build('camera',a.samples,(a.res,a.res*9//16))
    scene.render.fps,scene.render.fps_base = 30,1.
    render.independent_frames(scene)
    if a.bake_only:
        cloth.bake(scene,case.groups,a.cache)
        return
    if not a.cache.exists():
        parser.error(f'Bake the cloth cache first with --bake-only ({a.cache})')
    render.guided_oidn(scene, quality=scene.cycles.denoising_quality, store_passes=True)
    if a.res>960:
        scene.cycles.use_adaptive_sampling = False
    print(f'Cycles device={scene.cycles.device}, samples={scene.cycles.samples}, '
          f'adaptive={scene.cycles.use_adaptive_sampling}, denoiser={scene.cycles.denoiser}, '
          f'passes={scene.cycles.denoising_input_passes}, persistent={scene.render.use_persistent_data}',flush=True)
    shot = Assembly(scene,case.groups,a.cache)
    a.out.mkdir(parents=True,exist_ok=True)
    meta = a.metadata_out or a.out
    meta.mkdir(parents=True,exist_ok=True)
    catalog = {k:dict(id=i,label=label) for i,(k,label) in enumerate(LABELS.items(),1)}
    shots.write_json(meta/'ids.json',catalog)
    if a.ids:
        objects = {o.name:catalog[k]['id'] for k,objs in shot.objects.items() for o in objs}
        scene.compositing_node_group = shots.index_output(scene,objects,a.out/'ids')
        scene.render.dither_intensity = 0
    shots.write_json(meta/'events.json',shot.events())
    if a.events_only:
        return
    anchor_file = meta/'anchors.json'
    anchors = json.loads(anchor_file.read_text()) if anchor_file.exists() else {}
    # Keep a read-only source for the background resolve, including random-access rerenders.
    rendered_hold = None
    for f in frames:
        # The first and last hold frames render independently for the stability check.
        # Use hard links for identical in-between poses from this invocation only.
        if f in range(91,99) and rendered_hold is not None:
            for folder in (['cycles','rgb','ids'] if a.ids else ['rgb']):
                src = a.out/folder/f'{rendered_hold:04d}.png'
                dst = a.out/folder/f'{f:04d}.png'
                link_frame(src,dst)
            anchors[str(f)] = anchors[str(rendered_hold)]
            shots.write_json(anchor_file,anchors)
            continue
        shot.pose(f)
        dst = a.out/('cycles' if a.ids else 'rgb')/f'{f:04d}.png'
        publish_still(case.render_still,scene,dst)
        if a.ids:
            link_frame(dst,a.out/'rgb'/dst.name)
        if f>=90:
            rendered_hold = f
        anchors[str(f)] = shot.anchors()
        if a.ids:
            add_visible_anchors(anchors[str(f)],a.out/'ids'/f'{f:04d}.png',catalog)
        shots.write_json(anchor_file,anchors)
        print(f'FRAME {f} done',flush=True)
    if a.ids and all((a.out/'cycles'/f'{f:04d}.png').is_file() and
                     (a.out/'ids'/f'{f:04d}.png').is_file() for f in range(cloth.COUNT)):
        host = os.environ.get('PYTHON') or os.environ.get('POST_PYTHON','python3')
        subprocess.run([host,str(HERE/'assemble_stability.py'),str(a.out)],check=True)


if __name__=='__main__':
    main()
