"""Radiance of the installed opal strips, traffic arrows, kerb optics and vehicle lamps."""

import math
import bpy
from mathutils import Vector
from entities.mesh import Batch, START, END
from entities import modules
from materials import ASSETS, multiply

# Relative scene-linear radiances. White strip cores clip in the reference JPEG.
# Color is the effective camera RGB of a warm-neutral phosphor LED after white balance.
LED_RGB = (1.0, 0.88, 0.79)
CIRCUIT_POWER = (0.9070, 0.8925)
LED_RADIANCE = 75
SIGNAL_RADIANCE = 390
EXPOSURE = 0.3851


def emitter(name, rgb, strength):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.remove(t.nodes.get("Principled BSDF"))
    em = t.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*rgb, 1)
    em.inputs["Strength"].default_value = strength
    t.links.new(em.outputs[0], t.nodes.get("Material Output").inputs["Surface"])
    return m


def roof_optic(left=False):
    m = emitter("Phosphor LED / ceiling", LED_RGB, LED_RADIANCE)
    t = m.node_tree
    sep = t.nodes.new("ShaderNodeSeparateXYZ")
    t.links.new(t.nodes.new("ShaderNodeNewGeometry").outputs["Incoming"], sep.inputs[0])
    cosine = t.nodes.new("ShaderNodeMath")
    cosine.operation = "ABSOLUTE"
    t.links.new(sep.outputs["Z"], cosine.inputs[0])
    lobe = t.nodes.new("ShaderNodeMath")
    lobe.operation = "MULTIPLY_ADD"
    t.links.new(cosine.outputs[0], lobe.inputs[0])
    lobe.inputs[1].default_value = LED_RADIANCE * 0.66
    lobe.inputs[2].default_value = LED_RADIANCE * 0.52
    flux = lobe.outputs[0]
    if left:
        # The left lane's red-channel pavement profile rises between 20 and 90 m.
        # The linear fit is bounded at either end of that measured interval.
        m.name = "Phosphor LED / left circuit"
        pos = t.nodes.new("ShaderNodeSeparateXYZ")
        t.links.new(t.nodes.new("ShaderNodeNewGeometry").outputs["Position"], pos.inputs[0])
        ramp = t.nodes.new("ShaderNodeMapRange")
        for field, value in [("From Min", 20), ("From Max", 90), ("To Min", 1.12), ("To Max", 1.62)]:
            ramp.inputs[field].default_value = value
        t.links.new(pos.outputs["Y"], ramp.inputs["Value"])
        power = t.nodes.new("ShaderNodeMath")
        power.operation = "MULTIPLY"
        t.links.new(flux, power.inputs[0])
        t.links.new(ramp.outputs[0], power.inputs[1])
        # Cross-throw lobe of the wall-side row, fitted against the vertical
        # profile of the far verge. Angle is measured across the bore.
        angle = t.nodes.new("ShaderNodeMath")
        angle.operation = "DIVIDE"
        t.links.new(sep.outputs["X"], angle.inputs[0])
        t.links.new(cosine.outputs[0], angle.inputs[1])
        shoulder = t.nodes.new("ShaderNodeMapRange")
        shoulder.interpolation_type = "SMOOTHSTEP"
        for field, value in [("From Min", 2.70), ("From Max", 3.50), ("To Min", 0), ("To Max", 4.5)]:
            shoulder.inputs[field].default_value = value
        t.links.new(angle.outputs[0], shoulder.inputs["Value"])
        width = t.nodes.new("ShaderNodeMath")
        width.operation = "POWER"
        t.links.new(sep.outputs["X"], width.inputs[0])
        width.inputs[1].default_value = 4
        gain = t.nodes.new("ShaderNodeMath")
        gain.operation = "MULTIPLY_ADD"
        t.links.new(shoulder.outputs[0], gain.inputs[0])
        t.links.new(width.outputs[0], gain.inputs[1])
        gain.inputs[2].default_value = 1
        cross = t.nodes.new("ShaderNodeMath")
        cross.operation = "MULTIPLY"
        t.links.new(power.outputs[0], cross.inputs[0])
        t.links.new(gain.outputs[0], cross.inputs[1])
        # The outer lip shields the nearby rising roof. Downward rays still
        # illuminate the panel courses and the walkway below.
        shield = t.nodes.new("ShaderNodeMapRange")
        shield.interpolation_type = "SMOOTHSTEP"
        for field, value in [("From Min", -.68), ("From Max", -.25), ("To Min", .018), ("To Max", 1.)]:
            shield.inputs[field].default_value = value
        t.links.new(angle.outputs[0], shield.inputs["Value"])
        outer = t.nodes.new("ShaderNodeMath")
        outer.operation = "MULTIPLY"
        t.links.new(cross.outputs[0], outer.inputs[0])
        t.links.new(shield.outputs[0], outer.inputs[1])
        flux = outer.outputs[0]
    # A recessed opal strip sends less flux sideways under the roof haunch.
    # Use the direction in the fixture's cross section for every receiver.
    across = t.nodes.new("ShaderNodeMath")
    across.operation = "DIVIDE"
    t.links.new(sep.outputs["X"], across.inputs[0])
    t.links.new(cosine.outputs[0], across.inputs[1])
    shield = t.nodes.new("ShaderNodeMapRange")
    shield.label = "Wall-side housing cutoff"
    shield.interpolation_type = "SMOOTHSTEP"
    for key, value in [("From Min", .78), ("From Max", 1.65), ("To Min", 1.), ("To Max", .48)]:
        shield.inputs[key].default_value = value
    t.links.new(across.outputs[0], shield.inputs[0])
    transmitted = t.nodes.new("ShaderNodeMath")
    transmitted.operation = "MULTIPLY"
    t.links.new(flux, transmitted.inputs[0])
    t.links.new(shield.outputs[0], transmitted.inputs[1])
    flux = transmitted.outputs[0]
    # The source keeps bright cores downrange but its reflection in the wall
    # falls off at the long-axis viewing angle. Fit this independently of the
    # cross-tunnel distribution which lights the upper wall.
    axis = t.nodes.new("ShaderNodeMath")
    axis.operation = "ABSOLUTE"
    t.links.new(sep.outputs["Y"], axis.inputs[0])
    cutoff = t.nodes.new("ShaderNodeMapRange")
    cutoff.interpolation_type = "SMOOTHSTEP"
    for field, value in [("From Min", 0.915), ("From Max", 0.995), ("To Min", 1), ("To Max", 0.16)]:
        cutoff.inputs[field].default_value = value
    t.links.new(axis.outputs[0], cutoff.inputs["Value"])
    directed = t.nodes.new("ShaderNodeMath")
    directed.operation = "MULTIPLY"
    t.links.new(flux, directed.inputs[0])
    t.links.new(cutoff.outputs[0], directed.inputs[1])
    t.links.new(directed.outputs[0], t.nodes.get("Emission").inputs["Strength"])
    return m


