"""Prepare masked sRGB sky plates in ordinary Python and install a world-fixed Cycles sky."""
import math

import numpy as np

from unrender.core.projection import rays


def sky_mask(rgb, seeds, *, include=(), exclude=(), min_value=55, max_saturation=175,
             edges=(45, 110), limit=None):
    """Flood plausible sky from (x,y) seeds inside an optional mask. Manual polygons take precedence."""
    import cv2
    rgb = np.ascontiguousarray(rgb, dtype=np.uint8)
    _, sat, val = cv2.split(cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV))
    eligible = (val >= min_value) & (sat <= max_saturation)
    if limit is not None:
        eligible &= np.asarray(limit) != 0
    barriers = cv2.Canny(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), *edges)
    _, labels = cv2.connectedComponents((eligible & (barriers == 0)).astype('uint8'), connectivity=4)
    ids = {labels[y, x] for x, y in seeds} - {0}
    selected = np.isin(labels, list(ids)).astype('uint8') * 255
    # Recover the one-pixel Canny boundary on the sky side.
    selected = cv2.dilate(selected, None) * eligible.astype('uint8')
    for polys, fill in ((include, 255), (exclude, 0)):
        for poly in polys:
            cv2.fillPoly(selected, [np.int32(poly)], fill)
    return selected


def infill_from_donor(rgb, trusted, donor, *, clearance_px=13, blend_px=55):
    """Register a clean cloud donor to trusted sky and blend it into an sRGB photo.

    The donor spans the working width and starts at row zero. It may end at the horizon.
    Clearance and transition distances are measured from the foreground mask in pixels.
    """
    import cv2
    rgb=np.ascontiguousarray(rgb,dtype=np.uint8)
    donor=np.ascontiguousarray(donor,dtype=np.uint8)
    trusted=np.uint8(np.asarray(trusted)!=0)*255
    h,w=trusted.shape
    if rgb.shape!=(h,w,3) or donor.ndim!=3 or donor.shape[1:]!=(w,3) or not 0<donor.shape[0]<=h:
        raise ValueError('Expected an RGB sky donor at the working width within the image height')
    if clearance_px<0 or blend_px<=0:
        raise ValueError('Expected nonnegative clearance and positive blend width')
    height=donor.shape[0]
    a=cv2.cvtColor(donor,cv2.COLOR_RGB2GRAY)
    b=cv2.cvtColor(rgb[:height],cv2.COLOR_RGB2GRAY)
    sift=cv2.SIFT_create(3000,contrastThreshold=.012)
    kp1,d1=sift.detectAndCompute(a,None)
    kp2,d2=sift.detectAndCompute(b,trusted[:height])
    matches=[]
    if d1 is not None and d2 is not None and len(d2)>=2:
        matches=[m for m,n in cv2.BFMatcher().knnMatch(d1,d2,k=2) if m.distance<.77*n.distance]
    if len(matches)>=8:
        src=np.float32([kp1[m.queryIdx].pt for m in matches])
        dst=np.float32([kp2[m.trainIdx].pt for m in matches])
        M,inliers=cv2.estimateAffine2D(src,dst,method=cv2.RANSAC,ransacReprojThreshold=3.5)
        if M is not None and inliers.sum()>=8:
            donor=cv2.warpAffine(donor,M,(w,height),borderMode=cv2.BORDER_REFLECT_101)
    donor=cv2.copyMakeBorder(donor,0,h-height,0,0,cv2.BORDER_REFLECT_101).astype('f')
    dist=cv2.distanceTransform(trusted,cv2.DIST_L2,5)
    weight=np.clip((dist-5)/18,0,1).astype('f')
    # Calculate offsets only on uncontaminated cloud patches. A broad transition avoids tracing
    # the silhouette of removed cables into the texture when donor and original differ slightly.
    diff=(rgb.astype('f')-donor)*weight[:,:,None]
    def average(a,sigma):
        return cv2.GaussianBlur(a,(0,0),sigma)
    coarse=average(diff,92)/np.maximum(average(weight,92)[:,:,None],.025)
    den=average(weight,30)[:,:,None]
    offset=(average(diff,30)+.12*coarse)/(den+.12)
    t=np.clip((dist-clearance_px)/blend_px,0,1)[:,:,None]
    t=t*t*(3-2*t)
    return np.rint(np.clip((donor+offset)*(1-t)+rgb*t,0,255)).astype('uint8')

def guarded_camera(spec, guard_px):
    """Intrinsics for a symmetrically padded sky plate on the same optical axis."""
    return dict(spec, resolution=[n+2*guard_px for n in spec['resolution']],
                cx=spec['cx']+guard_px, cy=spec['cy']+guard_px)


