"""Registered room shell, stepped joinery and recessed fixtures in metres."""
from unrender.geometry.solids import Batch
from .sleep_geometry import finish


def build(c):
    paint = ('Warm plaster',(.515,.473,.46))
    floor = ('Warm grey floor',(.55,.52,.48))
    ceiling = ('Ceiling paint',(.70,.66,.63))
    wood = ('Walnut lining',(.103,.061,.042))
    trim = ('Painted skirting',(.71,.665,.63))
    black = ('Black fixture frame',(.016,.015,.018))
    blue = ('Blue opal diffuser',(.46,.68,.93))
    batch = Batch()
    colors = {}
    def slab(name, color, x0,x1,y0,y1,z0,z1):
        colors[color[0]] = color
        batch.box(name,color[0],x0,x1,y0,y1,z0,z1)

    H = 2.49
    slab('Floor',floor,-.10,4.1,-.105,3.90,-.10,0)
    slab('Ceiling',ceiling,-.10,4.1,-.105,3.90,H,H+.10)
    slab('U return',paint,4,4.1,-.105,3.90,0,H)
    slab('V return',paint,-.10,4,3.8,3.90,0,H)
    slab('Door reveal backing',('Shadow behind door',(.041,.031,.029)),0,4,-.105,-.066,0,H)
    for name,x0,x1,z0,z1 in [('Far plaster',0,1.900,0,H),('Near plaster',2.795,4,0,H),
                              ('Door lintel',1.900,2.795,2.051,H)]:
        slab(name,paint,x0,x1,-.066,0,z0,z1)
    slab('Flush door leaf',paint,1.904,2.791,-.046,-.001,.061,2.047)
    # Skirting is stepped in section. Reverse the section axes for the door wall.
    section = [(0,0),(.008,0),(.008,.0545),(.0073,.0566),(.0058,.057),(0,.057)]
    batch.prism_x('Continuous skirting',trim[0],0,4,section)
    colors[trim[0]] = trim
    toe = [(0,0),(.0874,0),(.0874,.0013),(.084,.0045),(.080,.005),(0,.005)]
    batch.prism_x('Door threshold',trim[0],1.900,2.795,toe)
    for name,y0,y1,z0,z1 in [('Far bed wall',0,.766,0,H),('Near bed wall',1.475,3.8,0,H),
                              ('Under panel',.766,1.475,0,.811),('Over panel',.766,1.475,2.134,H)]:
        slab(name,paint,-.10,0,y0,y1,z0,z1)
    slab('Exterior plaster skin',paint,-.105,-.10,0,3.8,0,H)
    slab('Light-box backing',black,-.10,-.047,.766,1.475,.811,2.134)
    # The opal face sits just behind the rim. A deep reveal creates a
    # second dark stripe in the native edge profile of this oblique view.
    lip = .002
    front = .002
    y0,y1 = .766 + lip, 1.475 - lip
    z0,z1 = .811 + lip, 2.134 - lip
    slab('Diffuser', blue, front-.009, front, y0, y1, z0, z1)
    rim = ('Anodised diffuser rim',(.23,.244,.252))
    for left,right in ((.766,y0),(y1,1.475)):
        slab('Light-box rim stile',rim,-.047,.003,left,right,.811,2.134)
    for bottom,top in ((.811,z0),(z1,2.134)):
        slab('Light-box rim rail',rim,-.047,.003,y0,y1,bottom,top)
    slab('Wainscot',wood,0,.013,0,3.8,0,.708)
    cap = [(0,.708),(.013,.708),(.015,.7094),(.015,.7128),(.0136,.714),(0,.714)]
    batch.span('Lining cap',wood[0],0,3.8,cap)
    # Both clipped corners are registered on the common underside of the
    # black fitting. The narrower opaque wing sits beside the luminous field.
    slab('Opaque ceiling wing',black,.096,.243,.105,.63,H-.040,H)
    slab('Ceiling light backing',black,.243,.69,.030,.63,H-.034,H)
    for u0,u1 in ((.243,.282),(.651,.69)):
        slab('Ceiling bezel stile',black,u0,u1,.030,.63,H-.040,H-.034)
    for v0,v1 in ((.030,.071),(.588,.63)):
        slab('Ceiling bezel rail',black,.282,.651,v0,v1,H-.040,H-.034)
    slab('Ceiling light field',('Frosted ceiling field',(.91,.89,.80)),.282,.651,.071,.588,H-.039,H-.034)
    for (name,key),obj in zip(batch.parts,batch.finish(c.collection,{})):
        finish(c,obj,name,colors[key])
    return c.objects
