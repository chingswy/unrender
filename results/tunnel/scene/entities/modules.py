"""Door sets, marker boxes, kerb inserts and suspended ceiling equipment."""
import json
import bpy
import numpy as np
from materials import DATA, material, multiply, mineral
from unrender.geometry.solids import repeat
from .mesh import Batch, START, END
from . import tunnel


def wall_set(g, a, side, x, direction, aperture):
    y0,y1,z0,z1,key = aperture
    left = key=='left_door'
    cabinet = key=='cabinet'
    w,h = y1-y0,z1-z0
    prefix = {'left_door':'Left access','right_door':'Service door','cabinet':'Hose cabinet'}[key]

    def plate(name,mat,d0,d1,u0,u1,v0,v1):
        g.box(prefix+' '+name,mat,*sorted((x+direction*d0,x+direction*d1)),
              y0+u0,y0+u1,z0+v0,z0+v1)

    # Set the reveal in the wall thickness. Four separate returns leave the aperture open.
    depth = .43 if left else (.095 if cabinet else .11)
    jamb = .075 if left else .035
    for u in (0,w-jamb):
        plate('jamb','edge',-depth,.009,u,u+jamb,0,h)
    for z in (0,h-jamb):
        plate('sill and lintel','edge',-depth,.009,jamb,w-jamb,z,z+jamb)
    inset = .37 if left else (.017 if cabinet else .032)
    plate('frame seal','reveal',-inset-.025,-inset,jamb,w-jamb,jamb,h-jamb)
    mid=w/2
    if cabinet:
        for u0,u1 in [(jamb+.006,mid-.006),(mid+.006,w-jamb-.006)]:
            plate('folded leaf','cabinet',-inset,-.003,u0,u1,jamb+.007,h-jamb-.007)
            plate('inspection pane rim','edge',-.003,.006,u0+.049,u1-.049,h*.49,h-.085)
            plate('inspection pane','smoked glass',.006,.009,u0+.066,u1-.066,h*.49+.018,h-.103)
        plate('turn latch','metal',.002,.024,mid+.035,mid+.080,h*.47,h*.54)
        plate('equipment label','panel upper',.002,.006,w*.22,w*.40,h*.30,h*.347)
    else:
        for u0,u1 in [(jamb+.009,mid-.005),(mid+.005,w-jamb-.009)]:
            plate('metal leaf','door' if not left else 'reveal',-inset-.004,-inset+.009,
                  u0,u1,jamb+.003,h-jamb-.008)
        for u in (jamb+.025,w-jamb-.025):
            for z in (.19,h*.48,h-.22):
                plate('hinge knuckles','metal',-inset+.010,-inset+.037,u-.014,u+.014,z-.046,z+.046)
        u = mid-.095
        plate('lock backplate','edge',-inset+.009,-inset+.025,u-.037,u+.037,.91,1.07)
        plate('lever neck','metal',-inset+.025,-inset+.085,u-.013,u+.013,.986,1.016)
        plate('lever','metal',-inset+.066,-inset+.092,u-.14,u+.016,.986,1.012)
        if not left:
            for u in (w*.26,w*.68):
                plate('inspection label','panel upper',-inset+.010,-inset+.014,u,u+.10,h*.77,h*.82)
            for z in (.13,.163,.196,.229):
                plate('lower vent slots','edge',-inset+.010,-inset+.013,w*.54,w*.75,z,z+.012)
    if not left and not (cabinet and abs(y0-a["cabinet"]["near"]) < .001):
        plaque_w,plaque_h=(.39,.115) if cabinet else (.30,.16)
        plate('identification plaque','edge',0,.014,mid-plaque_w/2,mid+plaque_w/2,h+.044,h+.044+plaque_h)
        plate('plaque inset','panel upper',.014,.019,mid-plaque_w*.42,mid+plaque_w*.42,h+.061,h+.028+plaque_h)
        plate('plaque mark','cabinet',.019,.021,mid-.045,mid+.045,h+.084,h+.101)
    if key=='right_door':
        plate('wall call point','edge',0,.035,-.58,-.40,.96,1.12)
        plate('call button','door',.035,.053,-.53,-.45,1.00,1.08)


