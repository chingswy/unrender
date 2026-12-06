"""Tunnel finishes in linear RGB and scene metres."""

from pathlib import Path
import bpy
import numpy as np

ASSETS = Path(__file__).resolve().parents[1] / "assets"

DATA = Path(__file__).resolve().parent / "data"

ROAD_ALBEDO = 0.2452
BINDER_FRACTION = 0.3904
ENAMEL_COAT = 0.1503


class Finish:
    def __init__(self, name, color, roughness, metallic=0):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = (*color, 1)
        self.tree = self.mat.node_tree
        self.p = self.tree.nodes.get("Principled BSDF")
        self.set("Base Color", (*color, 1))
        self.set("Metallic", metallic)
        self.set("Roughness", roughness)

    def wire(self, value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def set(self, name, value):
        self.wire(value, self.p.inputs[name])

    def node(self, kind, label=""):
        node = self.tree.nodes.new(kind)
        node.label = label
        return node

    def coords(self):
        geom = self.node("ShaderNodeNewGeometry")
        split = self.node("ShaderNodeSeparateXYZ")
        self.wire(geom.outputs["Position"], split.inputs[0])
        return split.outputs[0], split.outputs[1], split.outputs[2], geom.outputs["Random Per Island"]

    def op(self, operation, a, b):
        node = self.node("ShaderNodeMath")
        node.operation = operation
        self.wire(a, node.inputs[0])
        self.wire(b, node.inputs[1])
        return node.outputs[0]

    def linear(self, value, slope, intercept):
        return self.op("ADD", self.op("MULTIPLY", value, slope), intercept)

    def uv(self, u, v):
        node = self.node("ShaderNodeCombineXYZ")
        self.wire(u, node.inputs[0])
        self.wire(v, node.inputs[1])
        return node.outputs[0]

    def image(self, name, u, v, wrap="MIRROR"):
        node = self.node("ShaderNodeTexImage", name)
        node.image = bpy.data.images.load(str(ASSETS / (name + '.jpg')), check_existing=True)
        node.image.colorspace_settings.name = "sRGB"
        node.extension = wrap
        self.wire(self.uv(u, v), node.inputs["Vector"])
        return node.outputs["Color"]

    def tint(self, rgb, factor):
        node = self.node("ShaderNodeVectorMath", "Diffuse reflectance")
        node.operation = "SCALE"
        node.inputs[0].default_value = rgb
        self.wire(factor, node.inputs["Scale"])
        self.set("Base Color", node.outputs[0])

    def bump(self, height, distance):
        node = self.node("ShaderNodeBump")
        node.inputs["Strength"].default_value = 1
        node.inputs["Distance"].default_value = distance
        self.wire(height, node.inputs["Height"])
        self.set("Normal", node.outputs[0])


    def noise(self, label, scale, detail=3):
        node = self.node("ShaderNodeTexNoise", label)
        pos = self.node("ShaderNodeNewGeometry").outputs["Position"]
        self.wire(pos, node.inputs["Vector"])
        node.inputs["Scale"].default_value = scale
        node.inputs["Detail"].default_value = detail
        return node.outputs["Fac"]

    def remap(self, label, value, low, high, start, end):
        node = self.node("ShaderNodeMapRange", label)
        node.interpolation_type = "SMOOTHSTEP"
        for key, v in zip(("From Min", "From Max", "To Min", "To Max"), (low, high, start, end)):
            node.inputs[key].default_value = v
        self.wire(value, node.inputs["Value"])
        return node.outputs[0]


def panel(side, row, dirt):
    # Powder-coated rolled sheet with a slight crown between the folded edges.
    pigments = (.83, .90, .53) if side == "left" else (.61, .73, .73)
    rgb = tuple(pigments[row] * c for c in (1., .94, .89))
    f = Finish(f"{side} enamel / course {row + 1}", rgb, .32)
    _, _, z, island = f.coords()
    pigment = f.linear(island, .056, .972)
    if dirt and row == 0:
        foot = f.remap("Road dust at the foot of the sheet", z, .30, .48, 1., 0.)
        grime = f.op("MULTIPLY", foot, f.noise("Splash deposits", 13))
        pigment = f.op("MULTIPLY", pigment, f.linear(grime, -.39, 1.))
    position = f.node("ShaderNodeAttribute")
    position.attribute_name = "panel_position"
    uv = f.node("ShaderNodeSeparateXYZ")
    f.wire(position.outputs["Vector"], uv.inputs[0])
    tilt = f.node("ShaderNodeCombineXYZ", "Pressed sheet curvature")
    slope = f.op("ADD", f.linear(uv.outputs["X"], .094, -.038), f.linear(island, .066, -.033))
    f.wire(slope, tilt.inputs["Y"])
    f.wire(f.linear(uv.outputs["Y"], .034, -.017), tilt.inputs["Z"])
    bent = f.node("ShaderNodeVectorMath")
    bent.operation = "ADD"
    f.wire(f.node("ShaderNodeNewGeometry").outputs["Normal"], bent.inputs[0])
    f.wire(tilt.outputs[0], bent.inputs[1])
    unit = f.node("ShaderNodeVectorMath")
    unit.operation = "NORMALIZE"
    f.wire(bent.outputs[0], unit.inputs[0])
    edge = f.op("MINIMUM", uv.outputs["X"], f.linear(uv.outputs["X"], -1, 1))
    shoulder = f.remap("Dust in the folded ends", edge, .002, .035, .76, 1.) if dirt else 1.
    pigment = f.op("MULTIPLY", pigment, shoulder)
    if dirt:
        orange_peel = f.noise("Orange peel in enamel", 95, 2)
        pigment = f.op("MULTIPLY", pigment, f.linear(f.noise("Enamel weathering", 2.4), .09, .955))
    f.tint(rgb, pigment)
    base = f.node("ShaderNodeBsdfDiffuse", "Pigmented enamel")
    f.wire(f.p.inputs["Base Color"].links[0].from_socket, base.inputs["Color"])
    gloss = f.node("ShaderNodeBsdfGlossy", "Rolled clearcoat")
    roughness = .153 if side == "right" else .19
    f.wire(f.linear(orange_peel, .035, roughness-.0175) if dirt else roughness, gloss.inputs["Roughness"])
    gloss.inputs["Anisotropy"].default_value = .48
    gloss.inputs["Tangent"].default_value = (0, 1, 0)
    f.wire(unit.outputs[0], gloss.inputs["Normal"])
    finish = f.node("ShaderNodeMixShader", "Enamel coating")
    finish.inputs[0].default_value = ENAMEL_COAT
    f.wire(base.outputs[0], finish.inputs[1])
    f.wire(gloss.outputs[0], finish.inputs[2])
    f.wire(finish.outputs[0], f.tree.nodes["Material Output"].inputs["Surface"])
    return f.mat


def road(dirt):
    rgb = tuple(ROAD_ALBEDO*c for c in (1., .95, .97))
    f = Finish("Banked asphalt / rolled aggregate", rgb, .43)
    fine = f.noise("Crushed stone and fines", 285, 2)
    aggregate = f.noise("Aggregate clusters", 34)
    attr = f.node("ShaderNodeAttribute")
    attr.attribute_name = "section_x"
    x = attr.outputs["Fac"]
    # Two swept tire paths in each 3.72 m lane, following the bank and bend.
    across = f.op("FLOORED_MODULO", f.linear(x, 1., 1.82), 3.72)
    distance = f.op("ABSOLUTE", f.linear(across, 1., -1.86), 0.)
    tracks = f.op("ABSOLUTE", f.linear(distance, 1., -.79), 0.)
    traffic = f.remap("Worn binder in the wheel tracks", tracks, .12, .57, 1., 0.)
    shade = f.op("ADD", f.linear(aggregate, .27, .79), f.linear(fine, .15, 0.))
    if dirt:
        gutter = f.remap("Dust along the shoulder", x, 1.99, 2.32, 0., .25)
        shade = f.op("ADD", shade, f.op("MULTIPLY", gutter, aggregate))
        # Compacted tracks expose more dark binder between the aggregate grains.
        shade = f.op("MULTIPLY", shade, f.linear(traffic, -.15, 1.03))
    f.tint(rgb, shade)
    if dirt:
        _, station, _, _ = f.coords()
        centre = f.linear(x, .395, 29.88)
        offset = f.op("SUBTRACT", station, centre)
        width = f.op("ABSOLUTE", f.op("ADD", offset, f.linear(aggregate, .11, -.055)), 0.)
        seam = f.remap("Mineral-filled transverse joint", width, .07, .17, 1., 0.)
        ends = f.op("MINIMUM", f.linear(x, 1, 5.24), f.linear(x, -1, .21))
        seam = f.op("MULTIPLY", seam, f.remap("Joint ends", ends, 0., .41, 0., 1.))
        stock = f.p.inputs["Base Color"].links[0].from_socket
        repair = f.node("ShaderNodeMixRGB", "Weathered grey joint filler")
        f.wire(f.op("MULTIPLY", seam, f.linear(aggregate, .6, .29)), repair.inputs[0])
        f.wire(stock, repair.inputs[1])
        repair.inputs[2].default_value = (.55, .52, .46, 1.)
        f.set("Base Color", repair.outputs[0])
    f.set("Roughness", f.op("ADD", f.linear(traffic, -.115, .43), f.linear(fine, .09, -.045)))
    f.set("Coat Weight", .12)
    f.set("Coat Roughness", .23)
    f.bump(fine, .00019)
    stone = f.node("ShaderNodeBsdfDiffuse", "Exposed aggregate")
    f.wire(f.p.inputs["Base Color"].links[0].from_socket, stone.inputs["Color"])
    binder = f.node("ShaderNodeMixShader", "Rolled bitumen")
    f.wire(f.linear(traffic, BINDER_FRACTION*.40, BINDER_FRACTION*.80), binder.inputs[0])
    f.wire(stone.outputs[0], binder.inputs[1])
    f.wire(f.p.outputs[0], binder.inputs[2])
    f.wire(binder.outputs[0], f.tree.nodes["Material Output"].inputs["Surface"])
    return f.mat


def glass_beads(f, fraction, roughness):
    # Effective return lobe of road-marking beads and traffic-sign sheeting:
    # light near the observer direction is preferentially returned to its source.
    beads = f.node("ShaderNodeBsdfGlossy", "Glass bead retroreflection")
    base = f.p.inputs["Base Color"]
    f.wire(base.links[0].from_socket if base.is_linked else base.default_value[:], beads.inputs["Color"])
    beads.inputs["Roughness"].default_value = roughness
    f.wire(f.node("ShaderNodeNewGeometry").outputs["Incoming"], beads.inputs["Normal"])
    mix = f.node("ShaderNodeMixShader", "Bead coverage")
    f.wire(fraction, mix.inputs[0])
    f.wire(f.p.outputs[0], mix.inputs[1])
    f.wire(beads.outputs[0], mix.inputs[2])
    f.wire(mix.outputs[0], f.tree.nodes.get("Material Output").inputs[0])


def paint(white, dirt):
    rgb = (.85, .84, .77) if white else (.85, .74, .26)
    f = Finish("Edge paint" if white else "Yellow marking", rgb, .48)
    grain = f.noise("Exposed aggregate in the paint", 220, 2)
    f.tint(rgb, f.linear(grain, .34, .80) if dirt else 1.)
    f.bump(grain, .00014)
    glass_beads(f, .071, .32)
    return f.mat


def mineral(name, rgb, roughness, ceiling=False, matte=False):
    f = Finish(name, rgb, roughness)
    mottling = f.noise("Sprayed mineral finish" if ceiling else "Cast mineral grain", 2.8)
    f.tint(rgb, f.linear(mottling, .72, .64))
    f.set("Specular IOR Level", .065 if ceiling else .19)
    f.bump(f.noise("Mineral pores", 125, 2), .00065)
    if matte:
        surface = f.node("ShaderNodeBsdfDiffuse", "Soot-dark mineral surface")
        for key, destination in [("Base Color", "Color"), ("Normal", "Normal")]:
            f.wire(f.p.inputs[key].links[0].from_socket, surface.inputs[destination])
        f.wire(surface.outputs[0], f.tree.nodes["Material Output"].inputs[0])
    return f.mat


def curb_concrete(dirt, cap=False):
    rgb = (.135, .129, .125) if cap else (.55, .56, .55)
    f = Finish("Right curb / weathered crown" if cap else "Right curb / cast face", rgb, .79)
    pores = f.noise("Fine pores in cast concrete", 146)
    value = f.linear(pores, .34, .83)
    if dirt:
        _, _, z, _ = f.coords()
        runoff = f.noise("Irregular road spray", 6.5, 4)
        waterline = f.op("ADD", z, f.linear(runoff, .12, -.06))
        skirt = f.remap("Tire splash at the foot", waterline, -.045, .13, .78, .10)
        porescale = f.remap("Spalled concrete", f.noise("Broken surface", 23), .36, .61, .46, 1.)
        value = f.op("MULTIPLY", value, porescale)
        soil = f.op("MULTIPLY", skirt, f.linear(runoff, .9, .55))
        value = f.op("MULTIPLY", value, f.linear(soil, -.73, 1.))
    f.tint(rgb, value)
    f.set("Specular IOR Level", .16)
    f.bump(pores, .0012)
    return f.mat


def vehicle_skin(upper, rear, layout, dirt):
    tone = "blue" if upper else "brown"
    rgb = (0.28, 0.44, 0.52) if upper else (0.192, 0.110, 0.091)
    f = Finish(("Rear doors " if rear else "Cargo sides ") + tone, rgb, 0.50 if upper else 0.60, 0.10)
    x, y, z, _ = f.coords()
    truck = layout["truck"]
    unit = truck["height"] / 353
    ground = layout["crossfall"] * truck["x"]
    z0 = ground + (407 - (146 if upper else 294)) * unit
    height = (83 if upper else 148) * unit
    v = f.linear(z, 1 / height, -z0 / height)
    if rear and dirt:
        u = f.linear(x, 1 / truck["width"], 0.5 - truck["x"] / truck["width"])
        grain = f.image("rear-" + tone, u, v)
    elif dirt:
        length = 554 * unit
        u = f.linear(y, 1 / length, -truck["rear"] / length)
        normal = f.node("ShaderNodeSeparateXYZ")
        f.wire(f.node("ShaderNodeNewGeometry").outputs["Normal"], normal.inputs[0])
        side = f.op("GREATER_THAN", normal.outputs["X"], 0)
        mix = f.node("ShaderNodeMixRGB", "Color variation from matching side elevation")
        f.wire(side, mix.inputs[0])
        f.wire(f.image("cargo-right-" + tone, u, v), mix.inputs[1])
        f.wire(f.image("cargo-left-" + tone, u, v), mix.inputs[2])
        grain = mix.outputs[0]
    else:
        return f.mat
    f.set("Base Color", grain)
    return f.mat


def make(layout, *, dirt=True):
    # Principled reflectances are linear, before illumination and display exposure.
    palette = {
        "soffit": ((0.042, 0.035, 0.032), 0.87, 0),
        "fascia": ((0.044, 0.037, 0.033), 0.73, 0),
        "edge": ((0.17, 0.148, 0.131), 0.46, 0.36),
        "reveal": ((0.074, 0.060, 0.052), 0.70, 0),
        "metal": ((0.19, 0.17, 0.15), 0.44, 0.78),
        "brushed": ((0.48, 0.46, 0.42), 0.34, 0.76),
        "tag": ((0.04, 0.63, 0.77), 0.27, 0),
        "sign white": ((0.90, 0.91, 0.87), 0.23, 0),
        "smoked glass": ((0.050, 0.061, 0.060), 0.16, 0.25),
        "window glass": ((0.055, 0.079, 0.081), 0.105, 0),
        "tread": ((0.026, 0.022, 0.021), 0.78, 0),
        "body white": ((0.70, 0.69, 0.64), 0.32, 0.20),
        "rubber": ((0.017, 0.014, 0.014), 0.72, 0),
        "reflector yellow": ((0.82, 0.49, 0.038), 0.30, 0.08),
        "reflector red": ((0.56, 0.047, 0.027), 0.32, 0.08),
        "car 1": ((0.24, 0.285, 0.24), 0.26, 0.36),
        "car 2": ((0.48, 0.44, 0.39), 0.26, 0.39),
        "label": ((0.65, 0.62, 0.52), 0.41, 0),
    }
    reflective_sheeting = ("tag", "sign white", "reflector red", "reflector yellow")
    result = {
        name: Finish(name, *params).mat
        for name, params in palette.items()
        if name not in reflective_sheeting
    }
    for name in reflective_sheeting:
        f = Finish(name + " sheeting", *palette[name])
        glass_beads(f, 0.42, 0.23)
        result[name] = f.mat
    window = result["window glass"].node_tree
    mix = window.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.59
    window.links.new(window.nodes.get("Principled BSDF").outputs[0], mix.inputs[1])
    trans = window.nodes.new("ShaderNodeBsdfTransparent")
    trans.inputs[0].default_value = (0.65, 0.72, 0.72, 1)
    window.links.new(trans.outputs[0], mix.inputs[2])
    window.links.new(mix.outputs[0], window.nodes.get("Material Output").inputs[0])
    head = Finish("Dark sprayed vertical roof returns", (0.017, 0.016, 0.020), 0.91)
    # The head walls have a soot-dark matte finish. A pure diffuse closure avoids
    # turning the long vertical return into a mirror at near-axial incidence.
    matte = head.node("ShaderNodeBsdfDiffuse")
    matte.inputs["Color"].default_value = (0.017, 0.016, 0.020, 1)
    head.wire(matte.outputs[0], head.tree.nodes.get("Material Output").inputs[0])
    result["high wall"] = head.mat
    signal = Finish("Traffic signal face / matte black surround", (0.015, 0.017, 0.016), 0.84)
    signal.set("Specular IOR Level", 0.10)
    result["signal enclosure"] = signal.mat
    folded = head.mat.copy()
    folded.name = "Enamel folded edges / shaded rebate"
    folded.node_tree.nodes.get("Diffuse BSDF").inputs["Color"].default_value = (0.26, 0.219, 0.194, 1)
    result["folded edge"] = folded
    fascia = head.mat.copy()
    fascia.name = "Graphite return beside recessed soffit"
    fascia.node_tree.nodes.get("Diffuse BSDF").inputs["Color"].default_value = (0.023, 0.022, 0.024, 1)
    result["vertical return"] = fascia
    result["slab"] = mineral("Sprayed roof slab", (0.040, 0.038, 0.054), 0.87, True)
    result["curved roof"] = mineral("Sprayed curved roof", (0.086, 0.079, 0.095), 0.91, True, True)
    lip = Finish("Dark brown coated drip return", (0.030, 0.027, 0.025), 0.84, 0.06)
    lip.set("Specular IOR Level", 0.14)
    result["roof lip"] = lip.mat
    for upper, key in [(True, "truck upper"), (False, "cargo")]:
        result[key] = vehicle_skin(upper, False, layout, dirt)
        result["rear " + key] = vehicle_skin(upper, True, layout, dirt)
    result["door"] = Finish("Brushed service door", (.38, .332, .286), .42, .32).mat
    result["cabinet"] = Finish("Equipment cabinet coating", (.27, .229, .186), .38, .18).mat
    result["curb face"] = curb_concrete(dirt)
    result["curb cap"] = curb_concrete(dirt, cap=True)
    dusty = Finish("Unlit kerb insert / mineral deposits", (.62, .65, .61), .72, .02)
    result["dusty insert"] = dusty.mat
    result["dusty lens"] = Finish("Inactive kerb lens / chalked surface", (.78, .78, .72), .62).mat
    result["kerb"] = mineral("Cast curb", (0.64, 0.58, 0.53), 0.43)
    result.update({"road": road(dirt), "divider": paint(False, dirt), "white paint": paint(True, dirt)})
    for side in ("right", "left"):
        for i, role in enumerate(("panel lower", "panel middle", "panel upper")):
            result[side + " " + role] = panel(side, i, dirt)
    # These shared geometry keys also occur on labels, lamps and vehicle paint.
    result.update({k: result["label"] for k in ("panel lower", "panel middle", "panel upper")})
    return result


def bind(objects, entity, mats, layout):
    for obj in objects:
        name = obj.name
        mat = None
        if "cladding course" in name:
            side = name.split()[0].lower()
            mesh = obj.data
            xyz = np.empty(len(mesh.vertices) * 3, dtype="f")
            mesh.vertices.foreach_get("co", xyz)
            # The L2 stock part has three four-corner rings. Register local UV
            # continuously across chamfers and around pieces cut by the door.
            pieces = xyz.reshape(-1, 12, 3)[:, :, 1:]
            lo = pieces.min(axis=1, keepdims=True)
            uv = (pieces - lo) / np.maximum(pieces.max(axis=1, keepdims=True) - lo, 0.0001)
            local = np.zeros((len(mesh.vertices), 3), dtype="f")
            local[:, :2] = uv.reshape(-1, 2)
            attr = mesh.attributes.new("panel_position", "FLOAT_VECTOR", "POINT")
            attr.data.foreach_set("vector", local.ravel())
            if side == "right":
                mesh.materials.append(mats["folded edge"])
                normals = np.empty(len(mesh.polygons) * 3, dtype="f")
                mesh.polygons.foreach_get("normal", normals)
                returns = (np.abs(normals.reshape(-1, 3)[:, 0]) < 0.995).astype("i")
                mesh.polygons.foreach_set("material_index", returns)
            mat = mats[side + " " + ("panel lower", "panel middle", "panel upper")[int(name[-1]) - 1]]
        elif entity == "cars" and ("body shell" in name or " roof" in name):
            mat = mats["car " + name.split()[1]]
        elif name in ("Signal enclosures", "Signal face gaskets", "Signal faceplates", "Signal rain lips"):
            mat = mats["signal enclosure"]
        elif name in ("Right kerb face", "Rounded kerb arris"):
            mat = mats["curb face"]
        elif name == "Right kerb seat and cap":
            mat = mats["curb cap"]
        elif name.startswith(("Kerb lamp", "Kerb bezel", "Recessed luminaire", "Lens gasket")):
            mesh = obj.data
            mesh.materials.append(mats["dusty lens" if name.startswith("Kerb lamp optic") else "dusty insert"])
            for poly in mesh.polygons:
                if 0 < poly.center.y < 18:
                    poly.material_index = 1
        elif name == "Vertical roof return":
            mat = mats["vertical return"]
        elif name == "Left wall head":
            mat = mats["curved roof"]
        elif name == "Folded lip with drip return":
            mat = mats["roof lip"]
        elif name in ("Right wall head", "Inboard service channel"):
            mat = mats["high wall"]
        elif name.startswith(("Rear door skins", "Rear pressed folds")):
            mat = mats["rear truck upper" if obj.data.materials[0] == mats["truck upper"] else "rear cargo"]
        elif name == "Roof air deflector":
            mat = mats["body white"]
        elif name in ("Reflector backing", "Reflective diagonals"):
            mat = mats["reflector yellow" if name == "Reflector backing" else "reflector red"]
        if mat:
            obj.data.materials[0] = mat
        if obj.data.materials[0] in (mats["road"], mats["divider"], mats["white paint"]):
            # Measured wheel paths follow the cross section through the distant bend.
            mesh = obj.data
            xyz = np.empty(len(mesh.vertices) * 3, dtype="f")
            mesh.vertices.foreach_get("co", xyz)
            x, y = xyz.reshape(-1, 3)[:, :2].T
            stations, offsets = np.array(layout["centerline"]).T
            attr = mesh.attributes.new("section_x", "FLOAT", "POINT")
            attr.data.foreach_set("value", (x - np.interp(y, stations, offsets)).astype("f"))


def arrange_nodes():
    """Lay out the active shader DAGs in the saved, packed Blender scene."""
    for mat in bpy.data.materials:
        tree = mat.node_tree
        if tree is None or mat.users == 0:
            continue
        output = tree.nodes.get("Material Output")
        if output is None:
            continue
        depth = {output: 0}
        todo = [output]
        while todo:
            node = todo.pop()
            for socket in node.inputs:
                for link in socket.links:
                    child = link.from_node
                    level = depth[node] + 1
                    if level > depth.get(child, -1):
                        depth[child] = level
                        todo.append(child)
        rows = {}
        for node, level in depth.items():
            row = rows.get(level, 0)
            node.location = (-250 * level, -300 * row)
            rows[level] = row + 1


def material(obj):
    return bpy.data.objects[obj].data.materials[0]


def feed(tree, value, socket):
    if isinstance(value, bpy.types.NodeSocket):
        tree.links.new(value, socket)
    else:
        socket.default_value = value


def multiply(mat, socket, gain, color=False):
    tree = mat.node_tree
    previous = socket.links[0].from_socket if socket.is_linked else socket.default_value
    scale = tree.nodes.new("ShaderNodeVectorMath" if color else "ShaderNodeMath")
    scale.operation = "SCALE" if color else "MULTIPLY"
    if color and not socket.is_linked:
        previous = tuple(previous)[:3]
    feed(tree, previous, scale.inputs[0])
    feed(tree, gain, scale.inputs["Scale" if color else 1])
    tree.links.new(scale.outputs[0], socket)
    return scale.outputs[0]


def named(mat, label):
    return next(n for n in mat.node_tree.nodes if n.label == label)


def matte_surfaces():
    """Remove reflective lobes while retaining pigment, bump, glass visibility and lamp power."""
    for mat in bpy.data.materials:
        tree = mat.node_tree
        if not tree:
            continue
        for node in tree.nodes:
            if node.type == 'BSDF_PRINCIPLED':
                values = {'Metallic': 0, 'Coat Weight': 0, 'Specular IOR Level': 0, 'IOR': 1, 'Roughness': 1}
            elif node.type in ('BSDF_GLOSSY', 'BSDF_ANISOTROPIC'):
                values = {'Color': (0, 0, 0, 1)}
            elif node.label in ('Bead coverage', 'Enamel coating'):
                values = {0: 0}
            else:
                continue
            for key, value in values.items():
                socket = node.inputs[key]
                if socket.is_linked:
                    tree.links.remove(socket.links[0])
                socket.default_value = value


def marker_lamps():
    # A backlit panel has a lit perimeter even where the headlamp beam is weak.
    for label,color,power in [("White sign field",(.78,.94,1),1.38),
                              ("Turquoise sign surround",(.015,.70,1),.83),
                              ("Low wall luminous insert",(.34,.80,1),.96)]:
        obj=bpy.data.objects[label]
        mat=obj.data.materials[0].copy()
        mat.name=label+" / illuminated sign stock"
        obj.data.materials[0]=mat
        tree=mat.node_tree
        p=tree.nodes["Principled BSDF"]
        p.inputs["Emission Color"].default_value=(*color,1)
        p.inputs["Emission Strength"].default_value=power
        # The prominent foreground sign has a cyan bezel and a legible dark icon.
        named(mat,"Bead coverage").inputs[0].default_value=.15
    # Original right station signs recur through the far bend. Down there the
    # photographic cyan-white fields dominate their printed glyphs.
    icon=bpy.data.objects["Extinguisher pictogram"]
    mat=icon.data.materials[0].copy()
    mat.name="Dark cyan enamel / extinguisher"
    icon.data.materials[0]=mat
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=(.013,.047,.071,1)


def attenuated(stock, name, weight, sill_height=None):
    mat = stock.copy()
    mat.name = name
    tree = mat.node_tree
    surface = tree.nodes['Material Output'].inputs['Surface']
    black = tree.nodes.new('ShaderNodeBsdfDiffuse')
    black.inputs['Color'].default_value = (0,0,0,1)
    mix = tree.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value = weight
    if sill_height is not None:
        xyz = tree.nodes.new('ShaderNodeSeparateXYZ')
        tree.links.new(tree.nodes.new('ShaderNodeNewGeometry').outputs['Position'],xyz.inputs[0])
        fade = tree.nodes.new('ShaderNodeMapRange')
        for key,value in [('From Min',sill_height),('From Max',sill_height+.08),('To Min',weight),('To Max',1.)]:
            fade.inputs[key].default_value=value
        tree.links.new(xyz.outputs['Z'],fade.inputs['Value'])
        tree.links.new(fade.outputs[0],mix.inputs[0])
    tree.links.new(black.outputs[0],mix.inputs[1])
    tree.links.new(surface.links[0].from_socket,mix.inputs[2])
    tree.links.new(mix.outputs[0],surface)
    return mat
