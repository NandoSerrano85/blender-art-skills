"""What this Blender can do, in ten lines. Run it before starting.   blender -b -P doctor.py   or   import doctor"""
import bpy, shutil, sys


def report():
    print(f'Blender {bpy.app.version_string}, Python {sys.version.split()[0]}, ' + ('no window (background or module)' if bpy.app.background else 'with a window'))
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
    print('Engines:', ', '.join(engines) or 'Eevee and Workbench', '+ CYCLES' if hasattr(bpy.context.scene, 'cycles') else '- Cycles is not enabled')
    print('Eevee is called BLENDER_EEVEE (older scripts write BLENDER_EEVEE_NEXT, the name on 4.2 to 4.5, which is an error here)')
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
    print('Blender 5: action.fcurves is gone (use slots and channelbags), the compositor is scene.compositing_node_group')
    if bpy.app.version < (5, 0): print('NOT SUPPORTED: these skills need Blender 5.0 or later, and this is older. The scripts stop with an error on Blender 4, and nothing here is tested on it')
    for mod in ('PIL', 'numpy'):
        try: __import__(mod); print(mod, 'available')
        except ImportError: print(mod, 'missing')
    print('ffmpeg', 'available' if shutil.which('ffmpeg') else 'missing (only needed for MP4: motion.join and show.write; WebP and GIF need Pillow only)')
    if bpy.app.background:
        e = eevee_draws()
        print('Eevee', 'can draw here' if e else 'CANNOT draw here: there is no graphics context, and asking for an Eevee render ends the whole process without an error. Use Cycles, '
              'or on Linux give it a software driver (Mesa lavapipe: set VK_ICD_FILENAMES to its lvp_icd json) and try again')


def eevee_draws(timeout=120):
    """Can this Blender render with Eevee without a window? Asked in a separate process, because a missing graphics context does not raise
    an error: it stops the process. True or False."""
    import os, subprocess
    code = ("import bpy; s=bpy.context.scene; s.render.engine='BLENDER_EEVEE'; s.render.resolution_x=s.render.resolution_y=16; "
            "s.render.resolution_percentage=100; bpy.ops.render.render()")
    exe = bpy.app.binary_path
    cmd = [exe, '-b', '--factory-startup', '--python-exit-code', '1', '--python-expr', code] if exe and os.path.basename(exe).lower().startswith('blender') else [sys.executable, '-c', code]
    try: return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout).returncode == 0
    except (OSError, subprocess.TimeoutExpired): return False


report()