def kerb_lights(g,a):
    lo,hi=tunnel.START,tunnel.END
    f=a['right_lamps']
    x,z=f['x'],f['z']
    for y in repeat(f['first']-.12,f['pitch'],lo,hi):
        def bar(name,mat,d0,d1,u0,u1,v0,v1):
            g.box(name,mat,x+d0,x+d1,y+u0,y+u1,z+v0,z+v1)
        bar('Recessed luminaire backbox','reveal',.039,.052,-.173,.173,-.063,.063)
        for u in (-.176,.129):
            bar('Kerb lamp end castings','metal',-.012,.047,u,u+.047,-.067,.067)
        for v in (-.067,.040):
            bar('Kerb lamp bezel','metal',-.014,.043,-.130,.130,v,v+.027)
        if abs(y)<220:
            for u in (-.151,.151):
                g.rod('Kerb bezel screw seats','edge',(x-.013,y+u,z),(x-.012,y+u,z),.013,16)
                g.rod('Kerb bezel fasteners','brushed',(x-.014,y+u,z),(x-.013,y+u,z),.008,6)
        bar('Lens gasket','rubber',.009,.027,-.129,.129,-.040,.040)
        # Diffuser wraps the approaching end, keeping the lens visible at a grazing angle.
        g.prism_x('Kerb lamp optic','edge' if 0<y<18 else 'white lamp',x-.026,x+.010,
                  [(y-.098,z-.034),(y+.082,z-.034),(y+.099,z-.023),
                   (y+.099,z+.023),(y+.082,z+.034),(y-.098,z+.034)])
    if 'curb_profile' in a:
        # The pocket, lens, bezel and fasteners share the concrete face batter.
        for (name, _), (verts, _) in g.parts.items():
            if name.startswith(('Kerb lamp', 'Kerb bezel', 'Recessed luminaire', 'Lens gasket')):
                for i, (xx, yy, zz) in enumerate(verts):
                    # The closest inactive unit has an almost flush, chalked bezel.
                    depth = xx-x-g.shift(yy)
                    if 0 < yy < 18 and depth < 0:
                        xx -= .85*depth
                    verts[i] = (xx+a['curb_profile']['batter_dx_dz']*(zz-z), yy, zz)
    f=a['left_studs']
    x,z=f['x'],f['z']
    for y in repeat(f['first'],f['pitch'],lo,hi):
        g.box('Stud anchors','edge',x-.005,x+.018,y-.115,y+.115,z-.051,z+.051)
        g.span('Stud cast hoods','metal',y-.091,y+.091,[(x+.015,z-.041),(x+.067,z-.031),
               (x+.067,z+.024),(x+.039,z+.044),(x+.015,z+.044)])
        g.box('Amber facing traffic','amber',x+.021,x+.062,y-.095,y-.091,z-.030,z+.031)
        g.box('Amber side return','amber',x+.066,x+.070,y-.087,y+.066,z-.024,z+.020)


