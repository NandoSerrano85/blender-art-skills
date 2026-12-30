"""A hero asset: the one thing the picture, the game or the shop page is about. Held to more than the props around it, in one of two looks.

    import hero
    hero.mark(parts, 'pbr_ultra')                      # from now on every check of the kit holds these parts to it, also as a command on the .blend
    r = hero.build(parts, 'out/fox', 'stylized_toon')  # light quads, shared UVs, five pictures, and the look on top
    hero.check(parts)                                  # all checks that apply, in one list, the worst first

The checks and builders live in the companion skills; this finds them beside this one. A skill that is not there is named as not checked, never
passed over in silence.
"""
import importlib, os, sys
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'hero.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)
import finding
from finding import must, note, should

MODES = {
    'pbr_ultra': 'looks real under any light: colour without light in it, a normal map from the detailed model, roughness that varies, hollows darkened by occlusion',
    'stylized_toon': 'looks drawn: colour without light in it, tones in steps, one clean shadow edge across the face, outlines',
}
HOME = {'mesh_check': 'blender-modeling', 'quads': 'blender-modeling', 'uv_bake': 'blender-textures', 'material_check': 'blender-textures', 'cel_check': 'blender-cel-shading', 'toon': 'blender-cel-shading',
        'figure_check': 'blender-character-modeling'}


def _skill(name):
    """A script of a companion skill, or None when that skill is not installed."""
    try: return importlib.import_module(name)
    except ModuleNotFoundError as e:
        if e.name != name: raise
    folder = os.path.join(HERE, '..', '..', HOME[name], 'scripts')
    if not os.path.isfile(os.path.join(folder, name + '.py')): return None
    sys.path.append(os.path.abspath(folder)); return importlib.import_module(name)


def _mode(mode):
    if mode not in MODES: raise ValueError(f'mode is one of {", ".join(MODES)}, not {mode!r}')
    return mode


def mark(objects, mode='pbr_ultra'):
    """Write on the objects which look they are held to. mode None takes the mark off."""
    for o in objects:
        if mode is None:
            if 'hero' in o: del o['hero']
        elif o.type == 'MESH': o['hero'] = _mode(mode)
    return objects


def build(parts, out, mode='pbr_ultra', colors=None, line=3, **more):
    """bake_hero_asset, then the look. parts: the detailed model, part by part. For stylized_toon every material becomes a toon one that reads the
    baked colour, parts with a face are shaded like an egg, and each part gets an outline of `line` pixels (it needs a camera; without one a
    two-hundredth of the size). colors: {material name: '#rrggbb'}, the colour its shadow is worked out from; the mean of the picture otherwise.
    more goes to bake_hero_asset (faces, size, low, delight ...). Returns what it returns, with the light parts under 'parts'."""
    _mode(mode); bake = _skill('uv_bake'); t = _skill('toon') if mode == 'stylized_toon' else None
    if not bake or mode == 'stylized_toon' and not t: raise RuntimeError('this needs the skill ' + (HOME['toon'] if bake else HOME['uv_bake']) + ' beside this one')
    r = bake.bake_hero_asset(parts, out, mode=mode, **more)
    if not t: return r
    import numpy as np
    img = bpy.data.images.load(r['files']['color'], check_existing=True); w, h = img.size; px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px); px = px.reshape(h, w, 4); made = {}
    cam = bpy.context.scene.camera; whole = max(max(l.dimensions) for l in r['parts'])
    for l in r['parts']:
        uv = l.data.uv_layers.active.data
        for i, s in enumerate(l.material_slots):
            name = s.material.name.removesuffix(' baked')
            if name not in made:
                mids = [sum((uv[k].uv for k in p.loop_indices), uv[0].uv * 0) / p.loop_total for p in l.data.polygons if p.material_index == i] or [uv[0].uv]
                c = np.median([px[int(v[1] % 1 * h) % h, int(v[0] % 1 * w) % w, :3] for v in mids], axis=0)
                made[name] = t.toon(name + ' toon', (colors or {}).get(name) or '#%02x%02x%02x' % tuple(int(round(float(x) * 255)) for x in c), picture=img)
            s.material = made[name]
        if any(w_ in l.name.lower() for w_ in ('head', 'face')): t.round_normals(l)
        if line: t.ink(l, t.px(line, l) if cam else whole / 200)
    return r


def check(objects=None, mode=None, figure=None, clothes=(), needs=None, quiet=False, json=None):
    """Hold the asset to its mode with every check that applies. objects: its parts (default: everything marked). mode: default the one marked.
    figure: what figure.body() or figure.retopo() returned, when it is a character; clothes and needs go to figure_check. Returns the findings, the worst first."""
    objects = [o for o in (objects or bpy.context.scene.objects) if o.type == 'MESH' and (objects or o.get('hero'))]; marks = {o.get('hero') for o in objects} - {None}
    if not objects: raise ValueError('nothing to check: pass the parts, or mark them first (hero.mark)')
    if mode is None:
        if len(marks) != 1: raise ValueError(f'the parts are marked {", ".join(sorted(marks)) or "with no mode"}: say which with mode=')
        mode = marks.pop()
    _mode(mode); out = []; missing = []
    def ask(name, work):
        s = _skill(name)
        if s: out.extend(finding.every(work(s)))
        else: missing.append(f'{name} ({HOME[name]})')
    ask('mesh_check', lambda s: s.hero(objects, quiet=True)['notes'])
    ask('material_check', lambda s: s.hero(objects, mode, quiet=True)['notes'])
    if mode == 'stylized_toon': ask('cel_check', lambda s: s.hero(objects, quiet=True)['notes'])
    if figure is not None: ask('figure_check', lambda s: s.check(figure, clothes, [o for o in objects if o is not figure.mesh and o not in clothes], quiet=True, hero=True, **({'needs': needs} if needs is not None else {})))
    if missing: out.append(should(f'not checked, because the skill is not installed: {", ".join(missing)}', 'Install it, or go through its list by eye'))
    out = finding.first(out)
    finding.done(out, 'hero asset', 'hero.check', quiet, f'hero asset, {mode}: everything that can be measured is in order. Now look at it (review.sheet)')
    if json: finding.write(json, out)
    return out


if __name__ == '__main__':
    finding.command(check)
