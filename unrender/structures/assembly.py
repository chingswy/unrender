"""Build a placed assembly of mesh parts with one object-index pass label."""
import math

import bmesh
import bpy
from mathutils import Vector

from unrender.core.objects import mesh_object


class Parts:
    """Group local-metre geometry under a placed root in a named child collection."""

    def __init__(self, name, *, location=(0, 0, 0), yaw_degrees=0, pass_index=0,
                 parent_collection=None):
        self.objects = []
        self.collection = bpy.data.collections.new(name)
        parent = bpy.context.scene.collection if parent_collection is None else parent_collection
        parent.children.link(self.collection)
        self.root = bpy.data.objects.new(name + ' origin', None)
        self.collection.objects.link(self.root)
        self.root.location = location
        self.root.rotation_euler.z = math.radians(yaw_degrees)
        self.index = pass_index

    def finish(self, obj, name, bevel=0):
        """Adopt an object in assembly-local coordinates and apply its pass ID and bevel."""
        for collection in list(obj.users_collection):
            collection.objects.unlink(obj)
        self.collection.objects.link(obj)
        obj.name = name
        obj.parent = self.root
        obj.pass_index = self.index
        if bevel:
            modifier = obj.modifiers.new('Rounded edges', 'BEVEL')
            modifier.width, modifier.segments = bevel, 4
            obj.modifiers.new('Face normals', 'WEIGHTED_NORMAL')
        self.objects.append(obj)
        return obj

    def mesh(self, name, verts, faces, bevel=0, smooth=False):
        obj = mesh_object(None, name, verts, faces, smooth=smooth)
        return self.finish(obj, name, bevel)

    def box(self, name, loc, size, bevel=0):
        x, y, z = (dimension / 2 for dimension in size)
        vertices = [(-x,-y,-z), (x,-y,-z), (x,y,-z), (-x,y,-z),
                    (-x,-y,z), (x,-y,z), (x,y,z), (-x,y,z)]
        faces = [(3,2,1,0), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]
        obj = self.mesh(name, vertices, faces, bevel)
        obj.location = loc
        return obj

    def rod(self, name, a, b, r, r2=None):
        """Capped, 32-sided rod with an optional second radius."""
        a, b = Vector(a), Vector(b)
        axis = b - a
        mesh = bpy.data.meshes.new('Cone')
        bm = bmesh.new()
        try:
            bm.loops.layers.uv.new('UVMap')
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=32,
                                  radius1=r, radius2=r if r2 is None else r2,
                                  depth=axis.length, calc_uvs=True)
            bm.to_mesh(mesh)
        finally:
            bm.free()
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        obj.location = (a + b) / 2
        obj.rotation_euler = axis.to_track_quat('Z', 'Y').to_euler()
        return self.finish(obj, name, min(.002, r * .16))

    def cylinder(self, name, x, y, z0, z1, r, r2=None):
        return self.rod(name, (x, y, z0), (x, y, z1), r, r2)
