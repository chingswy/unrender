"""Bind lake objects to the evaluated, triangulated wave mesh at their waterlines."""
from unrender.review.inspect.contacts import surface_tracks
from unrender.pipeline.common import linear_keys
from scene.lake.demo_common import PERIOD

def bind(scene, objects):
    frames=range(1,PERIOD+1)
    xy=[obj.location[:2] for obj in objects]
    rows=surface_tracks(scene,scene.objects['Water surface'],xy,frames)
    for obj,heights in zip(objects,zip(*rows)):
        if any(h is None for h in heights):
            raise ValueError(f'{obj.name} lies outside the water surface')
        for frame,height in enumerate((*heights,heights[0]),1):
            obj.location.z=height
            obj.keyframe_insert(data_path='location',index=2,frame=frame)
        linear_keys(obj)
        action=obj.animation_data.action
        bag=action.layers[0].strips[0].channelbag(obj.animation_data.action_slot)
        for curve in bag.fcurves:
            curve.modifiers.new('CYCLES')
