"""Evaluate the broad two-sided scatter of the thin windshield independently of its fine coverage."""
import numpy as np
import bpy

def fit_plane(rgb):
    """Integrate a smooth incident radiance field over the windshield from unit-coverage probes.

    The sampled image is top-down. Mesh UV is bottom-up. UV gradients across
    this small plane are retained; the high-frequency dust mask stays in the glass shader.
    """
    h, w = rgb.shape[:2]
    row, col = np.indices((h,w))
    design = np.column_stack([np.ones(h*w), ((col+.5)/w-.5).ravel(), (.5-(row+.5)/h).ravel()])
    return np.linalg.lstsq(design, rgb.reshape(-1,3), rcond=None)[0]

def use_probe(scene, *, restore=False):
    pane = bpy.data.objects['Windshield | interior pane']
    tree = pane.data.materials[0].node_tree
    scatter = next(n for n in tree.nodes if n.label == 'Two-sided dirt')
    coverage = next(n for n in tree.nodes if n.label == 'Coverage')
    color = pane.data.color_attributes.new(name='Incident film radiance',type='FLOAT_COLOR',domain='POINT')
    attribute = tree.nodes.new('ShaderNodeVertexColor')
    attribute.layer_name = color.name
    emission = tree.nodes.new('ShaderNodeEmission')
    emission.label = 'Integrated incident light scattered toward camera'
    tree.links.new(attribute.outputs['Color'],emission.inputs['Color'])
    switch = tree.nodes.new('ShaderNodeMixShader')
    switches = tree.nodes.new('ShaderNodeLightPath')
    tree.links.new(switches.outputs['Is Camera Ray'],switch.inputs[0])
    tree.links.new(scatter.outputs[0],switch.inputs[1])
    tree.links.new(emission.outputs[0],switch.inputs[2])
    tree.links.new(switch.outputs[0],coverage.inputs[2])
    uv = np.empty((len(pane.data.vertices),2),dtype='f')
    layer = pane.data.uv_layers.active
    for loop in pane.data.loops:
        uv[loop.vertex_index] = layer.data[loop.index].uv
    design = np.column_stack([np.ones(len(uv)), uv-.5])
    def set_light(coefficients):
        rgb = np.maximum(design @ coefficients,0)
        rgba = np.column_stack([rgb,np.ones(len(uv))]).astype('f')
        color.data.foreach_set('color',rgba.ravel())
        pane.data.update()
    def undo():
        tree.links.new(scatter.outputs[0],coverage.inputs[2])
        for node in (switch,switches,emission,attribute):
            tree.nodes.remove(node)
        pane.data.color_attributes.remove(color)
    return (set_light, undo) if restore else set_light

def sample_path(scene, frames, scratch):
    """Trace the same unit-coverage scatter BSDF at each exposure, without denoising.

    Secondary rays keep the actual transparent windshield. Each probe sees the
    original scene, including any moving vehicle lights and the physical shutter.
    """
    pane = bpy.data.objects['Windshield | interior pane']
    tree = pane.data.materials[0].node_tree
    output = next(n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL')
    original = output.inputs['Surface'].links[0].from_socket
    scatter = next(n for n in tree.nodes if n.label == 'Two-sided dirt')
    switch = tree.nodes.new('ShaderNodeMixShader')
    rays = tree.nodes.new('ShaderNodeLightPath')
    tree.links.new(rays.outputs['Is Camera Ray'],switch.inputs[0])
    tree.links.new(original,switch.inputs[1])
    tree.links.new(scatter.outputs[0],switch.inputs[2])
    tree.links.new(switch.outputs[0],output.inputs[0])
    r, c = scene.render, scene.cycles
    settings = r.image_settings
    old = (r.resolution_x,r.resolution_y,r.resolution_percentage,c.samples,c.use_adaptive_sampling,
           c.use_denoising,settings.file_format,settings.color_mode,settings.color_depth,r.filepath)
    values = {}
    path = scratch/'incident.exr'
    try:
        r.resolution_x,r.resolution_y,r.resolution_percentage = 32,24,100
        c.samples,c.use_adaptive_sampling,c.use_denoising = 4096,False,False
        settings.file_format,settings.color_mode,settings.color_depth = 'OPEN_EXR','RGB','32'
        for frame in frames:
            scene.frame_set(frame)
            r.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            img = bpy.data.images.load(str(path),check_existing=False)
            try:
                pixels = np.empty(len(img.pixels),np.float32)
                img.pixels.foreach_get(pixels)
                rgb = pixels.reshape(24,32,4)[::-1,:,:3]
                values[frame] = fit_plane(rgb)
            finally:
                bpy.data.images.remove(img)
                path.unlink(missing_ok=True)
    finally:
        (r.resolution_x,r.resolution_y,r.resolution_percentage,c.samples,c.use_adaptive_sampling,
         c.use_denoising,settings.file_format,settings.color_mode,settings.color_depth,r.filepath) = old
        tree.links.new(original,output.inputs[0])
        tree.nodes.remove(switch)
        tree.nodes.remove(rays)
    return values
