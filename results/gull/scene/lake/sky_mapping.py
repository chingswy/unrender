"""Angular registration of the lake's three trimmed image textures."""
import math


class Mapping:
    def __init__(self, tree):
        self.tree = tree

    def math(self, operation, a, b=0):
        node = self.tree.nodes.new('ShaderNodeMath')
        node.operation = operation
        for socket, value in zip(node.inputs, (a, b)):
            if isinstance(value, (int, float)):
                socket.default_value = value
            else:
                self.tree.links.new(value, socket)
        return node.outputs[0]

    def split(self, vector):
        xyz = self.tree.nodes.new('ShaderNodeSeparateXYZ')
        self.tree.links.new(vector, xyz.inputs[0])
        return xyz.outputs

    def xy(self, x, y):
        node = self.tree.nodes.new('ShaderNodeCombineXYZ')
        self.tree.links.new(x, node.inputs[0])
        self.tree.links.new(y, node.inputs[1])
        return node.outputs[0]


def register_world(scene, guard):
    tree = scene.world.node_tree
    nodes, link = tree.nodes, tree.links.new
    mapping = Mapping(tree)
    op = mapping.math
    env = next(n for n in nodes if n.type == 'TEX_ENVIRONMENT')
    rotated = env.inputs['Vector'].links[0].from_socket
    norm = nodes.new('ShaderNodeVectorMath')
    norm.operation = 'NORMALIZE'
    link(rotated, norm.inputs[0])
    x, y, z = mapping.split(norm.outputs[0])
    u = op('SUBTRACT', .5, op('DIVIDE', op('ARCTAN2', y, x), math.tau))
    # A flat image repeats only in longitude. Clamp latitude to a valid texel
    # centre, including the seam at the zenith. Negative elevation takes a
    # single constant horizon colour measured over the full azimuth.
    half_texel = .5 / env.image.size[1]
    v = op('MULTIPLY', op('ARCSINE', z), 2 / math.pi)
    v = op('MINIMUM', 1 - half_texel, op('MAXIMUM', half_texel, v))
    sky = nodes.new('ShaderNodeTexImage')
    sky.name = 'Upper hemisphere'
    sky.image = env.image
    link(mapping.xy(u, v), sky.inputs['Vector'])
    blend = nodes.new('ShaderNodeMixRGB')
    blend.name = 'Sky above the horizon'
    horizon = [((v/255+.055)/1.055)**2.4 for v in (134,160,201)]
    blend.inputs[1].default_value = (*horizon, 1)
    link(op('GREATER_THAN', z, 0), blend.inputs[0])
    link(sky.outputs['Color'], blend.inputs[2])
    for edge in list(env.outputs[0].links):
        link(blend.outputs[0], edge.to_socket)
    nodes.remove(env)

    # The survey projected a 150-pixel transition beyond the registered lens.
    # Use the single photographed cloud patch on both sides of that angular
    # transition. Only its captured 1000 columns and 575 sky rows are stored.
    plate = next(n for n in nodes if n.type == 'TEX_IMAGE' and n != sky)
    plate.name = 'Registered cloud patch'
    w, h = plate.image.size
    full_w, full_h = 1000 + 2*guard, 1333 + 2*guard
    u, v, _ = mapping.split(plate.inputs[0].links[0].from_socket)
    px = op('SUBTRACT', op('MULTIPLY', u, full_w), .5)
    py = op('SUBTRACT', op('MULTIPLY', op('SUBTRACT', 1, v), full_h), .5)
    distance = op('MINIMUM', op('MINIMUM', px, op('SUBTRACT', full_w-1, px)),
                             op('MINIMUM', py, op('SUBTRACT', full_h-1, py)))
    fade = nodes.new('ShaderNodeMapRange')
    fade.clamp = True
    fade.interpolation_type = 'SMOOTHSTEP'
    link(distance, fade.inputs['Value'])
    fade.inputs['From Max'].default_value = guard
    col = op('PINGPONG', op('SUBTRACT', px, guard), w-1)
    row = op('ABSOLUTE', op('SUBTRACT', py, guard))
    tex_u = op('DIVIDE', op('ADD', col, .5), w)
    tex_v = op('SUBTRACT', 1, op('DIVIDE', op('ADD', row, .5), h))
    link(mapping.xy(tex_u, tex_v), plate.inputs[0])
    coverage = list(plate.outputs['Alpha'].links)
    alpha = op('MULTIPLY', plate.outputs['Alpha'], fade.outputs[0])
    for edge in coverage:
        link(alpha, edge.to_socket)


def register_shore(material, source_width, margin):
    """Map surveyed ridge extensions into the one stored span of shore pixels."""
    tree = material.node_tree
    mapping = Mapping(tree)
    op = mapping.math
    tex = next(n for n in tree.nodes if n.type == 'TEX_IMAGE')
    uv = tree.nodes.new('ShaderNodeTexCoord').outputs['UV']
    u, v, _ = mapping.split(uv)
    col = op('SUBTRACT', op('MULTIPLY', u, source_width+2*margin), margin+.5)
    col = op('PINGPONG', col, source_width-1)
    u = op('DIVIDE', op('ADD', col, .5), source_width)
    tree.links.new(mapping.xy(u, v), tex.inputs[0])
