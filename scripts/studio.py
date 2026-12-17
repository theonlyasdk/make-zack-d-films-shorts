"""Import inside Blender. Call configure(scene) and optionally lights(scene, center, radius)."""
import bpy
from mathutils import Vector

def configure(scene, preview=False):
    r = scene.render
    r.engine = 'CYCLES'
    r.resolution_x, r.resolution_y = 1296, 2304
    r.resolution_percentage = 25 if preview else 100
    r.pixel_aspect_x = r.pixel_aspect_y = 1
    r.fps, r.fps_base = 30, 1.001
    scene.frame_start, scene.frame_end = 1, 884
    c = scene.cycles
    c.seed, c.use_animated_seed = 73129, False
    c.samples, c.adaptive_min_samples = (32, 8) if preview else (256, 32)
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.04 if preview else 0.008
    c.max_bounces, c.diffuse_bounces = 10, 3
    c.glossy_bounces, c.transmission_bounces = 4, 8
    c.transparent_max_bounces = 12
    c.use_denoising = True
    try:
        c.denoiser = "OPENIMAGEDENOISE"
        c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    except (TypeError, AttributeError):
        c.use_denoising = False
        c.samples *= 2
        c.adaptive_threshold *= .625
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure, scene.view_settings.gamma = 0, 1
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_depth = '16'
    r.film_transparent = True
    r.image_settings.color_mode = 'RGBA'

def lights(scene, center=(0,0,0), radius=1.0):
    """Front camera on negative Y. Scale power with the square of subject radius."""
    if radius <= 0:
        raise ValueError('Positive radius in scene units required')
    for role, offset, size, watts, rgb in [
        ('Key', (-3,-4,4), 3, 1250, (1,.89,.79)),
        ('Fill', (3,-3,2), 4, 410, (.74,.87,1)),
        ('Rim', (2,3,3), 2, 950, (.84,.93,1))]:
        name = 'ASDK_' + role
        obj = scene.objects.get(name)
        if obj is None:
            obj = bpy.data.objects.new(name,bpy.data.lights.new(name,'AREA'))
            scene.collection.objects.link(obj)
        obj.data.shape = 'DISK'
        obj.data.size, obj.data.energy, obj.data.color = size*radius, watts*radius**2, rgb
        obj.location = Vector(center)+Vector(offset)*radius
        obj.rotation_euler = (-Vector(offset)).to_track_quat('-Z','Y').to_euler()