def overhead(g,a):
    lo,hi=tunnel.START,tunnel.END
    for j,f in enumerate(a['led'],1):
        x,z,L,w=f['x'],f['z'],f['length'],f['width']
        g.box(f'Row {j} conduit','slab',x-.028,x+.028,lo,hi,z+.082,z+.111)
        for y in repeat(f['first'],f['pitch'],lo,hi):
            for station in (y-.33*L,y+.33*L):
                g.box(f'Row {j} mounting feet','edge',x-.092,x+.092,station-.042,station+.042,z+.068,z+.120)
            g.span(f'Row {j} folded housings','edge',y-L/2-.027,y+L/2+.027,[
                (x-w*.65,z+.012),(x-w*.53,z+.003),(x+w*.53,z+.003),(x+w*.65,z+.012),
                (x+w*.57,z+.059),(x+w*.36,z+.078),(x-w*.36,z+.078),(x-w*.57,z+.059)])
            g.span(f'Row {j} opal diffusers','white lamp',y-L/2,y+L/2,[
                (x-w*.50,z+.009),(x-w*.47,z+.001),(x-w*.34,z-.003),
                (x+w*.34,z-.003),(x+w*.47,z+.001),(x+w*.50,z+.009)])
    sx,lip=a['section']['step_x'],a['section']['step_lip']
    for y in repeat(1.4,4.62,lo,hi):
        g.box('Channel support cleats','fascia',sx-.130,sx+.008,y-.026,y+.026,lip+.082,lip+.104)
    sig=a['signals']
    for y in repeat(sig['y'],sig['repeat'],lo,hi):
        for index, x in enumerate(sig['x']):
            z=sig['z']
            for name,mat,half,ystart,yend,bot,top in [
                ('Anchor plates','edge',.102,.035,.178,z+.695,a['section']['ceiling']),
                ('Hanger tubes','slab',.035,.072,.142,z+.375,z+.702),
                ('Hanger crossheads','edge',.145,.052,.157,z+.364,z+.407),
                ('Signal enclosures','edge',.38,0,.185,z-.38,z+.38),
                ('Signal face gaskets','rubber',.352,-.009,0,z-.350,z+.350),
                ('Signal faceplates','fascia',.336,-.013,-.009,z-.334,z+.334),
                ('Signal rain lips','reveal',.385,-.068,.192,z+.357,z+.380)]:
                g.box(name,mat,x-half,x+half,y+ystart,y+yend,bot,top)
            if 'signal_aperture' in a:
                aperture = a['signal_aperture']
                ox, oz = aperture['centre_offsets_xz'][index]
                for key, name, mat, front, back in [
                    ('rim','Green down arrow lenses','green',-.023,-.014),
                    ('core','Arrow emitting cores','arrow core',-.025,-.023),
                ]:
                    scale = aperture['scale'][index]
                    outline = [(x+ox+scale*dx, z+oz+scale*dz) for dx,dz in aperture[key]]
                    g.span(name,mat,y+front,y+back,outline)
                continue
            arrow=[(-.049,.242),(.049,.242),(.049,-.047),(.204,.104),(.246,.062),
                   (.246,.013),(0,-.231),(-.246,.013),(-.246,.062),(-.204,.104),(-.049,-.047)]
            g.span('Green down arrow lenses','green',y-.023,y-.014,[(x+dx,z+dz) for dx,dz in arrow][::-1])
            g.span('Arrow emitting cores','arrow core',y-.025,y-.023,
                   [(x+.83*dx,z+.83*dz) for dx,dz in arrow][::-1])


def markers(g,a):
    lo,hi=tunnel.START,tunnel.END
    tags=a['right_tags']
    more=[(tags[-1][0],y,3.619) for y in repeat(tags[-1][1]+48,48,max(lo,tags[-1][1]+1),hi)]
    for x,y,z in [*tags,*more,*[(-8.36,y,4.106) for y in repeat(58.4,118,lo,hi)]]:
        if not lo<=y<=hi:
            continue
        is_right=x>0
        wall=a['section']['right_wall' if is_right else 'left_wall']
        # Right boxes hang below the stepped soffit, left boxes cantilever from the wall.
        if is_right:
            section=a['section']
            underside=section['step_lip']+(section['right_levels'][-1]-section['step_lip'])*(x-section['step_x'])/(wall-section['step_x'])
            g.box('Marker suspension tab','edge',x-.024,x+.024,y+.032,y+.070,z+.155,max(z+.168,underside+.004))
        else:
            g.box('Wall marker support','edge',*sorted((wall,x)),y+.032,y+.075,z+.128,z+.159)
        g.box('Marker perimeter','edge',x-.106,x+.106,y,y+.088,z-.165,z+.165)
        g.box('Turquoise sign surround','tag',x-.096,x+.096,y-.007,y,z-.153,z+.153)
        g.box('White sign field','sign white',x-.076,x+.076,y-.010,y-.007,z-.115,z+.115)
        glyph=[(-.025,-.075),(.018,-.075),(.021,.019),(.012,.032),(.006,.039),(.011,.050),
               (.042,.065),(.039,.073),(.004,.065),(-.014,.059),(-.021,.039),(-.028,.016)]
        g.span('Extinguisher pictogram','rubber',y-.013,y-.010,[(x+dx,z+dz) for dx,dz in glyph])
    x=a['section']['left_wall']
    for first in (48.3,73.6):
        for y in repeat(first,tunnel.DOOR_REPEAT,lo,hi):
            g.box('Low wall location plates','edge',x,x+.026,y-.115,y+.115,.89,1.10)
            g.box('Low wall luminous insert','tag',x+.026,x+.030,y-.091,y+.091,.92,1.074)


