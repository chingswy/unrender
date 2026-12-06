from scene.layout import P, START, END, cable_x, ground_batch

def build(ctx):
    b=ground_batch()
    # Closed shallow steel box, with inclined outer webs below the anchor shelves.
    stations=[START,P['near'],P['near']+P['length'],END]
    rings=[]
    for y in stations:
        left,right=cable_x('left',y)-.62,cable_x('right',y)+.62
        rings.append([(left,y,-.32),(left+2,y,-1.72),(right-2,y,-1.72),
                      (right,y,-.32),(right,y,0),(left,y,0)])
    b.loft('Closed deck and shoulders','asphalt',[r[::-1] for r in rings])
    # Continuous foundation with battered kerbs on the two exposed median faces.
    b.span('Median curb','concrete',START,END,[(-3.67,0),(-2.94,0),(-2.94,.046),
           (-2.982,.176),(-3.015,.20),(-3.597,.20),(-3.631,.176),(-3.67,.046)])
    for side in ('left','right'):
        ledge=[]
        for y in stations:
            x=cable_x(side,y)
            ledge.append([(x-.52,y,0),(x+.52,y,0),(x+.52,y,.21),(x-.52,y,.21)])
        b.loft('Continuous anchor shelf '+side,'concrete',[r[::-1] for r in ledge])
        sign=-1 if side=='left' else 1
        lip=[]
        for y in stations:
            x=cable_x(side,y)+sign*.60
            section=[(-.12,-.39),(.10,-.39),(.10,.005),(.072,.064),(-.12,.064)]
            ring=[(x+sign*u,y,z) for u,z in section]
            lip.append(ring[::-1] if sign>0 else ring)
        b.loft('Edge fascia and drip '+side,'steel',lip)
    return b.finish(ctx.group('Deck','Roadway'),ctx.mats)
