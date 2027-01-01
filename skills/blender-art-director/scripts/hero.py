"""A hero asset: the one thing the picture, the game or the shop page is about. Held to more than the props around it, in one of two looks.

    import hero
    hero.mark(parts, 'pbr_ultra')                      # from now on every check of the kit holds these parts to it, also as a command on the .blend
    r = hero.build(parts, 'out/fox', 'stylized_toon')  # light quads, shared UVs, five pictures, and the look on top. The mark goes over to the light parts
    hero.check(r['parts'])                             # all checks that apply, in one list, the worst first (the detailed parts do as well: their light ones are checked)

A character also says what it is built for, target='drawn', 'game' or 'film' (references/targets.md), to mark, build or check. It is written on
the objects beside the mode, printed on every review sheet, and never guessed: a character without one is reported.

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
HOME = {'mesh_check': 'blender-modeling', 'quads': 'blender-modeling', 'uv_bake': 'blender-textures', 'material_check': 'blender-textures', 'procedural': 'blender-textures', 'cel_check': 'blender-cel-shading', 'toon': 'blender-cel-shading',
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


def mark(objects, mode='pbr_ultra', asset=None, target=None):
    """Write on the objects which look they are held to, and that they are one asset. asset: its name (default: that of the first object), so that two
    heroes in a scene are counted apart. mode None takes the mark off. target: 'game', 'drawn' or 'film', for a character; left out, what is there stays."""
    objects = list(objects); finding.target(target)
    for o in objects:
        if mode is None: [o.pop(k, None) for k in ('hero', 'hero asset', 'hero files', 'hero target')]
        elif o.type == 'MESH':
            o['hero'] = _mode(mode); o['hero asset'] = asset or objects[0].name
            if target: o['hero target'] = target
    return objects


def build(parts, out, mode='pbr_ultra', colors=None, line=3, face=None, target=None, **more):
    """bake_hero_asset, then the look. parts: the detailed model, part by part. For stylized_toon every material becomes a toon one that reads the
    baked colour, parts with a face are shaded like an egg, and each part gets an outline of `line` pixels (it needs a camera; without one a
    two-hundredth of the size). face: the parts that show a face (default: those with the word head or face in their name). colors: {material name: '#rrggbb'}, the colour its shadow is worked out from; the mean of the picture otherwise.
    target: what a character is built for ('game', 'drawn', 'film'); without it, the one the parts are marked with.
    more goes to bake_hero_asset (faces, size, low, delight, and weight: {part or material: how many times the pixels it gets}, more for a face or an eye ...). Returns what it returns, with the light parts under 'parts'."""
    _mode(mode); bake = _skill('uv_bake'); t = _skill('toon') if mode == 'stylized_toon' else None
    if not bake or mode == 'stylized_toon' and not t: raise RuntimeError('this needs the skill ' + (HOME['toon'] if bake else HOME['uv_bake']) + ' beside this one')
    parts = list(parts) if isinstance(parts, (list, tuple, set)) else [parts]             # a set keeps no order: put it in one, once
    if colors: _unused(colors, parts)
    target = _aim(parts, finding.target(target))
    r = bake.bake_hero_asset(parts, out, mode=mode, **more)
    for p in parts: p.pop('hero target', None)                                  # like the mark, it goes over to the light parts
    for l in r['parts']:
        l.pop('hero target', None)
        if target: l['hero target'] = target
    if not target and finding.character(r['parts']):
        r['notes'] += finding.about([_untargeted().of(r['parts'][0].name)], check='hero.build'); more.get('quiet') or finding.show(r['notes'][-1:])
    if not t: _skill('procedural').portable_sheen(r['parts']); return r         # the glTF export forgets how strong a sheen is
    import numpy as np
    img = bpy.data.images.load(r['files']['color'], check_existing=True); w, h = img.size; px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px); px = px.reshape(h, w, 4); made = {}
    cam = bpy.context.scene.camera; whole = max(max(l.dimensions) for l in r['parts']); light = dict(zip(parts, r['parts'])); faces = _faces(r['parts']) if face is None else [light.get(o, o) for o in face]
    for l in r['parts']:
        uv = l.data.uv_layers.active.data
        for i, s in enumerate(l.material_slots):
            name = s.material.get('source') or s.material.name
            if name not in made:
                mids = [sum((uv[k].uv for k in p.loop_indices), uv[0].uv * 0) / p.loop_total for p in l.data.polygons if p.material_index == i] or [uv[0].uv]
                c = np.median([px[int(v[1] % 1 * h) % h, int(v[0] % 1 * w) % w, :3] for v in mids], axis=0)
                made[name] = t.toon(name + ' toon', (colors or {}).get(name) or '#%02x%02x%02x' % tuple(int(round(float(x) * 255)) for x in c), picture=img)
            s.material = made[name]
        if l in faces: t.round_normals(l)
        if line: t.ink(l, t.px(line, l) if cam else whole / 200)
    return r


def _faces(objects): return [o for o in objects if finding.named(o.name, 'head', 'face')]


def _aim(objects, given=None):
    """The target given, or else the one the objects agree on, or None."""
    said = {o.get('hero target') for o in objects} - {None}
    return given or (said.pop() if len(said) == 1 else None)


def _untargeted():
    return should('a character with no target stated: what it is built for decides its face, its texture and its light, and nothing here guesses it',
                  "Say target='game' (a free camera and a sun that moves, the usual one), 'drawn' or 'film' to hero.build or hero.mark: references/targets.md")


def _unused(colors, parts):
    """A colour for a material that is not there is a slip of the pen: say so."""
    there = {s.material.name if s.material else o.name for o in parts for s in o.material_slots} | {o.name for o in parts if not len(o.material_slots)}; odd = sorted(set(colors) - there)
    if odd: raise ValueError(f'colors names materials that no part has: {", ".join(odd)}. There are: {", ".join(sorted(there))}')


def _asked(objects):
    """The parts to check: what was given, a detailed part standing for the light one that was made of it, or else what is marked."""
    if objects is None: return [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.get('hero')]
    return list(dict.fromkeys(o.get('hero light') or o for o in objects if o.type == 'MESH'))


def check(objects=None, mode=None, figure=None, clothes=(), needs=None, kinds=None, face=None, least=2, faces=None, quiet=False, json=None, drawn=(), overlays=(), target=None):
    """Hold the asset to its mode with every check that applies: how it is built, whether its meshes are sound and cross themselves, its unwrap, its
    materials and pictures, and its look. objects: its parts (default: everything marked; several assets are then checked one after the other). mode: default the one marked.
    figure: what figure.body() or figure.retopo() returned, when it is a character; clothes, needs and kinds go to figure_check. face: the parts that show a
    face. least: the fewest parts (1 for a stone or a coin). faces: (fewest, most) in place of the usual budget. drawn: the views there are drawings of,
    for a character made from them; overlays: what drawing.overlay(view=...) returned, one for each. target: what a character is built for, when
    it is not written on the parts. Returns the findings, the worst first."""
    finding.target(target); objects = _asked(objects)
    if not objects: raise ValueError('nothing to check: pass the parts, or mark them first (hero.mark)')
    assets = finding.heroes(objects); out = []
    if len(assets) > 1 and figure is None:
        for name, parts in assets.items(): out += [f.of(name) if name and not f.object else f for f in check(parts, mode, None, clothes, needs, kinds, face, least, faces, quiet=True, target=target)]
        good = f'{len(assets)} hero assets'
    else:
        marks = {o.get('hero') for o in objects} - {None}
        if mode is None:
            if len(marks) != 1: raise ValueError(f'the parts are marked {", ".join(sorted(marks)) or "with no mode"}: say which with mode=')
            mode = marks.pop()
        _mode(mode); aim = _aim(objects, target); good = f'hero asset, {mode}' + (f', target {aim}' if aim else '')
        out, asked = _all_checks(objects, mode, figure, clothes, needs, kinds, face, least, faces, aim); good += f' ({", ".join(asked)})'
        if not aim and len({o.get('hero target') for o in objects} - {None}) > 1: out.append(should('the parts state different targets', 'Mark them all with one (hero.mark(parts, mode, target=...))'))
        elif not aim and (figure is not None or finding.character(objects)): out.append(_untargeted())
    out = finding.first(out + _unlaid(drawn, overlays, objects))
    finding.done(out, 'hero asset', 'hero.check', quiet, good + ': nothing found. Now look at it (review.sheet): whether it is a good likeness, no check can say')
    if json: finding.write(json, out)
    return out


def _unlaid(drawn, overlays, objects):
    """A character made from drawings is not done until every drawn view has been laid over them, as the model is now, and what those
    overlays found is put right. drawn: the views, or {view: the drawing's file}."""
    same = lambda v: 'left' if v == 'side' else v
    files = {same(k): v for k, v in drawn.items()} if isinstance(drawn, dict) else {}
    views = [drawn] if isinstance(drawn, str) else list(drawn) or [o['view'] for o in overlays]
    out = []
    for v in {same(v): v for v in views}.values():
        laid = [o for o in overlays if same(o['view']) == same(v)]
        if not laid: out.append(must(f'made from drawings, and no overlay of the drawn {v} view has a score', "Render it with drawing.studio and lay it over with drawing.overlay(view=...); pass the results as overlays="))
        for o in laid: out += _one_overlay(v, o, files, objects)          # every one counts: a bust sheet and a full figure, this round and the last
    return out


def _one_overlay(v, o, files, objects):
    if o.get('agree') is None: return [must(f'made from drawings, and an overlay of the drawn {v} view has no score', 'Put right what it says and lay it over again')]
    import drawing
    out = []
    v_ = 'left' if v == 'side' else v
    if v_ in files and (os.path.basename(files[v_]) != o.get('drawing') or drawing.digest(files[v_]) not in (None, o.get('digest'))):
        out.append(must(f'the overlay of the {v} view was laid over another drawing ({o.get("drawing")})', 'Lay it over the one that was given for this view'))
    parts = o.get('parts')
    if not parts: out.append(should(f'the {v} overlay is of a render that studio did not make: nothing ties it to this model', 'Render with drawing.studio'))
    else:
        now = drawing.prints(objects, o.get('frame'))
        changed = [x for x in now if parts.get(x) != now[x]]
        if changed: out.append(must(f'the {v} overlay is not of the model as it is now ({", ".join(changed[:4])} changed or was not in it)', 'Render and lay it over again'))
    score = f'the {v} view agrees {o["agree"]:.1%} with its drawing'
    unread = 1 - o.get('judged', 1)
    if unread > .2: out.append(should(f'{unread:.0%} of the heights of the {v} view could not be judged', 'Read why in its overlay; name the gaps (holes=) or pose the model as drawn'))
    out.append(should(score, 'Put right what its overlay names') if o['agree'] < .9 else note(score))
    return out + [finding.Finding(f.severity, f'{v} view: {f.seen}', f.fix) for f in o.get('notes', []) if f.severity != 'note']


def _all_checks(objects, mode, figure, clothes, needs, kinds, face, least, faces, target):
    """(findings, names of the checks that ran)."""
    out, missing, ran = [], [], []
    def ask(name, work):
        s = _skill(name)
        if not s: missing.append(f'{name} ({HOME[name]})'); return
        ran.append(name); out.extend(finding.every(work(s)))
    def meshes(s):
        budget = {'faces': faces} if faces else {}
        yield s.hero(objects, least=least, quiet=True, **budget)['notes']
        yield [n.of(name) for name, _, notes in s.check(objects, quiet=True, hero=False, hidden=True)[0] for n in notes if n.severity != 'note']
        for o in objects: yield [n.of(o.name) for n in s.self_hits(o, quiet=True)['notes'] if n.severity != 'note']
    ask('mesh_check', lambda s: list(meshes(s)))
    ask('material_check', lambda s: s.hero(objects, mode, quiet=True)['notes'])
    ask('uv_bake', lambda s: [[n.of(o.name) for n in s.report(o, quiet=True, bake=True)['notes'] if n.severity != 'note'] for o in objects if o.data.uv_layers])
    if mode == 'stylized_toon': ask('cel_check', lambda s: s.hero(objects, faces=face, quiet=True)['notes'])
    if figure is not None: ask('figure_check', lambda s: s.check(figure, clothes, [o for o in objects if o is not figure.mesh and o not in clothes], quiet=True, hero=True, kinds=kinds or {}, target=target, **({'needs': needs} if needs is not None else {})))
    elif finding.character(objects): ask('figure_check', lambda s: [s.face_shade(s._face_parts(objects, kinds), target, quiet=True), s.mouth_fan(s._face_parts(objects, kinds), quiet=True)])
    if missing: out.append(should(f'not checked, because the skill is not installed: {", ".join(missing)}', 'Install it, or go through its list by eye'))
    return out, ran


if __name__ == '__main__':
    finding.command(check)
