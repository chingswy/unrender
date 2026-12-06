"""Measured standing gull. The table is in standing heights, converted to metres at construction."""
import math
import bpy
from mathutils import Matrix, Vector
from unrender.geometry import creature, quad

from scene.layout import CROSS, HEADING, ORIGIN, PHOTO
from unrender.core.projection import rays
import numpy as np

H = .322
# Axes of the demo cage are across, aft and up. The mid-heel is its local origin.
HEEL_Y = -.0975
BASIS = Matrix((tuple(CROSS),tuple(-HEADING),(0,0,1))).transposed()



def xyz(v):
    return tuple(n*H for n in v)


def section(p, w, h, normal, exponent=2):
    return creature.Section(xyz(p), H*w, H*h, exponent, normal)


def body(col):
    # Fitted sections in standing heights, progressing from rump to crown.
    # Ventral Y/Z, dorsal Y/Z and full transverse diameter on the centred cage.
    spans = [
        (0.2690, 0.2586, 0.2673, 0.3300, 0.0632),
        (0.2314, 0.2343, 0.2267, 0.3640, 0.1269),
        (0.1547, 0.2066, 0.1499, 0.4230, 0.2316),
        (0.0548, 0.1764, 0.0753, 0.5150, 0.3209),
        (-0.0595, 0.1720, 0.0117, 0.5690, 0.3828),
        (-0.1809, 0.2010, -0.0527, 0.6080, 0.3716),
        (-0.2863, 0.2527, -0.1076, 0.6370, 0.3169),
        (-0.3569, 0.3378, -0.1398, 0.6670, 0.2605),
        (-0.3842, 0.4513, -0.1517, 0.7020, 0.2104),
        (-0.3827, 0.5493, -0.1654, 0.7420, 0.2226),
        (-0.3595, 0.6452, -0.1682, 0.7760, 0.1722),
        (-0.3197, 0.7553, -0.1670, 0.7910, 0.1450),
        (-0.3096, 0.8238, -0.1635, 0.8280, 0.1288),
        (-0.3086, 0.8559, -0.1525, 0.8570, 0.1344),
        (-0.3444, 0.8840, -0.1527, 0.8840, 0.1449),
        (-0.3676, 0.9160, -0.1585, 0.9160, 0.1459),
        (-0.3508, 0.9450, -0.1664, 0.9450, 0.1354),
        (-0.3263, 0.9730, -0.1838, 0.9730, 0.1081),
        (-0.2972, 0.9910, -0.2079, 0.9910, 0.0651),
        (-0.2682, 0.9980, -0.2350, 0.9980, 0.0311),
    ]
    stations=[]
    for y0,z0,y1,z1,width in spans:
        z=(z0+z1)*.5
        # Tuck the keel behind the neck and carry the lower breast toward the legs.
        chest=math.exp(-((z-.45)/.17)**2)
        y0+=.073*math.exp(-((z0-.30)/.080)**2)-.004*math.exp(-((z0-.49)/.085)**2)
        z0-=.010*math.exp(-((y0+.045)/.18)**2)
        width+=.025*chest
        # Feathered forehead recedes to the gape. The poll is wide and low,
        # with the extra head depth carried behind the orbital plane.
        forehead=math.exp(-((z-.900)/.031)**2)
        y0+=.041*forehead
        y1+=.022*math.exp(-((z-.927)/.064)**2)
        if z>.958:
            y0-=.014*(z-.958)/.04
            y1+=.010*(z-.958)/.04
            width+=.004*(z-.958)/.04
        dy,dz=y1-y0,z1-z0
        # The lower abdominal sections flatten into the paired haunches.
        profile=2+.79*math.exp(-((z-.39)/.105)**2)
        if z>.94:
            blend=min(1,(z-.94)/.045)
            z0-=.0045*blend
            z1-=.0045*blend
        stations.append(section((0,(y0+y1)/2,(z0+z1)/2),width,math.hypot(dy,dz),(0,-dz,dy),profile))
    trunk = creature.sagittal_shell(col, 'Trunk, neck and crown', stations, half_spans=12)
    for vert in trunk.data.vertices:
        x,y,z = vert.co/H
        # Keep the keel over the toes, and carry the fullest breast forward of
        # the hock. The lower abdomen tapers where the legs emerge.
        fore = -.052*math.exp(-((z-.451)/.145)**2)+.024*math.exp(-((z-.687)/.072)**2)
        fore += .026*math.exp(-((z-.29)/.066)**2)
        width = 1-.18*math.exp(-((z-.26)/.09)**2)-.15*math.exp(-((z-.85)/.16)**2)
        width -= .12*math.exp(-((z-.60)/.065)**2)
        fore -= .017*math.exp(-((z-.49)/.15)**2)
        width += .094*math.exp(-((z-.44)/.115)**2)-.045*math.exp(-((z-.56)/.055)**2)
        rise = .013*math.exp(-((z-.17)/.048)**2)+.007*math.exp(-((z-.993)/.036)**2)
        # The neck narrows below the jaw and flares where it joins the breast.
        skull = math.exp(-((z-.936)/.052)**4)
        throat = .084*math.exp(-((z-.855)/.034)**2)
        throat += .034*math.exp(-((z-.710)/.043)**2)
        width *= 1+.024*skull-throat
        y = -.245+(y+.245)*(1-.040*skull-throat)
        y -= .004*skull
        if z>.963:
            width *= 1+.045*min(1,(z-.963)/.032)
            y = -.25+(y+.25)*(1+.12*min(1,(z-.963)/.032))
        # Carry the forward-facing breast out below the throat. Its keel is
        # round across the viewing direction, with the fullness higher than the belly.
        keel = max(0.,min(1.,(-y-.105)/.18))
        fore -= keel*.033*math.exp(-((z-.558)/.115)**2)
        chest = math.exp(-((z-.552)/.128)**2)
        fore += max(0.,-y-.17)*.24*chest
        width += keel*.154*chest
        fore += keel*.022*math.exp(-((z-.413)/.106)**2)
        fore -= keel*.014*math.exp(-((z-.430)/.082)**2)
        # The shoulder falls away behind the neck, above the widest breast.
        shoulder = math.exp(-((z-.600)/.064)**2)
        dorsal = min(1., max(0., (y+.25)/.12))
        fore += shoulder*(.014*keel-.025*dorsal)
        width *= 1-.050*shoulder
        # Flatten the frontal forehead just above the cere.
        y -= .009*max(0.,min(1.,(-y-.255)/.055))*math.exp(-((z-.937)/.027)**2)
        rise += .001*max(0.,min(1.,(z-.966)/.027))
        vert.co = xyz((x*width,y+fore,z+rise))
    trunk.data.update()
    return trunk


