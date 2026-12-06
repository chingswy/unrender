"""Cab-over box truck. Longitudinal and height stations follow the generated side elevation."""
import math
import bpy
from .mesh import Batch


class Truck:
    # Pixel datums of the supplied side cell: rear post 99, roof 54, tyre contact 407.
    def __init__(self, batch, layout):
        self.g = batch
        v = layout['truck']
        self.x,self.y,self.w = v['x'],v['rear'],v['width']
        self.unit = v['height'] / (407-54)
        self.ground = self.x*layout['crossfall']

    def point(self, transverse, station, down):
        return (self.x+transverse*self.w, self.y+(station-99)*self.unit,
                self.ground+(407-down)*self.unit)

    def box(self,name,mat,x0,x1,u0,u1,v0,v1):
        a=self.point(x0,u0,v1)
        b=self.point(x1,u1,v0)
        self.g.box(name,mat,a[0],b[0],a[1],b[1],a[2],b[2])

    def side(self,name,mat,x0,x1,outline):
        yz=[self.point(0,u,v)[1:] for u,v in outline]
        self.g.prism_x(name,mat,self.x+x0*self.w,self.x+x1*self.w,yz)

    def rod(self,name,mat,a,b,r,sides=12):
        self.g.rod(name,mat,self.point(*a),self.point(*b),r,sides)

    def cargo(self):
        # Real top/bottom extrusions and joints between the three side sheets.
        self.box('Cargo core','cargo',-.486,.486,101,654,55,307)
        for a,b in [(104,265),(266,457),(458,651)]:
            for lower,upper,mat in [(63,146,'truck upper'),(146,294,'cargo')]:
                self.box('Cargo side sheets',mat,-.496,.496,a,b,lower,upper)
        for v in (55,296):
            self.box('Cargo edge rails','brushed',-.5,.5,100,654,v,v+8)
        for u in (100,645):
            self.box('Corner posts','metal',-.500,.500,u,u+9,55,306)
            self.box('Roof corner caps','edge',-.500,.500,u,u+10,54,62)
        self.box('Cargo roof sheet','truck upper',-.489,.489,109,645,55,59)
        self.box('Cab end cargo wall','truck upper',-.482,.482,653,655,62,299)
        for x in (-.47,.47):
            self.box('Cargo front marker','amber',x-.020,x+.020,653,656,60,64)

    def rear_doors(self):
        self.box('Rear aperture seal','rubber',-.483,.483,99.6,103,60,302)
        for lo,hi in [(-.466,-.003),(.003,.466)]:
            for z0,z1,mat in [(62,141,'truck upper'),(143,298,'cargo')]:
                self.box('Rear door skins',mat,lo,hi,99,101,z0,z1)
            for v in (160,181,208,236,264,290):
                self.box('Rear pressed folds','cargo',lo+.012,hi-.012,98.5,99.2,v,v+1.25)
        for sign in (-1,1):
            def limits(middle,half):
                return (sign*middle-half,sign*middle+half)
            for v in (89,134,171,223,273):
                self.box('Rear strap hinges','metal',*limits(.455,.040),96,100,v-1.8,v+1.8)
                self.rod('Hinge pins','brushed',(sign*.478,96,v-4),(sign*.478,96,v+4),.014)
            bar=sign*.238
            self.rod('Door lock rods','metal',(bar,96.8,151),(bar,96.8,309),.014)
            for v in (156,211,281,301):
                self.box('Rod guide collars','brushed',bar-.014,bar+.014,95.1,98.3,v-1.9,v+1.9)
            self.rod('Lock levers','metal',(bar,95.4,286),(bar-sign*.091,95.4,286),.011)
            self.box('Warning board surrounds','edge',*limits(.280,.039),93.8,97,219,278)
            self.box('Reflector backing','panel upper',*limits(.280,.029),93.4,93.8,222,275)
            for v in (225,241,257):
                x=sign*.280
                poly=[(x-.029,v+4),(x+.029,v-4),(x+.029,v+2),(x-.029,v+10)]
                self.g.span('Reflective diagonals','metal',self.point(0,93.1,0)[1],self.point(0,93.4,0)[1],
                            [(self.point(t,0,z)[0],self.point(0,0,z)[2]) for t,z in poly])
            self.box('Rear lamp carrier','rubber',*limits(.384,.095),99,126,317,346)
            self.box('Rear red optics','red',*limits(.385,.063),97.6,99.5,322,339)
            self.box('Reversing lens','panel upper',*limits(.384,.024),96.9,97.7,325,335)
            self.box('Rear clearance lenses','amber',*limits(.425,.023),98.4,99.4,58,61)
            self.box('Underride supports','edge',*limits(.29,.026),126,145,314,367)
        self.box('Licence plate frame','edge',-.096,.096,112,115,325,341)
        self.box('Licence plate','panel upper',-.075,.075,111,112,328,337)
        self.box('Rear underride rail','metal',-.41,.41,106,145,361,371)

    def wheel(self,x,u,side,dual=False):
        # Revolved asymmetric cross-section: crowned tread, recessed rim dish and raised hub.
        def spun(name,mat,rings,cap=False,vents=False,n=64):
            verts=[]
            faces=[]
            for dx,r in rings:
                for i in range(n):
                    t=2*math.pi*i/n
                    verts.append(self.point(x+side*dx,u+r*math.cos(t),361-r*math.sin(t)))
            for row in range(len(rings)-1):
                for i in range(n):
                    if vents and row==2 and i%8 in (1,2,3):
                        continue
                    a=row*n+i
                    b=row*n+(i+1)%n
                    faces.append((a,b,b+n,a+n))
            if cap:
                faces.append(tuple(range((len(rings)-1)*n,len(rings)*n)))
            if side<0:
                faces=[f[::-1] for f in faces]
            self.g.solid(name,mat,verts,faces)
        spun('Pneumatic tyres','rubber',[(-.052,27),(-.052,37),(-.045,42),(-.035,45),(-.026,46),
             (-.019,46),(-.016,45.3),(-.013,46),(.010,46),(.013,45.3),(.016,46),(.028,46),
             (.039,43.6),(.048,40.4),(.050,37),(.048,32),(.045,28.2),(-.052,27)])
        if dual:
            return
        spun('Sidewall moulding','tread',[(.050,37.7),(.051,37.2),(.051,36.8),(.050,36.4)])
        spun('Dark wheel well','reveal',[(.023,28),(.024,28)],True)
        spun('Wheel rim flanges','brushed',[(.040,29.4),(.052,29.4),(.056,28.5),(.056,27.0),
             (.052,26.1),(.030,24.8),(.027,23.6)])
        spun('Vented stamped wheel centres','metal',[(.027,24.3),(.033,23.8),(.041,22.4),
             (.050,18.0),(.054,16.4),(.056,12)],True,True)
        spun('Axle hub caps','brushed',[(.055,11.8),(.066,10.8),(.071,9),(.072,7.6)],True)
        for i in range(8):
            t=2*math.pi*i/8
            q=u+14.4*math.cos(t)
            z=361-14.4*math.sin(t)
            self.rod('Lug nuts','brushed',(x+side*.054,q,z),(x+side*.062,q,z),.014,6)

    def underbody(self):
        for sign in (-1,1):
            x=sign*.254
            self.box('Chassis longitudinals','edge',x-.026,x+.026,121,799,307,338)
            for u in (295,709):
                self.wheel(sign*.411,u,sign)
                if u==295:
                    self.wheel(sign*.306,u,sign,True)
                t=math.radians
                outer=[(u+56*math.cos(t(i)),361-56*math.sin(t(i))) for i in range(12,170,6)]
                inner=[(u+51*math.cos(t(i)),361-51*math.sin(t(i))) for i in reversed(range(12,170,6))]
                self.side('Steel wheel arches','edge',sign*.29,sign*.464,outer+inner)
                self.side('Trailing mud flaps','rubber',sign*.29,sign*.463,
                          [(u-55,346),(u-51,346),(u-53,386),(u-57,389)])
                for spring in range(3):
                    self.side('Leaf springs','edge',x-.026,x+.026,[(u-51+spring*7,342+spring*2),
                              (u,351+spring*2),(u+51-spring*7,342+spring*2),
                              (u+51-spring*7,345+spring*2),(u,354+spring*2),(u-51+spring*7,345+spring*2)])
            self.box('Side guard rails','metal',sign*.38-.015,sign*.38+.015,356,650,356,364)
            for u in (377,502,645):
                self.box('Side guard brackets','edge',sign*.38-.013,sign*.38+.013,u,u+4,309,358)
            for u in (129,617):
                self.box('Side marker mounts','rubber',sign*.488-.005,sign*.488+.005,u,u+11,306,314)
                self.box('Side amber markers','amber',sign*.495-.003,sign*.495+.003,u+1,u+10,308,312)
        for u in (295,709):
            self.rod('Axle housings','edge',(-.42,u,361),(.42,u,361),.090)
            self.rod('Differential cases','reveal',(-.071,u,362),(.071,u,362),.154,20)
        for u in (150,335,503,644):
            self.box('Frame crossmembers','edge',-.27,.27,u,u+7,313,331)
        self.box('Fuel tank','metal',-.395,-.12,478,604,323,361)
        for u in (492,587):
            self.box('Fuel tank straps','edge',-.4,-.116,u,u+4,322,361)
        self.box('Battery housing','reveal',.15,.375,496,582,321,355)
        self.box('Battery cover','edge',.15,.38,494,584,319,324)

    # Windshield and front fascia follow this crown in plan and the cab tilt in elevation.
    nose_profile=[(143,748),(150,772),(160,779),(176,783),(223,793),(242,799),
                  (259,805),(285,807),(308,807),(329,800)]
    def nose(self,x,v):
        data=self.nose_profile
        for (z0,u0),(z1,u1) in zip(data,data[1:]):
            if v<=z1:
                u=u0+(u1-u0)*max(0,(v-z0)/(z1-z0))
                break
        else:
            u=data[-1][1]
        return u-11.5*(abs(x)/.46)**4

    def nose_band(self,name,mat,rows,offset,xc=0):
        # Row width varies with height. Facets follow the same crown as the cab.
        rings=[]
        for v,half in rows:
            xs=[xc+half*i/4 for i in range(-4,5)]
            rings.append([self.point(x,self.nose(x,v)+offset,v) for x in xs])
        verts=sum(rings,[])
        faces=[(r*9+i,r*9+i+1,(r+1)*9+i+1,(r+1)*9+i)
               for r in range(len(rows)-1) for i in range(8)]
        self.g.solid(name,mat,verts,faces)

    def cab(self):
        # Lower body follows the circular front wheel arch all the way through the shell.
        body=[(665,328),(659,291),(659,241)]
        front=[v for v,_ in self.nose_profile if v>=242]
        arch=[(761,329),(756,323),(745,312),(731,306),(713,302),(699,303),
              (684,308),(671,317),(665,328)]
        rings=[]
        for x in (-.46,-.427,-.35,0,.35,.427,.46):
            profile=body+[(self.nose(x,v),v) for v in front]+arch[:-1]
            rings.append([self.point(x,u,v) for u,v in profile[::-1]])
        self.g.loft('Sculpted tilting cab','body white',rings)
        self.side('Cab roof pressing','body white',-.449,.449,
                  [(660,166),(662,155),(672,146),(688,143),(747,143),(759,149),(765,159),
                   (769,165),(754,158),(687,158),(670,165)])
        self.side('Back of cab','body white',-.446,.446,[(659,242),(659,168),(670,151),
                  (680,151),(671,169),(671,242)])
        self.side('Cabin dashboard','cabinet',-.403,.403,[(753,229),(784,226),(796,239),(796,247),(751,245)])
        self.box('Cab back lining','cabinet',-.427,.427,671,673,161,240)
        for seat in (-.225,.225):
            self.box('Seat cushions','cabinet',seat-.121,seat+.121,688,730,235,245)
            self.side('Seat backrests','cabinet',seat-.125,seat+.125,
                      [(680,201),(691,201),(705,238),(692,240)])
            self.box('Head restraints','rubber',seat-.072,seat+.072,682,693,179,202)
        wheel=[]
        for i in range(21):
            t=i*math.pi/10
            wheel.append((-.237+.074*math.cos(t),748+8*math.sin(t),227+9*math.sin(t)))
        for a,b in zip(wheel,wheel[1:]):
            self.rod('Steering wheel rim','rubber',a,b,.014,8)
        self.side('Roof air deflector','panel upper',-.375,.375,
                  [(671,142),(670,104),(673,98),(681,100),(744,127),(760,140),(757,144),(699,140)])
        for side in (-.30,.30):
            self.box('Deflector shoes','edge',side-.016,side+.016,685,712,139,146)
        for sign in (-1,1):
            x=sign*.46
            def trim(name,mat,depth,outline):
                self.side(name,mat,x+sign*depth,x+sign*(depth+.0025),outline)
            outline=[(679,291),(679,210),(700,214),(716,220),(777,239),(790,237),(792,281),(786,290),(723,285)]
            trim('Door perimeter gasket','reveal',0,outline)
            trim('Cab doors','body white',.003,[(681,288),(682,213),(700,217),(716,223),(778,242),
                 (787,240),(789,279),(785,287),(723,282)])
            trim('Rear door pillar','body white',.001,[(661,244),(661,169),(674,151),(684,151),(684,243)])
            # Open the leaf below the light and build the window surround as an annulus.
            # The closed lower door skin meets the belt line running under the glass.
            outer=[(680,160),(755,153),(771,162),(782,198),(791,239),(785,244),(714,225),(698,218),(680,211)]
            inner=[(698,162),(757,162),(769,169),(778,198),(783,237),(776,239),(717,220),(704,215),(698,207)]
            ext=[self.point(x+sign*.008,u,v) for u,v in outer]
            ins=[self.point(x+sign*.009,u,v) for u,v in inner]
            n=len(ext)
            quads=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
            self.g.solid('Window frames','body white',ext+ins,quads)
            glass=[(702,166),(756,166),(766,172),(774,198),(779,232),(776,234),(718,216),(708,211),(702,205)]
            border=[self.point(x+sign*.010,u,v) for u,v in glass]
            self.g.solid('Window rubbers','rubber',ins+border,quads)
            trim('Side window glass','window glass',.008,glass)
            trim('Door release recesses','rubber',.007,[(694,264),(697,260),(708,260),(715,264),(715,272),(694,272)])
            trim('Door handles','edge',.010,[(697,265),(712,265),(712,268),(697,268)])
            self.side('Cab entry step','edge',sign*.30,sign*.461,[(763,316),(795,316),(795,349),(766,350)])
            self.box('Step tread','metal',*sorted((sign*.30,sign*.46)),766,795,345,348)
            for v in (177,206):
                self.rod('Mirror bracket','edge',(sign*.444,778,v-11),(sign*.565,788,v-11),.015)
                self.rod('Mirror arm','edge',(sign*.565,788,v-11),(sign*.570,796,v+4),.016)
            for bot,top in [(170,198),(202,216)]:
                self.side('Mirror casings','rubber',sign*.544,sign*.621,
                          [(795,bot+2),(798,bot),(805,bot+2),(808,top-4),(805,top),(799,top)])
                self.box('Mirror insert','smoked glass',*sorted((sign*.551,sign*.611)),794.1,795,bot+3,top-3)
        # Glazing is open into the cab. Build gaskets only around the perimeter.
        rows=[(157,.355),(159,.386),(165,.401),(180,.405),(220,.412),
              (229,.407),(233,.391),(235,.357)]
        self.nose_band('Front windscreen','window glass',rows,2.1)
        self.nose_band('Cab brow','body white',[(145,.420),(150,.446),(155,.458),(157,.458)],2.)
        self.nose_band('Windscreen upper rubber','rubber',[(155,.352),(157,.355)],2.3)
        self.nose_band('Front scuttle','body white',[(235,.458),(239,.458),(243,.455)],2.)
        self.nose_band('Windscreen lower rubber','rubber',[(235,.357),(238,.354)],2.3)
        for sign in (-1,1):
            for name,mat in [('Windscreen side seals','rubber'),('A pillars','body white')]:
                verts=[]
                for v,half in rows:
                    limits=(half,half+.012) if mat=='rubber' else (half+.012,.459)
                    for d in limits:
                        xx=sign*d
                        verts.append(self.point(xx,self.nose(xx,v)+2.1,v))
                self.g.solid(name,mat,verts,[(j,j+1,j+3,j+2) for j in range(0,len(verts)-2,2)])
        self.box('Dash mirror','edge',-.055,.055,770,774,165,170)
        for sign in (-1,1):
            a,b=sign*.071,sign*.288
            self.rod('Wiper arms','edge',(a,self.nose(a,239)+3.1,239),(b,self.nose(b,229)+4,229),.010)
            self.rod('Wiper blades','rubber',(b-sign*.135,self.nose(b-sign*.135,232)+4,232),
                     (b+sign*.054,self.nose(b+sign*.054,227)+4,227),.013)
        self.nose_band('Grille surround','metal',[(280,.308),(283,.318),(302,.289),(310,.270)],1.6)
        for v,width in [(284,.281),(292,.245),(300,.216)]:
            self.nose_band('Grille air slots','rubber',[(v,width),(v+3.2,width-.012)],2.2)
        self.side('Front wrap bumper','edge',-.456,.456,[(789,318),(806,318),(811,322),(811,342),
                  (808,355),(805,359),(790,359),(786,355),(786,323)])
        self.box('Front bumper intake','rubber',-.212,.212,810,811.7,336,347)
        self.box('Front licence bracket','metal',-.083,.083,811.5,813,323,339)
        for sign in (-1,1):
            for name,mat,v,z,w,offset in [('Headlight surrounds','metal',287,314,.071,2.),
                       ('Headlight lenses','panel upper',292,311,.058,2.8)]:
                self.nose_band(name,mat,[(v,w*.60),(z-5,w),(z,w)],offset,sign*.375)
            self.nose_band('Turn indicators','amber',[(289,.012),(311,.012)],3.,sign*.436)
            self.box('Fog bezels','rubber',sign*.355-.066,sign*.355+.066,810,812,327,346)
            self.box('Lower fog lenses','brushed',sign*.355-.052,sign*.355+.052,812,813.5,330,343)
            for v in (300,304,308):
                self.nose_band('Headlamp prism ribs','brushed',[(v,.043),(v+.7,.043)],3.2,sign*.375)