def signal_optic(name, rgb, strength):
    """Louvred arrow optics send light towards approaching drivers."""
    mat = emitter(name, rgb, strength)
    tree = mat.node_tree
    direction = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(tree.nodes.new("ShaderNodeNewGeometry").outputs["Incoming"], direction.inputs[0])
    transmission = strength
    transverse = tree.nodes.new("ShaderNodeMath")
    transverse.operation = "ABSOLUTE"
    tree.links.new(direction.outputs["X"], transverse.inputs[0])
    for label, component, low, high, a, b in [
        ("Lower shoulder", direction.outputs["Z"], -.112, -.058, .44, 1.0),
        ("Upper cutoff", direction.outputs["Z"], -.012, .038, 1.0, .002),
        ("Side screen", transverse.outputs[0], .25, .51, 1.0, .0001),
    ]:
        lobe = tree.nodes.new("ShaderNodeMapRange")
        lobe.label = label
        lobe.interpolation_type = "SMOOTHSTEP"
        for key, value in [("From Min", low), ("From Max", high), ("To Min", a), ("To Max", b)]:
            lobe.inputs[key].default_value = value
        tree.links.new(component, lobe.inputs["Value"])
        product = tree.nodes.new("ShaderNodeMath")
        product.operation = "MULTIPLY"
        if isinstance(transmission, bpy.types.NodeSocket):
            tree.links.new(transmission, product.inputs[0])
        else:
            product.inputs[0].default_value = transmission
        tree.links.new(lobe.outputs[0], product.inputs[1])
        transmission = product.outputs[0]
    # Narrow forward lobe of the integral signal lens. The enlarged aperture
    # preserves the calibrated off-axis flux that reaches the walls and road.
    optical_axis = tree.nodes.new("ShaderNodeAttribute")
    optical_axis.attribute_name = "signal_optical_axis"
    separation = tree.nodes.new("ShaderNodeVectorMath")
    separation.operation = "DISTANCE"
    tree.links.new(optical_axis.outputs["Vector"], separation.inputs[0])
    tree.links.new(direction.inputs[0].links[0].from_socket, separation.inputs[1])
    forward = tree.nodes.new("ShaderNodeMapRange")
    forward.interpolation_type = "SMOOTHSTEP"
    for field, value in [("From Min", .014), ("From Max", .037), ("To Min", 1), ("To Max", .377)]:
        forward.inputs[field].default_value = value
    tree.links.new(separation.outputs["Value"], forward.inputs[0])
    output = tree.nodes.new("ShaderNodeMath")
    output.operation = "MULTIPLY"
    tree.links.new(transmission, output.inputs[0])
    tree.links.new(forward.outputs[0], output.inputs[1])
    tree.links.new(output.outputs[0], tree.nodes.get("Emission").inputs["Strength"])
    return mat


