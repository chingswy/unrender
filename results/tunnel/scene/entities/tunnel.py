"""Concrete shell, lined walls, pavement and recessed kerb castings."""
import json
import math
import bpy
import numpy as np
from materials import DATA, Finish, attenuated
from unrender.geometry.solids import repeat
from .mesh import Batch, START, END

PANEL_JOINT = .032
PAINT_WIDTH = .15
DOOR_REPEAT = 125.
KERB_POCKET_HALF = .175


def openings(layout, side, start, end):
    keys = ('right_door', 'cabinet') if side == 'Right' else ('left_door',)
    for key in keys:
        f = layout[key]
        width = f['far'] - f['near']
        for y in repeat(f['near'], DOOR_REPEAT, start-width, end):
            yield (y, y + width, f['bottom'], f['top'], key)


def cut_rect(rect, holes):
    """Split only the cladding intercepted by a reveal. Keep the jamb pieces."""
    pieces = [rect]
    for ya, yb, za, zb, _ in holes:
        result = []
        for y0, y1, z0, z1 in pieces:
            lo, hi = max(y0, ya), min(y1, yb)
            bot, top = max(z0, za), min(z1, zb)
            if lo >= hi or bot >= top:
                result.append((y0, y1, z0, z1))
                continue
            result.extend(p for p in [(y0, lo, z0, z1), (hi, y1, z0, z1),
                                       (lo, hi, z0, bot), (lo, hi, top, z1)]
                          if p[1]-p[0] > .0005 and p[3]-p[2] > .0005)
        pieces = result
    return pieces


def cladding(g, a, side, x, outward, levels):
    holes = list(openings(a, side, START, END))
    stock = [*repeat(*a['joints'], START, END)]
    if side == 'Right':
        survey = a['joint_stations']
        stock = [y for y in stock if y < survey[0]-1 or y > survey[-1]+1]
        stock.extend(y for y in survey if START < y < END)
    bounds = sorted({START, *stock, END})
    # Straight stock is cut at a change of tunnel axis as well as at a bay end.
    for y0, y1 in zip(bounds, bounds[1:]):
        cuts = [h for h in holes if h[0] < y1 and h[1] > y0]
        for lo, hi, bot, top in cut_rect((y0, y1, levels[0]-.035, levels[-1]), cuts):
            g.box(side+' shell behind joints', 'reveal', *sorted((x+outward*.032, x+outward*.24)),
                  lo, hi, bot, top)
        for row, (bottom, top) in enumerate(zip(levels, levels[1:])):
            stock_rect = (y0+PANEL_JOINT/2, y1-PANEL_JOINT/2,
                          bottom+(-.008 if side=='Right' and row==0 else .012), top-.010)
            for lo, hi, bot, cap in cut_rect(stock_rect, cuts):
                # The reveal is a real 4 mm chamfer around a 32 mm deep independent skin.
                e = min(.004, (hi-lo)*.2, (cap-bot)*.2)
                rings = []
                for depth, inset in ((0,e), (.004,0), (.032,0)):
                    xx = x+outward*depth
                    yz = [(lo+inset,bot+inset), (hi-inset,bot+inset),
                          (hi-inset,cap-inset), (lo+inset,cap-inset)]
                    rings.append([(xx,y,z) for y,z in (yz if outward==1 else yz[::-1])])
                g.loft(f'{side} cladding course {row+1}', ('panel lower','panel middle','panel upper')[row], rings)


