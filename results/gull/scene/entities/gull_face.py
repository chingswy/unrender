"""Facial feather tracts attached to the rounded cheek and orbital opening."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from unrender.geometry import feathers
from scene.entities.gull import H, xyz


def facial_feathers(col,trunk,shader):
    """Instance a closed, cambered facial vane on both sides of the head."""
    def surface(t,u):
        width = .5*feathers._ramp((.06,.73,1.,.96,.76,.055),t)
        return (u*width,t,.019*(1-abs(u))*width-.062*t*t), (0,0,1), .012

    def pearl(t,u):
        c = .76+.10*t+.055*(1-abs(u))
        return (c,c*.985,c*.960)

    source = feathers.closed_vane(col,'Orbital and loral vanes.R',surface,pearl,shader,spans=6)
    # All facial feathers share topology and material. Object colour supplies
    # the charcoal and pearl pigment of the tract at each attachment.
    tree = shader.node_tree
    socket = tree.nodes['Principled BSDF'].inputs['Base Color']
    pigment = socket.links[0].from_socket
    tint = tree.nodes.new('ShaderNodeVectorMath')
    tint.operation = 'MULTIPLY'
    info = tree.nodes.new('ShaderNodeObjectInfo')
    tree.links.new(info.outputs['Color'],tint.inputs[0])
    tree.links.new(pigment,tint.inputs[1])
    tree.links.new(tint.outputs[0],socket)

    skin = BVHTree.FromObject(trunk,bpy.context.evaluated_depsgraph_get())
    eye = col.objects['Eye.R'].parent.matrix_basis.translation/H
    rng = np.random.default_rng(28409)
    reflect = Matrix.Diagonal((-1,1,1,1))
    count = 0
    for j,z0 in enumerate(np.arange(.863,.982,.0060)):
        for y0 in np.arange(-.355,-.158,.0078):
            y = y0+.0039*(j%2)+rng.uniform(-.0018,.0018)
            z = z0+rng.uniform(-.0014,.0014)
            dy,dz = y-eye.y,z-eye.z
            if math.hypot(dy/.0145,dz/.0128)<1.08:
                continue
            p,n,_,_ = skin.ray_cast(xyz((.24,y,z)),(-1,0,0))
            if p is None or n.x<.38:
                continue
            ear = math.exp(-((y+.235)/.023)**2-((z-.902)/.020)**2)
            orbit = math.exp(-((dy+.005)/.027)**2-((dz+.002)/.016)**2)
            tract = max(ear,orbit)
            if tract<.045:
                continue
            # Winter auricular pigment sits aft and below the eye on each cheek.
            ear_ink = math.exp(-((y+.218)/.015)**2-((z-.899)/.024)**2)
            density = max(.95*ear_ink,.82*orbit)
            brightness = (1-.93*density)*rng.uniform(.965,1.015)
            flow = Vector((0,1,-.40-.48*math.tanh(dy/.034)))
            along = (flow-n*n.dot(flow)).normalized()
            axes = Matrix((along.cross(n),along,n)).transposed().to_4x4()
            scale = .38+.62*math.sqrt(tract)
            size = Matrix.Diagonal((H*.0072*scale,H*rng.uniform(.009,.016)*scale,H*.009,1))
            mount = Matrix.Translation(p-n*.000012) @ axes @ size
            for side in ('R','L'):
                obj = source if count==0 and side=='R' else source.copy()
                if obj != source:
                    col.objects.link(obj)
                obj.name = ('Orbital and loral vanes' if count==0 else f'Cheek vane {count:03}')+'.'+side
                obj.color = (brightness,brightness,brightness,1)
                obj.parent = trunk
                obj.matrix_basis = mount if side=='R' else reflect@mount
                obj['feather_count'] = 1
            count += 1


def socket_pigment(tree,trunk,eye,color):
    """Shade the feather bed underneath the small orbital vanes in trunk space."""
    nodes,link=tree.nodes,tree.links.new
    tex=nodes.new('ShaderNodeTexCoord')
    tex.object=trunk
    # Mirror the feather-scale mottling about the sagittal plane. The ear is
    # a narrow charcoal oval, and the crown carries a much lighter grey wash.
    folded=nodes.new('ShaderNodeVectorMath')
    folded.operation='ABSOLUTE'
    link(tex.outputs['Object'],folded.inputs[0])
    mottle=nodes.new('ShaderNodeTexNoise')
    mottle.inputs['Scale'].default_value=640
    mottle.inputs['Detail'].default_value=2
    link(folded.outputs[0],mottle.inputs['Vector'])
    charcoal=(.026,.027,.031,1)
    for label,y,z,ry,rz,opacity,tone in (
        ('Orbital shadow',eye.y-.014*H,eye.z+.003*H,.042,.020,.90,charcoal),
        ('Winter ear spot',-.215*H,.899*H,.025,.036,.99,(.013,.014,.017,1)),
        ('Winter crown',-.327*H,.970*H,.066,.029,.22,(.22,.24,.27,1)),
    ):
        sub=nodes.new('ShaderNodeVectorMath')
        sub.operation='SUBTRACT'
        link(tex.outputs['Object'],sub.inputs[0])
        sub.inputs[1].default_value=(0,y,z)
        metric=nodes.new('ShaderNodeVectorMath')
        metric.operation='MULTIPLY'
        link(sub.outputs[0],metric.inputs[0])
        metric.inputs[1].default_value=(0,1/(H*ry),1/(H*rz))
        length=nodes.new('ShaderNodeVectorMath')
        length.operation='LENGTH'
        link(metric.outputs[0],length.inputs[0])
        ramp=nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.interpolation='EASE'
        ramp.color_ramp.elements[0].color=(opacity,opacity,opacity,1)
        ramp.color_ramp.elements[1].color=(0,0,0,1)
        if label=='Winter ear spot':
            centre=ramp.color_ramp.elements.new(.43)
            centre.color=(.94,.94,.94,1)
        link(length.outputs['Value'],ramp.inputs[0])
        mix=nodes.new('ShaderNodeMixRGB')
        mask=ramp.outputs[0]
        if label=='Winter crown':
            grain=nodes.new('ShaderNodeMath')
            grain.operation='MULTIPLY_ADD'
            link(mottle.outputs['Fac'],grain.inputs[0])
            grain.inputs[1].default_value=.90
            grain.inputs[2].default_value=.31
            mod=nodes.new('ShaderNodeMath')
            mod.operation='MULTIPLY'
            link(mask,mod.inputs[0])
            link(grain.outputs[0],mod.inputs[1])
            mask=mod.outputs[0]
        mix.label=label
        link(mask,mix.inputs[0])
        link(color,mix.inputs[1])
        mix.inputs[2].default_value=tone
        color=mix.outputs[0]
    link(color,nodes['Principled BSDF'].inputs['Base Color'])


