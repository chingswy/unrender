"""Periodic layered water waves in world XY metres. Angles in radians from +X toward +Y."""
import math
import numpy as np


def dominant_wave(rectified, metres_per_px, *, wavelengths):
    """Dominant 2-D FFT peak on a metric, fully covered patch. Image up = +Y; direction modulo pi."""
    rgb = np.asarray(rectified)
    if rgb.ndim == 3 and rgb.shape[2] == 4 and np.any(rgb[..., 3] != 255):
        raise ValueError('Choose a fully covered rectified water patch')
    lum = rgb[..., :3] @ [.2126, .7152, .0722] if rgb.ndim == 3 else rgb
    h, w = lum.shape
    if metres_per_px <= 0 or not 0 < wavelengths[0] < wavelengths[1]:
        raise ValueError('Expected positive metric pitch and an ordered wavelength band')
    yy, xx = np.indices((h,w))
    design = np.column_stack((np.ones(h*w), xx.ravel(), yy.ravel()))
    trend = design @ np.linalg.lstsq(design, lum.ravel(), rcond=None)[0]
    window = np.outer(np.hanning(h), np.hanning(w))
    power = np.abs(np.fft.rfft2((lum-trend.reshape(h,w))*window))**2
    ky, kx = np.meshgrid(-np.fft.fftfreq(h, metres_per_px), np.fft.rfftfreq(w, metres_per_px),
                         indexing='ij')
    freq = np.hypot(kx, ky)
    band = (freq >= 1/wavelengths[1]) & (freq <= 1/wavelengths[0])
    if not band.any() or power[band].max() <= 0:
        raise ValueError('Patch does not resolve a wave in this band')
    idx = np.unravel_index(np.argmax(np.where(band, power, -1)), power.shape)
    return dict(wavelength_m=float(1/freq[idx]), direction_rad=float(np.arctan2(ky[idx],kx[idx]) % np.pi),
                peak_to_median=float(power[idx]/max(np.median(power[band]), 1e-15)))


def directional_spectrum(rectified, metres_per_px, wavelength_edges, angle_bins=8):
    """Bin detrended image power by metric wavelength and unsigned wave-normal angle from +X.

    Cells record power fraction, mean frequency and mean normal angle. Image up is world +Y.
    Luminance is a proxy for reflected slope, so weights describe visible texture, not wave height.
    """
    rgb = np.asarray(rectified, dtype=float)
    if rgb.ndim not in (2,3) or min(rgb.shape[:2]) < 3 or (rgb.ndim == 3 and rgb.shape[2] not in (3,4)):
        raise ValueError('Expected a rectangular luminance, RGB or RGBA patch')
    if rgb.ndim == 3 and rgb.shape[2] == 4 and np.any(rgb[..., 3] != 255):
        raise ValueError('The metric water patch must be fully covered')
    image = rgb[..., :3] @ [.2126, .7152, .0722] if rgb.ndim == 3 else rgb
    if not np.isfinite(image).all() or np.ptp(image) == 0:
        raise ValueError('Patch must have finite, varying intensities')
    edges = np.asarray(wavelength_edges, dtype=float)
    if (not np.isfinite(metres_per_px) or metres_per_px <= 0 or edges.ndim != 1 or
            len(edges) < 2 or not np.isfinite(edges).all() or edges[0] <= 0 or
            np.any(np.diff(edges) <= 0) or not isinstance(angle_bins, (int, np.integer)) or angle_bins < 1):
        raise ValueError('Expected increasing wavelength limits, positive pitch and angular bin count')
    h, w = image.shape
    yy, xx = np.indices((h,w))
    design = np.column_stack((np.ones(h*w), xx.ravel(), yy.ravel()))
    plane = design @ np.linalg.lstsq(design, image.ravel(), rcond=None)[0]
    window = np.outer(np.hanning(h), np.hanning(w))
    psd = abs(np.fft.fft2((image-plane.reshape(h,w))*window))**2
    fx, fy = np.meshgrid(np.fft.fftfreq(w,metres_per_px), -np.fft.fftfreq(h,metres_per_px))
    frequency = np.hypot(fx,fy)
    wavelength = 1/np.maximum(frequency, 1e-15)
    angles = np.arctan2(fy,fx) % np.pi
    cells = []
    for lo, hi in zip(edges[:-1],edges[1:]):
        for sector in range(angle_bins):
            mask = ((wavelength >= lo) & (wavelength < hi) &
                    (angles >= np.pi*sector/angle_bins) & (angles < np.pi*(sector+1)/angle_bins))
            weight = psd[mask].sum()
            if weight > 0:
                cells.append(dict(band_m=[float(lo),float(hi)],sector=int(sector),
                                  wavelength_m=float(weight/(frequency[mask]@psd[mask])),
                                  direction_rad=float(angles[mask]@psd[mask]/weight),power=float(weight)))
    total = sum(cell['power'] for cell in cells)
    if not total:
        raise ValueError('Patch contains no power in the requested bands')
    for cell in cells:
        cell['power'] /= total
    return cells


