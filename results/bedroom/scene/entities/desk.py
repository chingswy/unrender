"""Seated-height electric desk, its loose objects and the unplugged mains lead."""
import math
import bpy
from mathutils import Vector
from unrender.geometry import soft, solids
from scene.entities.work_forms import board, paint, rod, skin, spin, swatch, tube

TOP = .645


def build_frame(c, oak, black, bronze):
    board(c, 'Dark edge band', -.020, .011, [
        (.626,1.263,.609,.052),(.627,1.273,.618,.054),(.632,1.278,.622,.055)],
        swatch('Desktop edge band',(.002,.0014,.001),.52))
    top = board(c, 'Rounded desktop', -.020, .011, [
        (.631,1.277,.621,.055),(.633,1.278,.622,.055),(.644,1.278,.622,.055),
        (TOP,1.275,.619,.054)], oak)
    for x in (-.516,.457):
        # The longitudinal foot touches the ground at its two broad rubber end pads.
        stations = [(-.297,.007,.016,.028),(-.292,.002,.019,.034),(-.27,0,.027,.039),
                    (-.239,0,.039,.040),(-.208,.009,.041,.040),
                    (.208,.009,.041,.040),(.239,0,.039,.040),(.27,0,.027,.039),
                    (.292,.002,.019,.034),(.297,.007,.016,.028)]
        rings = []
        for y, bottom, high, w in stations:
            rings.append([(x-w+.003,y,bottom),(x+w-.003,y,bottom),(x+w,y,bottom+.003),
                          (x+w,y,high-.003),(x+w-.003,y,high),(x-w+.003,y,high),
                          (x-w,y,high-.003),(x-w,y,bottom+.003)])
        foot=skin(c,'T foot',rings,bronze,levels=1)
        bpy.context.view_layer.update()
        ev=foot.evaluated_get(bpy.context.evaluated_depsgraph_get())
        foot.location.z-=min((ev.matrix_world@v.co).z for v in ev.data.vertices)
        for tag,z0,z1,w,d,mat in [('Outer lift column',.036,.551,.067,.078,bronze),
                                  ('Lift guide collar',.548,.554,.0685,.0795,black),
                                  ('Upper lift stage',.551,.612,.053,.064,black)]:
            board(c, tag, x, 0, [(z0,w-.002,d-.002,.002),(z0+.001,w,d,.0025),
                                 (z1-.001,w,d,.0025),(z1,w-.002,d-.002,.002)],mat,steps=2)
        board(c,'Head bracket',x,0,[(.609,.103,.46,.018),(.613,.105,.465,.018),
                                     (.627,.104,.464,.017)],black,steps=3)
    rails = solids.Batch()
    for y in (-.043,.025):
        rails.box('Underframe rails','black',-.559,.51,y,y+.018,.599,.627)
    for obj in rails.finish(c.collection,{'black':black}):
        c.finish(obj,obj.name,.002)
    paint(c.box('Control bracket',(-.23,-.25,.620),(.048,.094,.014),.003),black)
    paddle = solids.Batch()
    paddle.prism_x('Control paddle','black',-.247,-.216,
                   [(-.293,.618),(-.289,.618),(-.271,.564),(-.276,.556),(-.285,.558),(-.294,.578)])
    for obj in paddle.finish(c.collection,{'black':black}):
        c.finish(obj,obj.name,.0025)
    return top


