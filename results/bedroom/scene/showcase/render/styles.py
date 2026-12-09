"""Painted bedroom looks. Materials, the window and ink follow the registered scene."""
import colorsys
import math

import bpy
import numpy as np
from mathutils import Vector


def pigment(code):
    """A display swatch expressed as scene-linear reflectance."""
    rgb = (int(code[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return tuple(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb)


# Plaster, bed wall, floor and bedding carry the largest colour masses in this view.
def palette(plaster, wall, floor, lining, cover, reverse, pillow, shell, cabinet, linen, knit):
    return {key: pigment(value) for key, value in {
        'Warm plaster': plaster, 'Bed wall paint': wall, 'Warm grey floor': floor,
        'Walnut lining': lining, 'Smoke duvet face': cover, 'Charcoal duvet reverse': reverse,
        'Charcoal pillow ticking': pillow, 'Seating · walnut veneer': shell,
        'Honey cabinet veneer': cabinet, 'Cabinet edge band': cabinet, 'Drawer walnut veneer': cabinet,
        'Study / Ivory linen': linen, 'Study / Grey cardigan': knit,
        'Study / Cardigan rib bands': knit,
    }.items()}


STYLES = {}
STYLES['watercolour'] = dict(medium='watercolour', saturation=.97, texture_mix=.22, spec=.025,
    bands=[(0, (.54, .55, .72)), (.32, (.71, .73, .82)), (.53, (.96, .95, .97)),
           (.79, (1.15, 1.08, .98)), (1, (1.35, 1.16, 1.0))],
    sun_elevation=49, sun_angle=11,
    palette=palette('f7dfbd', 'afc8b5', 'dfcfb3', 'b08476', 'a4a2c9', '8a89aa',
                    '9e9bb9', 'be8b65', 'd29a71', 'f5e3bb', '9caebf'),
    sky=('89b8ce', 'd3e4dd', 'f5ddbc', 'bac6cd', 'efddd1', 'fff3d9'))
STYLES['painted'] = dict(saturation=1.1, medium='painted', texture_mix=.25, spec=.07,
    sun_elevation=39, sun_azimuth=-19, sun_angle=2.8,
    palette=palette('e7c196', '64b1a8', 'c9bea9', '985e48', '647c99', '454f71',
                    '657491', 'ad7240', 'c88555', 'f1dfb4', '8697aa'),
    bands=[(0, (.29,.37,.54)), (.26,(.45,.52,.68)), (.39,(.61,.68,.79)),
           (.52,(.81,.83,.87)), (.70,(1.02,.99,.89)), (1,(1.42,1.23,.98))],
    sky=('518bc1', '9bd2e3', 'f4e1b9', '96adc5', 'e1e6e7', 'fff3d2'))
STYLES['golden'] = dict(medium='golden', sun_elevation=19, sun_azimuth=-34,
    sky=('52668d','e18f87','ffbf6e','996480','f3a075','ffe790'))


def _noise2(x, y, seed):
    """Smooth value noise used to paint a single UV sky, once at scene build."""
    ix, iy = np.floor(x), np.floor(y)
    fx, fy = _ease(0, 1, x-ix), _ease(0, 1, y-iy)
    def lattice(a, b):
        raw = np.sin(a*127.1 + b*311.7 + seed*23.32)*43758.5453
        return raw-np.floor(raw)-.5
    bottom = lattice(ix, iy)*(1-fx) + lattice(ix+1, iy)*fx
    top = lattice(ix, iy+1)*(1-fx) + lattice(ix+1, iy+1)*fx
    return bottom*(1-fy) + top*fy


def _cloud_painting(nodes, links, style):
    """Successive opaque washes. The upper lobes share a continuous, shaded belly."""
    u, v = np.meshgrid((np.arange(512)+.5)/512, (np.arange(768)+.5)/768)
    zenith, blue, horizon, shade, pearl, light = [np.array(pigment(s)) for s in style['sky']]
    def mix(a, b, t):
        return a + (b-a)*t[..., None]
    field = _noise2(13*u, 19*v, 3) + .42*_noise2(34*u, 48*v, 5) + .18*_noise2(81*u, 118*v, 9)
    sky = mix(horizon, blue, _ease(-.10,.57,v+.016*field))
    sky = mix(sky, zenith, _ease(.28,1.07,v))
    dusk = style['medium'] == 'golden'
    rng = np.random.default_rng(29)
    for base, height, cx, spread in [(.09,.12,.08,.92), (.18,.20,.98,.75),
                                      (.29,.36 if dusk else .32,.81,.38), (.66,.068,-.22,.34)]:
        crest = np.full_like(u, -1.)
        underside = np.full_like(u, 2.)
        body = np.full_like(u, -4.)
        for step in np.linspace(-1,1,15):
            centre = cx + spread*step
            envelope = np.exp(-2.8*step**2)
            z = base + height*(.12+.49*envelope) + .022*rng.random()
            rx = spread*rng.uniform(.16,.40)
            rz = height*(.28+.29*envelope)*rng.uniform(.75,1.15)
            x = (u-centre+.013*field)/rx
            y = (v-z+.011*field)/rz
            crest = np.maximum(crest,z + rz*np.sqrt(np.maximum(0,1-x*x)) - 2*(np.abs(x)>1))
            underside = np.minimum(underside,z - rz*np.sqrt(np.maximum(0,1-x*x)) + 2*(np.abs(x)>1))
            d = np.sqrt(np.maximum(0,1-x*x-y*y))
            body = np.maximum(body, .7*y - .30*x + .55*d - 2*(x*x+y*y>1.18))
        top = crest+.027*field
        foot = underside + .011*field
        mask = _ease(-.0035,.0035,top-v)*_ease(-.008,.008,v-foot)
        belly = _ease(foot, top+.004,v)
        cloud = mix(shade,pearl,np.clip(.61*belly+.49*_ease(-.20,.84,body)+.17*field,0,1))
        rim = np.exp(-np.maximum(0,top-v)/(.011 if dusk else .019))
        cloud = mix(cloud,light,np.clip(.49*_ease(.41,.96,body)+.75*rim+.13*field,0,1))
        sky = mix(sky,cloud,mask)
    # Light horizontal wisps above the cumulus bank.
    wisp = _noise2(3*u+2*v,41*v+u,21)+.33*_noise2(9*u,73*v,1)
    sky = mix(sky,pearl,.20*_ease(.18,.55,wisp)*_ease(.44,.78,v))
    if dusk:
        # Ragged, warm cirrus behind the high bank and a glow near the horizon.
        ribbons = _noise2(4*u+v,35*v-1.8*u,37) + .42*_noise2(11*u,92*v-4*u,8)
        sky = mix(sky,light,.30*_ease(.10,.56,ribbons)*_ease(.29,.63,v))
        glow = np.exp(-((u+.17)/.48)**2-((v-.11)/.18)**2)
        sky = mix(sky,np.array(pigment('ffe5aa')),.59*glow)
    rgba = np.ones((*u.shape,4),np.float32)
    rgba[...,:3] = sky
    img = bpy.data.images.new('Window • painted cloud banks',width=u.shape[1],height=u.shape[0],float_buffer=True)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    tex = nodes.new('ShaderNodeTexImage')
    tex.image, tex.extension = img, 'EXTEND'
    uv = nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'Surface metres'
    links.new(uv.outputs[0],tex.inputs[0])
    return tex.outputs['Color']


def _brush_tile(nodes, links, coords, wash):
    """Overlapping strokes with split tips and scalloped drying lines, in object space."""
    name = 'Cold press • pooled pigment' if wash else 'Bristle study • broken colour'
    img = bpy.data.images.get(name)
    if img is None:
        size = 768
        field = np.zeros((size,size),np.float32)
        rng = np.random.default_rng(401 if wash else 832)
        for i in range(3000 if wash else 6200):
            cx,cy = rng.integers(size,size=2)
            length = rng.uniform(10,46) * (2.1 if wash else 1)
            width = rng.uniform(2.1,8.5) * (3.3 if wash else 1)
            angle = rng.normal(-.13,.26) + .26*np.sin(4*math.pi*cy/size)
            # A curved bristle bundle; taper and stagger the tips at each end.
            dy,dx = np.mgrid[-math.ceil(length):math.ceil(length)+1,
                             -math.ceil(length):math.ceil(length)+1]
            u = (dx*math.cos(angle)+dy*math.sin(angle))/length
            v = (-dx*math.sin(angle)+dy*math.cos(angle))/width + .19*u*u
            ripple = .10*np.sin(5*v + i)+.048*np.sin(19*v+.42*i)
            edge = 1-(u+ripple)**2-v*v*(.82+.26*u)
            coverage = _ease(-.03,.13,edge)
            if wash:
                deposit = .24+.76*np.exp(-((edge-.14)/.16)**2)
            else:
                deposit = .73 + .20*np.sin(12*v+i)+.07*np.sin(25*v+.2*i)
            ys = (cy+dy[:,0])%size
            xs = (cx+dx[0])%size
            ix = np.ix_(ys,xs)
            a = coverage * rng.uniform(.22,.75)
            field[ix] = field[ix]*(1-a) + rng.uniform(-1,1)*deposit*a
        rgba = np.ones((size,size,4),np.float32)
        rgba[...,:3] = np.clip(.5+1.12*field[...,None],0,1)
        img = bpy.data.images.new(name,width=size,height=size,is_data=True)
        img.colorspace_settings.name = 'Non-Color'
        img.pixels.foreach_set(rgba.ravel())
        img.pack()
    tex = nodes.new('ShaderNodeTexImage')
    tex.image,tex.projection,tex.projection_blend = img,'BOX',.24
    links.new(coords,tex.inputs['Vector'])
    return tex.outputs['Color']


def _pigment_field(nodes, links, base, medium, name):
    """Broad underpainting, broken loaded-brush marks, then a fine dry-brush pass."""
    coord = nodes.new('ShaderNodeTexCoord').outputs['Object']
    def noise(vector, scale, detail, distortion=0):
        tex = nodes.new('ShaderNodeTexNoise')
        tex.inputs['Scale'].default_value = scale
        tex.inputs['Detail'].default_value = detail
        tex.inputs['Distortion'].default_value = distortion
        links.new(vector, tex.inputs['Vector'])
        return tex.outputs['Fac']
    wash = medium == 'watercolour'
    cloud = noise(coord, 2.9, 3.6, .38)
    stains = _ramp(nodes, links, cloud, [(.24,(.65,.72,.83)),(.43,(.90,.89,.90)),
                   (.53,(1.02,.99,.91)),(.74,(1.23,1.14,.98))], 'Wet underpainting')
    base = _mix(nodes, links, 'MULTIPLY', .40 if wash else .46, base, stains)
    # A cabinetmaker's measured grain UVs also orient the illustrator's long strokes.
    # Small dark pores break up the ribbon of a single, gently meandering growth band.
    from scene.materials import WOOD
    if name in WOOD:
        uv = nodes.new('ShaderNodeUVMap')
        uv.uv_map = 'Surface metres'
        drift = noise(uv.outputs[0], 3.1, 1.4)
        offset = nodes.new('ShaderNodeCombineXYZ')
        links.new(_math(nodes, links, 'MULTIPLY', drift, .042), offset.inputs['Y'])
        curved = nodes.new('ShaderNodeVectorMath')
        curved.operation = 'ADD'
        links.new(uv.outputs[0], curved.inputs[0])
        links.new(offset.outputs[0], curved.inputs[1])
        for scale, strength, stops, label in [
            ((3.1, 77, 1), .79, [(.23,(.72,.66,.62)), (.44,(.88,.85,.80)),
              (.57,(1.04,1.01,.92)), (.76,(1.18,1.12,1.04))], 'Walnut growth bands'),
            ((13, 286, 1), .54, [(.23,(.62,.58,.55)), (.38,(.85,.82,.78)),
              (.49,(1,1,1)), (.76,(1.06,1.04,1.02))], 'Broken grain strokes'),
        ]:
            grain_coords = nodes.new('ShaderNodeVectorMath')
            grain_coords.operation = 'MULTIPLY'
            links.new(curved.outputs[0], grain_coords.inputs[0])
            grain_coords.inputs[1].default_value = scale
            stroke = noise(grain_coords.outputs[0], 1, 1.2, .16)
            grain = _ramp(nodes, links, stroke, stops, label)
            base = _mix(nodes, links, 'MULTIPLY', strength*(.64 if wash else 1), base, grain)
        return base
    angle = nodes.new('ShaderNodeVectorRotate')
    angle.rotation_type = 'AXIS_ANGLE'
    angle.inputs['Axis'].default_value = (.62,.59,.51)
    angle.inputs['Angle'].default_value = .32
    links.new(coord, angle.inputs['Vector'])
    stretch = nodes.new('ShaderNodeVectorMath')
    stretch.operation = 'MULTIPLY'
    stretch.inputs[1].default_value = (9,16,36)
    if name == 'Warm grey floor':
        stretch.inputs[1].default_value = (9,40,19)
    links.new(angle.outputs[0], stretch.inputs[0])
    stroke = noise(stretch.outputs[0], 1, 1.5, .29)
    marks = _ramp(nodes, links, stroke, [(.28,(.70,.75,.84)),(.35,(.83,.85,.90)),
                  (.40,(.95,.94,.92)),(.54,(.99,.99,.99)),(.585,(1.12,1.10,1.05)),
                  (.66,(1.14,1.12,1.07)),(.73,(1.22,1.18,1.08))], 'Brush tip and broken bristles')
    base = _mix(nodes, links,'MULTIPLY', .22 if wash else .48, base, marks)
    # A one-metre tile, sampled triplanarly, puts each individual stroke on the mesh.
    if name in ('Warm grey floor','Warm plaster','Bed wall paint','Smoke duvet face',
                'Painted skirting','Charcoal pillow ticking'):
        shape = _brush_tile(nodes,links,angle.outputs[0],wash)
        brush = _ramp(nodes,links,shape,[(.08,(.85,.89,.92)),(.45,(.98,.97,.95)),
                       (.56,(1.03,1.03,1)),(.91,(1.14,1.13,1.08))],'Dry edges of individual strokes')
        base = _mix(nodes,links,'MULTIPLY',.58 if wash else .73,base,brush)
    fine = noise(coord, 245 if wash else 85, 1.5)
    grain = _ramp(nodes, links, fine, [(.28,(.89,.89,.91)),(.67,(1.06,1.05,1.04))], 'Pigment tooth')
    return _mix(nodes, links, 'MULTIPLY', .54 if wash else .26, base, grain)


def _wall_light(nodes, links, name, position, colour, style):
    """Daylight reflected from plaster and warm practicals dropping off with distance."""
    def distance(point):
        n = nodes.new('ShaderNodeVectorMath')
        n.operation = 'DISTANCE'
        links.new(position,n.inputs[0])
        n.inputs[1].default_value = point
        return n.outputs['Value']
    if name in ('Warm plaster','Bed wall paint','Painted skirting','Warm grey floor','Walnut lining'):
        d = _math(nodes, links, 'MULTIPLY', distance((.08,1.08,1.58)), .31)
        tint = _ramp(nodes, links, d, [(0,(1.34,1.21,.99)),(.40,(1.13,1.08,.96)),
                     (.73,(.93,.96,1)),(1,(.77,.83,.97))], 'Daylight across room')
        colour = _mix(nodes,links,'MULTIPLY',.77,colour,tint)
        z = nodes.new('ShaderNodeSeparateXYZ')
        links.new(position,z.inputs[0])
        tide = _ramp(nodes,links,z.outputs['Z'],[(0,(.69,.70,.72)),(.04,(.77,.77,.76)),
                     (.16,(.94,.94,.96)),(.40,(1,1,1))], 'Pigment and dust at skirting')
        if name in ('Warm plaster','Painted skirting','Walnut lining'):
            colour = _mix(nodes,links,'MULTIPLY',.62,colour,tide)
    if name in ('Warm plaster','Bed wall paint','Warm grey floor','Walnut lining','Honey cabinet veneer',
                'Cabinet edge band','Seating · ivory upholstery','Oat upholstered linen'):
        for source, radius, intensity in [('Lantern light',1.15,.33),('Bedside glow',.53,.53)]:
            obj = bpy.data.objects.get(source)
            if obj is None:
                continue
            d = _math(nodes,links,'MULTIPLY',distance(obj.location),1/radius)
            fall = _ramp(nodes,links,d,[(0,(1,1,1)),(.38,(.59,.59,.59)),(.76,(.12,.12,.12)),(1,(0,0,0))], 'Practical falloff')
            colour = _mix(nodes,links,'ADD',fall,colour,(intensity,intensity*.41,intensity*.09,1))
    return colour


def _lit_practical(nodes,links,name):
    uv = nodes.new('ShaderNodeTexCoord')
    xyz = nodes.new('ShaderNodeSeparateXYZ')
    links.new(uv.outputs['Generated'],xyz.inputs[0])
    if name == 'Washi paper shade':
        colour = _ramp(nodes,links,xyz.outputs['Z'],[(0,(.60,.31,.12)),(.16,(1,.62,.25)),
                       (.46,(1,.91,.64)),(.72,(1,.82,.49)),(1,(.89,.55,.25))],'Light through paper')
        return _lit_ribs(nodes,links,colour)
    colour = _ramp(nodes,links,xyz.outputs['Z'],[(0,(.66,.19,.035)),(.26,(1,.46,.09)),
                   (.50,(1,.78,.30)),(.70,(1,.57,.14)),(1,(.80,.29,.06))], 'Amber lamp core')
    edge = nodes.new('ShaderNodeLayerWeight')
    tint = _ramp(nodes,links,edge.outputs['Facing'],[(0,(1,1,1)),(1,(.72,.54,.35))], 'Amber fluting')
    x = _math(nodes,links,'SUBTRACT',xyz.outputs['X'],.5)
    y = _math(nodes,links,'SUBTRACT',xyz.outputs['Y'],.5)
    phase = _math(nodes,links,'MULTIPLY',_math(nodes,links,'ARCTAN2',y,x),32)
    flute = _math(nodes,links,'ADD',.86,_math(nodes,links,'MULTIPLY',_math(nodes,links,'COSINE',phase),.14))
    colour = _mix(nodes,links,'MULTIPLY',.83,colour,flute)
    return _mix(nodes,links,'MULTIPLY',.63,colour,tint)


WINDOW_PARTS = ('Diffuser', 'Light-box backing', 'Light-box rim', 'Exterior plaster skin')


def _math(nodes, links, operation, a, b=None):
    node = nodes.new('ShaderNodeMath')
    node.operation = operation
    for socket, value in zip(node.inputs, (a, b)):
        if isinstance(value, bpy.types.NodeSocket):
            links.new(value, socket)
        elif value is not None:
            socket.default_value = value
    return node.outputs[0]


def _mix(nodes, links, blend, factor, a, b):
    node = nodes.new('ShaderNodeMixRGB')
    node.blend_type = blend
    for socket, value in zip(node.inputs, (factor, a, b)):
        if isinstance(value, bpy.types.NodeSocket):
            links.new(value, socket)
        else:
            socket.default_value = value
    return node.outputs[0]


def _ramp(nodes, links, source, stops, label):
    node = nodes.new('ShaderNodeValToRGB')
    node.label = label
    ramp = node.color_ramp
    ramp.interpolation = 'LINEAR'
    for i, (position, rgb) in enumerate(stops):
        stop = ramp.elements[i] if i < 2 else ramp.elements.new(position)
        stop.position = position
        stop.color = (*rgb, 1)
    links.new(source, node.inputs[0])
    return node.outputs[0]


def _ease(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def _paint_base(mat, nodes, links, bsdf, style):
    flat = bsdf.inputs['Base Color'].default_value[:3]
    h, s, v = colorsys.rgb_to_hsv(*flat)
    target = colorsys.hsv_to_rgb(h, min(1, s * style['saturation']), v)
    target = style['palette'].get(mat.name, target)
    common = {
        'Seating · black leather': '424152', 'Seating · leather welt': '363648',
        'Seating · ivory upholstery': 'ebe0c7', 'Seating · ivory binding': 'cfbda2',
        'Study / Leaf': '729145', 'Wine lamp pedestal': '99535c',
        'Oat upholstered linen': 'dbbe9e', 'Study / Oiled walnut': '93653e',
        'Rack plinth walnut': '976e4e', 'Study / Desktop walnut': 'b9845f',
        'Washi paper shade': 'ffefd2',
    }
    if mat.name in common:
        target = pigment(common[mat.name])
    if style['medium'] in ('watercolour','painted','golden'):
        detail = {'Study / Folded black nylon':'404756','Study / Graphite':'484451',
                  'Study / Tray walnut':'996a40','Study / Dark stone':'64646b',
                  'Study / Leaf':'789149','Study / Soil':'614b40','Study / Smoked oak':'866547'}
        if mat.name in detail:
            target = pigment(detail[mat.name])
    base = (*target, 1)
    socket = bsdf.inputs['Base Color']
    if socket.is_linked and style['texture_mix']:
        src = socket.links[0].from_socket
        mean = max(sum(c * w for c, w in zip(flat, (.2126, .7152, .0722))), .004)
        bw = nodes.new('ShaderNodeRGBToBW')
        links.new(src, bw.inputs[0])
        value = _math(nodes, links, 'DIVIDE', bw.outputs[0], mean)
        clamp = nodes.new('ShaderNodeClamp')
        clamp.inputs['Min'].default_value, clamp.inputs['Max'].default_value = .5, 1.4
        links.new(value, clamp.inputs[0])
        base = _mix(nodes, links, 'MULTIPLY', style['texture_mix'], base, clamp.outputs[0])
    return base


def _lighting(nodes, links, style, normal):
    diffuse = nodes.new('ShaderNodeBsdfDiffuse')
    diffuse.inputs['Color'].default_value = (1, 1, 1, 1)
    links.new(normal, diffuse.inputs['Normal'])
    to_rgb = nodes.new('ShaderNodeShaderToRGB')
    links.new(diffuse.outputs[0], to_rgb.inputs[0])
    lum = nodes.new('ShaderNodeRGBToBW')
    links.new(to_rgb.outputs['Color'], lum.inputs[0])
    direct = _math(nodes, links, 'POWER', lum.outputs[0], .55)

    # A broad sky hemisphere models the whole room. Separate lit and shaded
    # swatches make the direct sun legible even on cream wool and pale flooring.
    facing = nodes.new('ShaderNodeVectorMath')
    facing.operation = 'DOT_PRODUCT'
    links.new(normal, facing.inputs[0])
    facing.inputs[1].default_value = (-.61, .54, .58)
    sun = _ramp(nodes, links, direct, [(.23, (0, 0, 0)), (.90, (1, 1, 1))], 'Direct sunlight')
    form = _math(nodes, links, 'MULTIPLY', facing.outputs['Value'], .245)
    level = _math(nodes, links, 'ADD', form, .405)
    level = _math(nodes, links, 'ADD', level, _math(nodes, links, 'MULTIPLY', sun, .55))
    bands = style['bands']
    band = _ramp(nodes, links, level, bands, 'Window light and painted half-tones')
    return _mix(nodes, links, 'MULTIPLY', sun, band, (1.18, 1.075, .96, 1))


def _lit_ribs(nodes, links, colour):
    uv = nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'Rib turns'
    split = nodes.new('ShaderNodeSeparateXYZ')
    links.new(uv.outputs[0],split.inputs[0])
    wave = _math(nodes,links,'PINGPONG',split.outputs['X'],.5)
    ribs = _ramp(nodes,links,wave,[(0,(.51,.35,.23)),(.065,(.67,.51,.37)),
                 (.17,(.99,.94,.84)),(.25,(1,1,1))],'Spiral embedded in lit paper')
    return _mix(nodes,links,'MULTIPLY',.92,colour,ribs)


def _furniture_tree(objects, root=None):
    """The furniture cages suffice for the broad contact wash. The render uses the full meshes."""
    from mathutils.bvhtree import BVHTree
    vertices, faces = [], []
    for obj in objects:
        if obj.type != 'MESH' or obj.hide_render:
            continue
        transform = obj.matrix_world
        if root:
            transform = root.matrix_world.inverted() @ transform
        mesh = obj.data
        first = len(vertices)
        vertices.extend(transform @ v.co for v in mesh.vertices)
        faces.extend(tuple(first + i for i in f.vertices) for f in mesh.polygons)
    return BVHTree.FromPolygons(vertices, faces) if faces else None


def _contact_image(tree, axes, bounds, direction, name, origin_z=.004, desktop=False):
    """Project nearby occluders onto the receiver, softening each distance band in metres."""
    x0, y0, x1, y1 = bounds
    pitch = .0035 if desktop else .013
    w, h = math.ceil((x1-x0)/pitch), math.ceil((y1-y0)/pitch)
    xs = x0 + (np.arange(w)+.5)*(x1-x0)/w
    ys = y0 + (np.arange(h)+.5)*(y1-y0)/h
    ray = Vector(direction).normalized()
    distances = np.full((h, w), np.inf, np.float32)
    origin = Vector((.004, .004, origin_z))
    for j, y in enumerate(ys):
        origin[axes[1]] = y
        for i, x in enumerate(xs):
            origin[axes[0]] = x
            d = tree.ray_cast(origin, ray, 1.8)[3]
            if d is not None:
                distances[j, i] = d

    # A nearby leg has a firm core. The shadow of a tabletop spreads with its height.
    pad = 56
    ph, pw = h + 2*pad, w + 2*pad
    freq2 = np.fft.fftfreq(ph)[:, None]**2 + np.fft.rfftfreq(pw)[None, :]**2
    opacity = np.zeros((h, w))
    bands = [(0, .09, .023), (.09, .29, .068), (.29, .53, .13),
                          (.53, .95, .24), (.95, 1.81, .37)]
    if desktop:
        bands = [(0,.012,.0035),(.012,.038,.008),(.038,.085,.019),(.085,.22,.032)]
    for lo, hi, sigma in bands:
        mask = (distances >= lo) & (distances < hi)
        weight = np.where(mask, np.exp(-.79 * distances), 0)
        fft = np.fft.rfft2(np.pad(weight, pad))
        fft *= np.exp(-2 * np.pi**2 * (sigma/pitch)**2 * freq2)
        blur = np.fft.irfft2(fft, s=(ph, pw))
        opacity += blur[pad:pad+h, pad:pad+w]
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = np.clip(opacity[..., None], 0, 1)
    img = bpy.data.images.new(name, width=w, height=h, is_data=True)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img, axes, bounds


def _contacts(scene):
    """Ground and wall washes in the fixed room frame; swivel shadow in the chair frame."""
    names = ('office', 'desk', 'rack', 'bed', 'picture', 'cabinet', 'lantern')
    stationary = [ob for name in names if (c := scene.collection.children.get(name))
                  for ob in c.objects]
    tree = _furniture_tree(stationary)
    maps = {}
    if tree:
        for name, axes, bounds, tilt in [
            ('floor', (0, 1), (0, 0, 4, 3.8), (-.24, .07, 1)),
            ('plaster', (0, 2), (0, 0, 4, 2.49), (-.16, 1, .66)),
            ('wall', (1, 2), (0, 0, 3.8, 2.49), (1, .05, .57)),
        ]:
            maps[name] = _contact_image(tree, axes, bounds, tilt, 'Ambient wash – ' + name)
    root = scene.objects.get('lounge origin')
    if root:
        tree = _furniture_tree(root.children, root)
        if tree:
            maps['lounge'] = _contact_image(tree, (0, 1), (-1, -1, 1, 1), (0, 0, 1),
                                            'Ambient wash – lounge')
    return maps


def _desktop_shadow(scene):
    desk = scene.collection.children.get('desk')
    top = scene.objects.get('Rounded desktop')
    if desk is None or top is None:
        return None
    items = [ob for ob in desk.objects if ob.get('desktop_item')]
    tree = _furniture_tree(items)
    if tree is None:
        return None
    corners = [top.matrix_world @ Vector(c) for c in top.bound_box]
    bounds = (*[min(p[i] for p in corners)-.015 for i in (0,1)],
              *[max(p[i] for p in corners)+.015 for i in (0,1)])
    height = max(p.z for p in corners) + .0002
    return _contact_image(tree,(0,1),bounds,(-.55,.32,1),'Desk objects on walnut',height,True)


def _receiver_wash(nodes, links, name, maps, position, colour):
    keys = {
        'Warm grey floor': ('floor', 'lounge'),
        'Warm plaster': ('plaster',),
        'Painted skirting': ('plaster',), 'Bed wall paint': ('wall',), 'Walnut lining': ('wall',),
    }.get(name, ())
    if name == 'Study / Desktop walnut' and 'desktop' in maps:
        keys = ('desktop',)
    for key in keys:
        if key not in maps:
            continue
        img, axes, (x0, y0, x1, y1) = maps[key]
        coords = position
        if key == 'lounge':
            local = nodes.new('ShaderNodeTexCoord')
            local.object = bpy.data.objects['lounge origin']
            coords = local.outputs['Object']
        sep = nodes.new('ShaderNodeSeparateXYZ')
        links.new(coords, sep.inputs[0])
        uv = nodes.new('ShaderNodeCombineXYZ')
        for i, (a, b) in enumerate(((x0, x1), (y0, y1))):
            offset = _math(nodes, links, 'SUBTRACT', sep.outputs[axes[i]], a)
            links.new(_math(nodes, links, 'DIVIDE', offset, b-a), uv.inputs[i])
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = img
        tex.extension = 'CLIP'
        links.new(uv.outputs[0], tex.inputs['Vector'])
        colour = _mix(nodes, links, 'MULTIPLY', tex.outputs['Color'], colour, (.32, .39, .52, 1))
    return colour


def _cabinet_recess(nodes, links, colour):
    """Soft falloff into the open niche, measured in the cabinet's local frame."""
    root = bpy.data.objects.get('cabinet origin')
    shelf, ceiling = bpy.data.objects.get('Niche shelf'), bpy.data.objects.get('Niche ceiling')
    if not (root and shelf and ceiling):
        return colour
    def corners(obj):
        m = root.matrix_world.inverted() @ obj.matrix_world
        return [m @ Vector(c) for c in obj.bound_box]
    lower, upper = corners(shelf), corners(ceiling)
    front, back = min(c.y for c in lower), max(c.y for c in lower)
    base, top = max(c.z for c in lower), min(c.z for c in upper)
    coord = nodes.new('ShaderNodeTexCoord')
    coord.object = root
    sep = nodes.new('ShaderNodeSeparateXYZ')
    links.new(coord.outputs['Object'], sep.inputs[0])
    half = _math(nodes, links, 'ABSOLUTE', sep.outputs['X'])
    inner = _math(nodes, links, 'LESS_THAN', half, max(c.x for c in lower) + .003)
    above = _math(nodes, links, 'GREATER_THAN', sep.outputs['Z'], base-.004)
    below = _math(nodes, links, 'LESS_THAN', sep.outputs['Z'], top+.004)
    depth = nodes.new('ShaderNodeMapRange')
    depth.inputs['From Min'].default_value, depth.inputs['From Max'].default_value = front-.015, back-.055
    links.new(sep.outputs['Y'], depth.inputs[0])
    inside = _math(nodes, links, 'MULTIPLY', inner, _math(nodes, links, 'MULTIPLY', above, below))
    return _mix(nodes, links, 'MULTIPLY', _math(nodes, links, 'MULTIPLY', inside, depth.outputs[0]),
                colour, (.15, .15, .21, 1))


def toon_material(mat, style, maps):
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes.get('Principled BSDF')
    out = next((n for n in nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
    if bsdf is None or out is None:
        return
    if mat.name in ('Washi paper shade', 'Amber ribbed glass'):
        colour = _lit_practical(nodes, links, mat.name)
    elif mat.name == 'Blue opal diffuser':
        colour = _cloud_painting(nodes, links, style)
    elif bsdf.inputs['Emission Strength'].default_value > 0:
        return
    else:
        # The floor has two contact maps and a brush tile. Drop its old photo map
        # to fit Metal's EEVEE texture bindings and let the painted wear show through.
        base_style = dict(style,texture_mix=0) if mat.name == 'Warm grey floor' else style
        base = _paint_base(mat, nodes, links, bsdf, base_style)
        geom = nodes.new('ShaderNodeNewGeometry')
        normal = geom.outputs['Normal']
        if mat.name in ('Seating · walnut veneer', 'Seating · black leather', 'Seating · ivory upholstery',
                        'Smoke duvet face', 'Charcoal duvet reverse', 'Charcoal pillow ticking'):
            coords = nodes.new('ShaderNodeTexCoord')
            axis = nodes.new('ShaderNodeSeparateXYZ')
            links.new(coords.outputs['Generated'], axis.inputs[0])
            bounce = _ramp(nodes, links, axis.outputs['Z'], [(.06, (.57, .62, .73)),
                           (.61, (.89, .91, .98)), (.95, (1.08, 1.04, 1))], 'Painted bounce light')
            base = _mix(nodes, links, 'MULTIPLY', .44 if style['texture_mix'] == 0 else .82, base, bounce)
        if 'duvet' in mat.name.lower() and bsdf.inputs['Normal'].is_linked:
            # Retain the sewing-pattern relief at brush scale, below the ink detector.
            blend = nodes.new('ShaderNodeMix')
            blend.data_type = 'VECTOR'
            blend.inputs['Factor'].default_value = .23
            links.new(normal, blend.inputs['A'])
            links.new(bsdf.inputs['Normal'].links[0].from_socket, blend.inputs['B'])
            normal = blend.outputs['Result']
        base = _pigment_field(nodes, links, base, style['medium'], mat.name)
        shade = _lighting(nodes, links, style, normal)
        colour = _mix(nodes, links, 'MULTIPLY', 1, base, shade)
        if 'duvet' in mat.name.lower():
            # Raking light across the sewn ridges, using the actual cloth normal.
            raking = nodes.new('ShaderNodeVectorMath')
            raking.operation = 'DOT_PRODUCT'
            links.new(normal, raking.inputs[0])
            raking.inputs[1].default_value = (-.35, -.91, .18)
            angle = _math(nodes, links, 'ADD', .5, _math(nodes, links, 'MULTIPLY', raking.outputs['Value'], .5))
            folds = _ramp(nodes, links, angle, [(.25, (.67, .73, .83)), (.43, (.79, .84, .91)),
                          (.60, (1.04, 1.04, 1.04)), (.76, (1.16, 1.13, 1.08))], 'Fabric planes')
            colour = _mix(nodes, links, 'MULTIPLY', .78, colour, folds)
        colour = _receiver_wash(nodes, links, mat.name, maps, geom.outputs['Position'], colour)
        colour = _wall_light(nodes, links, mat.name, geom.outputs['Position'], colour, style)
        if mat.name in ('Honey cabinet veneer', 'Cabinet edge band', 'Wooden drawer interior'):
            colour = _cabinet_recess(nodes, links, colour)
        # Screen-space occlusion follows the scene, including a moving chair.
        ao = nodes.new('ShaderNodeAmbientOcclusion')
        ao.inputs['Distance'].default_value = .24
        ao.samples = 6
        contact = _ramp(nodes, links, ao.outputs['AO'], [(0, (.52, .58, .68)),
                        (.68, (.88, .90, .94)), (1, (1, 1, 1))], 'Contact shadow')
        colour = _mix(nodes, links, 'MULTIPLY', .80, colour, contact)
        if bsdf.inputs['Metallic'].default_value > .3 or mat.name.startswith('Seating · black leather'):
            facing = nodes.new('ShaderNodeLayerWeight')
            glint = _ramp(nodes, links, facing.outputs['Facing'], [(.18, (0, 0, 0)),
                          (.77, (.13, .13, .13)), (.88, (1, 1, 1))], 'Rolled edge catchlight')
            amount = _math(nodes, links, 'MULTIPLY', glint, style['spec'])
            colour = _mix(nodes, links, 'SCREEN', amount, colour, (.67, .77, .85, 1))

    em = nodes.new('ShaderNodeEmission')
    links.new(colour, em.inputs['Color'])
    surface = em.outputs[0]
    if bsdf.inputs['Transmission Weight'].default_value > .5 and mat.name != 'Amber ribbed glass':
        clear = nodes.new('ShaderNodeBsdfTransparent')
        glass = nodes.new('ShaderNodeMixShader')
        glass.inputs[0].default_value = .78
        links.new(clear.outputs[0], glass.inputs[1])
        links.new(surface, glass.inputs[2])
        surface = glass.outputs[0]
    if mat.name == 'Washi paper shade' and 'Reveal' in nodes:
        links.new(surface, nodes['Reveal'].inputs[2])
        surface = nodes['Reveal'].outputs[0]
    links.new(surface, out.inputs['Surface'])
    mat['showcase_style'] = True


def open_window(scene, open_=True):
    for obj in scene.objects:
        if obj.type == 'MESH' and obj.name.startswith(WINDOW_PARTS):
            obj.visible_shadow = not open_


def sun_through_window(scene, strength=6.0, elevation=42, azimuth=-4):
    if strength <= 0:
        return None
    open_window(scene)
    data = bpy.data.lights.new('Sun through window', 'SUN')
    data.energy = strength
    data.angle = math.radians(1)
    data.color = (1, .90, .74)
    obj = bpy.data.objects.new('Sun through window', data)
    scene.collection.objects.link(obj)
    el, az = math.radians(elevation), math.radians(azimuth)
    f = Vector((math.cos(el)*math.cos(az), math.cos(el)*math.sin(az), -math.sin(el)))
    obj.rotation_euler = f.to_track_quat('-Z', 'Y').to_euler()
    return obj


def npr_lights(scene, elevation, angle, azimuth):
    for obj in scene.objects:
        if obj.type == 'LIGHT' and obj.name not in ('Lantern light', 'Bedside glow'):
            obj.hide_render = True
    bg = scene.world.node_tree.nodes['Background']
    bg.inputs[0].default_value = (.75, .80, 1.0, 1)
    bg.inputs[1].default_value = .035
    sun_through_window(scene, elevation=elevation, azimuth=azimuth).data.angle = math.radians(angle)


def apply(scene, name, samples):
    """Set the approved painted surfaces, practicals and protected notebook inks."""
    style = STYLES[name]
    scene['showcase_style'] = name
    _practicals(scene)
    scene.render.dither_intensity = 0
    scene.camera.data.dof.use_dof = False
    scene.view_layers[0].material_override = None
    if name == 'golden':
        _golden(scene, style, samples)
    else:
        maps = _contacts(scene)
        desk_map = _desktop_shadow(scene)
        if desk_map:
            maps['desktop'] = desk_map
        for mat in bpy.data.materials:
            if mat.use_nodes and mat.node_tree and not mat.get('showcase_style') and not mat.name.startswith('Print '):
                toon_material(mat, style, maps)
        scene.render.engine = 'BLENDER_EEVEE'
        scene.eevee.taa_render_samples = samples
        scene.eevee.use_shadows = True
        scene.eevee.use_raytracing = False
        scene.view_settings.view_transform = 'Standard'
        scene.view_settings.look = 'None'
        scene.view_settings.exposure = 0
        scene.view_settings.use_curve_mapping = False
        npr_lights(scene, style['sun_elevation'], style['sun_angle'], style.get('sun_azimuth', -4))
        tree = scene.world.node_tree
        world = next(n for n in tree.nodes if n.type == 'OUTPUT_WORLD')
        for link in list(world.inputs['Volume'].links):
            tree.links.remove(link)
        scene.render.use_freestyle = False
    _protect_print(scene)


def _practicals(scene):
    from relight import bedside_light
    bedside_light(scene, 4.5)
    light = scene.objects.get('Lantern light')
    if light:
        light.data.energy = 23
        bulb = bpy.data.materials['Lantern bulb'].node_tree.nodes['Principled BSDF']
        bulb.inputs['Emission Strength'].default_value = 13.8


def _sunlit_air(scene, sun):
    """A bounded, emissive air column. The volume ends on the real furniture."""
    from mathutils import Matrix
    pane = scene.objects['Diffuser']
    corners = [pane.matrix_world @ Vector(p) for p in pane.bound_box]
    low = [min(p[i] for p in corners) for i in range(3)]
    high = [max(p[i] for p in corners) for i in range(3)]
    ray = sun.rotation_euler.to_matrix() @ Vector((0,0,-1))
    length = 4.1/ray.x
    y0,y1,z0,z1 = low[1],high[1],low[2],high[2]
    # Transform a unit cube so Generated y/z are the aperture coordinates along each ray.
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj = bpy.context.object
    obj.name = 'Sunlight inside the window'
    mesh = obj.data
    skew = Matrix(((ray.x*length,0,0,0),(ray.y*length,y1-y0,0,0),
                   (ray.z*length,0,z1-z0,0),(0,0,0,1)))
    # Preserve the affine shear in the mesh. The texture is evaluated in world metres.
    mesh.transform(skew)
    obj.location = Vector((high[0]+.001,(y0+y1)/2,(z0+z1)/2)) + .5*length*ray
    mat = bpy.data.materials.new('Window air')
    mat.use_nodes = True
    nodes,links = mat.node_tree.nodes,mat.node_tree.links
    out = nodes.get('Material Output')
    nodes.remove(nodes.get('Principled BSDF'))
    geom = nodes.new('ShaderNodeNewGeometry')
    xyz = nodes.new('ShaderNodeSeparateXYZ')
    links.new(geom.outputs['Position'],xyz.inputs[0])
    def footprint(axis, lo, hi):
        offset = _math(nodes,links,'MULTIPLY',xyz.outputs['X'],ray[axis]/ray.x)
        q = _math(nodes,links,'SUBTRACT',xyz.outputs[axis],offset)
        q = _math(nodes,links,'MULTIPLY',_math(nodes,links,'SUBTRACT',q,lo),1/(hi-lo))
        return _ramp(nodes,links,q,[(0,(0,0,0)),(.12,(.6,.6,.6)),(.27,(1,1,1)),
                     (.48,(.54,.54,.54)),(.74,(.83,.83,.83)),(1,(0,0,0))],'Feathered aperture')
    weight = _math(nodes,links,'MULTIPLY',footprint(1,y0,y1),footprint(2,z0,z1))
    vol = nodes.new('ShaderNodeVolumePrincipled')
    vol.inputs['Density'].default_value = 0
    vol.inputs['Emission Color'].default_value = (1,.51,.17,1)
    links.new(_math(nodes,links,'MULTIPLY',weight,.115),vol.inputs['Emission Strength'])
    links.new(vol.outputs[0],out.inputs['Volume'])
    obj.data.materials.append(mat)
    obj.visible_shadow = obj.visible_diffuse = obj.visible_glossy = False


def _golden(scene, style, samples):
    from unrender.pipeline import render
    from scene.lights import area
    render.cycles(scene,samples=samples,seed=17,view_transform='AgX')
    render.independent_frames(scene)
    scene.cycles.max_bounces = 3
    scene.cycles.diffuse_bounces = 1
    # The air column has smooth, metre-scale density. Fine smoke-sized steps only
    # increase the render cost here. Keep the surface samples for the furniture.
    if samples <= 12:
        scene.cycles.volume_step_rate = 4
        scene.cycles.volume_max_steps = 96
        scene.cycles.adaptive_min_samples = 4
        scene.cycles.adaptive_threshold = .035
    scene.cycles.glossy_bounces = 1
    scene.cycles.sample_clamp_indirect = 2
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = .12
    scene.view_settings.use_curve_mapping = False
    scene.render.use_freestyle = False
    for obj in scene.objects:
        if obj.type == 'LIGHT' and obj.get('bedroom_rig'):
            obj.hide_render = True
    sun = sun_through_window(scene, 12.4,style['sun_elevation'],style['sun_azimuth'])
    sun.data.color = (1,.36,.087)
    sun.data.angle = math.radians(2.0)
    area(scene,'Reflected evening sky',(.027,1.13,1.52),(2,.70,.7),40,(.70,1.28),(.40,.61,1))
    area(scene,'Blue room bounce',(2.7,2.8,2.15),(.84,.43,.70),24,(2.6,2.1),(.43,.59,1))
    room = scene.world.node_tree.nodes['Background']
    room.inputs[1].default_value = .08
    room.inputs[0].default_value = (.39,.46,.68,1)
    palette_ = dict(STYLES['painted'], medium='golden', texture_mix=.46)
    palette_['palette'] = palette('e1bd9c','98b0b6','c6b5ae','995c48','73829f','555571',
                                  '788397','aa7046','cc8b60','efd5ab','9298b0')
    for mat in bpy.data.materials:
        if mat.name.startswith('Print ') or not mat.node_tree:
            continue
        nodes,links = mat.node_tree.nodes,mat.node_tree.links
        bs = nodes.get('Principled BSDF')
        if not bs:
            continue
        if mat.name == 'Blue opal diffuser':
            sky = _cloud_painting(nodes,links,style)
            em = nodes.new('ShaderNodeEmission')
            links.new(sky,em.inputs['Color'])
            em.inputs['Strength'].default_value = 1.65
            links.new(em.outputs[0],nodes.get('Material Output').inputs['Surface'])
        elif mat.name == 'Frosted ceiling field':
            bs.inputs['Emission Strength'].default_value = 0
        elif mat.name == 'Amber ribbed glass':
            links.new(_lit_practical(nodes,links,mat.name),bs.inputs['Emission Color'])
            bs.inputs['Emission Strength'].default_value = .72
            bs.inputs['Roughness'].default_value = .22
        elif mat.name not in ('Washi paper shade','Lantern bulb'):
            paint = _paint_base(mat,nodes,links,bs,palette_)
            paint = _pigment_field(nodes,links,paint,'golden',mat.name)
            links.new(paint,bs.inputs['Base Color'])
            # Broader, quieter reflections on the painted solids.
            if bs.inputs['Metallic'].default_value < .3:
                bs.inputs['Specular IOR Level'].default_value = .19
        elif mat.name == 'Washi paper shade':
            coated = nodes['Reveal'].inputs[2].links[0].from_socket
            light = nodes.new('ShaderNodeEmission')
            links.new(_lit_practical(nodes,links,mat.name),light.inputs[0])
            light.inputs[1].default_value = 1.07
            blend = nodes.new('ShaderNodeMixShader')
            blend.inputs[0].default_value = .72
            links.new(coated,blend.inputs[1])
            links.new(light.outputs[0],blend.inputs[2])
            links.new(blend.outputs[0],nodes['Reveal'].inputs[2])
    if scene.objects.get('Lantern bulb'):
        scene.objects['Lantern bulb'].visible_shadow = False
    bedside = scene.objects.get('Bedside glow')
    if bedside:
        bedside.data.specular_factor = .12
    _sunlit_air(scene,sun)


def _protect_print(scene):
    """Carry straight sRGB print and antialiased coverage inside the raw PNG across renames."""
    from pathlib import Path
    import tempfile
    import struct
    import zlib
    printed = [m for m in bpy.data.materials if m.users and m.name.startswith('Print ')]
    if not printed:
        return
    layer = scene.view_layers[0]
    aov = layer.aovs.add()
    aov.name, aov.type = 'Printed graphics', 'COLOR'
    colour_aov = layer.aovs.add()
    colour_aov.name, colour_aov.type = 'Unlit print colour', 'COLOR'
    preserve_shaded = False
    for mat in printed:
        if not mat.node_tree:
            mat.use_nodes = True
            bsdf = mat.node_tree.nodes['Principled BSDF']
            bsdf.inputs['Base Color'].default_value = mat.diffuse_color
            bsdf.inputs['Roughness'].default_value = mat.roughness
            bsdf.inputs['Metallic'].default_value = mat.metallic
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        # Read the source graph without replacing the surface output or any input.
        output = next((n for n in nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
        surface = output.inputs['Surface'] if output else None
        shader = surface.links[0].from_node if surface and surface.is_linked else None
        colour = (shader.inputs.get('Base Color') or shader.inputs.get('Color')) if shader else None
        mask = nodes.new('ShaderNodeOutputAOV')
        mask.aov_name = aov.name
        mask.inputs['Color'].default_value = (1, float(colour is None), 0, 1)
        if colour is None:
            # A custom closure can have several paints. Preserve its rendered appearance.
            preserve_shaded = True
            continue
        ink = nodes.new('ShaderNodeOutputAOV')
        ink.aov_name = colour_aov.name
        if colour.is_linked:
            links.new(colour.links[0].from_socket, ink.inputs['Color'])
        else:
            ink.inputs['Color'].default_value = colour.default_value
    layer.update_render_passes()
    tree = bpy.data.node_groups.new('Print coverage', 'CompositorNodeTree')
    tree.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
    src = tree.nodes.new('CompositorNodeRLayers')
    tree.links.new(src.outputs['Image'],tree.nodes.new('NodeGroupOutput').inputs['Image'])
    file = tree.nodes.new('CompositorNodeOutputFile')
    file.file_name = ''
    file.format.media_type = 'IMAGE'
    file.format.file_format, file.format.color_mode, file.format.color_depth = 'PNG','RGBA','8'
    file.format.color_management = 'OVERRIDE'
    file.format.view_settings.view_transform = 'Standard'
    file.format.view_settings.look = 'None'
    file.save_as_render = True
    file.file_output_items.new('RGBA','####')
    coverage = tree.nodes.new('CompositorNodeSetAlpha')
    coverage.inputs['Type'].default_value = 'Replace Alpha'
    masks = tree.nodes.new('CompositorNodeSeparateColor')
    tree.links.new(src.outputs[aov.name], masks.inputs[0])
    colour = src.outputs[colour_aov.name]
    if preserve_shaded:
        colour = _mix(tree.nodes, tree.links, 'ADD', masks.outputs[1], colour, src.outputs['Image'])
    tree.links.new(colour, coverage.inputs['Image'])
    tree.links.new(masks.outputs[0], coverage.inputs['Alpha'])
    tree.links.new(coverage.outputs['Image'],file.inputs[0])
    scene.compositing_node_group = tree
    directory = tempfile.TemporaryDirectory(prefix='unrender-print-')
    file.directory = directory.name
    def embed(rendered_scene, *_):
        if rendered_scene.compositing_node_group != tree:
            return
        dst = Path(bpy.path.abspath(rendered_scene.render.filepath))
        mask_file = Path(directory.name)/f'{rendered_scene.frame_current:04d}.png'
        if dst.suffix.lower() == '.png' and dst.is_file() and mask_file.is_file():
            payload = b'prNT' + mask_file.read_bytes()
            with dst.open('r+b') as f:
                f.seek(-12,2)
                end = f.read(12)
                if end[4:8] != b'IEND':
                    raise ValueError(f'Incomplete render {dst}')
                f.seek(-12,2)
                f.write(struct.pack('>I',len(payload)-4)+payload+struct.pack('>I',zlib.crc32(payload))+end)
            mask_file.unlink()
    # stage.build may replace the scene between views in the same Blender process.
    for old in list(bpy.app.handlers.render_complete):
        if getattr(old,'_unrender_print',False):
            bpy.app.handlers.render_complete.remove(old)
    embed._unrender_print = True
    bpy.app.handlers.render_complete.append(embed)