def build(ctx):
    col = ctx['Gull']
    trunk = body(col)
    # Local bill sections run from the feathered commissure to the descending nail.
    # The commissure flares back into each cheek. The distal cutting edges narrow
    # before the upper nail turns down past the shorter mandible.
    bill=[(-.253,.899,.093,.012,.006),(-.272,.898,.090,.016,.006),
          (-.292,.897,.073,.019,.008),(-.312,.895,.053,.020,.009),
          (-.342,.892,.043,.018,.010),(-.370,.889,.033,.015,.010),
          (-.390,.887,.025,.013,.008),(-.404,.885,.018,.010,.006),
          (-.414,.882,.011,.006,.003),(-.420,.876,.005,.003,.001),
          (-.421,.873,.001,.001,.0005)]
    sections=[]
    for y,g,w,t,b in bill:
        distal=min(1.,max(0.,(-y-.285)/.136))
        gape=g+.018*max(0,min(1,(y+.419)/.148))-.007*distal
        sections.append((y+.013*distal,gape,w*(1+.10*distal),t*1.08,b*1.18))
    bill=sections
    def mandible(name,upper):
        rings=[]
        for y,gape,width,top,bottom in bill:
            ring=[]
            fore=y if upper else -.253+(y+.253)*.955
            for j in range(9):
                a=math.pi*(j/8-.5)
                dz=math.sin(a)
                u=math.cos(a)
                # Draw the mouth corners back and leave a narrow line between jaws.
                commissure=.037*abs(u)**2*math.exp(-((y+.266)/.029)**2)
                height=(top if upper else bottom)*max(dz,0)+.0006*min(dz,0)
                z=gape+(1 if upper else -1)*(.00062+height)
                ring.append(xyz((width*.5*u,fore+commissure-.013,z)))
            rings.append(ring)
        jaw=creature.sagittal_rings(col,name,rings,levels=2)
        # Store pigment at the anatomical cutting rims before extending the bill.
        # The ventral half of each ring lies on the apposed plane of the jaws.
        jaw.data.attributes.new('Tomial pigment','FLOAT','POINT')
        ridge=jaw.data.attributes.new('Culmen pigment','FLOAT','POINT')
        edge=jaw.data.attributes['Tomial pigment']
        rows = np.array(bill)[::-1]
        for v in jaw.data.vertices:
            _,fore,z = v.co/H
            y = fore+.013
            gape = np.interp(y,rows[:,0],rows[:,1])
            depth = np.interp(y,rows[:,0],rows[:,3 if upper else 4])
            height = np.clip(((z-gape)*(1 if upper else -1)-.00062)/depth,0,1)
            distal=np.interp(-y,[.253,.335,.365,.39,.410],[.05,.16,.55,.94,1.])
            dorsal=np.interp(-y,[.26,.34,.39,.418],[.1,.33,.90,.15]) if upper else 0.
            rim=math.exp(-((height-.19)/.52)**4)
            crest=np.interp(height,[0,.53,.81,1],[0,0,.30,1])
            ridge.data[v.index].value=crest*dorsal
            edge.data[v.index].value=distal*rim
        return jaw
    mandible('Bill',True)
    mandible('Mandible',False)
    creature.sagittal_shell(col,'Gape',[section((0,y-.013,g),w*.96,.0020,(0,-1,0))
                               for y,g,w,_,_ in bill[:-2]],half_spans=8,levels=1,relax=0)
    def eye(c,name):
        # A shallow oval cornea behind the orbital feathers.
        profiles=[(-.006,.018,.017),(-.002,.026,.024),(.0002,.024,.022),
                  (.0024,.019,.017),(.0033,.010,.009)]
        rings=[]
        for x,w,h in profiles:
            ring=[]
            for j in range(24):
                a=math.tau*j/24
                v=math.sin(a);u=math.cos(a)
                ring.append(xyz((x,.5*w*u,.5*h*(v*(.65+.35*abs(v))-.12*u))))
            rings.append(ring)
        return quad.skin(c,name,rings,levels=2)
    def orbit_rim(c,name):
        rings=[]
        for dx,wy,hz in [(-.003,.033,.029),(.0003,.029,.026),(.0011,.026,.024),
                         (.0007,.024,.022),(-.002,.023,.021)]:
            rings.append([xyz((dx,.5*wy*math.cos(a),.5*hz*(math.sin(a)*(.65+.35*abs(math.sin(a)))-.12*math.cos(a))))
                          for a in [math.tau*j/24 for j in range(24)]])
        return quad.skin(c,name,rings,loop=True,levels=1)
    landmark=xyz((.06,-.282,.937))
    rims=creature.paired(col,'Orbital rim',landmark,orbit_rim)
    eyes=creature.paired(col,'Eye',landmark,eye)
    # Seat the lids on the evaluated cheek surface. Both eyes look slightly forward.
    from mathutils.bvhtree import BVHTree
    skin=BVHTree.FromObject(trunk,bpy.context.evaluated_depsgraph_get())
    origin=Vector(ORIGIN)-BASIS @ Vector(xyz((0,HEEL_Y,0)))
    camera_origin=BASIS.transposed() @ (Vector([r[3] for r in PHOTO['camera_to_world'][:3]])-origin)
    def photo_ray(pixel):
        return (BASIS.transposed() @ Vector(rays(PHOTO,pixel))).normalized()
    # The near eye is registered on the evaluated cheek at the native pupil.
    eye_pixel=((2232+81.5)/4.284,(2430+79.5)*1333/5712)
    near_eye=skin.ray_cast(camera_origin,photo_ray(eye_pixel))[0]
    loc, normal, _, _ = skin.ray_cast((.12, near_eye.y, near_eye.z), (-1,0,0))
    along = Vector((0,0,1)).cross(normal).normalized()
    axes = Matrix((normal, along, normal.cross(along))).transposed().to_4x4()
    mount = Matrix.Translation(loc-normal*.00010) @ axes @ Matrix.Diagonal((1.12,1.22,1.18,1.))
    for parts in (eyes, rims):
        parts['R'].matrix_basis = mount
        parts['L'].matrix_basis = Matrix.Diagonal((-1,1,1,1)) @ mount

    shoulder = (.075,-.187,.582)
    wing_sections = [(.085,-.193,.574,.030,.039),(.098,-.153,.553,.076,.101),
                 (.126,-.080,.493,.093,.159),(.142,.005,.445,.103,.175),
                 (.141,.088,.412,.089,.164),(.106,.161,.390,.074,.155),
                 (.084,.228,.357,.065,.106),(.051,.276,.341,.040,.051),
                 (.024,.322,.331,.018,.017),(.017,.339,.325,.002,.003)]
    def wing(c, name):
        return creature.shell(c,name,[section((x-shoulder[0],y-shoulder[1],z-shoulder[2]),
                             w,h,(0,1,0)) for x,y,z,w,h in wing_sections],sides=12)
    wings = creature.paired(col, 'Folded wing', xyz(shoulder), wing)
    for side, pivot in wings.items():
        sign = 1 if side == 'R' else -1
        pivot.location += Vector(xyz((-.024*sign,-.071,-.042)))

    def leg(c,name):
        leg_parts = []
        def tube(label, coords, radii):
            obj = creature.limb(c,label,[xyz(p) for p in coords],[r*H for r in radii])
            leg_parts.append(obj)
        pad=[(-.005,.023,.014),(.003,.033,.020),(.014,.026,.015),(.024,.008,.009)]
        heel=creature.shell(c,name+' heel pad',
                    [section((0,-y,-.294+h/2),w,h,(0,-1,0)) for y,w,h in pad],sides=12,levels=1)
        leg_parts.append(heel)
        paths=[]
        for a,length in [(-.54,.122),(0,.135),(.56,.128)]:
            dx,dy = math.sin(a),-math.cos(a)
            base = .016*dx
            path = [(base,0,-.276),(base+dx*.025,dy*.025,-.284),
                    (base+dx*length*.64,dy*length*.64,-.2910),
                    (base+dx*length*.92,dy*length*.92,-.2925),
                    (base+dx*length,dy*length,-.293)]
            paths.append([xyz(v) for v in path])
            tube(name+' forward toe',path,[.010,.009,.0058,.0048,.0014])
        leg_parts.append(creature.web(c,name+' web',paths,thickness=.004*H,reach=.89))
        tube(name+' hind toe',[(0,0,-.278),(0,.013,-.283),(.004,.034,-.2925),(.007,.043,-.293)],
             [.009,.008,.004,.0015])
        return leg_parts
    # The stance width is measured across the heel centres. The feet and their
    # corresponding hocks form a mirrored pair in the bird's local frame.
    stance = .113
    feet = creature.paired(col, 'Leg and foot', xyz((stance, HEEL_Y, .294)), leg)
    for part in feet['R'].children:
        sole = -.294*H
        for v in part.data.vertices:
            if v.co.z < sole:
                v.co.z = sole+.025*(v.co.z-sole)
    origin = Vector(ORIGIN)-BASIS @ Vector(xyz((0,HEEL_Y,0)))
    cap = ctx['Post'].objects['Cap and drip'].evaluated_get(bpy.context.evaluated_depsgraph_get())
    start = cap.matrix_world.inverted() @ (Vector(ORIGIN)+Vector((0,0,.1)))
    hit, loc, _, _ = cap.ray_cast(start, cap.matrix_world.inverted().to_3x3() @ Vector((0,0,-1)))
    if not hit:
        raise ValueError('Registered stance missed the post cap')
    origin.z = (cap.matrix_world @ loc).z
    parent = bpy.data.objects.new('Perched gull',None)
    col.objects.link(parent)
    parent.matrix_world = Matrix.Translation(origin) @ BASIS.to_4x4()
    for pivot in feet.values():
        pivot.matrix_basis = pivot.matrix_basis @ Matrix.Rotation(math.radians(3),4,'Z')
        for part in pivot.children:
            if 'forward toe' in part.name or ' web' in part.name:
                part.scale.x = 1.30

    joints = [(.107, HEEL_Y-.003, .015),(.107,-.101,.032),(.107,-.100,.061),
              (.108,-.099,.121),(.109,-.099,.137),(.109,-.097,.146),
              (.109,-.094,.157),(.108,-.091,.173),(.106,-.087,.205),
              (.102,-.082,.245),(.100,-.080,.276)]
    radii = [.0038,.0037,.0030,.00285,.00340,.0048,.0051,.00380,.00285,.0025,.0023]
    centres = [xyz((stance+x-.107,y,z)) for x,y,z in joints]
    creature.paired(col, 'Leg and foot tarsus', (0,0,0),
                    lambda c,n: creature.limb(c,n,centres,radii,sides=10,levels=2))

    from scene.entities.gull_plumage import dress
    dress(col,trunk)
    for ob in col.objects:
        if ob != parent and ob.parent is None:
            ob.parent=parent
        ob.pass_index=1
    return list(col.objects)
