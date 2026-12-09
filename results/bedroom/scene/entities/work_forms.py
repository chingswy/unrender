"""Control cages and studio swatches shared by the two study-area assemblies."""

import bpy
from mathutils import Vector
from unrender.geometry import quad, shapes


def swatch(name, rgb, roughness=.56, metal=0):
    name = 'Study / ' + name
    material = bpy.data.materials.get(name)
    if material is None:
        material = bpy.data.materials.new(name)
        material.use_nodes = True
        material.diffuse_color = (*rgb, 1)
        shader = material.node_tree.nodes['Principled BSDF']
        shader.inputs['Base Color'].default_value = (*rgb, 1)
        shader.inputs['Roughness'].default_value = roughness
        shader.inputs['Metallic'].default_value = metal
    return material


def paint(obj, material):
    obj.data.materials.append(material)
    return obj


def skin(ctx, name, rings, material, levels=1, loop=False):
    obj = quad.skin(ctx.collection, name, rings, material=material, levels=levels, loop=loop)
    return ctx.finish(obj, name)


def spin(ctx, name, x, y, profile, material, segments=24):
    obj = quad.lathe(ctx.collection, name, profile, segments=segments, levels=1, material=material)
    ctx.finish(obj, name)
    obj.location = (x, y, 0)
    return obj


def board(ctx, name, x, y, profile, material, steps=5):
    rings = [[(x + u, y + v, z) for u, v in shapes.rounded_rect(w, d, r, steps)]
             for z, w, d, r in profile]
    return skin(ctx, name, rings, material, levels=0)


def tube(ctx, name, centers, radii, material, sides=10, levels=1, loop=False):
    return ctx.finish(shapes.tube(ctx.collection, name, centers, radii, material, sides, levels, loop), name)


def rod(ctx, name, start, end, radius, material, sides=12):
    a, b = Vector(start), Vector(end)
    d = (b-a).normalized() * min(radius*.55, (b-a).length/5)
    return tube(ctx, name, [a, a+d, b-d, b], [radius*.85, radius, radius, radius*.85], material, sides)

