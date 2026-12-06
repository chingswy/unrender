"""Case coordinates. The post and bird each have an independently registered heading."""
import json
from math import cos, sin
from pathlib import Path

import numpy as np

CASE = Path(__file__).resolve().parents[1]
REG = CASE / 'scene/data/registration'
DATA = json.loads((REG/'layout.json').read_text())
CENTER = np.array(DATA['center'])
RAIL_X = np.array([cos(DATA['yaw']), sin(DATA['yaw']), 0])
LAKE_Y = np.array([-RAIL_X[1], RAIL_X[0], 0])
UP = np.array([0,0,1])
BAY = 3.64  # 3.246 m clear + two 22 mm inserted ends gives a 3.29 m tube.
CAP_SIDE = .50
SHAFT = .394
FLOOR = -.97
RAIL_Z = (-.23566,-.44337,-.62827,-.81320)
RADII = (.04225,.02048,.02070,.02127)
FEET = np.array(DATA['feet'])
ORIGIN = FEET.mean(axis=0)
HEADING = np.array([.53,-(1-.53**2)**.5,0])
CROSS = np.array([-HEADING[1],HEADING[0],0])
PHOTO = json.loads((CASE/'scene/cameras.json').read_text())['photo']

def post_xyz(v):
    x,y,z=v
    return CENTER + x*RAIL_X + y*LAKE_Y + z*UP

def bird_xyz(v):
    fore,side,z=v
    # The breast leans a few millimetres toward the bird's left over the planted legs.
    # This vanishes at the heels, primary tips and neck.
    weight=np.interp(z,[.065,.095,.185,.235],[0.,1.,1.,0.])
    return ORIGIN + (fore+.004*weight)*HEADING + (side+.007*weight)*CROSS + z*UP
