"""Bridge surface finishes. Shader coordinates are in local or bridge-space metres."""
import bpy

from scene.layout import CASE, read


class Surface:
    def __init__(self, tree):
        self.tree = tree

    def node(self, kind, label=None):
        node = self.tree.nodes.new(kind)
        if label:
            node.label = label
        return node

    def set(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, op, a, b):
        n = self.node('ShaderNodeMath')
        n.operation = op
        self.set(n.inputs[0], a)
        self.set(n.inputs[1], b)
        return n.outputs[0]

    def scaled(self, coord, xyz):
        n = self.node('ShaderNodeVectorMath')
        n.operation = 'MULTIPLY'
        self.set(n.inputs[0], coord)
        self.set(n.inputs[1], xyz)
        return n.outputs['Vector']

    def noise(self, coord, scale, detail=2):
        n = self.node('ShaderNodeTexNoise')
        self.set(n.inputs['Vector'], coord)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        return n.outputs['Fac']

    def ramp(self, fac, stops, label):
        n = self.node('ShaderNodeValToRGB', label)
        self.set(n.inputs[0], fac)
        n.color_ramp.elements.remove(n.color_ramp.elements[1])
        for i, (position, color) in enumerate(stops):
            el = n.color_ramp.elements.new(position) if i else n.color_ramp.elements[0]
            el.position = position
            rgb = (color,)*3 if isinstance(color, (int, float)) else color
            el.color = (*rgb, 1)
        return n.outputs['Color']

    def mix(self, a, b, factor):
        n = self.node('ShaderNodeMixRGB')
        for port, val in zip(n.inputs, (factor, a, b)):
            self.set(port, val)
        return n.outputs[0]

    def bump(self, bs, height, distance, strength):
        n = self.node('ShaderNodeBump')
        self.set(n.inputs['Height'], height)
        self.set(n.inputs['Distance'], distance)
        self.set(n.inputs['Strength'], strength)
        self.set(bs.inputs['Normal'], n.outputs['Normal'])

    def image(self, path, uv, *, scalar=False):
        n = self.node('ShaderNodeTexImage')
        n.image = bpy.data.images.load(str(path), check_existing=True)
        if scalar:
            n.image.colorspace_settings.name = 'Non-Color'
        self.set(n.inputs['Vector'], uv)
        return n.outputs['Color']

    def replace_shader(self, shader):
        self.set(self.tree.nodes.get('Material Output').inputs['Surface'], shader)


def finish(mat, rgb, roughness, metal=0, ior=1.45, coat=0, coat_rough=.22):
    bs = mat.node_tree.nodes.get('Principled BSDF')
    for key, value in [('Base Color', (*rgb,1)), ('Roughness', roughness), ('Metallic', metal),
                       ('IOR', ior), ('Coat Weight', coat), ('Coat Roughness', coat_rough)]:
        bs.inputs[key].default_value = value
    mat.diffuse_color = (*rgb, 1)
    return bs


def pavement():
    group = bpy.data.node_groups.new('Asphalt in bridge metres', 'ShaderNodeTree')
    group.interface.new_socket(name='Surface', in_out='OUTPUT', socket_type='NodeSocketShader')
    g = Surface(group)
    bs = g.node('ShaderNodeBsdfPrincipled')
    coord = g.node('ShaderNodeNewGeometry').outputs['Position']
    # Each traffic lane has two polish bands. Meandering tire tracks can be
    # followed in the moving shot. Their location is independent of the camera.
    lateral = g.node('ShaderNodeSeparateXYZ')
    g.set(lateral.inputs[0], coord)
    drift = g.noise(g.scaled(coord, (.035,.035,.035)), 1, 1)
    x = g.math('ADD', lateral.outputs['X'], g.math('MULTIPLY', drift, .54))
    x = g.math('ADD', x, 2.13)
    phase = g.math('PINGPONG', x, 1.98)
    normalised = g.math('DIVIDE', phase, 1.98)
    wear = g.ramp(normalised, [(0,0),(.19,0),(.34,.85),(.46,1),(.56,.70),(.72,0)], 'Wheel paths')
    tex = g.image(CASE/'assets/road/asphalt.jpg', g.scaled(coord, (1/2.4,1/3.2,0)))
    broad = g.noise(g.scaled(coord, (1.1,.22,1)), 1.2, 3)
    tint = g.math('MULTIPLY', g.math('ADD', broad, .50), g.math('SUBTRACT', 1., g.math('MULTIPLY', wear, .26)))
    scale = g.node('ShaderNodeVectorMath')
    scale.operation = 'SCALE'
    g.set(scale.inputs[0], tex)
    g.set(scale.inputs['Scale'], tint)
    g.set(bs.inputs['Base Color'], scale.outputs['Vector'])
    g.set(bs.inputs['Roughness'], g.math('SUBTRACT', g.math('ADD', .59, g.math('MULTIPLY', broad,.22)),
                                          g.math('MULTIPLY', wear,.20)))
    bs.inputs['IOR'].default_value = 1.19
    bs.inputs['Specular IOR Level'].default_value = .26
    g.bump(bs, g.noise(coord, 155, 1), .0010, .23)
    # Exposed aggregate is predominantly diffuse. Only binder-covered grains
    # carry the directional sky reflection. This keeps grazing light continuous.
    dry = g.node('ShaderNodeBsdfDiffuse')
    g.set(dry.inputs['Color'],scale.outputs['Vector'])
    g.set(dry.inputs['Normal'],bs.inputs['Normal'].links[0].from_socket)
    skin = g.node('ShaderNodeMixShader', 'Polished binder fraction')
    g.set(skin.inputs[0],g.math('ADD',.27,g.math('MULTIPLY',wear,.16)))
    g.set(skin.inputs[1],dry.outputs[0])
    g.set(skin.inputs[2],bs.outputs[0])
    g.set(g.node('NodeGroupOutput').inputs['Surface'], skin.outputs[0])
    return group