def build(ctx):
    a,coll,m=ctx
    g=Batch(a)
    for side,x,direction in [('Right',a['section']['right_wall'],-1),('Left',a['section']['left_wall'],1)]:
        for aperture in tunnel.openings(a,side,tunnel.START,tunnel.END):
            wall_set(g,a,side,x,direction,aperture)
    kerb_lights(g,a)
    overhead(g,a)
    markers(g,a)
    objects = g.finish(coll,m)
    if 'signal_aperture' in a:
        sig = a['signals']
        for obj in objects:
            if obj.name not in ('Green down arrow lenses', 'Arrow emitting cores'):
                continue
            axis = obj.data.attributes.new('signal_optical_axis', 'FLOAT_VECTOR', 'POINT')
            uv = obj.data.attributes.new('signal_lens_uv', 'FLOAT_VECTOR', 'POINT')
            # Adding an attribute may reallocate Blender's layer storage.
            axis = obj.data.attributes['signal_optical_axis']
            low, high = a['signal_aperture']['lens_range_m']
            for i, vertex in enumerate(obj.data.vertices):
                x, y, _ = vertex.co
                lateral = x-g.shift(y)
                lamp_x = min(sig['x'], key=lambda centre: abs(lateral-centre))
                index = sig['x'].index(lamp_x)
                offset_x, offset_z = a['signal_aperture']['centre_offsets_xz'][index]
                scale = a['signal_aperture']['scale'][index]
                u = ((lateral-lamp_x-offset_x)/scale-low)/(high-low)
                v = ((vertex.co.z-sig['z']-offset_z)/scale-low)/(high-low)
                uv.data[i].vector = (u,v,0)
                direction = (-lamp_x, -sig['y'], a['camera_height']-sig['z'])
                length = sum(v*v for v in direction)**.5
                axis.data[i].vector = tuple(v/length for v in direction)
    return objects


def flat_band(layout, modules, mats):
    """A shallow, pale carrier above the central row catches its upper rim spill."""
    x=layout['led'][0]['x']
    z=layout['section']['ceiling']
    g=Batch(layout)
    g.span('Central LED / splayed mounting strip','mount strip',START,END,
           [(x-.60,z+.002),(x-.60,z-.006),(x-.12,z-.050),(x+.12,z-.050),
            (x+.60,z-.006),(x+.60,z+.002)])
    mats['mount strip']=mineral('Sprayed grey LED carrier',(.056,.052,.061),.87,True)
    g.finish(modules,mats)
    housing=bpy.data.objects['Row 1 folded housings']
    rim=housing.data.materials[1].copy()
    rim.name='Central row / upper rim spill'
    rim.node_tree.nodes['Emission'].inputs['Strength'].default_value=22.
    housing.data.materials[1]=rim


