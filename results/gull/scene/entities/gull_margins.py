"""Cambered scapulars, wing coverts, remiges and rectrices in the gull's rest frame."""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from unrender.geometry import creature, feathers
from scene.entities.gull import H, xyz


class Mantle:
    """Surface from the visible lower wing border around the shoulder to the back."""

    def __init__(self,trunk,wing):
        graph = bpy.context.evaluated_depsgraph_get()
        skins = [(o.matrix_world.copy(),o.matrix_world.inverted(),BVHTree.FromObject(o,graph))
                 for o in (trunk,wing)]
        self.stations = np.linspace(0,1,85)
        self.across = np.linspace(-.20,1,45)
        grid = np.empty((len(self.stations),len(self.across),3))
        ticks = (0,.16,.32,.48,.64,.80,1)
        for i,s in enumerate(self.stations):
            lower_y = np.interp(s,ticks,(-.286,-.258,-.240,-.208,-.131,.002,.258))
            lower_z = np.interp(s,ticks,(.648,.591,.528,.465,.381,.319,.252))
            ridge_y = np.interp(s,ticks,(-.170,-.128,-.080,-.010,.090,.210,.405))
            free_x = np.interp(s,ticks,(.10,.13,.16,.17,.15,.096,.042))
            top = np.interp(s,ticks,(.705,.654,.596,.537,.461,.375,.294))
            w = np.clip((s-.62)/.34,0,1)
            w *= w*(3-2*w)
            for j,q in enumerate(self.across):
                angle = 1.48*q
                ray = Vector((math.cos(angle),0,math.sin(angle)))
                y = lower_y+(ridge_y-lower_y)*q
                foot = Vector(xyz((0,y,lower_z)))
                source = foot+ray*.22
                hits = []
                for world,inv,bvh in skins:
                    hit = bvh.ray_cast(inv@source,inv.to_3x3()@-ray,.28)[0]
                    if hit is not None:
                        hits.append(world@hit)
                flight = Vector((.005+free_x*ray.x,y,lower_z+(top-lower_z)*ray.z))
                if hits:
                    skin = max(hits,key=lambda p:p.dot(ray))/H
                    # At the wrist some rays still hit the rump. Keep the
                    # entire visible border on the outside of that volume.
                    base = foot/H
                    radius = (skin-base).dot(ray)
                    if radius>0:
                        radius += w*max(0.,(flight-base).dot(ray)-radius)
                        flight = base+ray*float(radius)
                grid[i,j] = flight
        # The smooth support bridges the union of the torso and folded upper arm.
        for _ in range(3):
            grid[1:-1] = .25*(grid[:-2]+2*grid[1:-1]+grid[2:])
            grid[:,1:-1] = .25*(grid[:,:-2]+2*grid[:,1:-1]+grid[:,2:])
        # Folded secondary quills add volume over the rear flank. The surface
        # rejoins the body along both margins of the tract.
        wrist = np.exp(-((grid[:,:,2]-.371)/.074)**2)
        grid[:,:,0] += .019*wrist*np.maximum(0,np.sin(np.pi*self.across))
        ds,dq = np.gradient(grid,axis=(0,1))
        normals = np.cross(ds,dq)
        self.normals = normals/np.maximum(np.linalg.norm(normals,axis=2,keepdims=True),1e-10)
        self.grid = grid

    def cell(self,s,q):
        a = max(0,min(.999999,s))*(len(self.stations)-1)
        b = max(0,min(.999999,(q-self.across[0])/(1-self.across[0])))*(len(self.across)-1)
        i,j = int(a),int(b)
        a,b = a-i,b-j
        return i,j,a,b

    def sample(self,s,q):
        i,j,a,b=self.cell(s,q)
        def interp(field):
            v,w = field[i:i+2,j:j+2]
            return Vector((1-a)*((1-b)*v[0]+b*v[1])+a*((1-b)*w[0]+b*w[1]))
        return interp(self.grid),interp(self.normals).normalized()


    def fit_outer_webs(self,objects):
        """Measure the overlap surface after the grey rows have been laid."""
        bpy.context.view_layer.update()
        graph=bpy.context.evaluated_depsgraph_get()
        verts,faces=[],[]
        for obj in objects:
            mesh=obj.evaluated_get(graph).data
            start=len(verts)
            verts.extend(obj.matrix_world@v.co for v in mesh.vertices)
            faces.extend(tuple(start+i for i in poly.vertices) for poly in mesh.polygons)
        surface=BVHTree.FromPolygons(verts,faces)
        heights=np.zeros(self.grid.shape[:2])
        for i,j in np.ndindex(heights.shape):
            base=Vector(self.grid[i,j])*H
            n=Vector(self.normals[i,j])
            hit=surface.ray_cast(base+.008*n,-n,.016)[0]
            if hit is not None:
                heights[i,j]=(hit-base).dot(n)
        # Bridge the submillimetre steps between neighbouring overlapped vanes.
        for _ in range(2):
            heights[1:-1]=.25*(heights[:-2]+2*heights[1:-1]+heights[2:])
            heights[:,1:-1]=.25*(heights[:,:-2]+2*heights[:,1:-1]+heights[:,2:])
        self.outer_height=heights

    def exposed(self,s,q):
        p,n=self.sample(s,q)
        i,j,a,b=self.cell(s,q)
        v,w=self.outer_height[i:i+2,j:j+2]
        height=(1-a)*((1-b)*v[0]+b*v[1])+a*((1-b)*w[0]+b*w[1])
        return H*p+float(height)*n,n