def road_shader(g, group):
    n = g.node('ShaderNodeGroup')
    n.node_tree = group
    return n.outputs['Surface']


def marking(mat, group, key=None, *, worn=True):
    g = Surface(mat.node_tree)
    bs = mat.node_tree.nodes.get('Principled BSDF')
    coord = g.node('ShaderNodeNewGeometry').outputs['Position']
    granules = g.noise(coord, 90, 2)
    g.bump(bs, granules, .00045, .18)
    if not worn:
        return
    if key:
        width, length = read(f'scene/data/{key}-placement.json')['size_m']
        xy = g.scaled(g.node('ShaderNodeTexCoord').outputs['Object'], (1/width,1/length,0))
        uv = g.node('ShaderNodeVectorMath')
        uv.operation = 'ADD'
        g.set(uv.inputs[0], xy)
        g.set(uv.inputs[1], (.5,0,0))
        wear_map = g.image(CASE/f'assets/road/{key}-paint.png', uv.outputs[0], scalar=True)
        # Even fully abraded areas keep a legible coat inside the traced strokes.
        opacity = g.ramp(wear_map, [(0, .52), (1, 1.)], 'Continuous stencil paint')
    else:
        field = g.noise(g.scaled(coord, (2.8, .48, 1)), 5, 4)
        opacity = g.ramp(field, [(.26,.28),(.32,.72),(.41,.96),(.62,1)], 'Abraded flecks')
    blend = g.node('ShaderNodeMixShader', 'Surviving paint over exposed aggregate')
    for socket, value in zip(blend.inputs, (opacity, road_shader(g, group), bs.outputs[0])):
        g.set(socket, value)
    g.replace_shader(blend.outputs[0])


def enamel(mat, median, worn):
    g = Surface(mat.node_tree)
    base = (.138,.015,.036) if median else (.36,.044,.046)
    bs = finish(mat, base, .66 if median else .48, .035, ior=1.28,
                coat=.012 if median else .06, coat_rough=.52)
    bs.inputs['Specular IOR Level'].default_value = .19 if median else .36
    if not worn:
        return
    geo = g.node('ShaderNodeNewGeometry')
    pos = geo.outputs['Position']
    axis = g.node('ShaderNodeSeparateXYZ')
    g.set(axis.inputs[0], geo.outputs['Normal'])
    patch = g.noise(g.scaled(pos, (1.4,.49,1.3)), 6, 4)
    p = g.math('ADD', patch, g.math('MULTIPLY', axis.outputs['Z'], .073))
    chip = g.ramp(p, [(.60,0),(.632,.03),(.656,.9),(.70,1)], 'Flaking enamel and primer')
    if not median:
        # The photographed sloping cap spans roughly four 1.88 m post bays.
        # The tile keeps the original orientation after its 24 x 8 texel overlap.
        uv = g.node('ShaderNodeVectorMath')
        uv.operation = 'DOT_PRODUCT'
        uv.inputs[1].default_value = (0,1/(7.52*480/504),0)
        g.set(uv.inputs[0], pos)
        swatch = g.node('ShaderNodeCombineXYZ')
        g.set(swatch.inputs['X'],uv.outputs['Value'])
        across = g.node('ShaderNodeVectorMath')
        across.operation = 'DOT_PRODUCT'
        across.inputs[1].default_value = (1/(.41*64/72),0,0)
        g.set(across.inputs[0],pos)
        g.set(swatch.inputs['Y'],across.outputs['Value'])
        flakes = g.image(CASE/'assets/bridge/rail-flakes.png',swatch.outputs[0],scalar=True)
        upward = g.math('GREATER_THAN',axis.outputs['Z'],.78)
        chip = g.math('MAXIMUM',chip,g.math('MULTIPLY',flakes,upward))
    faded = g.mix(tuple(c*.59 for c in base)+(1,), tuple(c*1.37 for c in base)+(1,), patch)
    substrate = g.ramp(p, [(.625,(.046,.022,.029)),(.659,(.17,.115,.12)),(.76,(.28,.25,.23))], 'Oxide and exposed zinc')
    if not median:
        substrate = g.mix((.28,.19,.167,1),(.66,.61,.54,1),patch)
    g.set(bs.inputs['Base Color'], g.mix(faded, substrate, chip))
    g.set(bs.inputs['Roughness'], g.math('ADD',.63 if median else .46,g.math('MULTIPLY',chip,.22)))
    g.bump(bs, chip, .0006, .26)


