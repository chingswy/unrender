"""The moving phone and its tilted, thin, dirt-bearing windshield."""
import json
import math

from unrender.core.objects import mesh_object

import bpy

from materials import ASSETS, DATA
FPS = 24
PHOTO_FRAME = 2
FILM_GAIN = .34


def glass(clear_spot=False):
    mat = bpy.data.materials.new('Windshield | thin glazing, dried drops and wipe')
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()

    def node(kind, label, pos):
        n = tree.nodes.new(kind)
        n.label, n.location = label, pos
        return n

    density = node('ShaderNodeTexImage', 'Dried water marks and dust', (-810, -140))
    density.image = bpy.data.images.load(str(ASSETS / 'windshield-dust.png'), check_existing=True)
    density.image.colorspace_settings.name = 'Non-Color'
    density.extension = 'EXTEND'
    uv = node('ShaderNodeTexCoord', 'Glass UV', (-1030,-140))
    tree.links.new(uv.outputs['UV'], density.inputs['Vector'])
    strength = node('ShaderNodeMath', 'Uniform film + dried deposits', (-560,-140))
    strength.operation = 'MULTIPLY_ADD'
    tree.links.new(density.outputs['Color'],strength.inputs[0])
    # The larger mud deposit absorbs the beam. Water rings on the rest of the glass scatter it.
    distance = node('ShaderNodeVectorMath', 'Mud spot radius on the windshield', (-1030, -530))
    distance.operation = 'DISTANCE'
    tree.links.new(uv.outputs['UV'], distance.inputs[0])
    distance.inputs[1].default_value = (.154, .858, 0)
    edge = node('ShaderNodeMapRange', 'Soft boundary of the dried spot', (-800, -530))
    edge.interpolation_type = 'SMOOTHSTEP'
    edge.inputs['From Min'].default_value = .022
    edge.inputs['From Max'].default_value = .057
    tree.links.new(distance.outputs['Value'], edge.inputs[0])
    scattering = node('ShaderNodeMath', 'Water film outside mud', (-610, -400))
    scattering.operation = 'MULTIPLY'
    scattering.inputs[1].default_value = FILM_GAIN
    tree.links.new(edge.outputs[0], scattering.inputs[0])
    tree.links.new(scattering.outputs[0], strength.inputs[1])
    strength.inputs[2].default_value = .0009

    # A thin parallel pane transmits undeviated rays. Keep the reflected lobe
    # separate from forward/back scatter off the residue on the real surface.
    clear = node('ShaderNodeBsdfTransparent','Direct transmission',(-530,400))
    clear.inputs['Color'].default_value=(.995,.996,.995,1)
    reflect = node('ShaderNodeBsdfGlossy','Microfacet reflection',(-530,220))
    reflect.inputs['Roughness'].default_value=.12
    fresnel = node('ShaderNodeFresnel','Coated inner surface',(-540,600))
    fresnel.inputs['IOR'].default_value=1.15
    pane = node('ShaderNodeMixShader','Thin glass',(-260,400))
    tree.links.new(fresnel.outputs[0],pane.inputs[0])
    tree.links.new(clear.outputs[0],pane.inputs[1])
    tree.links.new(reflect.outputs[0],pane.inputs[2])
    forward = node('ShaderNodeBsdfTranslucent','Practical light through film',(-540,-400))
    back = node('ShaderNodeBsdfDiffuse','Light reflected by residue',(-540,-560))
    for n in (back, forward):
        n.inputs['Color'].default_value=(.82,.92,1.0,1)
    scatter = node('ShaderNodeMixShader','Two-sided dirt',(-250,-380))
    scatter.inputs[0].default_value=.26
    tree.links.new(forward.outputs[0],scatter.inputs[1])
    tree.links.new(back.outputs[0],scatter.inputs[2])
    surface = node('ShaderNodeMixShader','Coverage', (10,220))
    tree.links.new(strength.outputs[0],surface.inputs[0])
    tree.links.new(pane.outputs[0],surface.inputs[1])
    tree.links.new(scatter.outputs[0],surface.inputs[2])
    out = node('ShaderNodeOutputMaterial','Pane surface',(240,220))
    tree.links.new(surface.outputs[0],out.inputs['Surface'])
    if not clear_spot:
        absorb = node('ShaderNodeBsdfTransparent','Opaque residue / absorbed fraction',(30,-140))
        absorb.inputs[0].default_value = (0,0,0,1)
        mix = node('ShaderNodeMixShader','Neutral transmission through dried blotch',(320,170))
        trans = node('ShaderNodeMath','Absorption by dried minerals',(-270,-720))
        trans.operation = 'MULTIPLY_ADD'
        tree.links.new(edge.outputs[0], trans.inputs[0])
        trans.inputs[1].default_value = .54
        trans.inputs[2].default_value = .46
        tree.links.new(trans.outputs[0], mix.inputs[0])
        tree.links.new(absorb.outputs[0],mix.inputs[1])
        tree.links.new(surface.outputs[0],mix.inputs[2])
        tree.links.new(mix.outputs[0],out.inputs['Surface'])
    return mat


def build(camera, coll, clear_spot=False):
    # Intersect an overscanned camera ray grid with one plane. UVs register
    # the wiper sweep even on the tilted pane. Depth varies across its height.
    data = camera.data
    tan_x = .5 * data.sensor_width / data.lens
    vertices, uv, faces = [], [], []
    nx, ny = 24, 20
    for j in range(ny+1):
        v = -0.16 + 1.32*j/ny
        for i in range(nx+1):
            u = -0.16 + 1.32*i/nx
            dx, dy = (2*u-1)*tan_x, (2*v-1)*tan_x*.75
            distance = .55 / (1+dy*math.tan(math.radians(34)))
            vertices.append((distance*dx,distance*dy,-distance))
            uv.append((u,v))
            a = j*(nx+1)+i
            if i<nx and j<ny:
                faces.append((a,a+1,a+nx+2,a+nx+1))
    pane = mesh_object(coll, 'Windshield | interior pane', vertices, faces, mesh_name='Tilted windshield')
    mesh = pane.data
    layer=mesh.uv_layers.new(name='Windshield surface coordinates')
    for loop in mesh.loops:
        layer.data[loop.index].uv=uv[loop.vertex_index]
    pane.parent=camera
    pane.data.materials.append(glass(clear_spot))
    return pane


def phone_lens(data):
    data.sensor_width *= 5.96/data.lens
    data.lens=5.96
    data.dof.use_dof=True
    data.dof.aperture_fstop=1.6
    data.dof.focus_distance=71.26


def configure(scene, coll, *, clear_spot=False, count=6):
    from unrender.pipeline.outdoor import constant_travel
    fit=json.loads((DATA/'windshield-fit.json').read_text())
    scene.render.fps=FPS
    scene.render.use_motion_blur=True
    scene.render.motion_blur_shutter=FPS*fit['exposure_s']
    scene.render.motion_blur_position='CENTER'
    camera=scene.camera
    phone_lens(camera.data)
    build(camera,coll,clear_spot)
    rig=bpy.data.objects.new('Car | constant forward travel',None)
    coll.objects.link(rig)
    camera.parent=rig
    for lamp in scene.objects:
        if lamp.type=='LIGHT' and lamp.name.startswith('Camera vehicle / low beam'):
            lamp.parent=rig
    constant_travel(scene, rig, fit['speed_m_s'], count, first=PHOTO_FRAME)