def lens_perimeter():
    # Relative on-axis output of the translucent rim, sampled in aperture
    # coordinates. It occupies only the physical lens in front of the gasket.
    mat = signal_optic("Green arrow / opal perimeter", (.051, 1.0, .268), 1/(2**EXPOSURE))
    tree = mat.node_tree
    coords = tree.nodes.new("ShaderNodeAttribute")
    coords.attribute_name = "signal_lens_uv"
    tex = tree.nodes.new("ShaderNodeTexImage")
    path = ASSETS / "arrow-lens-perimeter.png"
    tex.image = bpy.data.images.load(str(path), check_existing=True)
    tex.image.colorspace_settings.name = "Non-Color"
    tex.extension = "CLIP"
    tree.links.new(coords.outputs["Vector"], tex.inputs["Vector"])
    strength = tree.nodes.get("Emission").inputs["Strength"]
    gain = tree.nodes.new("ShaderNodeMath")
    gain.operation = "MULTIPLY"
    tree.links.new(strength.links[0].from_socket, gain.inputs[0])
    tree.links.new(tex.outputs["Color"], gain.inputs[1])
    tree.links.new(gain.outputs[0], strength)
    return mat


def make():
    return {
        "white lamp": roof_optic(),
        "left LED": roof_optic(True),
        "LED rim": emitter("Opal housing / upper rim spill", LED_RGB, 10.0),
        "kerb optic": emitter("Recessed white LED", (0.82, 0.90, 1.0), 7),
        "green": lens_perimeter(),
        "arrow core": signal_optic("Green arrow / centre", (0.00210, 1.0, 0.0033), SIGNAL_RADIANCE),
        "amber": emitter("Amber stud and clearance optic", (1.0, 0.39, 0.054), 9),
        "rear bulb": emitter("Rear lens / hot filament", (1.0, 0.20, 0.14), 14),
        "headlamp lens": emitter("Truck headlamp lens", (1.0, 0.91, 0.81), 8),
        "red": emitter("Tail lamp", (1.0, 0.002, 0.0026), 14),
    }


def unlit_surfaces():
    """The same apertures and backlit signs, with power off for the base pass."""
    for mat in bpy.data.materials:
        tree = mat.node_tree
        if not tree:
            continue
        em = tree.nodes.get('Emission')
        if em:
            lens = tree.nodes.new('ShaderNodeBsdfDiffuse')
            # Without power the driver sees the dyed cover of the aperture.
            lens.inputs['Color'].default_value = tuple(v * .3 for v in mat.diffuse_color[:3]) + (1,)
            tree.links.new(lens.outputs[0], tree.nodes['Material Output'].inputs['Surface'])
        p = tree.nodes.get('Principled BSDF')
        if p:
            p.inputs['Emission Strength'].default_value = 0


