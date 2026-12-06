"""Extend the lens' field for scatter from lights approaching the image boundary."""
from pathlib import Path
from tempfile import TemporaryDirectory

def develop_guard(source, out, depth, profile_path, guard):
    import cv2
    import numpy as np
    from unrender.camera.develop import develop_still, load_profile, read_exr

    config = load_profile(profile_path)
    padded_h, padded_w = read_exr(source).shape[:2]
    h, w = padded_h - 2*guard, padded_w - 2*guard
    if min(h,w) < 1 or guard < 1:
        raise ValueError('Invalid lens guard band')
    # Keep PSF radii, ray angles, aberration and vignetting on their original sensor grid.
    width_ratio = padded_w / w
    radius_ratio = float(np.hypot(padded_w-1,padded_h-1) / np.hypot(w-1,h-1))
    config['reference_width'] *= width_ratio
    config['corner_offsets_rb'] = [v*radius_ratio for v in config['corner_offsets_rb']]
    a,b = config['vignette_terms']
    config['vignette_terms'] = [a*radius_ratio**2,b*radius_ratio**4]
    field = config['depth_response']['outer_field']
    config['depth_response']['outer_field'] = [v/width_ratio for v in field]
    # Match the windshield shader's EXTEND sampler just beyond the calibrated texture.
    dust = cv2.imread(config['density_map'],cv2.IMREAD_UNCHANGED)
    dust = cv2.resize(dust,(w,h),interpolation=cv2.INTER_LINEAR)
    with TemporaryDirectory(dir=Path(out).parent) as tmp:
        config['density_map'] = str(Path(tmp)/'density.png')
        if not cv2.imwrite(config['density_map'],cv2.copyMakeBorder(dust,guard,guard,guard,guard,cv2.BORDER_REPLICATE)):
            raise OSError('Could not write extended lens coverage')
        develop_still(source,out,config,frame=0,depth=depth,short_edge=None,
                      crop=(guard,guard,guard+w,guard+h))
