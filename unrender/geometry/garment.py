"""Sewn panel topology, per-corner UVs and a thickened fabric shell."""
from mathutils import Vector


class Pattern:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.materials = []
        self.pieces = {}
        self.uv = []

    def vertex(self, point):
        self.verts.append(Vector(point))
        return len(self.verts) - 1

    def face(self, loop, piece, mat=0, uv=None):
        """Record a sewn face and its material slot, named panel and UV coordinates."""
        coords = [(self.verts[k].x, self.verts[k].y) for k in loop] if uv is None else uv
        if len(coords) != len(loop):
            raise ValueError("Each face corner needs a UV coordinate")
        self.uv.append(coords)
        self.faces.append(loop)
        self.materials.append(mat)
        self.pieces.setdefault(piece, set()).update(loop)

    def shell(self, mesh_factory, name, materials, thickness, *, uv_name='Fabric',
              uv_pitch=(1, 1), thickness_weight=None, levels=2):
        """Build via mesh_factory(name, verts, faces, smooth=True). Return object and index map.

        UV pitch is the pattern-space width and height of one texture repeat.
        An optional function of local vertex coordinates scales the shell thickness.
        """
        used = sorted(set().union(*self.pieces.values()))
        remap = {old: new for new, old in enumerate(used)}
        obj = mesh_factory(name, [self.verts[i] for i in used],
                           [[remap[i] for i in f] for f in self.faces], smooth=True)
        layer = obj.data.uv_layers.new(name=uv_name)
        for face, coords in zip(obj.data.polygons, self.uv):
            for k, (u, v) in zip(face.loop_indices, coords):
                layer.data[k].uv = (u / uv_pitch[0], v / uv_pitch[1])
        for material in materials:
            obj.data.materials.append(material)
        for face, slot in zip(obj.data.polygons, self.materials):
            face.material_index = slot
        for piece, indices in self.pieces.items():
            obj.vertex_groups.new(name=piece).add([remap[i] for i in indices], 1, 'REPLACE')
        wall = obj.modifiers.new('Outer and inner fabric with joined rims', 'SOLIDIFY')
        wall.thickness = thickness
        wall.offset = 0
        wall.thickness_clamp = .55
        if thickness_weight is not None:
            group = obj.vertex_groups.new(name='Loft under load')
            for vertex in obj.data.vertices:
                group.add([vertex.index], thickness_weight(vertex.co), 'REPLACE')
            wall.vertex_group = group.name
            wall.thickness_vertex_group = 0
        if levels:
            edge = obj.modifiers.new('Round the returned edges', 'SUBSURF')
            edge.levels = edge.render_levels = levels
        return obj, remap
