"""The phone aperture, moving shutter and reflections on the sloping windscreen."""
from math import cos, pi, sin

import bpy

from scene.layout import read

STILL_SECONDS = 1 / 9091
VIDEO_SECONDS = 1 / 1000


def reflected_patch(camera, collection, name, center, radii, rotation, radiance):
    """Sample a soft reflection on the same physical plane as the other glints."""
    spec = read('scene/cameras.json')['photo']
    ca, sa = cos(rotation), sin(rotation)

    def position(u, v):
        x = (u - spec['cx']) / spec['fx']
        y = (spec['cy'] - v) / spec['fx']
        # A sloped pane 0.72 m ahead at the principal ray, lower edge farther forward.
        depth = .72 / (1 + .49 * y)
        return x * depth, y * depth, -depth

    vertices = [position(*center)]
    weights = [1.]
    faces = []
    segments = 40
    for ring in range(1, 9):
        r = ring / 8
        for i in range(segments):
            theta = i * 2*pi/segments
            dx, dy = r*radii[0]*cos(theta), r*radii[1]*sin(theta)
            vertices.append(position(center[0]+ca*dx-sa*dy, center[1]+sa*dx+ca*dy))
            weights.append((1 - r*r)**3)
            a = 1 + (ring-1)*segments + i
            b = 1 + (ring-1)*segments + (i+1) % segments
            faces.append((0, b, a) if ring == 1 else (a-segments, b-segments, b, a))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    attr = mesh.attributes.new('Reflected radiance', 'FLOAT', 'POINT')
    attr.data.foreach_set('value', weights)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.parent = camera
    for kind in ('diffuse', 'glossy', 'transmission', 'volume_scatter', 'shadow'):
        setattr(obj, 'visible_' + kind, False)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    signal = tree.nodes.new('ShaderNodeAttribute')
    signal.attribute_name = attr.name
    glow = tree.nodes.new('ShaderNodeEmission')
    glow.inputs['Color'].default_value = (*radiance, 1)
    tree.links.new(signal.outputs['Fac'], glow.inputs['Strength'])
    combined = tree.nodes.new('ShaderNodeAddShader')
    tree.links.new(tree.nodes.new('ShaderNodeBsdfTransparent').outputs[0], combined.inputs[0])
    tree.links.new(glow.outputs[0], combined.inputs[1])
    tree.links.new(combined.outputs[0], tree.nodes.new('ShaderNodeOutputMaterial').inputs['Surface'])
    mesh.materials.append(mat)


def setup(scene):
    camera = scene.camera
    # Match the physical pupil using the registered camera's virtual sensor and lens.
    camera.data.dof.use_dof = True
    camera.data.dof.aperture_fstop = camera.data.lens / (5.96 / 1.6)
    camera.data.dof.focus_distance = 38
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = STILL_SECONDS * scene.render.fps
    glass = bpy.data.collections.new('Windscreen')
    scene.collection.children.link(glass)
    reflected_patch(camera, glass, 'Windscreen | right shoulder reflection',
                    (1315, 812), (38, 61), -.72, (.015, .016, .019))
    reflected_patch(camera, glass, 'Windscreen | lower blue reflection',
                    (235, 946), (347, 79), -.29, (.0016, .0012, .0058))
