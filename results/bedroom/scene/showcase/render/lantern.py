"""A paper-lantern floor lamp: three steel legs, an ovoid paper shade on a spiral rib.

The shade is a surface of revolution; the rib is one helix just inside the paper, so a lit
lamp shows it as a dark spiral through the paper. A small bulb and a point light sit at the
shade's centre. `reveal(t)` plays the generation: legs rise, the rib winds up, paper fills.
"""
import math

import bpy
import numpy as np
from mathutils import Vector

POSITION = (.24, .98)
SHADE_Z = (.66, 1.22)
LEG_TOP_R = .055
LEG_FOOT_R = .21
TURNS = 23


def profile(u):
    """Shade radius at height fraction u (0 bottom, 1 top)."""
    rim = .068*(1 - u) + .046*u
    return rim + (.205 - rim)*np.sin(np.pi*np.clip(u, 0, 1))**.72


def _mat(name, colour, rough=.5, metal=0.):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*colour, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    return m


def _paper():
    m = bpy.data.materials.get('Washi paper shade')
    if m:
        return m
    m = bpy.data.materials.new('Washi paper shade')
    m.use_nodes = True
    nt = m.node_tree
    nodes, links = nt.nodes, nt.links
    b = nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (.86, .82, .72, 1)
    b.inputs['Roughness'].default_value = .9
    out = nodes['Material Output']
    diffuse = nodes.new('ShaderNodeBsdfDiffuse')
    diffuse.inputs['Color'].default_value = (.86, .82, .72, 1)
    trans = nodes.new('ShaderNodeBsdfTranslucent')
    # The paper passes less light where it is bonded to the bamboo support.
    # U advances one unit per turn, exactly following the physical rib.
    uv = nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'Rib turns'
    split = nodes.new('ShaderNodeSeparateXYZ')
    links.new(uv.outputs['UV'], split.inputs[0])
    distance = nodes.new('ShaderNodeMath')
    distance.operation = 'PINGPONG'
    distance.inputs[1].default_value = .5
    links.new(split.outputs['X'], distance.inputs[0])
    tint = nodes.new('ShaderNodeValToRGB')
    tint.color_ramp.interpolation = 'EASE'
    tint.color_ramp.elements[0].color = (.26, .17, .095, 1)
    tint.color_ramp.elements[1].position = .105
    tint.color_ramp.elements[1].color = (.95, .80, .58, 1)
    links.new(distance.outputs[0], tint.inputs[0])
    links.new(tint.outputs['Color'], trans.inputs['Color'])
    # Fibre clouds in the paper vary its thickness.
    tex = nodes.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value = 90
    tex.inputs['Detail'].default_value = 8
    ramp = nodes.new('ShaderNodeMapRange')
    ramp.inputs['To Min'].default_value, ramp.inputs['To Max'].default_value = .45, .62
    links.new(tex.outputs['Fac'], ramp.inputs['Value'])
    mix = nodes.new('ShaderNodeMixShader')
    links.new(ramp.outputs[0], mix.inputs['Fac'])
    links.new(diffuse.outputs[0], mix.inputs[1])
    links.new(trans.outputs[0], mix.inputs[2])
    # Reveal: fade from transparent to paper.
    clear = nodes.new('ShaderNodeBsdfTransparent')
    fade = nodes.new('ShaderNodeMixShader')
    fade.name = 'Reveal'
    fade.inputs['Fac'].default_value = 1
    links.new(clear.outputs[0], fade.inputs[1])
    links.new(mix.outputs[0], fade.inputs[2])
    links.new(fade.outputs[0], out.inputs['Surface'])
    return m


def _emitter():
    m = bpy.data.materials.get('Lantern bulb')
    if m:
        return m
    m = bpy.data.materials.new('Lantern bulb')
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (1, .9, .7, 1)
    b.inputs['Emission Color'].default_value = (1, .78, .5, 1)
    b.inputs['Emission Strength'].default_value = 0
    return m