def laid_pair(col,name,surface,color,material,spans=16):
    return creature.paired(col,name,(0,0,0),
            lambda c,n:feathers.closed_vane(c,n,surface,color,material,spans=spans))


def mantle_tuck(s,q):
    """Depth of the proximal and ventral wing margins beneath the body plumage."""
    inner = max(0.,min(1.,(.39-s)/.23))
    lower = max(0.,min(1.,(.22-q)/.20))*max(0.,min(1.,(.69-s)/.40))
    return .0025*inner*inner*(3-2*inner)+.00115*lower*lower


def border_pigment(rgb,s,q):
    # Outer webs of the innermost grey coverts lighten into the flank plumage.
    ventral = max(0.,min(1.,(.29-q)/.25))
    proximal = max(0.,min(1.,(.40-s)/.22))
    edge = max(.66*ventral*ventral,.68*proximal*proximal)
    return (1-edge)*np.asarray(rgb)+edge*np.array((.67,.67,.65))


def coverts(col,mantle,material):
    # One feather bed continues below the independent grey webs. Its narrow
    # lower lip is visible at the same boundary in both the side and photo views.
    def bed(t,u):
        s,web = feathers.rounded_outline(t,u,.045,.83)
        q = .50+.487*web
        station = .155+.835*s
        p,n = mantle.sample(station,q)
        return p*H+n*(.00029-mantle_tuck(station,q)),n,.00048
    def lining(c,name):
        def pigment(t,u):
            s,web=feathers.rounded_outline(t,u,.045,.83)
            return border_pigment((.295,.326,.370),.155+.835*s,.50+.487*web)
        return feathers.closed_vane(c,name,bed,pigment,material,
                                    spans=38,lanes=np.linspace(-1,1,29))
    creature.paired(col,'Mantle lining',(0,0,0),lining)

    # Long flight coverts are overlapped by successively shorter rows towards
    # the shoulder. The outer few ranks continue across the folded wrist.
    rows = [
        # tract, count, first root, run, transverse limits, half width, bed height, linear RGB
        ('Secondaries',9,.32,.64,(.100,.70),.096,.00020,(.289,.322,.366)),
        ('Tertials',5,.25,.68,(.54,.806),.123,.00041,(.282,.316,.365)),
        ('Greater coverts',9,.235,.435,(.130,.77),.107,.00052,(.302,.335,.377)),
        ('Median coverts',8,.175,.31,(.133,.77),.111,.00064,(.333,.363,.396)),
        ('Scapulars',6,.17,.398,(.58,.808),.109,.00077,(.316,.352,.405)),
        ('Lesser coverts',8,.145,.205,(.137,.79),.119,.00084,(.379,.404,.438)),
    ]
    rng = np.random.default_rng(2840)
    for name,count,root,run,ranks,half_width,layer,rgb in rows:
        for i in range(count):
            f = i/(count-1)
            q0 = np.interp(f,(0,1),ranks)
            begin = root+.038*f+rng.uniform(-.007,.007)
            length = run*(.85+.16*f+rng.uniform(-.045,.045))
            flight = name in ('Secondaries','Tertials')
            if flight:
                length = min(.985-begin,run*(.948-.026*f)+rng.uniform(-.011,.012))
            value = rng.uniform(.92,1.055)
            marked = name in ('Greater coverts','Median coverts') and i in (1,2,4)
            def surface(t,u):
                s,web = feathers.rounded_outline(t,u,cap=.045 if flight else .095,end_width=.76)
                q = q0+.052*s+.024*math.sin(math.pi*s)+half_width*web
                p,n = mantle.sample(begin+length*s,q)
                camber = .00014*(1-u*u)+.000075*math.exp(-(u/.12)**2)
                lift = .00069+layer*(.30+.70*t)+.00030*t-.00110*(1-t)**3
                # A gentle rolled edge casts a soft, narrow shadow on its neighbour.
                p = H*p+n*(lift+camber-.00012*web-mantle_tuck(begin+length*s,q))
                return p,n,.00036
            def pigment(t,u):
                shaft = math.exp(-(u/.10)**2)
                base = np.array(rgb)*value*(.90+.10*t)+.022*shaft
                if marked:
                    mark = math.exp(-((t-.75)/.21)**2-((u+.77)/.16)**2)
                    base += .23*mark*(np.array((.36,.326,.302))-base)
                s,web = feathers.rounded_outline(t,u,cap=.045 if flight else .095,end_width=.76)
                q = q0+.052*s+.024*math.sin(math.pi*s)+half_width*web
                base = border_pigment(base,begin+length*s,q)
                rim = abs(u)**5*(.30 if flight else .17)*min(1.,t*2.7)
                tip = (.51 if flight else .24)*max(0.,(t-.90)/.10)
                return base+(np.array((.87,.88,.86))-base)*max(rim,tip)
            laid_pair(col,f'{name} {i+1:02}',surface,pigment,material)

    tracts = tuple(row[0] for row in rows)+('Mantle lining','Folded wing')
    shell = [o for o in col.objects if o.type=='MESH' and o.name.endswith('.R')
             and o.name.startswith(tracts)]
    mantle.fit_outer_webs([col.objects['Trunk, neck and crown'],*shell])

    # Small feathers grow from the white shoulder and lap over the grey roots.
    # Each is seated separately and ends at a slightly different depth on the fold.
    for row in range(2):
        for i in range(18):
            lane = -.032+i*.056+.025*row+rng.uniform(-.012,.012)
            begin = .090+.046*row+.045*max(0.,lane)+rng.uniform(-.012,.012)
            length = rng.uniform(.09,.15)+.022*row
            def shoulder_web(t,u):
                s,web = feathers.rounded_outline(t,u,.115,.74)
                q = lane+.029*s+.048*web
                p,n = mantle.exposed(begin+length*s,q)
                lift = -.00034+.00048*s+.00004*(1-u*u)
                return p+n*lift,n,.00013
            def shoulder_pearl(t,u):
                w = (.18+.18*t)*row+.07*abs(u)
                return (1-w)*np.array((.68,.675,.657))+w*np.array((.43,.46,.49))
            laid_pair(col,f'Shoulder contours {row+1}-{i+1:02}',shoulder_web,shoulder_pearl,material,10)

    # Flank feathers start on the breast side of the fold. Their free tips turn
    # onto the lower coverts and conceal the seam along the lateral shoulder.
    for row in range(2):
        for i in range(44):
            f = i/43
            begin = .15+.67*f+.009*row+rng.uniform(-.006,.006)
            length = rng.uniform(.036,.066)
            lane = -.053+.043*row+rng.uniform(-.014,.014)
            reach = .056+.027*row+.015*(1-f)+rng.uniform(-.009,.009)
            tone = rng.uniform(.62,.69)
            def fringe(t,u):
                s,web = feathers.rounded_outline(t,u,.13,.68)
                q = lane+reach*s+.021*web
                p,n = mantle.exposed(begin+s*length,q)
                lift = -.00024+.00037*t+.000035*(1-u*u)
                return p+n*lift,n,.00013
            def pearl(t,u):
                tip = (.21+.12*row)*t**2
                base = np.array((tone,tone*.995,tone*.975))
                return base+tip*(np.array((.44,.457,.47))-base)
            laid_pair(col,f'Flank contours {row+1}-{i+1:02}',fringe,pearl,material,10)


