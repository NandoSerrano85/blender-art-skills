"""Shared by the eval kits: start a clean scene, save it, open what a run left behind."""
import os
import bpy


def new():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not bpy.context.scene.world: bpy.context.scene.world = bpy.data.worlds.new('World')
    return bpy.context.scene


def save(folder, name):
    os.makedirs(folder, exist_ok=True); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, name)); return os.path.join(folder, name)


def opened(folder, name):
    """Open folder/name. -> a fault as text when it cannot be opened, else None."""
    p = os.path.join(folder, name)
    if not os.path.exists(p): return f'{name} was not saved'
    try: bpy.ops.wm.open_mainfile(filepath=p)
    except RuntimeError as e: return f'{name} cannot be opened: {e}'
    bpy.context.view_layer.update(); return None


def named(*names):
    """-> ([objects], [faults]) for the object names a brief asked for. Case and a numbered ending do not matter."""
    found, faults = [], []
    for n in names:
        hit = [o for o in bpy.context.scene.objects if o.name.lower().split('.')[0] == n.lower()]
        if hit: found.append(hit[0])
        else: faults.append(f'no object called {n} (there is: {", ".join(sorted(o.name for o in bpy.context.scene.objects)[:8])})')
    return found, faults


def file_faults(folder, *names, least=200):
    return [f'{n} is missing or empty' for n in names if not os.path.exists(os.path.join(folder, n)) or os.path.getsize(os.path.join(folder, n)) < least]


def glb(folder, name):
    """-> (the JSON part of a .glb as a dict, None) or (None, a fault as text)."""
    import json, struct
    p = os.path.join(folder, name)
    if not os.path.exists(p): return None, f'{name} was not written'
    with open(p, 'rb') as f: head = f.read(20); 
    if head[:4] != b'glTF': return None, f'{name} is not a binary glTF file'
    n = struct.unpack('<I', head[12:16])[0]
    with open(p, 'rb') as f: f.seek(20); return json.loads(f.read(n)), None
