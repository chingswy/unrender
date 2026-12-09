"""Resolve the moving cast light on the fixed P0 background from adjacent Cycles samples.

The rgb directory is the delivered sequence. The cycles directory preserves the independent
phone-developed source frames. A complete beauty + ID sequence can be resolved repeatedly.
"""
import argparse
from functools import lru_cache
from pathlib import Path

import numpy as np

from frames import link_frame


def resolve(out, start=22, end=57):
    import cv2
    raw,beauty,ids = out/'cycles',out/'rgb',out/'ids'
    files = [f'{f:04d}.png' for f in range(100)]
    for name in files:
        if not (ids/name).is_file():
            raise FileNotFoundError(ids/name)
        if not (raw/name).is_file():
            link_frame(beauty/name,raw/name)
    # Three frames in either direction preserve the travel of the shadow.
    radius = 3
    taps = np.arange(-radius,radius+1)
    weights = np.exp(-.5*(taps/2.4)**2)
    weights /= weights.sum()
    encoded = np.arange(256,dtype=np.float32)/255
    linear = np.where(encoded<=.04045,encoded/12.92,((encoded+.055)/1.055)**2.4)

    @lru_cache(maxsize=7)
    def sample(f):
        image = cv2.imread(str(raw/files[f]))
        mask = cv2.imread(str(ids/files[f]))
        if image is None or mask is None or image.shape!=mask.shape:
            raise ValueError(f'Invalid beauty / ID pair at frame {f}')
        return image,mask[:,:,2]!=0

    for f,name in enumerate(files):
        strength = np.clip((f-start+4)/4,0,1)*np.clip((end+14-f)/7,0,1)
        if strength==0:
            link_frame(raw/name,beauty/name)
            continue
        center,_ = sample(f)
        accumulated = np.zeros(center.shape,np.float32)
        moving = np.zeros(center.shape[:2],bool)
        for dt,weight in zip(taps,weights):
            neighbor,coverage = sample(int(f+dt))
            accumulated += np.float32(weight)*linear[neighbor]
            moving |= coverage
        # No neighboring item, antialiased edge or defocus halo is permitted to
        # contribute to a delivered foreground pixel. Feather out into the floor.
        dist = cv2.distanceTransform((~moving).astype(np.uint8),cv2.DIST_L2,5)
        scale = center.shape[1]/640
        mix = np.clip((dist-6*scale)/(8*scale),0,1)
        mix = (strength*mix*mix*(3-2*mix)).astype(np.float32)[:,:,None]
        radiance = linear[center]*(1-mix)+accumulated*mix
        srgb = np.where(radiance<=.0031308,12.92*radiance,1.055*np.maximum(0,radiance)**(1/2.4)-.055)
        result = np.rint(255*np.clip(srgb,0,1)).astype(np.uint8)
        tmp = beauty/(name+'.tmp.png')
        if not cv2.imwrite(str(tmp),result,[cv2.IMWRITE_PNG_COMPRESSION,4]):
            raise OSError(tmp)
        tmp.replace(beauty/name)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    resolve(args.out)