def original_right_kerb(g, a):
    s = a['section']
    r, toe = s['right_wall'], s['right_toe']
    bottom, top = a['crossfall']*toe, s['right_levels'][0]-.065
    face_depth = .055
    # Back and cap are continuous. A rectangular void behind each faceplate opens into the face.
    channel_x = r-.085
    channel_z = top+.065*(channel_x-toe)/(r-toe)
    g.span('Right kerb seat and cap','kerb',START,END,[
        (toe+face_depth,bottom),(r,a['crossfall']*r),(r,s['right_levels'][0]-.018),
        (channel_x,channel_z-.018),(channel_x,channel_z),(toe+.010,top),(toe+face_depth,top-.024)])
    g.span('Cladding toe drainage rebate','reveal',START,END,[
        (channel_x,channel_z-.018),(r,s['right_levels'][0]-.018),
        (r,s['right_levels'][0]-.012),(channel_x,channel_z-.012)])
    def face_strip(y0,y1,lo,hi):
        if y1>y0 and hi>lo:
            g.span('Right kerb face','kerb',y0,y1,[(toe,lo),(toe+face_depth,lo),(toe+face_depth,hi),(toe,hi)])
    light=a['right_lamps']
    cursor=START
    for y in repeat(light['first']-.12,light['pitch'],START-KERB_POCKET_HALF,END+KERB_POCKET_HALF):
        ya,yb=max(START,y-KERB_POCKET_HALF),min(END,y+KERB_POCKET_HALF)
        face_strip(cursor,ya,bottom,top-.012)
        face_strip(ya,yb,bottom,light['z']-.065)
        face_strip(ya,yb,light['z']+.065,top-.012)
        cursor=yb
    face_strip(cursor,END,bottom,top-.012)
    g.span('Rounded kerb arris','kerb',START,END,[(toe,top-.015),(toe+face_depth,top-.025),
           (toe+face_depth,top-.008),(toe+.010,top),(toe+.003,top-.003)])


def measured_right_kerb(g, layout):
    profile = layout['curb_profile']
    fit = json.loads((DATA/'curb-rebate-fit.json').read_text())
    names = ['Right kerb seat and cap','Cladding toe drainage rebate','Right kerb face',
             'Rounded kerb arris','Right liner / turned foot']
    wall=layout['section']['right_wall']
    toe,foot,head,crown=profile['front_xz']
    _,oldz=profile['back_top_xz']
    rear=wall-fit['slot_width_m']
    bed=oldz-fit['slot_depth_m']
    g.span(names[0],'kerb',START,END,[(toe[0]+.061,toe[1]),(wall,layout['crossfall']*wall),
          (wall,bed-.004),(rear,bed-.004),(rear,oldz-.006),(rear-.004,oldz-.003),
          crown,(head[0]+.061,head[1]),(foot[0]+.061,foot[1])])
    g.span(names[1],'reveal',START,END,[(rear,bed-.004),(wall+.035,bed-.004),
          (wall+.035,bed),(rear,bed)])
    # Continuous receiver geometry underneath the transverse joints.
    g.span('Backing inside curb casting joints','reveal',START,END,
           [(foot[0]+.024,foot[1]),(foot[0]+.058,foot[1]),
            (crown[0]+.055,crown[1]-.007),(crown[0]+.018,crown[1]-.007)])
    # Thin eased front corner, with a distinct planar face up to its shoulder.
    shoulder=[crown[0]-.008,crown[1]-.011]
    lamp=layout['right_lamps']
    pockets=list(repeat(lamp['first']-.12,lamp['pitch'],START-KERB_POCKET_HALF,END+KERB_POCKET_HALF))
    seams = {y for y in fit['face_joint_stations_m'] if START < y < END}
    cuts=sorted({START,END,*seams,
                 *[t for y in pockets for t in (y-KERB_POCKET_HALF,y+KERB_POCKET_HALF) if START<t<END]})
    for ya,yb in zip(cuts,cuts[1:]):
        a=ya+(.006 if ya in seams else 0)
        b=yb-(.006 if yb in seams else 0)
        for outline,n in [([toe,(toe[0]+.061,toe[1]),(foot[0]+.061,foot[1]),foot],names[2]),
                          ([head,(head[0]+.061,head[1]),crown,shoulder],names[3])]:
            g.span(n,'kerb',a,b,outline)
        opening=any(abs((a+b)/2-y)<KERB_POCKET_HALF for y in pockets)
        bands=[(foot[1],lamp['z']-.065),(lamp['z']+.065,head[1])] if opening else [(foot[1],head[1])]
        for lo,hi in bands:
            x0=lamp['x']+profile['batter_dx_dz']*(lo-lamp['z'])
            x1=lamp['x']+profile['batter_dx_dz']*(hi-lamp['z'])
            g.span(names[2],'kerb',a,b,[(x0,lo),(x0+.061,lo),(x1+.061,hi),(x1,hi)])
    # Surveyed level of the edge above the trough. The final fold casts a real
    # shadow onto the recessed bed. Only the measured near bays have an extended hem.
    yy=np.array([5.6,*fit['station_m'],32.5])
    zz=np.array([.282,*fit['half_depth_z_m'],.303])
    end = min(END, yy[-1])
    if START >= end:
        return
    rings=[]
    for y in sorted({START, end, *yy[(yy > START) & (yy < end)]}):
        z = np.interp(y, yy, zz)
        top=.312
        rings.append([(x,y,h) for x,h in [(2.551,top),(2.548,top-.002),
                      (2.545,z+.004),(2.543,z),(2.549,z-.001),(2.554,top-.004)]])
    g.loft(names[4],'hem',rings)


