"""Display-space watercolour, painted and golden grades on float RGB in [0, 1]."""
from functools import lru_cache

import cv2
import numpy as np


def luminance(img):
    """Rec.709 luma of display RGB."""
    return img[..., 0]*.2126 + img[..., 1]*.7152 + img[..., 2]*.0722


@lru_cache(maxsize=4)
def paper(h, w, seed):
    """Screen-fixed paper grain, combining fine tooth, pulp and short lateral fibres."""
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal((h, w), dtype=np.float32)
    fibres = cv2.blur(noise, (max(3, round(w/180)), 1))
    pulp = rng.standard_normal((max(2, h//5), max(2, w//5)), dtype=np.float32)
    pulp = cv2.resize(pulp, (w, h), interpolation=cv2.INTER_CUBIC)
    return np.clip(.37*noise + .45*fibres + .32*pulp, -1.5, 1.5)


def wash(img, radius):
    """Overlapping low-variance brush footprints, with continuous weights at ties."""
    radius = max(1, radius)
    k = 2*radius + 1
    lum = luminance(img)
    means = cv2.boxFilter(img, -1, (k, k))
    mu = cv2.boxFilter(lum, -1, (k, k))
    var = np.maximum(cv2.boxFilter(lum*lum, -1, (k, k)) - mu*mu, 0)
    # Put more pigment from the locally homogeneous side of an edge onto the paper.
    weights = 1 / (.00028 + var)**2
    pad_mean = cv2.copyMakeBorder(means, radius, radius, radius, radius, cv2.BORDER_REFLECT)
    pad_weight = cv2.copyMakeBorder(weights, radius, radius, radius, radius, cv2.BORDER_REFLECT)
    out, total = np.zeros_like(img), np.zeros_like(lum)
    h, w = lum.shape
    for y, x in ((0, 0), (0, 2*radius), (2*radius, 0), (2*radius, 2*radius)):
        weight = pad_weight[y:y+h, x:x+w]
        total += weight
        out += pad_mean[y:y+h, x:x+w] * weight[..., None]
    return out / total[..., None]


def glow(img, scale):
    """A small bloom around bright surfaces. The 3D render supplies beam occlusion."""
    h, w = img.shape[:2]
    small = cv2.resize(img, (max(1, w//4), max(1, h//4)), interpolation=cv2.INTER_AREA)
    source = np.maximum(luminance(small) - .82, 0)
    halo = .6*cv2.GaussianBlur(source, (0, 0), max(.5, 2.4*scale))
    halo += .4*cv2.GaussianBlur(source, (0, 0), max(1, 9*scale))
    halo = cv2.resize(halo, (w, h), interpolation=cv2.INTER_LINEAR)
    return img + halo[..., None] * np.float32([.24, .20, .14]) * (1 - img)


def watercolour(img, scale):
    """Combine wet-edge pigment, paper tooth and warm stock."""
    colour = .44*img + .56*wash(img, max(1, round(2.3*scale)))
    lum = luminance(colour)
    edge = np.maximum(cv2.GaussianBlur(lum,(0,0),max(.65,2.9*scale))-lum,0)
    colour *= 1-np.minimum(edge,.30)[...,None]*np.float32([.44,.53,.36])
    # The visible tooth is on the painted surfaces. A quiet final veil unifies the paper.
    stock = np.float32([1.,.973,.925])
    return stock + .921*(colour-stock) + .0015*paper(*img.shape[:2],3)[...,None]


def painted(img, scale):
    """Blend local brush footprints with a soft highlight glow."""
    brush = wash(img, max(1,round(2.35*scale)))
    colour = .40*img + .60*brush
    lum = luminance(colour)[...,None]
    return glow(lum+1.045*(colour-lum),scale)


def _along_brush(img, scale):
    """Follow the tangent of the smoothed structure tensor, rejecting crossings."""
    lum = luminance(img)
    gx = cv2.Sobel(lum,-1,1,0,ksize=3)
    gy = cv2.Sobel(lum,-1,0,1,ksize=3)
    radius = max(.85,2.6*scale)
    xx_yy = cv2.GaussianBlur(gx*gx-gy*gy,(0,0),radius)
    xy = cv2.GaussianBlur(2*gx*gy,(0,0),radius)
    phi = .5*np.arctan2(xy,xx_yy)
    dx, dy = -np.sin(phi),np.cos(phi)
    h,w = lum.shape
    x = np.arange(w,dtype=np.float32)[None,:]
    y = np.arange(h,dtype=np.float32)[:,None]
    total = np.ones_like(lum)
    acc = img.copy()
    for length, amount in [(-4,.44),(-2,.8),(2,.8),(4,.44)]:
        tap = cv2.remap(img,x+dx*(scale*length),y+dy*(scale*length),cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_REPLICATE)
        error = np.max(np.abs(tap-img),axis=2)
        wt = amount/(1+(error/.072)**4)
        acc += tap*wt[...,None]
        total += wt
    return acc/total[...,None]


def golden(img, scale):
    """Apply directional brush strokes, warm halation and a split-tone grade."""
    colour = _along_brush(.42*img+.58*wash(img,max(1,round(3.0*scale))), scale)
    lum = luminance(colour)
    shadow = np.clip(1-lum/.61,0,1)**1.55
    highlight = np.clip((lum-.36)/.64,0,1)
    colour += shadow[...,None]*np.float32([.004,.010,.039])
    colour += highlight[...,None]*(1-colour)*np.float32([.125,.036,-.063])
    colour = lum[...,None]+1.14*(colour-lum[...,None])
    # Ochre in the sun-facing midtones, slate teal in the sky-lit room and lilac in deep shade.
    sun = np.clip((colour[...,0]-colour[...,2]-.05)*3.2,0,1)*np.sin(np.pi*np.clip(lum,0,1))
    colour += sun[...,None]*np.float32([.054,.009,-.067])
    cool = np.clip((colour[...,2]-colour[...,0]+.035)*2.8,0,1)*(1-lum)
    colour += cool[...,None]*np.float32([-.022,.022,.012])
    # Two radii of warm halation and a faint horizontal flare centred on bright emitters.
    h,w = lum.shape
    mask = cv2.resize(np.maximum(lum-.74,0), (max(1,w//4),max(1,h//4)),interpolation=cv2.INTER_AREA)
    halo = cv2.GaussianBlur(mask,(0,0),max(.8,7*scale))
    halo += .55*cv2.GaussianBlur(mask,(0,0),max(2,29*scale))
    halo += .16*cv2.GaussianBlur(mask,(0,0),max(1,22*scale),sigmaY=max(.5,1.2*scale))
    halo = cv2.resize(halo,(w,h),interpolation=cv2.INTER_LINEAR)
    return colour + halo[...,None]*np.float32([.48,.25,.12])*(1-colour)


GRADES = {'watercolour': watercolour, 'painted': painted, 'golden': golden}


def grade(style, rgb):
    """Grade float32 display RGB, scaling the brush footprint to the image width.

    The result retains out-of-gamut values for compositing before clipping to display.
    """
    return GRADES[style](rgb, rgb.shape[1]/1920)