class Lantern:
    def __init__(self, scene, parent_collection=None):
        self.scene = scene
        self.coll = bpy.data.collections.new('lantern')
        (parent_collection or scene.collection).children.link(self.coll)
        self.objects = []
        x, y = POSITION
        self.base = Vector((x, y, 0))
        steel = _mat('Black steel rod', (.02, .02, .022), .35, .8)
        bamboo = _mat('Bamboo rib', (.36, .24, .12), .6)
        # Shade mesh.
        z0, z1 = SHADE_Z
        nu, nv = 56, 64
        verts, faces = [], []
        for i in range(nu + 1):
            u = i/nu
            r = float(profile(u))
            z = z0 + (z1 - z0)*u
            for j in range(nv):
                a = 2*math.pi*j/nv
                verts.append((x + r*math.cos(a), y + r*math.sin(a), z))
        for i in range(nu):
            for j in range(nv):
                a, b = i*nv + j, i*nv + (j + 1) % nv
                faces.append((a, b, b + nv, a + nv))
        me = bpy.data.meshes.new('Paper shade')
        me.from_pydata(verts, [], faces)
        me.materials.append(_paper())
        uv = me.uv_layers.new(name='Rib turns')
        for p in me.polygons:
            p.use_smooth = True
            row, col = divmod(p.index, nv)
            # Use nv at the seam so interpolation wraps through one complete turn.
            for loop, (i, j) in zip(p.loop_indices, ((row, col), (row, col+1),
                                                     (row+1, col+1), (row+1, col))):
                uv.data[loop].uv = (TURNS*i/nu - j/nv, i/nu)
        self.shade = self._link(bpy.data.objects.new('Paper shade', me))
        # Rim rings.
        self.rings = []
        for name, u in (('Shade bottom ring', 0), ('Shade top ring', 1)):
            r = float(profile(u))
            self.rings.append(self._ring(name, (x, y, z0 + (z1 - z0)*u), r, .0025, steel))
        # Spiral rib as a bevelled curve; bevel_factor_end animates its winding.
        cu = bpy.data.curves.new('Spiral rib', 'CURVE')
        cu.dimensions = '3D'
        cu.bevel_depth = .0022
        cu.bevel_resolution = 2
        sp = cu.splines.new('POLY')
        n = TURNS*40
        sp.points.add(n - 1)
        for k in range(n):
            u = k/(n - 1)
            a = 2*math.pi*TURNS*u
            r = float(profile(u)) - .0025
            sp.points[k].co = (x + r*math.cos(a), y + r*math.sin(a), z0 + (z1 - z0)*u, 1)
        cu.materials.append(bamboo)
        self.rib = self._link(bpy.data.objects.new('Spiral rib', cu))
        # Legs.
        self.legs = []
        for k in range(3):
            a = math.radians(90 + 120*k)
            top = Vector((x + LEG_TOP_R*math.cos(a), y + LEG_TOP_R*math.sin(a), z0 + .02))
            foot = Vector((x + LEG_FOOT_R*math.cos(a), y + LEG_FOOT_R*math.sin(a), 0))
            self.legs.append(self._rod(f'Steel leg {k + 1}', foot, top, .0042, steel))
        self.stem = self._rod('Lamp stem', Vector((x, y, z0 + .02)), Vector((x, y, (z0 + z1)/2 - .03)),
                              .004, steel)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=.028, location=(x, y, (z0 + z1)/2))
        bulb = bpy.context.active_object
        bulb.name = 'Lantern bulb'
        for c in list(bulb.users_collection):
            c.objects.unlink(bulb)
        bulb.data.materials.append(_emitter())
        self.bulb = self._link(bulb)
        data = bpy.data.lights.new('Lantern light', 'POINT')
        data.shadow_soft_size = .03
        data.color = (1, .76, .48)
        data.energy = 0
        self.light = bpy.data.objects.new('Lantern light', data)
        self.light.location = (x, y, (z0 + z1)/2)
        self.coll.objects.link(self.light)

    def _link(self, obj):
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        self.coll.objects.link(obj)
        self.objects.append(obj)
        return obj

    def _ring(self, name, centre, r, t, mat):
        bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=t, location=centre,
                                         major_segments=64, minor_segments=8)
        o = bpy.context.active_object
        o.name = name
        o.data.materials.append(mat)
        return self._link(o)

    def _rod(self, name, a, b, r, mat):
        d = b - a
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d.length, vertices=16,
                                            location=(a + b)/2)
        o = bpy.context.active_object
        o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
        o.name = name
        o.data.materials.append(mat)
        o['rest'] = [*a, *b]
        return self._link(o)

    def set_light(self, watts):
        """Bulb power in watts of the point light; the bulb surface glows with it."""
        self.light.data.energy = watts
        em = bpy.data.materials['Lantern bulb'].node_tree.nodes['Principled BSDF']
        em.inputs['Emission Strength'].default_value = watts*.6

    def reveal(self, t):
        """0: nothing; .0-.3 legs rise; .25-.75 rib winds; .7-1 paper fills."""
        def seg(a, b):
            v = min(1, max(0, (t - a)/(b - a)))
            return v*v*(3 - 2*v)
        legs = seg(0, .3)
        for o in self.legs + [self.stem]:
            length = seg(.3, .46) if o == self.stem else legs
            o.hide_render = length <= 0
            o.scale = (1, 1, max(length, 1e-3))
            ax, ay, az, bx, by, bz = o['rest']
            a, b = Vector((ax, ay, az)), Vector((bx, by, bz))
            o.location = a + (b - a)*length/2
        # Seat the lower rim on the tripod; fit the upper one once the rib reaches it.
        for o, scale in zip(self.rings, (seg(.29, .34), seg(.75, .81))):
            o.hide_render = scale <= 0
            o.scale = (max(scale, 1e-3),)*3
        wind = seg(.32, .75)
        self.rib.hide_render = wind <= 0
        self.rib.data.bevel_factor_end = wind
        paper = seg(.7, 1.0)
        self.shade.hide_render = paper <= 0
        bpy.data.materials['Washi paper shade'].node_tree.nodes['Reveal'].inputs['Fac'].default_value = paper
        self.bulb.hide_render = paper <= 0
        self.bulb.scale = (paper,)*3