def prepare_plate(rgb, mask, support, *, feather_px=30, repair_px=16, guard_px=0):
    """Fill masked sky from trusted colours and fade to an extension. Guard band is outside the photo."""
    import cv2
    rgb = np.asarray(rgb)
    valid = (np.asarray(mask) != 0) & (np.asarray(support) != 0)
    if not valid.any() or feather_px <= 0 or repair_px < 0 or guard_px < 0:
        raise ValueError('Expected valid sky, positive feather and nonnegative repair/guard')
    # Normalised convolution keeps excluded trees, cables and vehicles out of every pyramid level.
    weights = valid.astype('f')
    colors = np.asarray(rgb, dtype='f') * weights[..., None]
    pyramid = []
    while min(weights.shape) > 1:
        pyramid.append((colors, weights))
        colors = cv2.pyrDown(colors)
        weights = cv2.pyrDown(weights)
    filled = np.broadcast_to(np.median(rgb[valid], axis=0), colors.shape).astype('f').copy()
    for colors, weights in reversed(pyramid):
        h,w = weights.shape
        smooth = cv2.pyrUp(filled, dstsize=(w,h))
        local = colors / np.maximum(weights[..., None], 1e-7)
        alpha = np.clip(weights*2, 0, 1)[..., None]
        filled = local*alpha + smooth*(1-alpha)
    distance = cv2.distanceTransform((~valid).astype('uint8'), cv2.DIST_L2, 5)
    ok = ((distance <= repair_px) & (np.asarray(support) != 0)).astype('uint8')
    if guard_px:
        pad = (guard_px,)*4
        filled = cv2.copyMakeBorder(filled, *pad, cv2.BORDER_REFLECT_101)
        ok = cv2.copyMakeBorder(ok, *pad, cv2.BORDER_REFLECT_101)
    h,w = ok.shape
    y,x = np.ogrid[:h,:w]
    border = np.minimum(np.minimum(x,w-1-x), np.minimum(y,h-1-y))
    inside = cv2.distanceTransform(ok, cv2.DIST_L2, 5)
    alpha = np.minimum(np.clip(inside/2.5, 0, 1), np.clip(border/feather_px, 0, 1))
    alpha = alpha**2 * (3-2*alpha)
    return np.dstack((np.uint8(np.clip(filled,0,255).round()), np.uint8(np.rint(alpha*255))))


def estimate_sun(rgb, mask, spec, *, direction_hint=None, percentile=94):
    """Luminance-weighted bright-cloud direction and angular diameter (radians); optional shading prior."""
    import cv2
    light = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype('f'), (0, 0), 6)
    y, x = np.nonzero(mask)
    if not len(x):
        raise ValueError('Empty sky mask')
    directions = rays(spec, np.column_stack((x, y)))
    directions /= np.linalg.norm(directions, axis=1)[:, None]
    weights = np.maximum(light[y, x] - np.percentile(light[y, x], percentile), 0)
    if direction_hint is not None:
        hint = np.asarray(direction_hint, dtype=float)
        weights *= np.exp(8*(directions @ (hint / np.linalg.norm(hint)) - 1))
    if weights.sum() == 0:
        weights[:] = 1
    center = np.average(directions, weights=weights, axis=0)
    center /= np.linalg.norm(center)
    angle = np.arccos(np.clip(directions @ center, -1, 1))
    width = 2 * math.sqrt(np.average(angle**2, weights=weights))
    return center.tolist(), max(math.radians(.53), width)


