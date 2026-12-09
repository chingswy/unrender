"""Photographic swatches on metre-scaled surfaces, with separate relief and finish."""
import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ASSETS = Path(__file__).resolve().parents[1]/'assets/surfaces'

JPEG_SWATCHES = ('drawer', 'duvet_crinkle', 'floor_marks', 'opal', 'plinth_scuff', 'work_cotton_grain')

# Linear reflectances, initial roughness and physical tile dimensions in metres.
WOOD = {
    'Seating · walnut veneer': ('walnut', (.164,.054,.011), .40, (0.31488,0.1097222), .70),
    'Seating · ply end grain': ('cabinet', (.63,.37,.16), .42, (0.18375,0.048125), .25),
    'Seating · dark ply': ('walnut', (.19,.079,.028), .44, (0.18368,0.0482778), .32),
    'Walnut lining': ('lining', (.094,.058,.041), .52, (0.3800788,0.576408), .72),
    'Honey cabinet veneer': ('cabinet', (.29,.124,.054), .43, (0.275625,0.0590625), .70),
    'Drawer walnut veneer': ('drawer', (.292,.113,.028), .48, (0.266875,0.0450625), .68),
    'Cabinet edge band': ('cabinet', (.24,.112,.058), .45, (0.25375,0.0546875), .62),
    'Wooden drawer interior': ('cabinet', (.23,.119,.069), .57, (0.240625,0.0590625), .58),
    'Study / Smoked oak': ('walnut', (.22,.154,.115), .40, (0.4110933,0.1053333), .46),
    'Study / Desktop walnut': ('walnut', (.365,.254,.181), .39, (0.4110933,0.1053333), .48),
    'Study / Tray walnut': ('cabinet', (.182,.096,.044), .40, (0.20125,0.0415625), .68),
    'Study / Oiled walnut': ('walnut', (.072,.029,.014), .37, (0.23616,0.0833889), .93),
    'Foundation timber': ('cabinet', (.33,.22,.13), .66, (0.3325,0.06125), .55),
}
CLOTH = {
    'Seating · ivory upholstery': ('boucle',(.47,.435,.355),(0.0588214,0.0633167),.68),
    'Seating · ivory binding': ('boucle',(.46,.405,.32),(0.0435714,0.0480333),.45),
    'Oat upholstered linen': ('upholstery',(.72,.66,.63),(0.0451382,0.0405214),.78),
    'Study / Ivory linen': ('upholstery',(.74,.625,.466),(0.03725,0.0339857),.49),
    'Smoke duvet face': ('upholstery',(.160,.153,.154),(0.0328676,0.0305),.16),
    'Charcoal duvet reverse': ('upholstery',(.119,.109,.122),(0.0328676,0.0305),.22),
    'Charcoal pillow ticking': ('upholstery',(.101,.090,.084),(0.0328676,0.0305),.24),
    'Fitted sheet': ('upholstery',(.47,.425,.39),(0.0341824,0.0322429),.28),
}
PAINT = {
    'Warm plaster': ((.72,.691,.69),.88),
    'Ceiling paint': ((.42,.43,.44),.91),
    'Painted skirting': ((.78,.744,.715),.52),
    'Warm grey floor': ((.57,.54,.50),.53),
    'Wine lamp pedestal': ((.023,.006,.013),.38),
    'Study / Taupe enamel': ((.262,.227,.174),.38),
    'Seating · ivory enamel': ((.78,.757,.69),.35),
    'Seating · black casting': ((.016,.015,.017),.37),
    'Seating · brushed edge': ((.47,.46,.45),.20),
    'Study / Brushed brass': ((.73,.47,.17),.25),
    'Black fixture frame': ((.018,.017,.020),.37),
}


def grain_axes(obj):
    name = obj.name
    if name.startswith('Peg'):
        verts=obj.data.vertices
        a=sum((v.co for v in list(verts)[:16]),Vector())/16
        b=sum((v.co for v in list(verts)[-16:]),Vector())/16
        axis=(b-a).normalized()
        return axis,axis.orthogonal().normalized()
    if name in ('Pole','Socket','Wainscot') or name.startswith('Full-depth side'):
        return Vector((0,0,1)), Vector((0,1,0))
    return Vector((1,0,0)),Vector((0,1,0))


