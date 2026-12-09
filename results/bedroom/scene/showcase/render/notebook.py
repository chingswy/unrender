"""The finale's opening desk notebook. All dimensions are in metres."""
import math
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector

from shots import desk_parts
from project_paths import SHARED_ROOT

SVG = SHARED_ROOT / 'assets/logo.svg'
URL = 'github.com/chingswy/unrender'


def logo_image():
    """Resolve the SVG's nested clips, <use> and masks at 4× final print size."""
    with TemporaryDirectory(prefix='folio-print-') as tmp:
        directory = Path(tmp)
        png = directory / 'wordmark.png'
        if shutil.which('rsvg-convert'):
            subprocess.run(['rsvg-convert', '-w', '3426', '-h', '1028', '-o', png, SVG], check=True)
        else:
            chrome = (shutil.which('chromium') or shutil.which('google-chrome')
                      or '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
            html = directory / 'print.html'
            html.write_text('<style>*{margin:0}svg{width:3426px;height:1028px;display:block}</style>'
                            + SVG.read_text())
            subprocess.run([chrome, '--headless', '--disable-gpu', '--hide-scrollbars',
                            '--no-first-run', f'--user-data-dir={directory / "profile"}',
                            '--default-background-color=00000000', '--window-size=3426,1028',
                            f'--screenshot={png}', html.as_uri()], check=True, stdout=subprocess.DEVNULL,
                           stderr=subprocess.PIPE, timeout=60)
        image = bpy.data.images.load(str(png))
        image.name = 'Unrender • original SVG print'
        image.pack()
        return image


def stock(name, colour):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*colour, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*colour, 1)
    shader.inputs['Roughness'].default_value = .92
    shader.inputs['Specular IOR Level'].default_value = .12
    return mat