def kerbs(g, a):
    if 'curb_profile' in a:
        measured_right_kerb(g, a)
    else:
        original_right_kerb(g, a)
    s = a['section']
    l,L=s['left_wall'],s['left_toe']
    crown=s['left_levels'][0]
    g.span('Left raised walkway','kerb',START,END,[(l,a['crossfall']*l),(L,a['crossfall']*L),
           (L,crown-.070),(L-.010,crown-.055),(l+.028,crown),(l,crown-.003)])


def build(ctx, *, curved_left_roof=False):
    a,coll,m=ctx
    g=Batch(a)
    s=a['section']
    l,r=s['left_wall'],s['right_wall']
    ce,lip,sx=s['ceiling'],s['step_lip'],s['step_x']
    zl,zr=s['left_levels'],s['right_levels']
    b=a['crossfall']
    g.span('Banked road deck','road',START,END,[(l-.24,b*l-.25),(r+.24,b*r-.25),(r+.24,b*r),(r,b*r),(l,b*l),(l-.24,b*l)])
    if 'curb_profile' in a:
        hem = Finish("Folded enamel foot",(.39,.37,.355),.38,.09)
        hem.set("Specular IOR Level",.22)
        m["hem"] = hem.mat
    kerbs(g,a)
    for side,x,direction,levels in [('Left',l,-1,zl),('Right',r,1,zr)]:
        g.box(side+' foundation upstand','kerb',*sorted((x,x+.24*direction)),START,END,b*x-.003,levels[0]-.034)
        cladding(g,a,side,x,direction,levels)
        if side == 'Left' and curved_left_roof:
            # Tangent to the panel head and to the roof just outboard of the
            # surveyed left LED row. Its full section continues through the bend.
            end_x = a['led'][1]['x'] - .14
            profile = [(l-.24, zl[-1])]
            for i in range(41):
                angle = (math.pi/2)*i/40
                profile.append((l+(end_x-l)*(1-math.cos(angle)),
                                zl[-1]+(ce-zl[-1])*math.sin(angle)))
            profile.append((l-.24,ce))
            g.span('Left wall head','slab',START,END,profile)
        else:
            g.box(side+' wall head','slab',*sorted((x,x+.24*direction)),START,END,levels[-1],ce)
        g.span(side+' panel head flashing','edge',START,END,[
            (x-.006*direction,levels[-1]-.008),(x+.055*direction,levels[-1]-.008),
            (x+.055*direction,levels[-1]+.022),(x-.014*direction,levels[-1]+.022)])
    g.box('Flat roof slab','slab',l-.24,r+.24,START,END,ce,ce+.26)
    g.span('Stepped roof haunch','soffit',START,END,[(sx,lip),(r,zr[-1]),(r,ce),(sx,ce)])
    g.box('Vertical roof return','fascia',sx-.015,sx,START,END,lip,ce)
    g.span('Folded lip with drip return','edge',START,END,[(sx-.006,lip+.025),(sx-.006,lip-.012),
           (sx+.102,lip-.072),(sx+.145,lip-.025),(sx+.138,lip-.013),
           (sx+.099,lip-.052),(sx+.008,lip-.003),(sx+.008,lip+.025)])
    g.span('Inboard service channel','fascia',START,END,[(sx-.130,lip+.094),(sx-.130,lip+.018),
           (sx-.065,lip+.018),(sx-.065,lip+.065),(sx-.077,lip+.065),(sx-.077,lip+.030),
           (sx-.118,lip+.030),(sx-.118,lip+.094)])
    for label,x,mat in [('Left divider',a['left_divider'],'divider'),('Centre solid',a['yellow_solid'],'divider'),
                        ('White edge',a['white'],'white paint')]:
        g.stripe(label,mat,x,PAINT_WIDTH,START,END)
    for end in repeat(a['dash_far'],a['dash_length']+a['dash_gap'],START,END+a['dash_length']):
        g.stripe('Broken divider','divider',a['yellow_dash'],PAINT_WIDTH,max(START,end-a['dash_length']),min(END,end))
    objects = g.finish(coll,m)
    if curved_left_roof:
        left = next(obj for obj in objects if obj.name == 'Left wall head')
        for face in left.data.polygons:
            face.use_smooth = face.normal.x > 0 and face.normal.z < 0
    return objects