def glint_roughness(glint_width_rad, source_width_rad=0.):
    """GGX roughness seed from reflected FWHM, subtracting source width in quadrature (small angles)."""
    # Normal tilts by half the reflected angle. GGX D falls to half at tan(theta) ~ .644 alpha.
    width = math.sqrt(max(0., glint_width_rad**2-source_width_rad**2))
    return min(1., math.sqrt(math.tan(min(width, math.pi)/4)/math.sqrt(math.sqrt(2)-1)))


def wave(wavelength_m, direction_rad, amplitude_m, cycles, phase=0.):
    """One sine mode. Integer cycles per loop close both position and velocity."""
    if wavelength_m <= 0 or amplitude_m < 0 or int(cycles) != cycles:
        raise ValueError('Need positive wavelength, nonnegative amplitude, integer temporal frequency')
    k = math.tau/wavelength_m
    return (k*math.cos(direction_rad), k*math.sin(direction_rad), amplitude_m, int(cycles), phase)


def height(x, y, phase, waves, *, wave_coordinates=None):
    """Elevation above rest level in metres, using the same optional phase coordinates as surface()."""
    if wave_coordinates is not None:
        x, y = wave_coordinates(x, y)
    return sum(a*np.sin(kx*x+ky*y+offset-math.tau*n*phase) for kx,ky,a,n,offset in waves)


def _drive(socket, expression, path='default_value'):
    socket.driver_add(path).driver.expression = expression


def _angle(cycles, frames, first):
    return f'({math.tau*cycles:.15g}*((frame-({first}))%({frames}))/({frames}))'


def surface(collection, name, xs, ys, waves, material, *, period_frames, first=1, level=0, wave_coordinates=None):
    """Animate a metre grid with sine/cosine keys. wave_coordinates(x,y) can bend the wave phase in metres."""
    import bpy
    if period_frames <= 0 or min(len(xs),len(ys)) < 2 or min(np.diff(xs)) <= 0 or min(np.diff(ys)) <= 0:
        raise ValueError('Expected increasing XY grid stations and positive period')
    x, y = (a.ravel() for a in np.meshgrid(xs,ys))
    xyz = np.column_stack((x, y, np.full(x.shape, level)))
    w = len(xs)
    idx = np.arange(x.size).reshape(len(ys),w)[:-1,:-1].ravel()
    faces = np.column_stack((idx, idx+1, idx+1+w, idx+w))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(xyz.tolist(), [], faces.tolist())
    mesh.update()
    mesh.polygons.foreach_set('use_smooth', np.ones(len(faces), dtype=bool))
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    mesh.materials.append(material)
    obj.shape_key_add(name='Rest level')
    wx, wy = (x, y) if wave_coordinates is None else wave_coordinates(x, y)
    for i, (kx,ky,a,n,offset) in enumerate(waves):
        t = kx*wx + ky*wy + offset
        for label, component, factor in [('sine', np.sin(t), 'cos'), ('cosine', -np.cos(t), 'sin')]:
            key = obj.shape_key_add(name=f'{i+1} {label}')
            key.slider_min = -1
            delta = xyz.copy()
            delta[:,2] += a*component
            key.data.foreach_set('co', delta.astype('f').ravel())
            _drive(key, f'{factor}({_angle(n, period_frames, first)})', 'value')
    return obj


