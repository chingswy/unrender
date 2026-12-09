"""A pegged valet with two sewn, open-front garments settled over their hooks."""
from mathutils import Vector
from scene.entities.work_forms import spin, swatch, tube
from scene.entities.work_garments import garment


def rack_frame(c):
    walnut=swatch('Oiled walnut',(.108,.047,.023),.43)
    hardware=swatch('Socket reveal',(.041,.023,.015),.48)
    spin(c,'Weighted plinth',0,0,[(.153,0),(.164,0),(.171,.0025),(.175,.007),
             (.175,.013),(.1725,.020),(.169,.023),(.164,.024),(.1615,.024),(.161,.0225),
             (.1595,.0225),(.159,.0243),(.155,.0246)],walnut,48)
    spin(c,'Socket',0,0,[(.025,.024),(.028,.024),(.0285,.027),(.028,.166),
                    (.0275,.174),(.026,.176),(.022,.176)],walnut)
    spin(c,'Socket bushing',0,0,[(.022,.1745),(.0235,.176),(.023,.177),(.020,.177)],hardware)
    shaft=spin(c,'Pole',0,0,[(.020,.160),(.021,.17),(.021,1.633),(.0207,1.637),
                              (.0185,1.638)],walnut)
    tips=[((0,0,1.493),(-.069,-.068,1.604)),((0,0,1.382),(-.093,-.007,1.474)),
          ((0,0,1.287),(.083,.013,1.368)),((0,0,1.17),(.112,0,1.258)),
          ((0,0,.703),(-.079,-.120,.797)),((0,0,.782),(-.032,-.091,.887))]
    pegs=[]
    for a,b in tips:
        a,b=Vector(a),Vector(b)
        axis=(b-a).normalized()
        pegs.append(tube(c,'Peg',[a,a+.010*axis,b-.006*axis,b,b+.0045*axis,b+.007*axis],
                         [.0088,.0095,.0095,.009,.0067,.0019],walnut,16))
    return [shaft]+pegs


def build(c):
    frame=rack_frame(c)
    knit=garment(c,True,frame)
    garment(c,False,[*frame,knit])
    return c.objects