def marking_residue(layout):
    # The white, hairline paint residue continues straight through the unpainted
    # gaps beside the broken line. Its cross-section is visible at 9.9–20.6 m.
    g=Batch(layout)
    g.stripe("Remnant beside dashed yellow paint","residue",-1.487,.010,START,END)
    g.stripe("Worn edge of centre solid","residue",-1.744,.009,START,END)
    pigment=Finish("Weathered road marking edge",(.54,.51,.37),.68)
    for obj in g.finish(bpy.data.collections["tunnel"],{"residue":pigment.mat}):
        obj.location.z=.0004


def marking_footprint(layout, colour, dirt):
    data = json.loads((DATA / f'final-{colour}-edges.json').read_text())
    targets = [('Centre solid','yellow_solid'),('Broken divider','yellow_dash')] if colour=='yellow' else [('White edge','white')]
    if colour=='yellow' and dirt:
        targets += [('Worn edge of centre solid','yellow_solid'),('Remnant beside dashed yellow paint','yellow_dash')]
    for name,key in targets:
        fit = data[key]
        station = np.array(fit['station_m'])
        offsets = np.array(fit['edge_correction_m'])
        ob = bpy.data.objects[name]
        stock = ob.data.materials[0]
        residue = name.startswith(('Worn','Remnant'))
        centre = layout[key] if not residue else (-1.744 if key=='yellow_solid' else -1.487)
        width = (.009 if key=='yellow_solid' else .010) if residue else .15
        intervals = [(START,END)]
        if name=='Broken divider':
            length = layout['dash_length']
            pitch = length + layout['dash_gap']
            intervals = [(max(START,t-length),min(END,t)) for t in repeat(layout['dash_far'],pitch,START,END+length)]
        g = Batch(layout)
        for lo,hi in intervals:
            if hi<=lo:continue
            cuts = sorted({lo,hi,*[s for s in g.stations if lo<s<hi],*station[(station>lo)&(station<hi)]})
            rings = []
            for y in cuts:
                dl,dr = [np.interp(y,station,offsets[:,i],left=0,right=0) for i in (0,1)]
                a = centre-width/2+(dr if residue else dl)
                b = centre+width/2+dr
                rings.append([(a,y,layout['crossfall']*a+.001),(b,y,layout['crossfall']*b+.001),
                              (b,y,layout['crossfall']*b+.003),(a,y,layout['crossfall']*a+.003)])
            # Same winding as Batch.span for the original painted strip.
            g.loft(name, 'paint', [ring[::-1] for ring in rings])
        verts,faces = g.parts[(name,'paint')]
        mesh = bpy.data.meshes.new(name+' / surveyed edges')
        mesh.from_pydata(verts,[],faces)
        mesh.materials.append(stock)
        mesh.update()
        ob.data = mesh