def bind(objects, mats):
    for obj in objects:
        if obj.name in ("Headlight lenses", "Reversing lens"):
            obj.data.materials[0] = mats["headlamp lens" if obj.name == "Headlight lenses" else "rear bulb"]
        if obj.name.endswith("folded housings") and obj.name.startswith("Row "):
            # Very narrow upper bevel beside the folded casing. Its return
            # lights the roof immediately next to the installed strip.
            obj.data.materials.append(mats["LED rim"])
            for face in obj.data.polygons:
                if .40 < face.normal.z < .96 and abs(face.normal.x) > .3:
                    face.material_index = 1
        if obj.name == "Row 2 opal diffusers":
            obj.data.materials[0] = mats["left LED"]
        if obj.name.startswith("Kerb lamp optic") and obj.data.materials[0] == mats["white lamp"]:
            obj.data.materials[0] = mats["kerb optic"]


def vehicle_beams(scene):
    # The viewpoint is inside a moving car. Two broad, forward throw headlamps
    # account for the warm lift of the near verge, absent further down the bore.
    vehicle_y = -10 if scene.camera.name == "back10" else 0
    for x in (-0.68, 0.68):
        lamp = bpy.data.lights.new("Camera vehicle / low beam", "SPOT")
        lamp.energy = 900
        lamp.color = (1, 0.93, 0.88)
        lamp.spot_size = math.radians(83)
        lamp.spot_blend = 0.95
        lamp.shadow_soft_size = 0.11
        obj = bpy.data.objects.new(lamp.name, lamp)
        scene.collection.objects.link(obj)
        obj.location = (x, vehicle_y + 1.50, 0.63)
        obj.rotation_euler = Vector((0.025, 1, -0.045)).to_track_quat("-Z", "Y").to_euler()