def metric_uv(obj):
    mesh=obj.data
    layer=mesh.uv_layers.get('Surface metres')
    if layer:
        return
    layer=mesh.uv_layers.new(name='Surface metres',do_init=False)
    tangent,across=grain_axes(obj)
    textured_wood=any(m and m.name in WOOD for m in mesh.materials)
    for face in mesh.polygons:
        normal=face.normal
        axis=max(range(3),key=lambda i:abs(normal[i]))
        # Along the grain, follow the real length of the member. The second
        # coordinate wraps its section; horizontal surfaces use their XY plane.
        side=normal.cross(tangent)
        for i in face.loop_indices:
            p=mesh.vertices[mesh.loops[i].vertex_index].co
            if obj.name=='Floor':
                uv=(1-p.x/2.85,1-p.y/2.62)
            elif obj.name=='Diffuser':
                uv=((p.y-.770)/.701,(p.z-.815)/1.315)
            elif obj.name.startswith(('Pole','Socket','Peg')) and textured_wood:
                radial=tangent.cross(across)
                theta=math.atan2(p.dot(radial),p.dot(across))
                uv=(p.dot(tangent),theta*(.0095 if obj.name.startswith('Peg') else .022))
            elif textured_wood and obj.name.startswith(('Walnut seat shell','Walnut back shell')):
                uv=(p.x, p.z+.66*p.y)
            elif textured_wood and side.length>.4:
                second=max(range(3),key=lambda j:abs(side[j]))
                uv=(p.dot(tangent),p[second])
            else:
                uv=((p.y,p.z),(p.x,p.z),(p.x,p.y))[axis]
            layer.data[i].uv=uv


def plinth_wear(obj):
    camera=next(c for c in json.loads((ASSETS.parents[1]/'scene/cameras.json').read_text()) if c['name']=='photo')
    to_camera=Matrix(camera['camera_to_world']).inverted()@obj.matrix_world
    layer=obj.data.uv_layers.new(name='Lacquer abrasion',do_init=False)
    for loop in obj.data.loops:
        p=to_camera@obj.data.vertices[loop.vertex_index].co
        x=camera['cx']-camera['fx']*p.x/p.z
        y=camera['cy']+camera['fx']*p.y/p.z
        layer.data[loop.index].uv=((x-710)/204,1-(y-3562)/102)
    mat=obj.data.materials[0].copy()
    mat.name='Rack plinth walnut'
    obj.data.materials[0]=mat


class Surface:
    def __init__(self,mat):
        self.tree=mat.node_tree
        self.bsdf=self.tree.nodes.get('Principled BSDF')

    def node(self,kind,label):
        node=self.tree.nodes.new(kind)
        node.label=label
        return node

    def link(self,out,inp):
        self.tree.links.new(out,inp)

    def texture(self, name, dimensions=None, uv='Surface metres', color=False, tiled=True):
        coords=self.node('ShaderNodeUVMap',uv)
        coords.uv_map=uv
        vector=coords.outputs[0]
        if dimensions:
            mapping=self.node('ShaderNodeVectorMath','Metres per repeat')
            mapping.operation='MULTIPLY'
            mapping.inputs[1].default_value=(1/dimensions[0],1/dimensions[1],1)
            self.link(vector,mapping.inputs[0])
            vector=mapping.outputs[0]
        tex=self.node('ShaderNodeTexImage',name)
        tex.image=bpy.data.images.load(str(ASSETS/(name + ('.jpg' if name in JPEG_SWATCHES else '.png'))),check_existing=True)
        tex.image.colorspace_settings.name='sRGB' if color else 'Non-Color'
        tex.extension='REPEAT' if tiled else 'EXTEND'
        self.link(vector,tex.inputs[0])
        return tex.outputs['Color']

    def ramp(self,channel,lo,hi,label):
        ramp=self.node('ShaderNodeValToRGB',label)
        for stop,value in zip(ramp.color_ramp.elements,(lo,hi)):
            stop.color=(*value,1)
        self.link(channel,ramp.inputs[0])
        return ramp.outputs[0]

    def pigment(self,channel,rgb,contrast):
        scale=lambda k:tuple(max(0,c*k) for c in rgb)
        tint=self.ramp(channel,scale(1-contrast),scale(1+contrast),'Pigment variation')
        self.link(tint,self.bsdf.inputs['Base Color'])

    def finish(self,height,rough,distance,normal=None):
        gloss=self.ramp(height,(rough+.045,)*3,(rough-.045,)*3,'Surface roughness')
        self.link(gloss,self.bsdf.inputs['Roughness'])
        bump=self.node('ShaderNodeBump','Local surface relief')
        bump.inputs['Distance'].default_value=distance
        self.link(height,bump.inputs['Height'])
        if normal:
            self.link(normal,bump.inputs['Normal'])
        self.link(bump.outputs[0],self.bsdf.inputs['Normal'])
        return bump.outputs[0]