def cushion(c, top, linen):
    n, m = 14, 12
    verts, faces = [], []
    # Shared perimeter joins the two fabric panels into a single stuffed casing.
    def point(i,j,upper):
        u,v = 2*i/n-1,2*j/m-1
        fullness = max(0,(1-u*u)*(1-v*v))**.63
        x = .184*u*(.92+.08*v*v)
        y = .140*v*(.915+.085*u*u)
        edge = .025+.002*math.sin(15*v+5*u)*abs(u)**4+.004*math.sin(5*u+2*v)+.003*math.cos(8*v-u)+.004*u*v
        z = edge + (.086 if upper else -.021)*fullness
        if not upper:
            # Compress the lower panel into a footprint under the fill. Its outer
            # margin rises continuously to the seam, with puckers at the corners.
            z=.0015+edge*max(abs(u),abs(v))**7
        if upper:
            z += .0028*math.cos(15*u+4*v)*math.exp(-5*(1-abs(v)))*fullness
        angle = .12
        return (-.496+x*math.cos(angle)-y*math.sin(angle),
                .122+x*math.sin(angle)+y*math.cos(angle),TOP+z)
    ids = {}
    for upper in (False,True):
        for j in range(m+1):
            for i in range(n+1):
                k=(i,j,upper)
                if upper and (i in (0,n) or j in (0,m)):
                    ids[k]=ids[i,j,False]
                else:
                    ids[k]=len(verts);verts.append(point(i,j,upper))
        for j in range(m):
            for i in range(n):
                cell=[ids[a,b,upper] for a,b in [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]]
                faces.append(cell if upper else cell[::-1])
    obj=c.mesh('Desktop cushion',verts,faces,smooth=True)
    paint(obj,linen)
    # A closed inset batting former provides the fill's resistance to compression.
    center=Vector((-.496,.122,TOP+.036))
    filling=c.mesh('Temporary cushion filling',[center+(Vector(v)-center)*.91 for v in verts],faces)
    soft.settle(obj,[top,filling],isolate=True,frames=7,mass=.07,bending=2,thickness=.0016,quality=6)
    c.objects.remove(filling)
    data=filling.data
    bpy.data.objects.remove(filling,do_unlink=True)
    bpy.data.meshes.remove(data)
    sub=obj.modifiers.new('Soft stuffed corners','SUBSURF')
    sub.levels=sub.render_levels=2
    soft.drop(obj,[top])
    seam=([ids[i,0,True] for i in range(n)]+[ids[n,j,True] for j in range(m)]
          +[ids[i,m,True] for i in range(n,0,-1)]+[ids[0,j,True] for j in range(m,0,-1)])
    # Subdivision moves the seam inwards. Read the seam off the actual limit surface.
    graph=bpy.context.evaluated_depsgraph_get()
    from mathutils.bvhtree import BVHTree
    tree=BVHTree.FromObject(obj,graph)
    path=[tree.find_nearest(obj.data.vertices[i].co)[0]+obj.location for i in seam]
    tube(c,'Cushion sewn welt',path,.00125,linen,6,1,loop=True)


def umbrella(c,top,nylon,black):
    rings=[]
    for t,r in [(0,.007),(.025,.014),(.11,.022),(.42,.029),(.68,.032),(.80,.032),
                (.85,.026),(.89,.030),(.95,.027),(.986,.024),(1,.019)]:
        ring=[]
        for k in range(40):
            a=math.tau*k/40
            fold=(.86+.14*math.cos(10*a)) * (1+.035*math.sin(a*3+.5))
            angle=a+.60*t+.10*math.sin(4*t)
            ring.append((-.324+.518*t,.274+.009*t+r*fold*math.cos(angle),
                         TOP+.0325+r*fold*math.sin(angle)))
        rings.append(ring)
    canopy=skin(c,'Folded umbrella',rings,nylon,1)
    soft.drop(canopy,[top])
    z=TOP+.0325+canopy.location.z
    rod(c,'Umbrella ferrule',(-.334,.274,z),(-.319,.274,z),.0055,black)
    rod(c,'Umbrella handle',(.188,.283,z),(.313,.286,z),.013,black)
    # The closed canopy strap lies within the small waist of the bundle.
    rod(c,'Canopy tie',(.107,.2815,z),(.120,.2817,z),.030,black,24)


def plant(c,top,glaze,soil,twig):
    x,y=.227,.220
    base=TOP
    pot=spin(c,'Planter',x,y,[(.028,base),(.034,base+.001),(.040,base+.009),
                (.045,base+.029),(.044,base+.046),(.039,base+.077),(.0385,base+.079),
                (.035,base+.079),(.0345,base+.075),(.035,base+.064),(.030,base+.009)],glaze,32)
    soft.drop(pot,[top])
    spin(c,'Visible potting soil',x,y,[(.032,base+.066),(.0343,base+.071),(.031,base+.073)],soil)
    tube(c,'Woody stem',[(x,y,base+.070),(x+.003,y,base+.080),(x-.005,y+.002,base+.105),
                           (x-.008,y,base+.128)], [.0048,.0042,.0031,.0018],twig)
    leaves=[((-.007,0,.123),(-.047,.011,.167),.013,(.19,.102,.034)),
            ((-.003,-.001,.099),(.027,-.005,.092),.011,(.25,.19,.068)),
            ((.023,-.005,.093),(.039,-.010,.044),.008,(.46,.36,.10)),
            ((.002,.002,.085),(-.014,.018,.074),.010,(.16,.115,.037))]
    for idx,(a,b,width,col) in enumerate(leaves):
        start=Vector((x+a[0],y+a[1],base+a[2]));end=Vector((x+b[0],y+b[1],base+b[2]))
        tangent=(end-start).normalized();side=tangent.cross(Vector((.1,-1,.65))).normalized()
        verts=[]
        for j,s in enumerate((0,.10,.32,.60,.84,1)):
            p=start.lerp(end,s);p.z+=.006*math.sin(math.pi*s)
            w=width*(.04+.96*math.sin(math.pi*s)**.85)
            verts.extend((p-side*w+Vector((0,0,-.003*s)), p+Vector((0,0,.002*math.sin(math.pi*s))),
                          p+side*w+Vector((0,0,.002*math.sin(6*s+idx)))))
        fs=[(i,i+1,i+4,i+3) for row in range(5) for i in (3*row,3*row+1)]
        obj=c.mesh('Wilted leaf',verts,fs,smooth=True);paint(obj,swatch('Leaf '+str(idx+1),col))
        obj.modifiers.new('Leaf skin','SOLIDIFY').thickness=.00065
        obj.modifiers.new('Curled edge','SUBSURF').levels=1


