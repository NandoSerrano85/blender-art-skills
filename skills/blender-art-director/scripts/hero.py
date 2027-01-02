"""A hero asset: the one thing the picture, the game or the shop page is about. Held to more than the props around it, in one of two looks.

    import hero
    hero.mark(parts, 'pbr_ultra')                      # from now on every check of the kit holds these parts to it, also as a command on the .blend
    r = hero.build(parts, 'out/fox', 'stylized_toon')  # light quads, shared UVs, five pictures, and the look on top. The mark goes over to the light parts
    hero.check(r['parts'])                             # all checks that apply, in one list, the worst first (the detailed parts do as well: their light ones are checked)

A character also says what it is built for, target='drawn', 'game' or 'film' (references/targets.md), to mark, build or check. It is written on
the objects beside the mode, printed on every review sheet, and never guessed: a character without one is reported. What is a character is
said and never read from names: figure=, face=, kinds={'face': ...}, target=, a target mark, or figure.Head and figure.body having built it.

The checks and builders live in the companion skills; this finds them beside this one. A skill that is not there is named as not checked, never
passed over in silence.
"""
import contextlib, importlib, math, os, sys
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
    target: what a character is built for ('game', 'drawn', 'film'); without it, the one the parts are marked with. It is written on the parts
    too, so that the next build has it. In stylized_toon a face is shaded like an egg for 'game' and with none stated; 'film' keeps the mesh's
    own normals; 'drawn' takes the edited normals of the detailed part over to the light one, and says so when it could not.
    more goes to bake_hero_asset (faces, size, low, delight, and weight: {part or material: how many times the pixels it gets}, more for a face or an eye ...). Returns what it returns, with the light parts under 'parts'."""
    _mode(mode); bake = _skill('uv_bake'); t = _skill('toon') if mode == 'stylized_toon' else None
    if not bake or mode == 'stylized_toon' and not t: raise RuntimeError('this needs the skill ' + (HOME['toon'] if bake else HOME['uv_bake']) + ' beside this one')
    parts = list(parts) if isinstance(parts, (list, tuple, set)) else [parts]             # a set keeps no order: put it in one, once
    if colors: _unused(colors, parts)
    aim, wrong = finding.stated(parts, finding.target(target)); character = bool(face) or target is not None or finding.is_character(parts)
    shown = _faces(parts) if face is None else [o for o in parts if o in face]
    wanted = {p: target or p.get('hero target') for p in shown}
    unset = [p for p in shown if wanted[p] == 'drawn' and not _edited(p)]
    judged = []; look = _skill('figure_check')
    if not t and look:                                                          # the map is baked from these: judged before it is
        for p in shown:
            if wanted[p] == 'game': judged += look.face_shade([p], 'game', quiet=True)
    with _own_normals([p for p in shown if wanted[p] == 'film']):
        r = bake.bake_hero_asset(parts, out, mode=mode, **more)
    light = dict(zip(parts, r['parts']))
    for p, l in light.items():
        if target: p['hero target'] = target                                    # it stays on the detailed part, for the next build
        l.pop('hero target', None)
        if p.get('hero target') is not None: l['hero target'] = p['hero target']
        if p.get('kit figure'): l['kit figure'] = p['kit figure']
        if p.get('kit heads'): l['kit heads'] = p['kit heads']
    said = wrong + ([_untargeted().of(r['parts'][0].name)] if character and not aim and not wrong else [])
    said += [should(f'the hands of {p.name} are mittens, on a figure of {p["kit heads"]:.1f} heads', 'Build them with fingers: figure.retopo(body, fingers=True). Only a chibi, under 3.5 heads, keeps mittens', object=light[p].name)
             for p in parts if p.get('kit figure') == 'body' and p.get('kit heads', 0) >= 3.5 and 'index 1.L' not in p.vertex_groups]
    said += [should(f'{p.name} is from an older kit that did not note its height in heads, so whether its mittens are meant cannot be told', 'Build it again: figure.body and figure.retopo(body, fingers=True)', object=light[p].name)
             for p in parts if p.get('kit figure') == 'body' and not p.get('kit heads') and 'index 1.L' not in p.vertex_groups]
    faces = _faces(r['parts']) if face is None else [light.get(o, o) for o in face]
    for p, l in light.items():
        if l in faces and l.get('hero target') == 'film' and l.data.has_custom_normals: l.data.attributes.remove(l.data.attributes['custom_normal'])      # a low= mesh of the user's may have its own: a film has the mesh's
    said += judged + [should(f'the target is drawn and no normals were edited on this face ({p.name})', 'Edit the normals of the detailed part to the shapes that were drawn, or say another target', object=light[p].name) for p in unset]
    odd = [l.name for l in r['parts'] if t and face is None and l.get('kit figure') == 'head' and l not in faces]
    if odd: said.append(note(f'built by figure.Head and not rounded, because no name says head or face: {", ".join(odd)}', 'Name it head or face, or say face=[object], if it is a face'))
    said += [should(f'{p.name} has a face map, and the light part gets new materials without it', 'Leave the head out of hero.build and export it as it is, with its face map', object=l.name)
             for p, l in light.items() if any(s.material and 'face_map' in s.material for s in p.material_slots)]
    r['notes'] += finding.about(said, check='hero.build'); more.get('quiet') or finding.show(said)
    if not t: _skill('procedural').portable_sheen(r['parts']); return r         # the glTF export forgets how strong a sheen is
    import numpy as np
    img = bpy.data.images.load(r['files']['color'], check_existing=True); w, h = img.size; px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px); px = px.reshape(h, w, 4); made = {}
    cam = bpy.context.scene.camera; whole = max(max(l.dimensions) for l in r['parts']); source = {l: p for p, l in light.items()}; carried = []
    for l in r['parts']:
        uv = l.data.uv_layers.active.data
        for i, s in enumerate(l.material_slots):
            name = s.material.get('source') or s.material.name
            if name not in made:
                mids = [sum((uv[k].uv for k in p.loop_indices), uv[0].uv * 0) / p.loop_total for p in l.data.polygons if p.material_index == i] or [uv[0].uv]
                c = np.median([px[int(v[1] % 1 * h) % h, int(v[0] % 1 * w) % w, :3] for v in mids], axis=0)
                made[name] = t.toon(name + ' toon', (colors or {}).get(name) or '#%02x%02x%02x' % tuple(int(round(float(x) * 255)) for x in c), picture=img)
            s.material = made[name]
        if l in faces:
            if l.get('hero target') == 'drawn':
                if _edited(source[l]) and not _carry(source[l], l): carried.append(_lost(l, 'their directions could not be carried over'))
            elif l.get('hero target') != 'film': t.round_normals(l)
        if line: t.ink(l, t.px(line, l) if cam else whole / 200)
    r['notes'] += finding.about(carried, check='hero.build'); more.get('quiet') or finding.show(carried)
    return r


def _faces(objects): return [o for o in objects if finding.named(o.name, 'head', 'face')]


@contextlib.contextmanager
def _own_normals(parts):
    """For a while these parts have the mesh their modifiers make, without any edited normals: what a film bakes its face from."""
    held = []
    try:
        for o in parts:
            mods = [(m, m.show_viewport, m.show_render, getattr(m, 'levels', None)) for m in o.modifiers]
            for m, _, render, _ in mods:
                m.show_viewport = render
                if m.type in ('SUBSURF', 'MULTIRES'): m.levels = m.render_levels
            dg = bpy.context.evaluated_depsgraph_get(); dg.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); held.append((o, o.data, me, mods))
            if me.has_custom_normals: me.attributes.remove(me.attributes['custom_normal'])
            o.data = me
            for m, *_ in mods: m.show_viewport = m.show_render = False
        yield
    finally:
        for o, data, me, mods in held:
            o.data = data; bpy.data.meshes.remove(me)
            for m, view, render, levels in mods:
                m.show_viewport, m.show_render = view, render
                if levels is not None and m.type in ('SUBSURF', 'MULTIRES'): m.levels = levels


def _edited(o):
    """Has the object, as it is evaluated, normals that somebody set?"""
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); got = me.has_custom_normals; bpy.data.meshes.remove(me)
    return got


def _carry(source, light):
    """The normals of the detailed part onto the light one (Data Transfer, applied). True when the light part then shades the way the detailed one
    did: over all but a tenth of its surface within 20 degrees."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    seen = source.hide_viewport, source.hide_get(); source.hide_viewport = False; source.hide_set(False)
    try:
        m = light.modifiers.new('drawn normals', 'DATA_TRANSFER'); m.object = source; m.use_loop_data = True; m.data_types_loops = {'CUSTOM_NORMAL'}; m.loop_mapping = 'POLYINTERP_NEAREST'
        with bpy.context.temp_override(object=light, active_object=light): bpy.ops.object.modifier_apply(modifier=m.name)
        me = bpy.data.meshes.new_from_object(source.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        M, N = source.matrix_world, source.matrix_world.to_3x3().inverted_safe().transposed(); L, K = light.matrix_world, light.matrix_world.to_3x3().inverted_safe().transposed()
        tree = BVHTree.FromPolygons([M @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
        mean = lambda mesh, p, turn: (turn @ sum((mesh.corner_normals[i].vector for i in p.loop_indices), Vector())).normalized()
        theirs = [mean(me, p, N) for p in me.polygons]; bpy.data.meshes.remove(me); off = whole = 0.0
        for p in light.data.polygons:
            hit = tree.find_nearest(L @ p.center)[2]; whole += p.area
            if hit is None or mean(light.data, p, K).angle(theirs[hit], math.pi) > math.radians(20): off += p.area
        return off <= .1 * whole
    finally: source.hide_viewport = seen[0]; source.hide_set(seen[1])


def _lost(light, why):
    return should(f'the normals drawn on the face of {light.name} are not on the light part: {why}', 'Use stylized_toon with a finer low= mesh of the face, or edit the normals on the light part', object=light.name)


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
    light = lambda given: list(dict.fromkeys(o.get('hero light') or o for o in given))                   # a detailed part named here stands for its light one, as in objects
    face = face and light(face); kinds = kinds and {k: light(v) for k, v in kinds.items()}
    if not objects: raise ValueError('nothing to check: pass the parts, or mark them first (hero.mark)')
    assets = finding.heroes(objects); out = []
    named = list(face or ()) + list((kinds or {}).get('face', ()))                 # said to be a face, whatever its name
    if len(assets) > 1 and figure is None:
        for name, parts in assets.items():
            mine = [f for f in face if f in parts] if face else None; some = {**kinds, 'face': [f for f in kinds.get('face', ()) if f in parts]} if kinds else None
            out += [f.of(name) if name and not f.object else f for f in check(parts, mode, None, clothes, needs, some, mine, least, faces, quiet=True, target=target)]
        good = f'{len(assets)} hero assets'
    else:
        marks = {o.get('hero') for o in objects} - {None}
        if mode is None:
            if len(marks) != 1: raise ValueError(f'the parts are marked {", ".join(sorted(marks)) or "with no mode"}: say which with mode=')
            mode = marks.pop()
        _mode(mode); aim, wrong = finding.stated(objects, target); good = f'hero asset, {mode}' + (f', target {aim}' if aim else '')
        character = figure is not None or bool(named) or target is not None or finding.is_character(objects)
        out, asked = _all_checks(objects, mode, figure, clothes, needs, kinds, face, least, faces, aim, named, character); good += f' ({", ".join(asked)})'
        out += [f for f in wrong if f.seen not in {x.seen for x in out}]
        if character and not aim and not wrong: out.append(_untargeted())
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


def _all_checks(objects, mode, figure, clothes, needs, kinds, face, least, faces, target, named, character):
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
    if character:
        def look(s):
            said = {**(kinds or {}), **({'face': named} if named else {})}; whole = [*objects, *([figure.mesh] if figure is not None else [])]
            shown = s._face_parts(whole, said)
            if not shown and figure is None: yield note(s.NO_FACE)          # figure_check.check says it itself
            if figure is not None:
                yield s.check(figure, clothes, [o for o in objects if o is not figure.mesh and o not in clothes], quiet=True, hero=True, kinds=said, target=target, **({'needs': needs} if needs is not None else {}))
            else:
                yield s.face_shade(shown, target, quiet=True)
                yield s.mouth_fan(shown, quiet=True, eyes=s._eye_parts(whole, said))
        ask('figure_check', lambda s: finding.every(list(look(s))))
    if missing: out.append(should(f'not checked, because the skill is not installed: {", ".join(missing)}', 'Install it, or go through its list by eye'))
    return out, ran


if __name__ == '__main__':
    finding.command(check)