def configure(scene, isolated_truck=False):
    vehicle_beams(scene)
    scene.world.name = "Tunnel / black environment"
    scene.world.use_nodes = True
    tree = scene.world.node_tree
    bg = tree.nodes.get("Background")
    bg.inputs["Strength"].default_value = 0
    if isolated_truck:
        # A neutral camera backdrop for the registered elevations. Secondary rays
        # still see the real tunnel and its fixtures.
        back = tree.nodes.new("ShaderNodeBackground")
        back.inputs[0].default_value = (0.65, 0.65, 0.65, 1)
        mix = tree.nodes.new("ShaderNodeMixShader")
        tree.links.new(tree.nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"], mix.inputs[0])
        tree.links.new(bg.outputs[0], mix.inputs[1])
        tree.links.new(back.outputs[0], mix.inputs[2])
        tree.links.new(mix.outputs[0], tree.nodes.get("World Output").inputs[0])
    configure_render(scene)

def configure_render(scene, exposure=EXPOSURE):
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = exposure
    scene.view_settings.gamma = 1
    scene.cycles.max_bounces = 7
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.sample_clamp_indirect = 0


def right_wall_spill(scene,layout,coll):
    # Under the projecting haunch, the broad ceiling and under-ledge returns
    # approximate indirect illumination on the upper course. The other courses
    # receive direct light from the opal strips. All six reflect the signals.
    course=bpy.data.objects['Right cladding course 3']
    ordinary=bpy.data.collections.new('Opal direct light / receivers')
    for obj in list(scene.objects):
        if obj.type=='MESH' and obj!=course:
            ordinary.objects.link(obj)
    for j in (1,2):
        bpy.data.objects[f'Row {j} opal diffusers'].light_linking.receiver_collection=ordinary
    upper=bpy.data.collections.new('Upper wall spill / receiver')
    upper.objects.link(course)
    shift=Batch(layout).shift
    # Long patches integrate the unresolved bounce from consecutive bays.
    for name,x,z,width,energy,normal in [
            ('Ceiling bounce',-2.75,5.93,7.1,255,(0,0,-1)),
            ('Under-ledge bounce',1.39,3.50,1.00,24,(1,0,.05))]:
        start=START
        while start<END:
            length=min(32 if start<200 else (96 if start<700 else 192),END-start)
            y=start+length/2
            start+=length
            light=bpy.data.lights.new(f'{name} / {y:.0f} m','AREA')
            light.shape='RECTANGLE'
            light.size=width
            light.size_y=length
            light.energy=energy*length/32
            light.color=(1.,.89,.82)
            obj=bpy.data.objects.new(light.name,light)
            coll.objects.link(obj)
            obj.location=(x+shift(y),y,z)
            # Local Y is longitudinal, local -Z points at the wall.
            obj.rotation_euler.y=-math.atan2(normal[0],-normal[2])
            obj.light_linking.receiver_collection=upper


def louvres(mat):
    tree=mat.node_tree
    em=tree.nodes.get('Emission')
    previous=em.inputs['Strength'].links[0].from_socket
    sep=tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(tree.nodes.new('ShaderNodeNewGeometry').outputs['Incoming'],sep.inputs[0])
    angle=tree.nodes.new('ShaderNodeMath')
    angle.operation='ABSOLUTE'
    tree.links.new(sep.outputs['Z'],angle.inputs[0])
    knee=tree.nodes.new('ShaderNodeMapRange')
    knee.label='Opal aperture / grazing cutoff'
    knee.interpolation_type='SMOOTHSTEP'
    for key,value in [('From Min',.027),('From Max',.090),('To Min',.34),('To Max',1.)]:
        knee.inputs[key].default_value=value
    tree.links.new(angle.outputs[0],knee.inputs[0])
    output=tree.nodes.new('ShaderNodeMath')
    output.operation='MULTIPLY'
    tree.links.new(previous,output.inputs[0])
    tree.links.new(knee.outputs[0],output.inputs[1])
    tree.links.new(output.outputs[0],em.inputs['Strength'])


def dim_left_bays(fixture):
    # The photographed left circuit has deep interruptions at 124 and 153 m,
    # and shallower dips at 182 and 198 m. Dim the opal AND its upper rim.
    gains={32:0.,42:.015,52:.11,57:.48,58:.48}
    for part,slot in [('opal diffusers',0),('folded housings',1)]:
        mesh=bpy.data.objects['Row 2 '+part].data
        levels=mesh.attributes.new('Circuit output','FLOAT','FACE')
        for face in mesh.polygons:
            index=round((face.center.y-fixture['first'])/fixture['pitch'])
            levels.data[face.index].value=gains.get(index,1.)
        tree=mesh.materials[slot].node_tree
        strength=tree.nodes['Emission'].inputs['Strength']
        attribute=tree.nodes.new('ShaderNodeAttribute')
        attribute.attribute_name=levels.name
        scale=tree.nodes.new('ShaderNodeMath')
        scale.operation='MULTIPLY'
        if strength.is_linked:
            tree.links.new(strength.links[0].from_socket,scale.inputs[0])
        else:
            scale.inputs[0].default_value=strength.default_value
        tree.links.new(attribute.outputs['Fac'],scale.inputs[1])
        tree.links.new(scale.outputs[0],strength)


def rim_output(row, gain):
    """Reduce spill from the housing bevel on the optically resolved near run."""
    housing = bpy.data.objects[f'Row {row} folded housings']
    mat = housing.data.materials[1]
    tree = mat.node_tree
    xyz = tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(tree.nodes.new('ShaderNodeNewGeometry').outputs['Position'], xyz.inputs[0])
    ramp = tree.nodes.new('ShaderNodeMapRange')
    ramp.label = 'Near housing rim output'
    ramp.interpolation_type = 'SMOOTHSTEP'
    for key, value in [('From Min', 54.), ('From Max', 95.), ('To Min', gain), ('To Max', 1.)]:
        ramp.inputs[key].default_value = value
    tree.links.new(xyz.outputs['Y'], ramp.inputs['Value'])
    multiply(mat, tree.nodes['Emission'].inputs['Strength'], ramp.outputs[0])


def traffic_lights(layout,coll):
    shift=Batch(layout).shift
    # Downrange returns of the overhead circuit overlap in the polished lane.
    # Integrate their throw by station, with a gradual transition past 85 m.
    receivers=bpy.data.collections.new("Downrange pavement / receivers")
    receivers.objects.link(bpy.data.objects["Banked road deck"])
    for y,length,watts in [(105,36,410),(148,50,740),(207,66,970),(282,88,1120),
                           (380,106,1140),(502,136,1080)]:
        lamp=bpy.data.lights.new(f"Downrange road return / {y} m","AREA")
        lamp.shape="RECTANGLE"
        lamp.size=1.9
        lamp.size_y=length
        lamp.energy=watts
        lamp.color=(1,.92,.84)
        obj=bpy.data.objects.new(lamp.name,lamp)
        coll.objects.link(obj)
        obj.location=(-.82+shift(y),y,5.98)
        obj.light_linking.receiver_collection=receivers
    # White headlamps illuminate the fascia and number plate of each preceding
    # car. The dark rear glazing and bumper are independent of its brake lenses.
    for i,(label,car) in enumerate(zip(["Car 1","Car 2","Middle traffic car"],
                                       [*layout["cars"],dict(rear=368,x=-3.3,width=1.77,height=1.48)])):
        x,y,w,h=(car[k] for k in ("x","rear","width","height"))
        lamp=bpy.data.lights.new(label+" / following headlamps","AREA")
        lamp.shape="RECTANGLE"
        lamp.size=1.55
        lamp.size_y=.24
        lamp.energy=10
        lamp.color=(1,.94,.86)
        ob=bpy.data.objects.new(lamp.name,lamp)
        coll.objects.link(ob)
        ob.location=(x+shift(y),y-8,.64)
        ob.rotation_euler=Vector((0,1,-.025)).to_track_quat('-Z','Y').to_euler()
        receiver=bpy.data.collections.new(label+" / illuminated rear")
        for obj in bpy.data.collections["cars"].objects:
            if obj.name.startswith(label+" ") and "lower bumper" not in obj.name:
                receiver.objects.link(obj)
        # The reconstructed middle car lives in the review collection.
        for obj in list(coll.objects):
            if obj.type=="MESH" and obj.name.startswith(label+" "):
                receiver.objects.link(obj)
        ob.light_linking.receiver_collection=receiver


def fit_fixtures(layout, mats):
    shift=Batch(layout).shift
    for row,(key,fixture) in enumerate(zip(('white lamp','left LED'),layout['led']),1):
        louvres(mats[key])
        tree = mats[key].node_tree
        strength = tree.nodes['Emission'].inputs['Strength']
        drive = tree.nodes.new('ShaderNodeMath')
        drive.label = 'Circuit power'
        drive.operation = 'MULTIPLY'
        drive.inputs[1].default_value = CIRCUIT_POWER[row-1]
        tree.links.new(strength.links[0].from_socket, drive.inputs[0])
        tree.links.new(drive.outputs[0], strength)
        # The shallow convex lens sits between the housing's two opaque end returns.
        mesh=bpy.data.objects[f'Row {row} opal diffusers'].data
        for vertex in mesh.vertices:
            v=vertex.co
            centre_y=fixture['first']+fixture['pitch']*round((v.y-fixture['first'])/fixture['pitch'])
            v.y=centre_y+.94*(v.y-centre_y)
            if v.z < fixture['z']+.006:
                centre=fixture['x']+shift(v.y)
                v.x=centre+1.08*(v.x-centre)
                v.z-=.006 if v.z<fixture['z'] else .003
        mesh.update()
    dim_left_bays(layout['led'][1])
    modules.near_apertures()
    modules.left_fixture_positions(layout)
    rim_output(1,.04)


def tunnel_lighting(scene,layout,coll):
    shift=Batch(layout).shift
    right_wall_spill(scene,layout,coll)
    traffic_lights(layout,coll)
    scene.cycles.filter_width=1.05
    # Long-throw cores of the existing car lamps reach the retroreflectors
    # on the truck; forward light from traffic picks up the next vehicle.
    for label,x,y,width,z,watts,spread in [
            ('Camera car',0.,-8.50 if scene.camera.name=='back10' else 1.50,1.36,.64,1200,10),
            ('Truck',layout['truck']['x'],layout['truck']['rear']+7.22,1.76,.85,1480,26),
            ('Hatchback',layout['cars'][0]['x'],layout['cars'][0]['rear']+4.48,1.32,.65,1250,28),
            ('Middle car',-3.3,372.48,1.32,.65,1200,25)]:
        for side in (-1,1):
            beam=bpy.data.lights.new(f'{label} / forward beam {side:+d}','SPOT')
            beam.energy=watts
            beam.color=(1.,.95,.89)
            beam.spot_size=math.radians(spread)
            beam.spot_blend=.88
            beam.shadow_soft_size=.10
            lamp=bpy.data.objects.new(beam.name,beam)
            coll.objects.link(lamp)
            lamp.location=(x+shift(y)+side*width/2,y,z)
            lamp.rotation_euler=Vector((-.023 if label=='Camera car' else .007,1,-.003)).to_track_quat('-Z','Y').to_euler()
            if label=='Camera car':
                lamp.name='Camera vehicle / low beam long throw'
