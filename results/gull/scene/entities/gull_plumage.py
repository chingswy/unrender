"""Gull-specific tracts and coloration. All feathers are built from the shared feather module."""
import math
import bpy
from unrender.geometry import feathers
from scene.entities.gull import H


def matte(name, rgb, rough=.72):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    bs=m.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value=(*rgb,1.)
    bs.inputs['Roughness'].default_value=rough
    m.diffuse_color=(*rgb,1.)
    return m


def blend(a,b,f):
    f=max(0,min(1,f))
    return tuple(x*(1-f)+y*f for x,y in zip(a,b))


def dress(col,trunk):
    shader=feathers.material('Barbed vane pigment',barbs=79,contrast=.085,barb_sweep=.115)
    white=matte('Snow plumage',(.75,.735,.70))
    grey=matte('Underwing silver',(.305,.335,.372))
    horn=matte('Bill warm horn',(.44,.252,.155),.44)
    eye=matte('Eye umber',(.0032,.0022,.0020),.16)
    eye_bsdf=eye.node_tree.nodes['Principled BSDF']
    eye_bsdf.inputs['Specular IOR Level'].default_value=.21
    eye_bsdf.inputs['Coat Weight'].default_value=.19
    eye_bsdf.inputs['Coat Roughness'].default_value=.15
    legs=matte('Tarsus umber rose',(.35,.155,.105),.6)
    tree=legs.node_tree
    wave=tree.nodes.new('ShaderNodeTexWave')
    wave.wave_type='BANDS'
    wave.bands_direction='Z'
    wave.inputs['Scale'].default_value=12
    wave.inputs['Distortion'].default_value=1.8
    bump=tree.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.00008
    bump.inputs['Strength'].default_value=.21
    tree.links.new(wave.outputs['Fac'],bump.inputs['Height'])
    tree.links.new(bump.outputs['Normal'],tree.nodes['Principled BSDF'].inputs['Normal'])
    value=tree.nodes.new('ShaderNodeValToRGB')
    value.color_ramp.elements[0].color=(.20,.049,.030,1)
    value.color_ramp.elements[1].color=(.37,.115,.072,1)
    tree.links.new(wave.outputs['Fac'],value.inputs[0])
    tree.links.new(value.outputs[0],tree.nodes['Principled BSDF'].inputs['Base Color'])
    # Thin longitudinal keratin striae continue along both mandibles.
    htree=horn.node_tree
    uv=htree.nodes.new('ShaderNodeTexCoord')
    stretch=htree.nodes.new('ShaderNodeVectorMath');stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=(3100,160,2600)
    htree.links.new(uv.outputs['Object'],stretch.inputs[0])
    grain=htree.nodes.new('ShaderNodeTexNoise');grain.inputs['Scale'].default_value=1.
    htree.links.new(stretch.outputs[0],grain.inputs['Vector'])
    tone=htree.nodes.new('ShaderNodeValToRGB')
    tone.color_ramp.elements[0].color=(.31,.068,.024,1)
    tone.color_ramp.elements[1].color=(.82,.45,.25,1)
    htree.links.new(grain.outputs['Fac'],tone.inputs[0])
    htree.links.new(tone.outputs[0],htree.nodes['Principled BSDF'].inputs['Base Color'])
    rim=htree.nodes.new('ShaderNodeAttribute')
    rim.attribute_name='Tomial pigment'
    cutting_edge=htree.nodes.new('ShaderNodeMixRGB')
    htree.links.new(rim.outputs['Fac'],cutting_edge.inputs[0])
    htree.links.new(tone.outputs[0],cutting_edge.inputs[1])
    cutting_edge.inputs[2].default_value=(.028,.015,.014,1)
    culmen=htree.nodes.new('ShaderNodeAttribute')
    culmen.attribute_name='Culmen pigment'
    ridge_tone=htree.nodes.new('ShaderNodeMixRGB')
    htree.links.new(culmen.outputs['Fac'],ridge_tone.inputs[0])
    htree.links.new(cutting_edge.outputs[0],ridge_tone.inputs[1])
    ridge_tone.inputs[2].default_value=(.89,.64,.43,1)
    striae=htree.nodes.new('ShaderNodeBump')
    striae.inputs['Distance'].default_value=.000105
    striae.inputs['Strength'].default_value=.31
    htree.links.new(grain.outputs['Fac'],striae.inputs['Height'])
    htree.links.new(striae.outputs[0],htree.nodes['Principled BSDF'].inputs['Normal'])
    # The keratin darkens gradually into the nail on both jaws.
    axes=htree.nodes.new('ShaderNodeSeparateXYZ')
    htree.links.new(uv.outputs['Object'],axes.inputs[0])
    nail=htree.nodes.new('ShaderNodeMapRange')
    nail.interpolation_type='SMOOTHERSTEP'
    nail.inputs['From Min'].default_value=-.418*H
    nail.inputs['From Max'].default_value=-.379*H
    htree.links.new(axes.outputs['Y'],nail.inputs[0])
    blend_nail=htree.nodes.new('ShaderNodeMixRGB')
    blend_nail.inputs[1].default_value=(.038,.030,.032,1)
    htree.links.new(nail.outputs[0],blend_nail.inputs[0])
    htree.links.new(ridge_tone.outputs[0],blend_nail.inputs[2])
    htree.links.new(blend_nail.outputs[0],htree.nodes['Principled BSDF'].inputs['Base Color'])
    # The lower jaw has a richer orange cortex beneath the cutting rim.
    lower_horn=horn.copy()
    lower_horn.name='Lower bill amber horn'
    lower_tone=lower_horn.node_tree.nodes[tone.name].color_ramp
    lower_tone.elements[0].color=(.45,.133,.047,1)
    lower_tone.elements[1].color=(.85,.364,.155,1)
    horn_tip=matte('Black horn',(.049,.038,.031),.55)
    trunk.data.materials.append(white)
    for ob in list(col.objects):
        if ob.type!='MESH' or ob.data.materials:continue
        if ob.name in ('Bill','Mandible','Gape'):
            mat={'Bill':horn,'Mandible':lower_horn,'Gape':horn_tip}[ob.name]
        elif 'Eye' in ob.name or 'Nostril' in ob.name:
            mat=eye
        elif 'Orbital' in ob.name:
            mat=matte('Orbital umber',(.033,.025,.022))
        elif 'cuff' in ob.name:
            mat=white
        elif 'wing' in ob.name:
            mat=grey
        else:
            mat=legs
        ob.data.materials.append(mat)
        if 'forward toe' in ob.name or 'hind toe' in ob.name:
            ob.data.materials.append(horn_tip)
            reach=max(math.hypot(v.co.x,v.co.y) for v in ob.data.vertices)
            for face in ob.data.polygons:
                if math.hypot(face.center.x,face.center.y)>.89*reach:
                    face.material_index=1
    # Carry the auricular mark in the same point-color channel as the vane pigment.
    # Its soft boundary is interpolated through the head cage and its subdivision.
    skin=matte('Auricular and body plumage',(.8,.79,.75))
    tree=skin.node_tree
    pigment=tree.nodes.new('ShaderNodeVertexColor')
    pigment.layer_name='Plumage'
    tree.links.new(pigment.outputs['Color'],tree.nodes['Principled BSDF'].inputs['Base Color'])
    trunk.data.materials[0]=skin
    attr=trunk.data.color_attributes.new(name='Plumage',type='FLOAT_COLOR',domain='POINT')
    for v,item in zip(trunk.data.vertices,attr.data):
        x,y,z=v.co/H
        spot=math.exp(-((y+.233)/.038)**2-((z-.912)/.039)**2)*min(1,(abs(x)/.055)**2)
        eye_shadow=math.exp(-((y+.269)/.062)**2-((z-.934)/.025)**2)*min(1,(abs(x)/.05)**2)
        throat=min(1.,max(0.,(z-.65)/.18))
        pearl=blend((.668,.655,.624),(.86,.849,.823),throat)
        # The mantle carries its cool grey base continuously underneath the
        # scapulars and coverts. The throat and lower belly retain pearl down.
        shoulder = min(1,max(0,(.642-z)/.095))
        belly = min(1,max(0,(z-.22)/.115))
        boundary = -.25+.29*max(0.,min(1.,(.65-z)/.39))**1.65
        mantle = shoulder*belly*min(1,max(0,(y-boundary)/.10))
        pearl = blend(pearl,(.32,.35,.395),mantle)
        nape=math.exp(-((y+.147)/.033)**2-((z-.907)/.046)**2)
        pearl=blend(pearl,(.50,.505,.508),.33*nape)
        item.color=(*blend(pearl,(.115,.112,.108),.37*spot+.21*eye_shadow),1.)
    # Fine raised feather edges continue across the forehead and cheek.
    from scene.entities.gull_face import facial_feathers, socket_pigment
    socket_pigment(tree,trunk,col.objects['Eye.L'].parent.matrix_basis.translation,pigment.outputs[0])
    facial_feathers(col,trunk,shader)
    coords=tree.nodes.new('ShaderNodeTexCoord')
    down_noise=tree.nodes.new('ShaderNodeTexNoise')
    down_noise.inputs['Scale'].default_value=1750
    down_noise.inputs['Detail'].default_value=2.2
    tree.links.new(coords.outputs['Object'],down_noise.inputs['Vector'])
    ridge=tree.nodes.new('ShaderNodeBump')
    ridge.inputs['Distance'].default_value=.00017
    ridge.inputs['Strength'].default_value=.22
    tree.links.new(down_noise.outputs['Fac'],ridge.inputs['Height'])
    tree.links.new(ridge.outputs['Normal'],tree.nodes['Principled BSDF'].inputs['Normal'])
    from scene.entities.gull_margins import plumage
    plumage(col,trunk,shader)
    breast_contours(col,trunk,shader)


