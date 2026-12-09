"""Frame-based easing, velocity-matched drags and camera curves. Positions use caller units."""
import math

import numpy as np


def minimum_jerk(t):
    """Quintic ease from zero to one, clamped on either side."""
    t = min(1, max(0, t))
    return t*t*t*(t*(6*t - 15) + 10)


def span(frame, start, end):
    """Minimum-jerk progress over a frame interval, or a step for a collapsed interval."""
    return minimum_jerk((frame - start)/(end - start)) if end > start else float(frame >= end)


def drag(frame, knots, *, frequency, decay, fade):
    """Interpolate (frame, position, velocity/frame) knots, then settle at release.

    The release oscillation inherits the last velocity. frequency is radians/frame,
    decay is per frame, and fade gives two frame offsets for tapering the tail to zero.
    """
    if len(knots) == 0 or frequency <= 0 or decay < 0 or not 0 <= fade[0] < fade[1]:
        raise ValueError('Expected knots, a positive frequency and an ordered settling interval')
    if any(right[0] <= left[0] for left, right in zip(knots, knots[1:])):
        raise ValueError('Drag knot frames must increase')
    if frame <= knots[0][0]:
        return knots[0][1]
    for (start, a, va), (end, b, vb) in zip(knots, knots[1:]):
        if frame <= end:
            duration = end - start
            t = (frame - start)/duration
            return a + (b-a)*(t*t*(3-2*t)) + duration*t*(1-t)*((1-t)*va - t*vb)
    release, target, speed = knots[-1]
    t = frame - release
    tail = speed/frequency * math.exp(-decay*t) * math.sin(frequency*t)
    return target + tail*(1-span(t, *fade))


def smooth_stop_controls(start, velocity, acceleration, jerk, guides, finish, duration):
    """Bézier controls matching three incoming derivatives and a stationary endpoint.

    Supply vectors in the same coordinate space, with derivatives per unit of time
    and duration in those units. Interior guide vectors are control points.
    """
    if duration <= 0:
        raise ValueError('Duration must be positive')
    start = np.asarray(start, dtype=float)
    degree = len(guides) + 7
    d1 = np.asarray(velocity)*duration/degree
    d2 = np.asarray(acceleration)*duration**2/(degree*(degree-1))
    d3 = np.asarray(jerk)*duration**3/(degree*(degree-1)*(degree-2))
    return np.array([start, start+d1, start+2*d1+d2, start+3*d1+3*d2+d3, *guides, *[finish]*4])


def bezier(controls, t):
    """Evaluate the Bézier polygon at normalized time t by de Casteljau subdivision."""
    points = np.asarray(controls, dtype=float)
    if not len(points):
        raise ValueError('Expected at least one control')
    while len(points) > 1:
        points = (1-t)*points[:-1] + t*points[1:]
    return points[0]


def motion_profile(positions, fps):
    """Return speed, acceleration and jerk magnitudes from equally spaced positions.

    Each forward difference shortens the trace by one. With metre coordinates the
    three arrays are in m/s, m/s² and m/s³ and begin at frames 0.5, 1 and 1.5.
    """
    values = np.asarray(positions, dtype=float)
    if values.ndim != 2 or fps <= 0:
        raise ValueError('Expected a frame-by-coordinate array and positive fps')
    result = {}
    for name in ('speed', 'acceleration', 'jerk'):
        values = np.diff(values, axis=0)*fps
        result[name] = np.linalg.norm(values, axis=1)
    return result
