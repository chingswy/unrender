"""A mitred black moulding around a recessed mount on the bed wall."""
from .sleep_geometry import finish


def build(c):
    y, z = 2.460, 1.425
    w, h = .632, .706
    black = ('Ebonised picture moulding', (.013,.012,.015))
    # One closed extrusion. Each profile station meets the adjacent rail at a mitre.
    contour = [(0,.0004), (.001,0), (.035,0), (.040,.001),
               (.041,.003), (.035,.011), (.024,.020), (.019,.021),
               (.015,.018), (.015,.012), (0,.012)]
    verts = []
    for x, inset in contour:
        for sy, sz in ((-1,-1),(1,-1),(1,1),(-1,1)):
            verts.append((x, y+sy*(w/2-inset), z+sz*(h/2-inset)))
    faces = []
    for i in range(len(contour)):
        j = (i+1) % len(contour)
        for k in range(4):
            n = (k+1)%4
            faces.append((4*i+k,4*i+n,4*j+n,4*j+k))
    finish(c, c.mesh('Mitred black frame',verts,faces,.00035), 'Mitred black frame', black)
    finish(c,c.box('Inset picture field',(.012,y,z),(.013,w-.027,h-.027)), 'Inset picture field',
           ('Charcoal print mount',(.066,.059,.062)))
    finish(c,c.box('Backing board',(.003,y,z),(.006,w-.020,h-.020)), 'Backing board',
           ('Backing board fibre',(.14,.092,.053)))
    return c.objects
