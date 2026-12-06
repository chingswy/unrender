"""Build the measured tunnel, traffic and camera rig for the shared outdoor entry."""
from contextlib import contextmanager
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SCENE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(next(p for p in SCENE.parents if (p/'unrender').is_dir())), str(SCENE)]

from unrender.camera import intrinsics as registered
from unrender.pipeline import render
from unrender.shots import wire
from unrender.pipeline import common, outdoor
from entities import mesh, tunnel, modules, truck, cars, windshield
from shots import drive
import materials as finishes
import lights as practicals
import delivery

options = delivery.Options()
LEVELS = common.LAYERS

# Linear reflectances retain L1 part separation. Bright sources are geometric emitters.
# name: (linear RGB, extra self illumination)
SWATCHES={
    'road':((.21,.21,.21),.12),'kerb':((.43,.42,.40),.17),
    'panel lower':((.46,.45,.435),.23),'panel middle':((.56,.55,.53),.23),
    'panel upper':((.46,.45,.44),.23),'slab':((.063,.064,.07),.15),
    'soffit':((.065,.063,.065),.15),'fascia':((.027,.027,.031),.16),'edge':((.15,.15,.155),.16),
    'reveal':((.095,.091,.094),.19),'door':((.33,.32,.31),.2),
    'cabinet':((.18,.18,.19),.18),'divider':((.81,.76,.58),.28),
    'white paint':((.86,.85,.81),.28),'white lamp':((.97,.97,1.),6.0),
    'green':((.006,.94,.042),3.6),'arrow core':((.05,1.,.15),4.8),'tag':((.12,.70,.83),2.4),
    'amber':((.98,.56,.18),4.0),'red':((1.,.065,.035),3.0),
    'cargo':((.15,.145,.145),.21),'truck upper':((.36,.37,.37),.22),
    'metal':((.33,.33,.33),.16),'brushed':((.49,.49,.49),.16),
    'smoked glass':((.078,.088,.096),.13),'window glass':((.12,.14,.145),.02),'sign white':((.88,.91,.91),2.1),
    'tread':((.051,.051,.051),.13),'body white':((.72,.72,.72),.20),
    'rubber':((.04,.04,.043),.14),
}
def materials():
    result={}
    for name,(color,power) in SWATCHES.items():
        mat=bpy.data.materials.new(name);mat.diffuse_color=(*color,1);mat.use_nodes=True
        node=mat.node_tree.nodes.get('Principled BSDF')
        node.inputs['Base Color'].default_value=(*color,1)
        node.inputs['Roughness'].default_value={'metal':.49,'brushed':.55,'smoked glass':.29}.get(name,.88)
        if name in ('metal','brushed'):
            node.inputs['Metallic'].default_value=.48
        node.inputs['Emission Color'].default_value=(*color,1);node.inputs['Emission Strength'].default_value=power
        if name == 'window glass':
            node.inputs['Roughness'].default_value=.21
            tree=mat.node_tree
            clear=tree.nodes.new('ShaderNodeBsdfTransparent')
            clear.inputs[0].default_value=(.63,.69,.70,1)
            mix=tree.nodes.new('ShaderNodeMixShader')
            mix.inputs[0].default_value=.66
            tree.links.new(node.outputs[0],mix.inputs[1])
            tree.links.new(clear.outputs[0],mix.inputs[2])
            tree.links.new(mix.outputs[0],tree.nodes.get('Material Output').inputs['Surface'])
        result[name]=mat
    return result

def collection(name,parent):
    col=bpy.data.collections.new(name);parent.children.link(col);return col

def setup_light(scene, coll, layout=None):
    scene.world.color = (.23, .23, .23)
    # Tile the existing clay rig through the bend for full-scene build-ups.
    # Contiguous area sources keep the distant road visible with the LEDs off.
    shift = mesh.Batch(layout).shift if layout else None
    for name, x, z, start, stop, pitch, width, power in [
        ('Ceiling fill', -2.9, 5.96, -68, 318, 12, 7., 510),
        ('Reflected road light', -2.8, .45, -56, 240, 20, 9., 155),
    ]:
        end = mesh.END if layout else stop
        station = start
        while station < end:
            length = min(72, end - station) if layout and station > 240 else pitch
            y = station + length / 2 if layout else station
            light = bpy.data.lights.new(name, 'AREA')
            light.energy = power * length / pitch
            light.shape = 'RECTANGLE' if layout or z > 1 else 'DISK'
            light.size = width
            if light.shape == 'RECTANGLE':
                light.size_y = length if layout else 11.
            obj = bpy.data.objects.new(name, light)
            coll.objects.link(obj)
            obj.location = (x + (shift(y) if shift else 0), y, z)
            if z < 1:
                obj.rotation_euler.x = math.pi
            station += length