def mineral(mat, is_tower):
    g = Surface(mat.node_tree)
    geo = g.node('ShaderNodeNewGeometry').outputs['Position']
    bs = finish(mat, (.11,.105,.11) if is_tower else (.032,.025,.037), .89, ior=1.24)
    bs.inputs['Specular IOR Level'].default_value = .14
    scale = (.48,.48,.10) if is_tower else (3.5,.85,3)
    var = g.noise(g.scaled(geo,scale), 2, 4)
    colors = ((.081,.076,.081),(.167,.157,.160)) if is_tower else ((.010,.010,.024),(.09,.068,.085))
    tone = g.ramp(var, [(.22,colors[0]),(.78,colors[1])], 'Weathered cement')
    if not is_tower:
        split = g.node('ShaderNodeSeparateXYZ')
        g.set(split.inputs[0], geo)
        end = g.math('PINGPONG', g.math('ADD', split.outputs['Y'], .12), .91)
        joint = g.math('LESS_THAN',end,.012)
        tone = g.mix(tone, (.015,.014,.018,1), joint)
    g.set(bs.inputs['Base Color'],tone)
    g.bump(bs, g.noise(geo, 58, 2), .0017, .26)


def printed_sign(name, pigment_scale, backing):
    substrate = bpy.data.objects[name+' substrate'].data
    substrate.materials.append(backing)
    for face in substrate.polygons:
        if face.normal.y > .99:
            face.material_index = len(substrate.materials)-1
    material = bpy.data.materials[name+' registered face']
    g = Surface(material.node_tree)
    bs = material.node_tree.nodes['Principled BSDF']
    art = bs.inputs['Base Color'].links[0].from_socket
    pigment = g.node('ShaderNodeVectorMath', 'Printed ink reflectance')
    pigment.operation = 'SCALE'
    g.set(pigment.inputs[0],art)
    g.set(pigment.inputs['Scale'],pigment_scale)
    limit = g.node('ShaderNodeVectorMath')
    limit.operation = 'MINIMUM'
    g.set(limit.inputs[0],pigment.outputs[0])
    g.set(limit.inputs[1],(.80,.80,.80))
    g.set(bs.inputs['Base Color'],limit.outputs[0])
    material.node_tree.links.remove(bs.inputs['Emission Color'].links[0])
    bs.inputs['Emission Strength'].default_value = 0
    bs.inputs['IOR'].default_value = 1.24
    bs.inputs['Roughness'].default_value = .54
    bs.inputs['Specular IOR Level'].default_value = .10