def flight_stack(col,material):
    """Eight almost parallel primaries laid above the broad, shorter tail fan."""
    ticks = (.08,.16,.24,.32,.43,.55,.67,.70)
    for i in range(8):
        f = i/7
        start = .173+.033*f
        end = (.365,.413,.485,.545,.595,.625,.654,.678)[i]
        def surface(t,u):
            s,web = feathers.rounded_outline(t,u,cap=.055,end_width=.52)
            y = start+(end-start)*s
            cx = np.interp(y,ticks,(.125,.104,.082,.066,.048,.031,.018,.016))
            h = np.interp(y,ticks,(.389,.352,.305,.270,.239,.210,.193,.187))
            # The inner webs overlap the next shaft. A banked, cambered section
            # carries the dark face down the outside of the pale rectrices.
            cx += (.5-f)*np.interp(y,(.16,.39,.67),(.046,.055,.017))
            h += (f-.5)*np.interp(y,(.16,.39,.67),(.032,.028,.009))
            width = (.032 if u<0 else .023)*web
            tuck = max(0.,min(1.,(.34-y)/.16))
            x = cx+width-.047*tuck*tuck
            z = h-.57*width+.0022*(1-u*u)*math.sin(math.pi*t)-.0035*(1-f)-.018*tuck*tuck
            # The shortest inner primaries wrap the near edge of the tail.
            # Their downward-curved ends appear in front of the pale fan.
            curl = min(1.,max(0.,(s-.32)/.68))
            z -= .054*max(0.,1-f/.37)**1.3*curl*curl*(3-2*curl)
            n = Vector((.57,0,1)).normalized()
            return Vector(xyz((x,y,z))),n,H*.0013
        def pigment(t,u):
            shaft = math.exp(-(u/.085)**2)
            ink = np.array((.0060,.0063,.0078))*(.76+.60*f)
            ink += .006*shaft+.013*abs(u)**5+.002*max(0.,-u)
            # The basal webs are covered by the silvery secondaries. Their
            # transition to the black distal web runs along each individual shaft.
            base = .56*max(0.,1-t/.49)**2
            ink += base*(np.array((.28,.31,.35))-ink)
            # Small rounded apical spots on the outer remiges, with narrow
            # warm-grey wear along the margin of the inner feathers.
            spot = max(0,min(1,(t-(.925+.012*(i%3)))/.044))*(1-.42*abs(u)**2)
            return ink+(np.array((.82,.83,.81))-ink)*spot*(.97 if i>=4 else .44)
        laid_pair(col,f'Primaries {i+1:02}',surface,pigment,material,spans=24)


