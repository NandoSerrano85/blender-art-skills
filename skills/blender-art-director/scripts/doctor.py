"""What this Blender can do, in ten lines. Run it before starting.   blender -b -P doctor.py   or   import doctor"""
import bpy, shutil, sys


def report():
    v = bpy.app.version
    print(f'Blender {bpy.app.version_string}, Python {sys.version.split()[0]}, ' + ('no window (background or module)' if bpy.app.background else 'with a window'))
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
    print('Engines:', ', '.join(engines) or 'Eevee and Workbench', '+ CYCLES' if hasattr(bpy.context.scene, 'cycles') else '- Cycles is not enabled')
    print('Eevee is called', 'BLENDER_EEVEE_NEXT' if (4, 2) <= v[:2] < (5, 0) else 'BLENDER_EEVEE')
    try:
        p = bpy.context.preferences.addons['cycles'].preferences; found = []
        for k in ('OPTIX', 'METAL', 'CUDA', 'HIP', 'ONEAPI'):
            try: p.compute_device_type = k
            except TypeError: continue
            p.get_devices_for_type(k); found += [d.name for d in p.devices if d.type == k]
        print('Graphics card for Cycles:', ', '.join(dict.fromkeys(found)) or 'none: use 64 to 256 samples with denoising and render small first')
    except Exception as e: print('Graphics card for Cycles: could not ask', type(e).__name__)
    have = []
    for t in ('AgX', 'Khronos PBR Neutral', 'Filmic', 'Standard'):
        try: bpy.context.scene.view_settings.view_transform = t; have.append(t)
        except TypeError: pass
    print('View transforms:', ', '.join(have))
    if v >= (5, 0): print('5.x: action.fcurves is gone (use slots and channelbags), the compositor is scene.compositing_node_group')
    if v < (4, 2): print('Older than 4.2: these skills are written for 4.2 and later')
    for mod in ('PIL', 'numpy'):
        try: __import__(mod); print(mod, 'available')
        except ImportError: print(mod, 'missing')
    print('ffmpeg', 'available' if shutil.which('ffmpeg') else 'missing (only needed for video)')


report()
