"""Two shaped drawer pulls, a full-depth niche and a ribbed glass bedside lamp."""
import math
from unrender.geometry import quad
from .sleep_geometry import finish

WOOD = ('Honey cabinet veneer',(.32,.158,.069))
DRAWER = ('Drawer walnut veneer',(.32,.158,.069))
EDGE = ('Cabinet edge band',(.282,.132,.063))
INSIDE = ('Wooden drawer interior',(.244,.134,.073))
WINE = ('Wine lamp pedestal',(.062,.021,.030))
AMBER = ('Amber ribbed glass',(.55,.266,.083))


def drawer(c, name, base, top):
    """Lift the central underside of the slab to form the wide finger scallop."""
    stations = [(-.225,0),(-.185,0),(-.180,.001),(-.174,.004),(-.166,.010),
                (-.160,.0135),(-.153,.0145)]
    stations += [(-x,z) for x,z in reversed(stations)]
    verts = []
    for x,rise in stations:
        verts.extend([(x,-.189,base+rise),(x,-.163,base+rise+.002),
                      (x,-.163,top),(x,-.189,top)])
    faces = [(3,2,1,0)]
    for i in range(len(stations)-1):
        for j in range(4):
            k = (j+1)%4
            faces.append((4*i+j,4*i+k,4*i+k+4,4*i+j+4))
    faces.append(tuple(range(len(verts)-4,len(verts))))
    finish(c,c.mesh(name,verts,faces,.0018),name,DRAWER)
    # The interior has a bottom and four walls; the grip opens onto its underside.
    def box(label,xyz,dims):
        return finish(c,c.box(label,xyz,dims,.0008),label,INSIDE)
    z0 = base+.021
    box('Drawer bottom',(0,-.003,z0),(.407,.312,.008))
    for side in (-1,1):
        box('Drawer cheek',(side*.200,-.003,(z0+top-.009)/2),(.008,.312,top-.009-z0))
    box('Drawer rear',(0,.149,(z0+top-.009)/2),(.392,.008,top-.009-z0))


def build(c):
    w, front, back, h = .456,-.176,.165,.486
    cy,d = (front+back)/2,back-front
    def box(name,xyz,dims,mat=WOOD,bevel=.0014):
        return finish(c,c.box(name,xyz,dims,bevel),name,mat)
    box('Cabinet top',(0,cy,h-.008),(w,d,.016))
    for side in (-1,1):
        box('Full-depth side',(side*(w/2-.008),cy,(h-.016)/2),(.016,d,h-.016))
    box('Closed cabinet back',(0,back-.004,.252),(w-.032,.008,.436),EDGE)
    box('Niche shelf',(0,cy,.211),(w-.032,d-.008,.014),WOOD)
    box('Niche ceiling',(0,cy,.358),(w-.032,d-.010,.010),INSIDE)
    box('Bottom stretcher',(0,.001,.040),(w-.032,.275,.014),EDGE)
    drawer(c,'Lower drawer with finger pull',.044,.220)
    drawer(c,'Upper drawer with finger pull',.322,.470)
    def lathe(name,profile,mat,sides,rough,trans=0,deform=None):
        obj = quad.lathe(c.collection,name,profile,segments=sides,levels=1,deform=deform)
        obj.location = (-.002,.005,h)
        return finish(c,obj,name,mat,rough,trans)
    lathe('Lamp foot',[(.041,0),(.047,0),(.049,.002),(.050,.006),
                       (.048,.036),(.047,.050),(.044,.060),(.038,.070),
                       (.033,.073),(.030,.074),(.026,.074)],WINE,32,.40)
    # Outside ribs fade into the rolled lip. Smooth inner wall traps a real glass thickness.
    flute_profile = [(.023,.074),(.031,.074),(.034,.076),(.039,.080),(.043,.087),
                     (.044,.100),(.047,.186),(.048,.233),(.048,.242),
                     (.0475,.244),(.046,.2445),(.0453,.243),(.045,.238),
                     (.044,.18),(.041,.106),(.039,.092),(.035,.087),(.027,.085)]
    rings = []
    for j,(r,z) in enumerate(flute_profile):
        ring = []
        for i in range(160):
            a = math.tau*i/160
            amp = .0018*min(1,max(0,(z-.074)/.011),max(0,(.243-z)/.008)) if j <= 8 else 0
            radius = r+amp*math.cos(32*a)
            ring.append((radius*math.cos(a),radius*math.sin(a),z))
        rings.append(ring)
    glass = quad.skin(c.collection,'Lamp glass block',rings,levels=1)
    glass.location = (-.002,.005,h)
    finish(c,glass,'Lamp glass block',AMBER,.21,.78)
    return c.objects