def world(scene, spec, plate, hdri, *, tint=(1, 1, 1), yaw=0, fill=1, background=1,
          fill_color=None, extension_peak=None, plate_mask=None, ground_color=None):
    """Mix a registered photo with a lat-long environment. Yaw in radians, colours and gains linear.

    With ground_color, the environment image spans zenith to horizon and the
    lower hemisphere takes the supplied scene-linear RGB colour.
    """
    import bpy
    if scene.world is None:
        scene.world = bpy.data.worlds.new('Outdoor sky')
    scene.world.use_nodes = True
    tree = scene.world.node_tree
    tree.nodes.clear()
    node = tree.nodes.new
    link = tree.links.new
    direction = node('ShaderNodeTexCoord').outputs['Generated']
    def scalar(op, a, b):
        n = node('ShaderNodeMath')
        n.operation = op
        for i, value in enumerate((a, b)):
            if isinstance(value, (float, int)):
                n.inputs[i].default_value = value
            else:
                link(value, n.inputs[i])
        return n.outputs[0]
    def dot(axis):
        n = node('ShaderNodeVectorMath')
        n.operation = 'DOT_PRODUCT'
        link(direction, n.inputs[0])
        n.inputs[1].default_value = axis
        return n.outputs['Value']
    right, up, back = np.asarray(spec['camera_to_world'])[:3, :3].T
    depth = dot(-back)
    w, h = spec['resolution']
    uv = node('ShaderNodeCombineXYZ')
    for i, (axis, scale, offset) in enumerate(((right, spec['fx']/w, spec['cx']/w),
                                               (up, spec['fx']/h, 1-spec['cy']/h))):
        coord = scalar('DIVIDE', dot(axis), depth)
        link(scalar('ADD', scalar('MULTIPLY', coord, scale), offset), uv.inputs[i])
    photo = node('ShaderNodeTexImage')
    photo.image = bpy.data.images.load(str(plate), check_existing=True)
    photo.image.alpha_mode = 'CHANNEL_PACKED'
    # A separate coverage texture controls the footprint. Clamp colour at its
    # last texel so linear filtering does not mix black into that same edge.
    photo.extension = 'EXTEND' if plate_mask is not None else 'CLIP'
    link(uv.outputs[0], photo.inputs[0])
    alpha = photo.outputs['Alpha']
    if plate_mask is not None:
        coverage = node('ShaderNodeTexImage')
        coverage.image = bpy.data.images.load(str(plate_mask), check_existing=True)
        coverage.image.colorspace_settings.name = 'Non-Color'
        coverage.extension = 'CLIP'
        link(uv.outputs[0], coverage.inputs[0])
        alpha = coverage.outputs['Color']
    env = node('ShaderNodeTexEnvironment')
    env.image = bpy.data.images.load(str(hdri), check_existing=True)
    rotate = node('ShaderNodeVectorRotate')
    rotate.rotation_type = 'Z_AXIS'
    rotate.inputs['Angle'].default_value = yaw
    link(direction, rotate.inputs['Vector'])
    env_direction = rotate.outputs[0]
    if ground_color is not None:
        normal = node('ShaderNodeVectorMath')
        normal.operation = 'NORMALIZE'
        link(env_direction, normal.inputs[0])
        xyz = node('ShaderNodeSeparateXYZ')
        link(normal.outputs[0], xyz.inputs[0])
        z = xyz.outputs['Z']
        # Doubling the polar angle maps the upper hemisphere onto the full
        # lat-long sampler, preserving its longitude, seam and pole filtering.
        scale = node('ShaderNodeVectorMath')
        scale.operation = 'SCALE'
        link(normal.outputs[0], scale.inputs[0])
        link(scalar('MULTIPLY', z, 2), scale.inputs['Scale'])
        polar = node('ShaderNodeVectorMath')
        polar.operation = 'SUBTRACT'
        link(scale.outputs[0], polar.inputs[0])
        polar.inputs[1].default_value = (0, 0, 1)
        env_direction = polar.outputs[0]
    link(env_direction, env.inputs[0])
    gain = node('ShaderNodeVectorMath')
    gain.operation = 'MULTIPLY'
    gain.inputs[1].default_value = tint
    link(env.outputs[0], gain.inputs[0])
    mix = node('ShaderNodeMixRGB')
    link(scalar('MULTIPLY', alpha, scalar('GREATER_THAN', depth, 0)), mix.inputs[0])
    extended = gain.outputs[0]
    if extension_peak is not None:
        limit = node('ShaderNodeVectorMath')
        limit.operation = 'MINIMUM'
        link(extended, limit.inputs[0])
        limit.inputs[1].default_value = (extension_peak,) * 3
        extended = limit.outputs[0]
    if ground_color is not None:
        horizon = node('ShaderNodeMixRGB')
        link(scalar('GREATER_THAN', z, 0), horizon.inputs[0])
        horizon.inputs[1].default_value = (*ground_color, 1)
        link(extended, horizon.inputs[2])
        extended = horizon.outputs[0]
    link(extended, mix.inputs[1])
    link(photo.outputs['Color'], mix.inputs[2])
    # Keep weather in specular/transmission rays even when the diffuse basis is switched off.
    path = node('ShaderNodeLightPath')
    visible = scalar('MAXIMUM', path.outputs['Is Camera Ray'], path.outputs['Is Glossy Ray'])
    visible = scalar('MAXIMUM', visible, path.outputs['Is Transmission Ray'])
    switch = node('ShaderNodeMixShader')
    link(visible, switch.inputs[0])
    fill_socket = None
    for i, (label, strength) in enumerate((('Sky fill', fill), ('Visible sky', background)), start=1):
        bg = node('ShaderNodeBackground')
        bg.name = label
        bg.inputs['Strength'].default_value = strength
        if i == 1:
            fill_socket = bg.inputs['Strength']
        if i == 1 and fill_color is not None:
            bg.inputs['Color'].default_value = (*fill_color, 1)
        else:
            link(mix.outputs[0], bg.inputs['Color'])
        link(bg.outputs[0], switch.inputs[i])
    link(switch.outputs[0], node('ShaderNodeOutputWorld').inputs['Surface'])
    return fill_socket


def sun(scene, direction, angle, strength):
    """Directional source toward a world-space sky direction; full angular diameter in radians."""
    import bpy
    from mathutils import Vector
    light = bpy.data.lights.new('Cloud-filtered sun', 'SUN')
    light.angle, light.energy = angle, strength
    obj = bpy.data.objects.new(light.name, light)
    scene.collection.objects.link(obj)
    obj.rotation_euler = (-Vector(direction)).to_track_quat('-Z', 'Y').to_euler()
    return light