def construction_surface(scene, wire):
    clay = finishes.Finish('Neutral construction clay', (.48, .48, .48), 1)
    render.clay(scene, grey=.48, material=clay.mat)
    clay.set('Roughness', 1)
    clay.set('Specular IOR Level', 0)
    if wire:
        for obj in scene.objects:
            for modifier in obj.modifiers:
                if modifier.type == 'SUBSURF':
                    modifier.show_render = False


def build(scene, *, upto=None):
    camera = scene.camera.name
    cams = registered.load(SCENE/'cameras.json')
    scope = cams[camera].get('scope', 'scene')
    construction_clay = options.clay and (camera != 'photo' or options.mask)
    mask = options.mask
    camera_effects = (upto in (None, 'camera') and not (construction_clay or mask)
                      and scene.camera.data.type == 'PERSP' and (options.orbit is None or options.camera_effects))
    scene['tunnel_scope'] = scope
    scene['built_camera'] = camera
    scene['phone_exposure'] = camera_effects
    level = LEVELS.index(upto or 'camera')
    lit = level >= LEVELS.index('light')
    gloss = level >= LEVELS.index('gloss')
    dirt = level >= LEVELS.index('dirt')
    scene.world = bpy.data.worlds.new('Neutral studio')
    layout=json.loads((SCENE/'layout.json').read_text())
    if not construction_clay:
        layout["signal_aperture"] = json.loads((finishes.DATA / "arrow-apertures.json").read_text())
        layout["curb_profile"] = json.loads((finishes.DATA / "curb-section.json").read_text())
    clay = construction_clay or mask
    mat = materials() if clay else {**finishes.make(layout, dirt=dirt), **practicals.make()}
    tunnel.START, tunnel.END = mesh.START, mesh.END
    if scope=='section':
        y=layout['signals']['y'];tunnel.START=y-1.5;tunnel.END=y+1.5
    entities={'truck':(truck,), 'section':(tunnel,modules),'scene':(tunnel,modules,truck,cars)}
    build_scope = 'scene' if scope=='truck' and not clay else scope
    for mod in entities[build_scope]:
        name=mod.__name__.split('.')[-1]
        ctx=(layout,collection(name,scene.collection),mat)
        objs=mod.build(ctx,curved_left_roof=not construction_clay) if mod is tunnel else mod.build(ctx)
        if not clay:
            finishes.bind(objs,name,mat,layout)
            practicals.bind(objs,mat)
            if scope=='truck' and name!='truck':
                for obj in objs:obj.visible_camera=False
        if mask:
            for obj in objs:obj.is_holdout=name not in ('truck','cars')
    cameras = collection('Cameras', scene.collection)
    active = scene.camera
    scene.collection.objects.unlink(active)
    for name, spec in cams.items():
        if name == camera:
            cameras.objects.link(active)
        else:
            registered.add(spec, cameras)
    scene.camera = active
    if options.orbit is not None:
        azimuth, elevation = map(float, options.orbit[6:].split(','))
        pose = registered.orbit((-2.6, 41., 2.65), 4.8, azimuth, elevation)
        active = registered.add({**cams[camera], 'name': options.orbit, 'camera_to_world': pose}, cameras)
        scene.camera = active
    if options.percent is not None:
        registered.use(scene, active, cams[camera], scale=options.percent)
    scene.cycles.max_bounces = 3
    scene.render.image_settings.color_mode = 'RGB'
    if not clay and lit:
        practicals.configure(scene,scope=='truck')
    elif not lit:
        practicals.configure_render(scene, exposure=.18)
    if not clay and build_scope == 'scene':
        extras = collection('Reviewed fixture and traffic light',scene.collection)
        modules.flat_band(layout,extras,mat)
        cars.traffic(layout,extras,mat)
        if dirt:
            truck.cargo_wear()
        tunnel.finish_geometry(layout, dirt=dirt)
        modules.service_bay_trim(layout)
        modules.service_hardware(layout)
        finishes.marker_lamps()
        practicals.fit_fixtures(layout, mat)
        if lit:
            practicals.tunnel_lighting(scene,layout,extras)
        elif upto == 'base':
            practicals.unlit_surfaces()
        if upto in ('wire', 'clay'):
            construction_surface(scene, upto == 'wire')
        elif not gloss:
            finishes.matte_surfaces()
    if camera_effects:
        windshield.configure(scene, collection('Camera vehicle / glazing',scene.collection),
                             clear_spot=options.clear_spot, count=drive.FRAME_COUNT if options.drive else 6)
        bpy.data.collections['Opal direct light / receivers'].objects.link(bpy.data.objects['Windshield | interior pane'])
    if not clay and scope=='truck':
        vehicle=bpy.data.collections['truck'].objects
        for obj in scene.objects:
            if obj.type=='MESH' and obj.name not in vehicle:
                obj.visible_camera=False
        bpy.data.objects['Downstream box truck'].hide_render=True
    if (clay or not lit) and scope != 'truck':
        setup_light(scene,collection('Clay illumination',scene.collection), layout if not lit else None)
    if clay and scope in ('truck','section'):
        scene.world.use_nodes=True
        tree=scene.world.node_tree
        bg=tree.nodes.get('Background')
        bg.inputs['Color'].default_value=(.40,.40,.40,1)
        bg.inputs['Strength'].default_value=.95 if scope=='section' else .34
        if scope=='truck':
            sky=tree.nodes.new('ShaderNodeBackground')
            sky.inputs[0].default_value=(.99,.99,.99,1)
            sky.inputs[1].default_value=1.55
            mix=tree.nodes.new('ShaderNodeMixShader')
            tree.links.new(tree.nodes.new('ShaderNodeLightPath').outputs['Is Camera Ray'],mix.inputs[0])
            tree.links.new(bg.outputs[0],mix.inputs[1])
            tree.links.new(sky.outputs[0],mix.inputs[2])
            tree.links.new(mix.outputs[0],tree.nodes.get('World Output').inputs[0])
            v=layout['truck']
            x,y=v['x'],v['rear']+3.5
            for label,dx,dy,z,power,size in [('Key',-4,5,8,1600,6),('Fill',5,-4,5,620,5),('Top',1,-2,9,880,4)]:
                light=bpy.data.lights.new(label,'AREA')
                light.energy=power
                light.shape='DISK'
                light.size=size
                obj=bpy.data.objects.new(label,light)
                scene.collection.objects.link(obj)
                obj.location=(x+dx,y+dy,z)
                obj.rotation_euler=(Vector((x,y,1.6))-obj.location).to_track_quat('-Z','Y').to_euler()
            if not mask:
                bpy.ops.mesh.primitive_plane_add(size=200,location=(x,y,v['x']*layout['crossfall']-.001))
                floor=bpy.context.object
                floor.name='Studio floor'
                floor.data.materials.append(mat['panel middle'])
    if mask:scene.render.film_transparent=True;scene.render.image_settings.color_mode='RGBA'
    if upto == 'wire':
        bpy.context.view_layer.update()
        wire.configure(scene, mark_all=True)