def build(ctx, *, wear=True, reflections=True):
    m = ctx.mats
    printed_sign('Warning',8.5,m['steel'])
    printed_sign('Marker',7.2,m['steel'])
    road = pavement()
    g = Surface(m['asphalt'].node_tree)
    g.replace_shader(road_shader(g,road))
    for name, color in [('white',(.65,.52,.465)),('shoulder',(.46,.29,.18))]:
        finish(m[name],color,.64,ior=1.30)
    # Lamp diffusers and headlamp lenses use their own clear covers.
    lens = m['white'].copy()
    lens.name = 'Lamp diffuser'
    finish(lens,(.61,.64,.65),.25,.12,coat=.40)
    tail = m['red'].copy()
    tail.name = 'Tail lamp lens'
    finish(tail,(.135,.002,.004),.22,.22,coat=.75,coat_rough=.10)
    median = m['red'].copy()
    median.name = 'Median enamel'
    enamel(m['red'],False,wear)
    enamel(median,True,wear)
    for key in ('jin','shen'):
        glyph = read(f'scene/data/{key}-placement.json')['character']
        mat = m['white'].copy()
        mat.name = f'{glyph} abraded thermoplastic'
        marking(mat, road, key, worn=wear)
        bpy.data.objects[glyph].data.materials[0] = mat
    for col in [ctx.groups['Traffic'], ctx.groups['Fixtures']]:
        for ob in col.all_objects:
            for slot in ob.material_slots:
                if slot.material == m['white']:
                    slot.material = lens
                elif slot.material == m['red'] and col == ctx.groups['Traffic']:
                    slot.material = tail
                elif slot.material == m['red'] and ob.name.startswith('Median'):
                    slot.material = median
    for key in ('white','shoulder'):
        marking(m[key], road, worn=wear)
    for key in ('concrete','tower'):
        mineral(m[key], key=='tower')

    g = Surface(m['blade'].node_tree)
    bs = finish(m['blade'],(.021,.038,.068),.55, .05,ior=1.28)
    pos = g.node('ShaderNodeNewGeometry').outputs['Position']
    mottling = g.noise(g.scaled(pos,(1,1.3,.73)),6,4)
    g.set(bs.inputs['Base Color'],g.ramp(mottling,[(.24,(.006,.026,.056)),(.75,(.030,.074,.15))], 'Blue-grey blade pigment'))
    bs.inputs['Specular IOR Level'].default_value = .10
    bs.inputs['Metallic'].default_value = .012
    g.bump(bs,g.noise(pos,55,2),.00055,.17)
    for key, rgb, rough, metal, ior, coat, coat_rough in [
        ('steel',(.20,.21,.23),.54,.69,1.46,0,.2),
        ('rod',(.19,.17,.19),.48,.80,1.46,0,.2),
        ('jacket',(.039,.032,.043),.48,.16,1.45,.14,.40),
        ('sedan',(.012,.012,.018),.28,.58,1.47,.84,.135),
        ('suv',(.106,.104,.117),.25,.53,1.47,.78,.115),
        ('truck',(.25,.237,.23),.47,.27,1.44,.22,.32),
        ('glass',(.004,.008,.013),.075,.025,1.48,.16,.065),
        ('rubber',(.007,.006,.009),.78,0,1.33,0,.2),
        ('dark',(.014,.013,.017),.62,.14,1.37,0,.2),
        ('tarp',(.008,.034,.110),.67,.015,1.26,.025,.49),
        ('plate',(.029,.104,.063),.48,.15,1.4,.24,.28),
        ('sea',(.088,.128,.153),.30,.18,1.33,0,.2)]:
        finish(m[key],rgb,rough,metal,ior,coat,coat_rough)
    m['glass'].node_tree.nodes['Principled BSDF'].inputs['Transmission Weight'].default_value = .16
    # Worn drop-sides and tailboard. All coordinates follow the lorry's own chassis.
    bed = m['truck'].copy()
    bed.name = 'Weathered drop-side steel'
    g = Surface(bed.node_tree)
    bs = bed.node_tree.nodes['Principled BSDF']
    local = g.node('ShaderNodeTexCoord').outputs['Object']
    streak = g.noise(g.scaled(local,(21,10,3.5)),1,4)
    g.set(bs.inputs['Base Color'],g.ramp(streak,[(.28,(.072,.039,.041)),(.45,(.15,.101,.097)),
          (.58,(.25,.202,.19)),(.75,(.34,.292,.267))], 'Oxidised hauler enamel'))
    for ob in bpy.data.collections['Truck'].all_objects:
        if wear and ob.name.startswith(('Drop-side panels','Drop tailgate','Tailboard')):
            ob.data.materials[0] = bed
    for key, scale, amplitude in [('steel',76,.00020),('rod',104,.00015),('jacket',41,.00046),
                                  ('rubber',80,.00040),('tarp',100,.00035)]:
        g = Surface(m[key].node_tree)
        local = g.node('ShaderNodeTexCoord').outputs['Object']
        g.bump(m[key].node_tree.nodes['Principled BSDF'],g.noise(local,scale,2),amplitude,.18)

    if not reflections:
        # Keep each pigment connection, including the asphalt group's aggregate.
        for tree in [road, *(mat.node_tree for mat in bpy.data.materials if mat.use_nodes)]:
            for node in tree.nodes:
                if node.type == 'BSDF_PRINCIPLED':
                    for key in ('Metallic', 'Specular IOR Level', 'Coat Weight', 'Transmission Weight'):
                        node.inputs[key].default_value = 0