def build(ctx):
    a,coll,materials=ctx
    g=Batch(a)
    v=Truck(g,a)
    v.cargo()
    v.rear_doors()
    v.underbody()
    v.cab()
    objects=g.finish(coll,materials)
    # Castings, stamped leaves and bumper corners catch light at their true scale.
    widths={'Sculpted tilting cab':.022,'Roof air deflector':.03,'Front wrap bumper':.046,
            'Fog bezels':.009,'Lower fog lenses':.006,'Mirror casings':.021,'Mirror insert':.010,'Battery housing':.028,'Fuel tank':.055,
            'Cab doors':.004,'Rear lamp carrier':.016,'Rear underride rail':.012,
            'Cab roof pressing':.024,'Seat backrests':.041,'Head restraints':.046,
            'Corner posts':.011,'Roof corner caps':.009,'Rear red optics':.008}
    for obj in objects:
        if obj.name in widths:
            bevel=obj.modifiers.new('Rolled edges','BEVEL')
            bevel.width=widths[obj.name]
            bevel.segments=3
            bevel.harden_normals=True
            obj.modifiers.new('Face weighted normals','WEIGHTED_NORMAL')
    return objects


def cargo_wear():
    # Limit the patina to the rear metalwork. Generated side skins retain their own finish.
    for obj in ("Rear strap hinges","Rod guide collars","Door lock rods","Lock levers"):
        part=bpy.data.objects[obj]
        mat=part.data.materials[0].copy()
        mat.name=obj+" / rubbed finish"
        part.data.materials[0]=mat
        p=mat.node_tree.nodes["Principled BSDF"]
        p.inputs["Base Color"].default_value=(.56,.45,.41,1)
        p.inputs["Metallic"].default_value=.42
        p.inputs["Roughness"].default_value=.40