def breast_contours(col, trunk, shader):
    """Paired, close-laid feather tips over the throat, keel and lower breast."""
    masters = bpy.data.collections.new('Gull contour prototype')
    def surface(t,u):
        web = feathers._ramp((.05,.68,1.,.91,.62,.045),t)
        ridge = web*(.051*(1-abs(u))+.029*math.exp(-(u/.13)**2))
        return (.5*web*u,t,ridge+.035*t*t), (0,0,1), .021

    def pearl(t,u):
        c = .616+.122*t+.035*abs(u)
        return (c,c*.99,c*.969)

    master = feathers.closed_vane(masters,'Breast contour vane',surface,pearl,shader,spans=7,levels=0)
    master['vane_width'] = 1.
    def density(p,n):
        x,y,z=p/H
        if x<=0 or z<.17 or z>.892:
            return 0.
        # Leave the mantle and the folded-wing surface to their own tracts.
        throat = max(0.,min(1.,(.875-z)/.088))
        nape = max(0.,min(1.,(.825-z)/.090))
        taper = throat*(1-max(0.,n.y)*(1-nape))
        return taper*max(0.,min(1.,(-y-.005)/.18))*(.42+.58*max(0.,-n.y))

    def flow(p,n):
        x,y,z=p/H
        return (.18+max(0.,x)*1.2,.32+max(0.,.75-z)*1.8,-.96)

    groom,_ = feathers.contour(col,'Breast feather field.R',master,trunk,flow=flow,mask=density,
                               count=3600,length=(.0027,.0060),width=(.00058,.00135),
                               offset=-.00007,pitch=(.015,.074),seed=613)
    opposite=groom.copy()
    col.objects.link(opposite)
    opposite.name='Breast feather field.L'
    opposite.scale.x=-1