def horizontal_joints():
    # Profile minima on the right are 11–18 mm below the model joints.
    # Move only the two adjoining sheet ends. The outer wall edges stay surveyed.
    for course in (1,2,3):
        mesh=bpy.data.objects[f"Right cladding course {course}"].data
        xyz=np.empty((len(mesh.vertices),3),dtype="f")
        mesh.vertices.foreach_get("co",xyz.ravel())
        for z,offset in [(1.49548,-.013),(2.69784,-.016)]:
            dz=xyz[:,2]-z
            lip=abs(dz)<.024
            xyz[lip,2]+=offset-np.sign(dz[lip])*.0065
        mesh.vertices.foreach_set("co",xyz.ravel())
        mesh.update()


def left_sill(layout):
    settings = json.loads((DATA/'batch-sill.json').read_text())
    dz = settings['reveal_shift_m']
    # Ease the lower course back to the surveyed threshold ahead of the access door.
    station = [24,30,54,59]
    def weight(y):
        return np.interp(y,station,[0,1,1,0],left=0,right=0)
    crown = layout['section']['left_levels'][0]
    extra = .012*(settings['width_scale']-1)/2
    for name in ('Left cladding course 1','Left shell behind joints'):
        mesh = bpy.data.objects[name].data
        xyz = np.empty((len(mesh.vertices),3),dtype='f')
        mesh.vertices.foreach_get('co',xyz.ravel())
        low = xyz[:,2]<crown+.04
        xyz[low,2] += (dz+(extra if name.endswith('1') else 0))*weight(xyz[low,1])
        mesh.vertices.foreach_set('co',xyz.ravel())
        mesh.update()
        if 'shell' in name:
            mesh.materials.append(attenuated(mesh.materials[0],'Left sill / recessed backing',settings['reveal_gain'],crown))
            for f in mesh.polygons:
                if 30<=f.center.y<=54:
                    f.material_index=1
    wall,toe = (layout['section'][s] for s in ('left_wall','left_toe'))
    bank = layout['crossfall']
    for name in ('Left raised walkway','Left foundation upstand'):
        obj = bpy.data.objects[name]
        old = obj.data.materials[0]
        batch = Batch(layout)
        rings = []
        for y in sorted({START,END,*batch.stations,*station}):
            t = weight(y)
            if name.endswith('walkway'):
                rear = crown+(dz-extra)*t
                profile = [(wall,bank*wall),(toe,bank*toe),(toe,crown-.070),
                           (toe-.010,crown-.055),(wall+.028,rear),(wall,rear-.003)]
            else:
                top = crown-.034+dz*t
                profile = [(wall-.24,bank*wall-.003),(wall,bank*wall-.003),(wall,top),(wall-.24,top)]
            rings.append([(x,y,z) for x,z in reversed(profile)])
        batch.loft(name,'sill',rings)
        verts,faces = batch.parts[(name,'sill')]
        mesh = bpy.data.meshes.new(name+' / measured cross-section')
        mesh.from_pydata(verts,[],faces)
        mesh.materials.append(old)
        mesh.update()
        obj.data = mesh
        if name.endswith('walkway'):
            mesh.materials.append(attenuated(old,'Left sill / cast cap',settings['cap_gain']))
            for face in mesh.polygons:
                if 24<face.center.y<59 and face.center.z>crown-.08 and abs(face.normal.z)>.45:
                    face.material_index=1
        else:
            mesh.materials.append(attenuated(old,'Left sill / foundation',settings['reveal_gain']))
            for face in mesh.polygons:
                if 24<face.center.y<59:
                    face.material_index=1

def finish_geometry(layout, *, dirt=True):
    horizontal_joints()
    if dirt:
        marking_residue(layout)
    marking_footprint(layout, 'yellow', dirt)
    marking_footprint(layout, 'white', dirt)
    left_sill(layout)