def apply(groups,duvet_crinkle=True,layer="dirt"):
    weathered=layer in ("dirt","camera")
    for group in groups.values():
        for obj in group.objects:
            mats={m.name for m in obj.data.materials if m}
            if mats.intersection(WOOD) or mats.intersection(CLOTH) or obj.name in ('Floor','Diffuser') or any('leather' in m for m in mats):
                metric_uv(obj)
    if 'rack' in groups:
        plinth_wear(next(o for o in groups['rack'].objects if o.name=='Weighted plinth'))
    if 'envelope' in groups:
        # Two distinct painted surfaces meet at the inside corner. The bed
        # wall is the warmer grey in the face-on photographic samples.
        wall=bpy.data.materials['Warm plaster'].copy()
        wall.name='Bed wall paint'
        wall.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.59,.56,.55,1)
        wall.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.89
        for obj in groups['envelope'].objects:
            if obj.name in ('Far bed wall','Near bed wall','Under panel','Over panel','Exterior plaster skin'):
                obj.data.materials[0]=wall
    for mat in list(bpy.data.materials):
        if not mat.node_tree or not mat.node_tree.nodes.get('Principled BSDF'):
            continue
        s=Surface(mat)
        name=mat.name
        bs=s.bsdf.inputs
        if name in WOOD or name=='Rack plinth walnut':
            tile,rgb,rough,dimensions,contrast=WOOD.get(name,WOOD['Study / Oiled walnut'])
            h=s.texture(tile,dimensions)
            if name in ('Study / Oiled walnut','Rack plinth walnut'):
                curve=s.node('ShaderNodeMapRange','Open the measured grain range')
                curve.inputs['From Min'].default_value=.22
                curve.inputs['From Max'].default_value=.78
                s.link(h,curve.inputs['Value'])
                h=curve.outputs[0]
                bs['Specular IOR Level'].default_value=.25
            s.pigment(h,rgb,contrast)
            s.finish(h,rough,.00014)
            if name=='Drawer walnut veneer':
                # A slight value drift spans each veneer leaf. Local height
                # keeps the measured two-level change attached to the board.
                coords=s.node('ShaderNodeTexCoord','Drawer bounds')
                xyz=s.node('ShaderNodeSeparateXYZ','Height on drawer front')
                s.link(coords.outputs['Generated'],xyz.inputs[0])
                value=s.node('ShaderNodeMapRange','Veneer value along the leaf')
                value.inputs['To Min'].default_value=1.04
                value.inputs['To Max'].default_value=.96
                s.link(xyz.outputs['Z'],value.inputs['Value'])
                tint=s.node('ShaderNodeVectorMath','Modulate drawer pigment')
                tint.operation='SCALE'
                s.link(bs['Base Color'].links[0].from_socket,tint.inputs[0])
                s.link(value.outputs[0],tint.inputs['Scale'])
                s.link(tint.outputs[0],bs['Base Color'])
            if name=='Seating · walnut veneer':
                bs['Specular IOR Level'].default_value=.20
            if name=='Study / Desktop walnut':
                # The lower few millimetres of the slab meet the dark rim below.
                coords=s.node('ShaderNodeTexCoord','Local slab bounds')
                xyz=s.node('ShaderNodeSeparateXYZ','Height through veneer')
                s.link(coords.outputs['Generated'],xyz.inputs[0])
                edge=s.node('ShaderNodeMapRange','Transition at lower edge of slab')
                edge.inputs['From Min'].default_value=.36
                edge.inputs['From Max'].default_value=.41
                s.link(xyz.outputs['Z'],edge.inputs['Value'])
                mix=s.node('ShaderNodeMixRGB','Walnut face above the rim')
                mix.inputs[1].default_value=(.002,.0014,.001,1)
                s.link(bs['Base Color'].links[0].from_socket,mix.inputs[2])
                s.link(edge.outputs[0],mix.inputs[0])
                s.link(mix.outputs[0],bs['Base Color'])
                finish=s.ramp(edge.outputs[0],(.045,)*3,(.25,)*3,'Matte band and finished top')
                s.link(finish,bs['Specular IOR Level'])
            if name=='Rack plinth walnut' and weathered:
                scuff=s.texture('plinth_scuff',uv='Lacquer abrasion',tiled=False)
                mix=s.node('ShaderNodeMixRGB','Abraded finish at the front rim')
                s.link(bs['Base Color'].links[0].from_socket,mix.inputs[1])
                mix.inputs[2].default_value=(.54,.43,.36,1)
                s.link(scuff,mix.inputs[0])
                s.link(mix.outputs[0],bs['Base Color'])
            bs['Coat Weight'].default_value=0 if name=='Study / Desktop walnut' else .07
            bs['Coat Roughness'].default_value=rough+.04
        elif name=='Study / Desktop edge band':
            bs['Specular IOR Level'].default_value=.045
        elif name in CLOTH:
            tile,rgb,dimensions,contrast=CLOTH[name]
            h=s.texture(tile,dimensions)
            s.pigment(h,rgb,contrast)
            pillow=name=='Charcoal pillow ticking'
            bs['Sheen Weight'].default_value=.045 if pillow else .18
            bs['Specular IOR Level'].default_value=.12 if pillow else .26
            normal=s.finish(h,.92 if pillow else .84,.00055 if tile=='boucle' else .00032)
            if 'duvet' in name and duvet_crinkle:
                relief=s.texture('duvet_crinkle',uv='Blanket pattern',tiled=False)
                s.finish(relief,.83,.0135,normal)
        elif name in ('Seating · black leather','Seating · leather welt'):
            h=s.texture('leather',(0.0280889,0.025375))
            s.pigment(h,(.010,.009,.011),.31)
            s.finish(h,.42,.00018)
            bs['Specular IOR Level'].default_value=.24
            bs['Coat Weight'].default_value=.085
            bs['Coat Roughness'].default_value=.34
        elif name in PAINT:
            rgb,rough=PAINT[name]
            bs['Base Color'].default_value=(*rgb,1)
            bs['Roughness'].default_value=rough
            if name=='Warm grey floor' and weathered:
                h=s.texture('floor_marks',tiled=False)
                s.pigment(h,rgb,.77)
                s.finish(h,rough,.00036)
            if name=='Wine lamp pedestal':
                bs['Specular IOR Level'].default_value=.13
            if name in ('Study / Brushed brass','Seating · brushed edge'):
                bs['Metallic'].default_value=.94
                bs['Anisotropic'].default_value=.35
        elif name in ('Study / Cream overshirt','Study / Folded cotton bands','Study / Felled yoke seam'):
            for node in s.tree.nodes:
                if node.type=='VALTORGB':
                    for stop in node.color_ramp.elements:
                        stop.color=(*(v*k for v,k in zip(stop.color,(.69,.72,.79))),1)
        elif name in ('Study / Grey cardigan','Study / Cardigan rib bands'):
            for node in s.tree.nodes:
                if node.type=='VALTORGB':
                    for stop in node.color_ramp.elements:
                        stop.color=(*(min(1,v*k) for v,k in zip(stop.color,(1.23,1.21,1.25))),1)
        elif name=='Amber ribbed glass':
            bs['Base Color'].default_value=(.76,.43,.21,1)
            bs['Transmission Weight'].default_value=.97
            bs['Roughness'].default_value=.105
            bs['IOR'].default_value=1.49
        elif name=='Blue opal diffuser':
            h=s.texture('opal',color=True,tiled=False)
            s.link(h,bs['Emission Color'])
            bs['Base Color'].default_value=(.046,.061,.08,1)
            bs['Roughness'].default_value=.68
        elif name=='Frosted ceiling field':
            bs['Emission Color'].default_value=(1,.965,.92,1)

    if layer in ('base','light'):
        for mat in bpy.data.materials:
            if not mat.node_tree:continue
            tree=mat.node_tree
            shader=tree.nodes.get('Principled BSDF')
            if shader is None:continue
            if layer=='base':
                ink=tree.nodes.new('ShaderNodeEmission')
                ink.label='Unlit diffuse reflectance'
                channel=shader.inputs['Emission Color' if mat.name=='Blue opal diffuser' else 'Base Color']
                if channel.is_linked:
                    tree.links.new(channel.links[0].from_socket,ink.inputs['Color'])
                else:
                    ink.inputs['Color'].default_value=channel.default_value
                output=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
                tree.links.new(ink.outputs[0],output.inputs['Surface'])
            else:
                for channel in ('Metallic','Coat Weight','Specular IOR Level','Transmission Weight','Sheen Weight'):
                    socket=shader.inputs[channel]
                    for link in list(socket.links):
                        tree.links.remove(link)
                    socket.default_value=0