def tail_fan(col,material):
    for i in range(6):
        f = i/5
        def tail(t,u):
            s,web = feathers.rounded_outline(t,u,cap=.10,end_width=.71)
            x = .008+.033*f+(.003+.045*f)*s+.028*web
            y = .112+(.373-.057*f)*s
            z = .321-(.106+.024*f)*s-.010*f+.005*math.sin(math.pi*s)-.010*web
            return Vector(xyz((x,y,z))),Vector((0,.28,1)).normalized(),H*.0015
        def pearl(t,u):
            gray = .66+.068*t+.045*abs(u)**3-.052*f
            return (gray*.987,gray,gray*1.015)
        laid_pair(col,f'Rectrix {i+1:02}',tail,pearl,material)


def plumage(col,trunk,material):
    bpy.context.view_layer.update()
    mantle = Mantle(trunk,col.objects['Folded wing.R'])
    black = feathers.material('Flight feather eumelanin',barbs=98,contrast=.075,barb_sweep=.090)
    bs = black.node_tree.nodes['Principled BSDF']
    bs.inputs['Specular IOR Level'].default_value=.060
    bs.inputs['Sheen Weight'].default_value=.018
    bs.inputs['Roughness'].default_value=.78
    flight_stack(col,black)
    tail_fan(col,material)
    coverts(col,mantle,material)