@contextmanager
def view(scene, spec):
    """Mount the calibrated phone and both headlamp pairs on each registered pose."""
    camera = scene.camera
    source = scene.objects[scene['built_camera']]
    if spec.get('scope', 'scene') != scene['tunnel_scope'] or source.data.type != camera.data.type:
        raise ValueError('Group views by scene scope and projection (phone, truck, section or wall).')
    if camera == source or camera.data.type != 'PERSP':
        yield
        return
    headlamps = [ob for ob in scene.objects if ob.type == 'LIGHT' and ob.name.startswith('Camera vehicle / low beam')]
    station = -8.5 if camera.name == 'back10' else 1.5
    original_y = [light.location.y for light in headlamps]
    pane = scene.objects.get('Windshield | interior pane')
    data = camera.data
    try:
        for light in headlamps:
            light.location.y = station
        if pane is not None:
            # Keep the target camera's registered perspective while fitting the phone's physical focal length.
            previous = (data.sensor_width, data.lens, data.dof.use_dof,
                        data.dof.aperture_fstop, data.dof.focus_distance)
            windshield.phone_lens(data)
            camera.parent = source.parent
            pane.parent = camera
        bpy.context.view_layer.update()
        yield
    finally:
        if pane is not None:
            pane.parent = source
            camera.parent = None
            (data.sensor_width, data.lens, data.dof.use_dof,
             data.dof.aperture_fstop, data.dof.focus_distance) = previous
        for light, y in zip(headlamps, original_y):
            light.location.y = y
        bpy.context.view_layer.update()


def light_sources(scene):
    """Expose both opal circuits to scripts/blender/render_basis.py, with the other lamps held fixed."""
    sources = {}
    for row in (1, 2):
        tree = scene.objects[f'Row {row} opal diffusers'].data.materials[0].node_tree
        power = next(n for n in tree.nodes if n.label == 'Circuit power').inputs[1]
        sources[f'LED row {row}'] = (power, power.default_value)
    return sources


def setup_drive(scene):
    drive.setup(scene)
    if options.drive_frame is not None and options.percent is not None:
        scene.render.resolution_percentage = options.percent


def render_drive(scene, out):
    if options.save_blend:
        delivery.save_scene(scene, options.save_blend)
    if not options.save_only:
        drive.render(scene, out)


def render_still(scene, out):
    if options.drive_frame is not None and not options.save_only and Path(out).suffix.lower() == '.png':
        from tempfile import TemporaryDirectory
        directory = Path(out).resolve().parent
        directory.mkdir(parents=True, exist_ok=True)
        frame = scene.frame_current
        with TemporaryDirectory(dir=directory) as temp:
            with drive.exposure_setup(scene, [frame], Path(temp)) as (pose, guard):
                pose(frame)
                return delivery.still(scene, out, options, guard=guard)
    return delivery.still(scene, out, options)


if __name__ == '__main__':
    options = delivery.prepare_cli()
    outdoor.main()