def tray(c,top,wood,brass):
    x,y=.350,.010
    # The lip and recessed floor are a single stepped shell with rounded inside corners.
    obj=board(c,'Tray base',x,y,[(TOP,.309,.189,.018),(TOP+.002,.313,.193,.018),
          (TOP+.015,.313,.193,.018),(TOP+.016,.311,.191,.017),(TOP+.016,.303,.183,.015),
          (TOP+.006,.302,.182,.015),(TOP+.005,.299,.179,.014)],wood)
    soft.drop(obj,[top])
    for sign in (-1,1):
        xx=x+sign*.146
        for side in (-1,1):
            rod(c,'Brass stanchion',(xx,y+side*.052,TOP+.005),(xx,y+side*.052,TOP+.040),.0038,brass)
        rod(c,'Tray handle',(xx,y-.069,TOP+.041),(xx,y+.069,TOP+.041),.0047,brass,16)


def power_lead(c,black):
    # A hanging service loop becomes two open sweeps on the floor, ending in the plug.
    path=[(.208,-.018,.605),(.219,.016,.578),(.239,.066,.487),(.266,.126,.367),
          (.350,.218,.250),(.396,.265,.150),(.373,.285,.103),(.322,.218,.054),
          (.308,.174,.024),(.340,.119,.006),(.397,.073,.0025),(.289,.041,.0025),
          (.193,.045,.0025),(.194,.113,.0025),(.250,.170,.0025),(.326,.216,.0025),
          (.355,.256,.0025),(.359,.300,.0025),(.319,.314,.0025),(.236,.285,.0025),(.218,.241,.006)]
    tube(c,'Desk power lead',path,.00235,black,8,2)
    plug=paint(c.box('Loose plug',(.213,.230,.008),(.020,.030,.015),.0035),black)
    plug.rotation_euler.z=-.42
    for off in (-.004,.004):
        xx=.208+off
        rod(c,'Plug pin',(xx,.222,.008),(xx-.006,.210,.008),.0015,swatch('Nickel',(.46,.46,.42),.32,.70))


def build(c):
    black=swatch('Graphite',(.018,.016,.016),.42)
    oak=swatch('Smoked oak',(.205,.131,.087),.46)
    bronze=swatch('Taupe enamel',(.255,.214,.160),.40,.18)
    top=build_frame(c,swatch('Desktop walnut',(.205,.131,.087)),black,bronze)
    first=len(c.objects)
    cushion(c,top,swatch('Ivory linen',(.71,.615,.445),.86))
    umbrella(c,top,swatch('Folded black nylon',(.013,.014,.02),.65),black)
    plant(c,top,swatch('Ivory glaze',(.77,.743,.67),.24),swatch('Soil',(.042,.026,.013)),oak)
    tray(c,top,swatch('Tray walnut',(.187,.096,.038)),swatch('Brushed brass',(.59,.365,.127),.33,.68))
    for i,(w,d,col) in enumerate([(.125,.088,(.21,.18,.16)),(.122,.087,(.64,.46,.39)),
                                  (.121,.086,(.47,.062,.053)),(.119,.083,(.40,.36,.29))]):
        paint(c.box('Flat folio layer',(-.117,.070,TOP+.0035+i*.0042),(w,d,.006),.0014),
              swatch('Folio '+str(i),col))
    stone=paint(c.box('Small block',(-.217,.031,TOP+.0185),(.071,.061,.037),.002),
                swatch('Dark stone',(.051,.046,.041),.38))
    soft.drop(stone,[top])
    r=.025
    ball=spin(c,'Small ball',-.215,.035,[(max(.003,r*math.sin(math.pi*i/12)),
             TOP+.037+r*(1-math.cos(math.pi*i/12))) for i in range(13)],black)
    soft.drop(ball,[stone])
    power_lead(c,black)
    for obj in c.objects[first:]:
        obj['desktop_item']=True
    return c.objects