class Notebook:
    def __init__(self, groups):
        desk = groups['desk']
        layers = [o for _, objs in desk_parts(groups).values()
                  for o in objs if o.name.startswith('Flat folio layer')]
        original = max(layers, key=lambda o: o.matrix_world.translation.z)
        self.source = original
        w, d, thick = original.dimensions
        self.width, self.depth = w, d
        # The source and its replacement share the same assembly-local basis.
        self.basis = original.matrix_world.copy()
        centre = original.location.copy()
        original.hide_render = original.hide_viewport = True
        jacket = original.active_material
        cream = (.82, .76, .63)
        paper = stock('Notebook • uncoated cream stock', cream)
        self.skin = .00065
        base = -thick/2
        self.top_z = thick/2
        self.page_z = self.top_z - self.skin - .00010
        self.target = self.basis @ Vector((0, 0, self.page_z))
        self.frame_width = w*.963
        self.ink_width = w*.91*.45
        self.ink_y = .010
        self.print_target = self.basis @ Vector((0, self.ink_y, self.page_z))

        def board(name, width, depth, z0, z1, mat, bevel):
            obj = desk.box(name, centre + Vector((0, 0, (z1+z0)/2)),
                           (width, depth, z1-z0), bevel)
            obj.data.materials.append(mat)
            return obj

        board('Notebook • back cover', w, d, base, base+self.skin, jacket, .0003)
        inset = .0011
        board('Notebook • text block', w-2*inset, d-2*inset, base+self.skin,
              self.page_z-.00014, paper, .00032)
        # A single leaf relaxes as the cover lets go. The crown sits just inside the
        # binding and dies away before the printed baseline and the address.
        width, depth = w-2*inset, d-2*inset
        nx, ny = 24, 80
        verts, lifted = [], []
        for row in range(ny+1):
            y = depth*(row/ny-.5)
            for col in range(nx+1):
                x = width*(col/nx-.5)
                gutter = depth/2-y
                crown = .0028*math.exp(-((gutter-.0048-.0007*x/width)/.0044)**2)
                corner = .0012*math.exp(-((x+width/2)/.019)**2-((y+depth/2)/.013)**2)
                verts.append((x,y,self.page_z))
                lifted.append((x,y,self.page_z+crown+corner))
        faces = [(i,i+1,i+nx+2,i+nx+1) for row in range(ny) for col in range(nx)
                 for i in [row*(nx+1)+col]]
        self.leaf = desk.mesh('Notebook • printed leaf', verts, faces, smooth=True)
        self.leaf.location = centre
        self.leaf.shape_key_add(name='Pressed flat')
        self.bow = self.leaf.shape_key_add(name='Released sheet')
        for vert, co in zip(self.bow.data, lifted):
            vert.co = co
        skin = self.leaf.modifiers.new('Paper caliper', 'SOLIDIFY')
        skin.thickness, skin.offset = .00010, -1
        printed = stock('Print Unrender on uncoated stock', cream)
        self.leaf.data.materials.append(printed)
        tree = printed.node_tree
        nodes, links = tree.nodes, tree.links
        shader = nodes.get('Principled BSDF')
        # Keep the relief registered in rest coordinates as the shape key bows
        # the leaf. The sheet bends along Z without stretching its printed UVs.
        planar = nodes.new('ShaderNodeSeparateXYZ')
        links.new(nodes.new('ShaderNodeTexCoord').outputs['Object'],planar.inputs[0])
        rest = nodes.new('ShaderNodeCombineXYZ')
        links.new(planar.outputs['X'],rest.inputs['X'])
        links.new(planar.outputs['Y'],rest.inputs['Y'])
        rest.inputs['Z'].default_value = self.page_z
        coord = rest.outputs[0]

        def noise(scale, stretch, label):
            vector = nodes.new('ShaderNodeVectorMath')
            vector.operation = 'MULTIPLY'
            links.new(coord, vector.inputs[0])
            vector.inputs[1].default_value = stretch
            tex = nodes.new('ShaderNodeTexNoise')
            tex.label = label
            links.new(vector.outputs[0], tex.inputs['Vector'])
            tex.inputs['Scale'].default_value = scale
            tex.inputs['Detail'].default_value = 1.7
            tex.inputs['Distortion'].default_value = .24
            return tex.outputs['Fac']

        # Blender object coordinates are metres. These fields stay on the paper
        # during the entire move, including the slight ink pickup on tooth peaks.
        pulp = noise(225, (1,1,1), 'Pulp formation')
        fibre = noise(3600, (.33,1,1), 'Short laid fibres')
        grain = noise(5600, (1,1,1), 'Paper tooth')
        from styles import _mix, _math
        relief = _mix(nodes, links, 'MIX', .32, fibre, grain)
        tint = _mix(nodes, links, 'MIX', pulp, (.71,.67,.58,1), (.95,.91,.79,1))
        shade = _math(nodes,links,'MULTIPLY_ADD',relief,.52)
        shade.node.inputs[2].default_value = .74
        base_colour = _mix(nodes, links, 'MULTIPLY', 1, tint, shade)
        # The denoiser and the Golden hour brush filter both average out fine
        # pores. Carry their small absorptive component in the same registered
        # colour plate as the ink. Cycles still supplies the sheet illumination.
        pore_depth = _math(nodes,links,'MAXIMUM',_math(nodes,links,'SUBTRACT',.59,relief),0)
        self.pores = _math(nodes,links,'MULTIPLY',pore_depth,.41)
        bump = nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = .38
        bump.inputs['Distance'].default_value = .000040
        links.new(relief,bump.inputs['Height'])
        links.new(bump.outputs['Normal'], shader.inputs['Normal'])

        tex = nodes.new('ShaderNodeTexImage')
        tex.image, tex.extension = logo_image(), 'CLIP'
        # One print-source texel is roughly a quarter of a display pixel. The UV
        # nudge follows the fibres, giving the ink a broken edge at that scale.
        uv = self.leaf.data.uv_layers.new(name='Registered print')
        ink_height = self.ink_width * tex.image.size[1] / tex.image.size[0]
        for i, loop in enumerate(self.leaf.data.loops):
            x, y, _ = verts[loop.vertex_index]
            uv.data[i].uv = (.5+x/self.ink_width, .5+(y-self.ink_y)/ink_height)
        offset = nodes.new('ShaderNodeCombineXYZ')
        for channel, field, extent in [('X',grain,.00049),('Y',fibre,.00165)]:
            shift = _math(nodes,links,'MULTIPLY',_math(nodes,links,'SUBTRACT',field,.5),extent)
            links.new(shift,offset.inputs[channel])
        register = nodes.new('ShaderNodeVectorMath')
        register.operation = 'ADD'
        links.new(nodes.new('ShaderNodeUVMap').outputs[0], register.inputs[0])
        links.new(offset.outputs[0],register.inputs[1])
        links.new(register.outputs[0],tex.inputs['Vector'])
        self.coverage = tex.outputs['Alpha']
        pickup = _math(nodes,links,'MULTIPLY',_math(nodes,links,'MAXIMUM',
                       _math(nodes,links,'SUBTRACT',relief,.40),0),.065)
        self.ink_colour = _mix(nodes,links,'MIX',pickup,tex.outputs['Color'],tint)
        links.new(_mix(nodes,links,'MIX',self.coverage,base_colour,self.ink_colour),
                  shader.inputs['Base Color'])
        links.new(_mix(nodes,links,'MIX',self.coverage,(.94,)*3+(1,),(.78,)*3+(1,)),
                  shader.inputs['Roughness'])

        font = bpy.data.curves.new('URL letterpress outlines', 'FONT')
        font.body, font.align_x, font.size = URL, 'CENTER', .0029
        url = bpy.data.objects.new('Notebook • printed repository address', font)
        desk.finish(url, url.name)
        url.location = centre + Vector((0, self.ink_y-.0095, self.page_z + .000012))
        font.materials.append(stock('Print Graphite URL', (.047, .053, .060)))

        # Sample the flexible cover across its short axis. Its spine runs along X,
        # toward the back wall, in a clear portion of the desk beside the stack.
        self.strips = 40
        verts = [(x, d*(.5-i/self.strips), self.top_z)
                 for i in range(self.strips+1) for x in (-w/2, w/2)]
        faces = [(i, i+2, i+3, i+1) for i in range(0, self.strips*2, 2)]
        self.cover = desk.mesh('Notebook • flexible front cover', verts, faces, smooth=True)
        self.cover.location = centre
        self.cover.data.materials.append(jacket)
        self.cover.data.materials.append(paper)
        skin = self.cover.modifiers.new('Lined bookcloth', 'SOLIDIFY')
        skin.thickness, skin.offset, skin.material_offset = self.skin, -1, 1
        edges = self.cover.modifiers.new('Soft cover edges', 'BEVEL')
        edges.width, edges.segments = .00022, 3

    def finish_style(self, scene, name):
        """Protect the printed pigment while leaving bare stock in the lit beauty."""
        tree = self.leaf.active_material.node_tree
        from styles import _mix
        # Compositor Set Alpha takes premultiplied linear colour. Nest the ink
        # over the fibre valleys, then restore the small combined coverage.
        fibre_colour = _mix(tree.nodes,tree.links,'MULTIPLY',1,self.pores,(.17,.14,.10,1))
        premult = _mix(tree.nodes,tree.links,'MIX',self.coverage,fibre_colour,self.ink_colour)
        mask = _mix(tree.nodes,tree.links,'MIX',self.coverage,self.pores,(1,1,1,1))
        channels = tree.nodes.new('ShaderNodeCombineColor')
        tree.links.new(mask,channels.inputs['Red'])
        for node in list(tree.nodes):
            if node.type != 'OUTPUT_AOV':
                continue
            if node.aov_name == 'Printed graphics':
                tree.links.new(channels.outputs[0],node.inputs['Color'])
            elif node.aov_name == 'Unlit print colour':
                tree.links.new(premult,node.inputs['Color'])
        if name == 'golden':
            from scene.lights import area
            receivers = bpy.data.collections.new('Notebook • page light receivers')
            receivers.objects.link(self.leaf)
            receivers.objects.link(scene.objects['Notebook • printed repository address'])
            for label, xyz, power, size, colour in [
                ('Low window reflection',(-.105,.048,.046),.98,(.085,.032),(1,.80,.57)),
                ('Sky on the page',(.094,-.039,.105),.38,(.16,.11),(.70,.82,1)),
            ]:
                area(scene,label,self.basis @ Vector(xyz),self.print_target,power,size,colour)
                scene.objects[label].light_linking.receiver_collection = receivers

    def open(self, t):
        lift = min(1., t/.65)
        self.bow.value = lift*lift*(3-2*lift)
        # Integrate the local tangent so the paper keeps its arc length. The fore-edge
        # trails the spine, then straightens exactly at both flat poses.
        theta = math.pi*t
        y, z = self.depth/2, self.top_z
        step = self.depth/self.strips
        for i in range(self.strips+1):
            for j in (2*i, 2*i+1):
                co = self.cover.data.vertices[j].co
                co.y, co.z = y, z
            s = (i+.5)/self.strips
            angle = theta + .33*math.sin(theta)*(1-2*s)
            y -= step*math.cos(angle)
            z += step*math.sin(angle)
        self.cover.data.update()