def near_apertures():
    fits = json.loads((DATA/"led-ends.json").read_text())
    for row in (1,2):
        mesh = bpy.data.objects[f"Row {row} opal diffusers"].data
        xyz = np.empty((len(mesh.vertices),3),dtype="f")
        mesh.vertices.foreach_get("co",xyz.ravel())
        original = xyz[:,1].copy()
        value = np.ones(len(original),dtype="f")
        for lens in (f for f in fits if f["row"]==row):
            station = lens["station"]
            d = original-station
            part = abs(d)<.9
            xyz[part,1] = station+d[part]*lens["length_scale"]+lens["shift_m"]
            value[part] = 1/lens["length_scale"]
        mesh.vertices.foreach_set("co",xyz.ravel())
        mesh.update()
        power = mesh.attributes.new("Opal power per unit length","FLOAT","POINT")
        power.data.foreach_set("value",value)
        mat = mesh.materials[0]
        tree = mat.node_tree
        attr = tree.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = power.name
        # The end returns limit grazing emission. Electrical flux on the road
        # is distributed across the remaining opal area at steeper angles.
        xyz_node = tree.nodes.new("ShaderNodeSeparateXYZ")
        tree.links.new(tree.nodes.new("ShaderNodeNewGeometry").outputs["Incoming"],xyz_node.inputs[0])
        mix = tree.nodes.new("ShaderNodeMapRange")
        mix.inputs["From Min"].default_value=.30
        mix.inputs["From Max"].default_value=.70
        mix.inputs["To Min"].default_value=1
        tree.links.new(xyz_node.outputs["Z"],mix.inputs[0])
        tree.links.new(attr.outputs["Fac"],mix.inputs["To Max"])
        multiply(mat,tree.nodes["Emission"].inputs["Strength"],mix.outputs[0])


def service_bay_trim(layout):
    cabinet = layout["cabinet"]
    # Two field-cut panel ends above the opening are independent of the normal
    # stock joints already present along the tunnel. The thin projecting trim
    # catches and occludes illumination in every camera.
    batch = Batch(layout)
    top = layout['section']['right_levels'][-1]-.012
    for station,bottom in [(cabinet['far'],cabinet['top']),
                           (layout['right_door']['near'],layout['right_door']['top'])]:
        for lo,hi in [(bottom,2.675),(2.693,top)]:
            batch.loft('Service bay / pressed vertical panel end','gasket',[
                [(x,station+dy,z) for x,dy in [(2.550,-.026),(2.546,-.013),(2.544,0),
                                                 (2.548,.014),(2.553,.026),(2.553,-.026)]]
                for z in (lo,hi)])
    gasket = bpy.data.materials.new('Rolled service-bay joint')
    gasket.diffuse_color = (.16,.155,.133,1)
    gasket.use_nodes=True
    bsdf=gasket.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value=gasket.diffuse_color
    bsdf.inputs['Roughness'].default_value=.56
    batch.finish(bpy.data.collections['modules'],{'gasket':gasket})


def service_hardware(layout):
    window=bpy.data.objects["Hose cabinet inspection pane"]
    mat=window.data.materials[0].copy()
    mat.name="Hose cabinet / scuffed glazing"
    window.data.materials[0]=mat
    p=mat.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value=(.123,.115,.100,1)
    p.inputs["Roughness"].default_value=.24
    label=bpy.data.objects["Hose cabinet equipment label"]
    label.data.materials[0]=material("Turquoise sign surround")
    # The two rectangular stampings and dark lever catch visible on the service leaf.
    g=Batch(layout)
    y=layout["right_door"]["near"]
    z=layout["right_door"]["bottom"]
    for offset in (.43,1.28):
        g.box("Service door / worn identification patch","plate",2.558,2.562,y+offset,y+offset+.20,z+1.34,z+1.46)
    g.finish(bpy.data.collections["modules"],{"plate":bpy.data.materials["brushed"]})


def left_fixture_positions(layout):
    fits = json.loads((DATA/'final-left-led-positions.json').read_text())
    row = layout['led'][1]
    for part in ('mounting feet','folded housings','opal diffusers'):
        mesh = bpy.data.objects['Row 2 '+part].data
        xyz = np.empty((len(mesh.vertices),3),dtype='f')
        mesh.vertices.foreach_get('co',xyz.ravel())
        stations = np.rint((xyz[:,1]-row['first'])/row['pitch'])
        for fit in fits:
            k = round((fit['station_m']-row['first'])/row['pitch'])
            xyz[stations==k,:2] += fit['shift_xy_m']
        mesh.vertices.foreach_set('co',xyz.ravel())
        mesh.update()