def material(name, ripples, *, period_frames, near, far, depth_axis=(0,1), shore_xy=(0,0),
             depth_length_m=10., roughness=.15, transmission=.86, first=1, foam_slope=None,
             tint_stops=(), gust_scale_m=None, phase_warp_m=0., roughness_range=None):
    """Fresnel/transmitting dielectric with metric ripple bump, shallow-to-deep tint and optional crest foam.
    
    depth_axis points into deep water in XY. tint_stops contains (fraction, linear RGB) entries
    between near and far. gust_scale_m and phase_warp_m vary amplitude and phase in world metres.
    With gusts, roughness_range sets GGX roughness in calm and rougher patches.
    """
    import bpy
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    node, link = tree.nodes.new, tree.links.new
    p = node('ShaderNodeNewGeometry').outputs['Position']
    bsdf = tree.nodes.get('Principled BSDF')
    bsdf.inputs['IOR'].default_value = 1.333
    bsdf.inputs['Transmission Weight'].default_value = transmission
    bsdf.inputs['Roughness'].default_value = roughness
    def dot(v, position=p):
        n = node('ShaderNodeVectorMath')
        n.operation = 'DOT_PRODUCT'
        link(position, n.inputs[0])
        n.inputs[1].default_value = tuple(v)
        return n.outputs['Value']
    axis = np.array(depth_axis, float)
    if not np.linalg.norm(axis) or depth_length_m <= 0 or period_frames <= 0:
        raise ValueError('Need a depth direction and positive depth length and period')
    axis /= np.linalg.norm(axis)
    fade = node('ShaderNodeMapRange')
    start = np.dot(shore_xy,axis)
    fade.inputs['From Min'].default_value = start
    fade.inputs['From Max'].default_value = start + depth_length_m
    link(dot((*axis,0)), fade.inputs['Value'])
    colors = node('ShaderNodeValToRGB')
    ramp = colors.color_ramp
    ramp.elements[0].color = (*near,1)
    ramp.elements[1].color = (*far,1)
    for position, color in tint_stops:
        if not 0 < position < 1:
            raise ValueError('Intermediate tint positions must be between zero and one')
        ramp.elements.new(position).color = (*color,1)
    link(fade.outputs[0], colors.inputs[0])
    link(colors.outputs[0], bsdf.inputs['Base Color'])
    total = None
    def op(kind, x, y=None):
        n = node('ShaderNodeMath')
        n.operation = kind
        for i, value in enumerate((x,y)):
            if value is None:
                continue
            if isinstance(value, (int,float)):
                n.inputs[i].default_value = value
            else:
                link(value, n.inputs[i])
        return n
    wave_position = p
    gust = None
    if gust_scale_m is not None:
        if gust_scale_m <= 0 or phase_warp_m < 0:
            raise ValueError('Need positive gust scale and nonnegative phase warp')
        noise = node('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 1/gust_scale_m
        noise.inputs['Detail'].default_value = 2.2
        link(p,noise.inputs['Vector'])
        if roughness_range is not None:
            low, high = roughness_range
            if not 0 <= low <= high <= 1:
                raise ValueError('Roughness range must lie in [0,1]')
            spread = node('ShaderNodeMapRange')
            spread.inputs['From Min'].default_value = .25
            spread.inputs['From Max'].default_value = .75
            spread.inputs['To Min'].default_value = low
            spread.inputs['To Max'].default_value = high
            link(noise.outputs['Fac'], spread.inputs[0])
            link(spread.outputs[0], bsdf.inputs['Roughness'])
        gust = op('MULTIPLY_ADD',noise.outputs['Fac'],2.4)
        gust.inputs[2].default_value = -.43
        if phase_warp_m:
            warp = node('ShaderNodeVectorMath')
            warp.operation = 'SCALE'
            link(noise.outputs['Color'],warp.inputs[0])
            warp.inputs['Scale'].default_value = phase_warp_m
            warped = node('ShaderNodeVectorMath')
            warped.operation = 'ADD'
            link(p,warped.inputs[0])
            link(warp.outputs[0],warped.inputs[1])
            wave_position = warped.outputs[0]
    for kx,ky,a,n,offset in ripples:
        theta = op('ADD', dot((kx,ky,0),wave_position), offset)
        _drive(theta.inputs[1], f'{offset:.12g}-{_angle(n,period_frames,first)}')
        mode = op('MULTIPLY', op('SINE',theta.outputs[0]).outputs[0], a).outputs[0]
        total = mode if total is None else op('ADD',total,mode).outputs[0]
    if total is not None:
        if gust is not None:
            total = op('MULTIPLY',total,gust.outputs[0]).outputs[0]
        bump = node('ShaderNodeBump')
        bump.inputs['Distance'].default_value = 1
        link(total, bump.inputs['Height'])
        link(bump.outputs[0], bsdf.inputs['Normal'])
        if foam_slope is not None:
            slope = node('ShaderNodeSeparateXYZ')
            link(bump.outputs[0], slope.inputs[0])
            foam = op('LESS_THAN', slope.outputs['Z'], 1/math.sqrt(1+foam_slope**2))
            mix = node('ShaderNodeMixShader')
            link(foam.outputs[0], mix.inputs[0])
            link(bsdf.outputs[0], mix.inputs[1])
            white = node('ShaderNodeBsdfDiffuse')
            link(white.outputs[0], mix.inputs[2])
            link(mix.outputs[0], tree.nodes.get('Material Output').inputs['Surface'])
    return mat


def ride(obj, surface_object, *, offset_m=0., follow_normal=False):
    """Float an object's origin on the evaluated water mesh at its animated XY; offset in metres."""
    constraint = obj.constraints.new('SHRINKWRAP')
    constraint.name = 'Ride water'
    constraint.target = surface_object
    constraint.shrinkwrap_type = 'PROJECT'
    constraint.project_axis = 'NEG_Z'
    constraint.project_axis_space = 'WORLD'
    constraint.use_project_opposite = True
    constraint.distance = offset_m
    constraint.use_track_normal = follow_normal
    constraint.track_axis = 'TRACK_Z'
    return constraint
