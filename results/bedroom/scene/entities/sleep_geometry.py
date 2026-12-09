"""Profiles and simple identification colours for the sleep assembly."""
import bpy
from unrender.geometry import shapes


def finish(c, obj, name, color, roughness=.55, transmission=0):
    mat = bpy.data.materials.get(color[0])
    if mat is None:
        mat = bpy.data.materials.new(color[0])
        rgba = (*color[1], 1)
        mat.diffuse_color = rgba
        mat.use_nodes = True
        shader = mat.node_tree.nodes['Principled BSDF']
        shader.inputs['Base Color'].default_value = rgba
        shader.inputs['Roughness'].default_value = roughness
        shader.inputs['Transmission Weight'].default_value = transmission
        if transmission:
            shader.inputs['IOR'].default_value = 1.48
    obj.data.materials.append(mat)
    if obj not in c.objects:
        c.finish(obj, name)
    return obj


def bead(c, name, points, radius, color, closed=False, sides=6):
    obj = shapes.bead(c.collection, name, points, radius, closed=closed, sides=sides)
    return finish(c, obj, name, color)
