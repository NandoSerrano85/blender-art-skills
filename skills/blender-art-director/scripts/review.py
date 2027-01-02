"""Look at the work the way an art director does. Makes one sheet from the current scene and camera - the picture, the same picture in greys,
the subject as a black shape, plain clay, thumbnail size, and three turns round it - and prints the measurable faults, what to fix first at
the top. The foot of the sheet says which Blender, engine, device and view made it, and the PNG carries the same inside.

    import review; review.sheet('/tmp/review.png', subject=objs)            # inside Blender
    review.sheet('/tmp/review.png', subject=objs, findings=[mesh_check.check(objs), material_check.check(objs)])      # one list, worst first
    review.views('/tmp/before.png', objs)                                   # front, side, three-quarter, top and low, by cameras of its own
    review.views('/tmp/after.png', objs, like='/tmp/before.png')            # the same five cameras again, so the two sheets line up
    blender -b scene.blend -P review.py -- /tmp/review.png --json /tmp/review.json                  # from a terminal
"""
import collections, colorsys, contextlib, math, os, re, sys, tempfile
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'review.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import bmesh                                             # only there once bpy is loaded, and Blender 4 must meet the sentence above first
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # blender -P does not look beside the script
import finding
from finding import must, note, should

# the named cameras: (degrees round the subject from its front, degrees up). Front is -Y, where every kit of these skills faces; side is +X,
# the subject's own left. None for the height: the camera stands on the ground and looks up
VIEWS = {'front': (0, 0), 'side': (90, 0), 'three-quarter': (40, 15), 'top': (0, 90), 'low': (25, None)}
_MASK_VIEWS = {**VIEWS, 'back': (180, 0)}                   # a mask may lie where none of the usual views looks
HEAVY = 500                                                 # more things drawn than this, and the sheet leaves its added views out
HEAVY_FACES = 500_000                                       # or more faces than this, in the meshes that are drawn


def load(path):
    img = bpy.data.images.load(path); w, h = img.size
    img.colorspace_settings.name = 'Non-Color'             # the numbers as saved: a 16-bit file would otherwise be made linear and measure too dark
    a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)[::-1].copy()


def save(a, path):
    h, w = a.shape[:2]
    if a.shape[2] == 3: a = np.dstack([a, np.ones((h, w), np.float32)])
    img = bpy.data.images.new('sheet', w, h, alpha=True)
    img.pixels.foreach_set(np.clip(a[::-1], 0, 1).astype(np.float32).ravel())
    img.filepath_raw, img.file_format = path, 'PNG'; img.save(); bpy.data.images.remove(img)


def fit(a, w, h):
    """Shrink to w x h by averaging."""
    H, W = a.shape[:2]
    ys, xs = np.linspace(0, H, h + 1).astype(int), np.linspace(0, W, w + 1).astype(int)
    c = np.pad(np.cumsum(np.cumsum(a, 0, dtype=np.float64), 1), ((1, 0), (1, 0), (0, 0)))
    y0, y1, x0, x1 = ys[:-1], np.maximum(ys[1:], ys[:-1] + 1), xs[:-1], np.maximum(xs[1:], xs[:-1] + 1)
    s = c[y1][:, x1] - c[y0][:, x1] - c[y1][:, x0] + c[y0][:, x0]
    return (s / ((y1 - y0)[:, None, None] * (x1 - x0)[None, :, None])).astype(np.float32)


def grey(a): return a[..., :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)


def shoot(width, samples=None, transparent=None):
    """One render at about this width, read back. The settings it changes are put back, also when the render fails."""
    sc, r = bpy.context.scene, bpy.context.scene.render; im = r.image_settings
    quality = (sc.cycles, 'samples') if r.engine == 'CYCLES' else (sc.eevee, 'taa_render_samples')
    changed = [(r, 'resolution_percentage'), (r, 'filepath'), (r, 'film_transparent'), (im, 'file_format'), (im, 'color_mode'), (im, 'color_depth'), quality]
    with _kept(changed), tempfile.TemporaryDirectory() as d:
        r.resolution_percentage = max(5, min(100, math.ceil(100 * width / r.resolution_x)))
        if transparent is not None: r.film_transparent = transparent
        im.file_format, im.color_mode, im.color_depth = 'PNG', 'RGBA', '8'
        if samples: setattr(*quality, min(getattr(*quality), samples))
        r.filepath = os.path.join(d, 'shot.png'); bpy.ops.render.render(write_still=True)
        return load(r.filepath)


@contextlib.contextmanager
def _kept(places):
    """Put these settings, (thing, name), back at the end, whatever happens in between."""
    old = [(o, k, getattr(o, k)) for o, k in places]
    old = [(o, k, tuple(v) if isinstance(v, (Vector, Euler, Quaternion, bpy.types.bpy_prop_array)) else v) for o, k, v in old]       # these follow the thing they were read from
    try: yield
    finally:
        for o, k, v in old:
            now = getattr(o, k)
            if (tuple(now) if isinstance(v, tuple) else now) != v: setattr(o, k, v)        # only what was changed: linked data refuses even the same value


SEEN = {'MESH', 'CURVE', 'FONT', 'SURFACE', 'META', 'CURVES', 'POINTCLOUD', 'VOLUME'}       # what shows in a render


def _shows(o): return not o.hide_render and (o.type in SEEN or o.type == 'EMPTY' and o.instance_type == 'COLLECTION' and o.instance_collection is not None)


def _only_volume(o):
    """A mesh that is only the bounds of a fog or smoke: every material fills it and none has a surface. A view that paints surfaces leaves it out."""
    if o.type != 'MESH' or not o.material_slots: return False
    for slot in o.material_slots:
        m = slot.material
        out = m.node_tree.get_output_node('ALL') if m and m.node_tree else None
        if not out or out.inputs['Surface'].is_linked or not out.inputs['Volume'].is_linked: return False
    return True


def _drawn_lines(o): return o.type.startswith('GREASEPENCIL') and not o.hide_render


@contextlib.contextmanager
def _marker_cameras_off(sc):
    """A timeline marker that holds a camera takes over at every render, whatever scene.camera says. Lets go of them for a while."""
    held = [(m, m.camera) for m in sc.timeline_markers if m.camera]
    try:
        for m, _ in held: m.camera = None
        yield
    finally:
        for m, c in held: m.camera = c


def _camera(sc):
    """The camera a render of this frame uses: that of the last marker up to here that holds one, else the scene's."""
    held = sorted((m for m in sc.timeline_markers if m.camera), key=lambda m: m.frame)
    return ([m.camera for m in held if m.frame <= sc.frame_current] or [m.camera for m in held[:1]] or [sc.camera])[-1]


def _override(color, emission):
    m = bpy.data.materials.new('review override')
    if hasattr(m, 'use_nodes') and not m.use_nodes: m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    s, o = nt.nodes.new('ShaderNodeEmission' if emission else 'ShaderNodeBsdfDiffuse'), nt.nodes.new('ShaderNodeOutputMaterial')
    s.inputs[0].default_value = (*color, 1); nt.links.new(s.outputs[0], o.inputs[0])
    return m


def sheet(path, subject=None, cell=560, picture=None, turns=True, samples=48, findings=(), json=None, ground='auto', regions=None, masks=()):
    """findings: what the checks returned, in any shape; they are put in one order with what is measured here. json: a path to write them
    to, with the stamp. Returns what was measured: [(True or False, text)], a fault being a finding (finding.py). picture: a finished
    render to use. When it carries no stamp of its own, the foot of the sheet says that it speaks of the scene, not of the picture.
    Only the first picture goes through the compositor and the video strips, as the final render does; the others show the model. A stereo
    scene is looked at with one eye. The panels start at the top left; the stamp adds a line or more below them.
    To the right of the eight, in columns of two, the narrow views that apply: the blackout and the view from above when more than one thing stands in the scene besides
    its set, the colour regions when regions= names them (as in review.regions) or there are three materials or more, and each mask of
    masks=, as (object, name). What they find is in the same list. ground: the set, as in review.blackout. An added view that cannot be
    drawn is left out, with the reason in its place; in a scene with more than HEAVY (500) things drawn, all but the masks are, so that the
    sheet takes no longer than its eight panels need.
    The shape panel (and the numbers about the subject) leaves the set out and names it. The turned views keep one distance; when the shot
    holds a thing whole and a turn would cut it, all three step back together where that shows more of it, and say how far or that it is
    still cut. A picture file that the render asks for and
    that is not there is a must fix. A scene that puts nothing into the render is refused: a ValueError that says "nothing to draw"."""
    sc = bpy.context.scene; cam = _shot_camera(sc); findings = finding.every(findings)
    asked = _listed(subject); subject = [o for o in (_with_children(asked) if asked else sc.objects) if _shows(o) or _drawn_lines(o)]
    given = bool(asked) and any(o not in subject for o in _shown(sc))
    real = {owner.name_full for owner, _m, kind in _drawn(sc) if kind != 'LIGHT'}
    if not any(o.name_full in real for o in subject):
        raise ValueError(f'nothing to draw: {"the subject and its children put" if asked else "the scene puts"} nothing into the render (an armature, an empty, a lamp, a mesh without faces, '
                         'a curve without thickness, and what is off, left out or unseen by the camera do not show)')
    H = round(cell * sc.render.resolution_y / sc.render.resolution_x)
    r = sc.render; after = ('use_compositing', 'use_sequencer')
    with _marker_cameras_off(sc), _kept([(sc, 'camera'), (r, 'use_multiview')]):
        sc.camera = cam; r.use_multiview = False; pic = load(picture) if picture else shoot(cell * 2, samples)
    drawn, faces = _weight(); heavy = (f'{drawn:,} things are drawn here, more than {HEAVY}' if drawn > HEAVY else
                                       f'the meshes drawn here have {faces:,} faces, more than {HEAVY_FACES:,}' if faces > HEAVY_FACES else '')
    unsure = []
    if ground != 'auto': left = _listed(ground)
    else:
        try: left = [] if heavy else _set_pieces(sc, subject if given else [])
        except Exception as e: left, unsure = [], [note(f'the sheet did not look for the set: {e}')]
    clay, dark, said_clay = _clay(sc, cell, 24, left=left)
    keep = [o for o in subject if o not in left]; things = keep or subject; out_of_shape = [o for o in _shown(sc) if o in left] if keep else []
    every = _shown(sc)                                      # asked now: what a view has hidden is no longer listed
    with _through(sc) as (lens, paint):
        paint((0, 0, 0), True); sil = _alpha(sc, subject, cell)
        solid = _alpha(sc, every, cell) if given else sil                                  # where any object is: what is not, is backdrop
        shaped = _alpha(sc, things + [o for o in out_of_shape if o not in things], cell, hold=out_of_shape) if out_of_shape else sil
    with _marker_cameras_off(sc), _kept([(sc, 'camera'), (r, 'use_multiview')] + [(r, k) for k in after]):
        sc.camera = cam; r.use_multiview = False
        for k in after: setattr(r, k, False)                # they would paint over the turned views
        try: around, moved = _turned(subject, cam, cell, H, left, things, given=given) if turns else ([], '')
        finally: bpy.context.view_layer.update()
    g = grey(pic); three = lambda a: np.repeat(a, 3, 2)
    def headed(words, p):                                   # the words above the picture, not over it
        head = finding.caption(words, cell)[:H // 2]; return np.vstack([head, _inside(p, cell, H - len(head))])
    shape = fit(clay, cell, H)[..., :3]
    if said_clay: shape = headed('; '.join(said_clay), shape)
    flat_shape = three(1 - fit(shaped[..., None], cell, H) * 0.92)
    fog_only = all(_only_volume(o) for o in things)
    about_set = ('shape: only fog here, which has no shape to show' if fog_only else f'shape, left out as the set: {_names(out_of_shape, 3)}' if out_of_shape else 'shape, with the set: too many things to look for it' if heavy and not left else
                 'shape, with the set: nothing else stands there' if left and not keep else 'shape: no set found (ground= names it)' if shaped.mean() > 0.6 else '')
    if about_set: flat_shape = headed(about_set, flat_shape)
    if moved: around = [headed(moved, a) for a in around]
    panels = [fit(pic, cell, H)[..., :3], three(fit(g[..., None], cell, H)), flat_shape, shape, _thumbnails(pic, cell, H), *around]
    while len(panels) % 4: panels.append(np.full((H, cell, 3), 0.5, np.float32))
    more, words, extra, why_not = _narrow(sc, subject if given else [], cell, H, left, regions, masks, heavy); extra += unsure
    rows = [np.hstack(panels[i:i + 4]) for i in range(0, len(panels), 4)]
    if more:                                                # in columns of two on the right: the sheet stays a wide picture
        beside = []
        for w, p in zip(words, more):
            head = finding.caption(w, cell)[:H // 2]; beside.append(np.vstack([head, _inside(p, cell, H - len(head))]))
        if len(beside) % 2: beside.append(np.full((H, cell, 3), 0.5, np.float32))
        rows = [np.hstack([row, *beside[i::2]]) for i, row in enumerate(rows)]
    said = finding.stamp_of([picture]) if picture else finding.stamp(shown=subject if given else None)
    save(np.vstack(rows + [finding.caption(said, rows[0].shape[1])]), path); finding.mark(path, said)
    full_size = lambda a: fit(a[..., None], *pic.shape[1::-1])[..., 0] if a.shape != g.shape else a
    notes = measure(pic, full_size(shaped if out_of_shape else sil), full_size(solid))
    notes += [(False, f) for f in finding.about(dark + extra + _lost_files(sc, picture is None), '', 'review.sheet')]
    print(f'Review sheet: {path}\n  top: picture, greys, shape, clay. second row: thumbnails, then turned 90, 180 and 270 degrees' + (f'\n  on the right, in columns of two: {", ".join(words)}' if more else ''))
    if left: notes.append((True, f'taken as the set (ground= says otherwise): {_names(left)}'))
    if why_not: notes.append((True, why_not))
    if 'still cut' in moved:
        notes += [(False, f) for f in finding.about([should(f'turned views: {moved}', 'Look at the three with care, or frame the shot wider, or name subject=')], '', 'review.sheet')]
    elif moved: notes.append((True, f'turned views: {moved}'))
    for ok, text in notes: ok and print('  ok     ' + text)
    todo = finding.first(findings, notes)
    if todo: print('Fix first:'); finding.show(todo, '  ')
    if json: finding.write(json, todo, said=said)
    return notes


def _weight():
    """(how many things a render draws, how many faces the meshes among them have, each mesh counted once)."""
    drawn, faces = 0, {}
    for i in bpy.context.evaluated_depsgraph_get().object_instances:
        ob = i.object
        if ob.type not in SEEN: continue
        drawn += 1
        if ob.type == 'MESH' and ob.data is not None: faces[ob.data.as_pointer()] = len(ob.data.polygons)
    return drawn, sum(faces.values())


def _used_materials(ob):
    """The materials that faces of this evaluated object use (none: it puts no surface and no volume into a render), or None for a thing that
    has no faces by its nature."""
    slots = [s.material.original if s.material else None for s in ob.material_slots]
    if ob.type == 'MESH': me = ob.data
    elif ob.type in ('CURVE', 'FONT', 'SURFACE', 'META'): me = ob.to_mesh()
    else: return slots if ob.type in SEEN or ob.type.startswith('GREASEPENCIL') else []
    try:
        if me is None or not len(me.polygons): return []
        index = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', index)
        return [slots[k] for k in sorted({min(max(int(i), 0), len(slots) - 1) for i in np.unique(index)})] if slots else [None]
    finally:
        if ob.type != 'MESH': ob.to_mesh_clear()


def _drawn(sc, unseen=False):
    """What a render of this view layer shows, asked of the scene as it is evaluated for the render: [(object of the scene, materials, object
    type)] for everything drawn, instances included, fog and drawn lines too, and lamps (with no materials). Not what is off, left out or
    empty, and unless unseen=True not what the camera does not see. The one answer to "does the render show this"."""
    out = []
    with _as_rendered():
        there = {o.name_full for o in _there() if not o.hide_render and (unseen or getattr(o, 'visible_camera', True))}
        for i in bpy.context.evaluated_depsgraph_get().object_instances:
            ob = i.object; owner = (i.parent if i.is_instance else ob).original; src = ob.original
            if owner.name_full not in there: continue
            if i.is_instance and owner.instance_type == 'COLLECTION' and src.hide_render: continue
            if ob.type == 'LIGHT': out.append((src, [], 'LIGHT')); continue
            mats = _used_materials(ob)
            if mats: out.append((owner, [m for m in mats if m], ob.type))
    return out


def _pictures(tree, end):
    """(picture or None, node) for each picture node that reaches this output: walked back from it, through groups and reroutes, past muted
    nodes and links as the render passes them, and not through an input that has no say (hidden by the data type, or a mix that takes all
    from the other one)."""
    found, seen = [], set()
    todo = [(s, ()) for s in (end.inputs if end else ())]
    def unused(n, s):
        if not s.enabled: return True
        if n.type not in ('MIX', 'MIX_RGB', 'MIX_SHADER'): return False
        f = next((x for x in n.inputs if x.enabled and x.name in ('Fac', 'Factor')), None)
        if f is None or f.is_linked: return False
        pair = [x for x in n.inputs if x.enabled and x != f and x.name in ('A', 'B', 'Color1', 'Color2', 'Shader')]
        return len(pair) == 2 and (f.default_value == 0 and s == pair[1] or f.default_value == 1 and s == pair[0] and (n.type == 'MIX_SHADER' or n.blend_type == 'MIX'))
    while todo:                                                # a list, not calls within calls: a chain of any length
        socket, inside = todo.pop()
        for link in socket.links:
            if link.is_muted: continue
            n, out = link.from_node, link.from_socket; key = (n.as_pointer(), out.identifier, tuple(g.as_pointer() for g in inside))
            if key in seen: continue
            seen.add(key)
            if n.mute: todo += [(l.from_socket, inside) for l in n.internal_links if l.to_socket == out]
            elif n.type == 'GROUP' and n.node_tree:
                todo += [(s, inside + (n,)) for o in n.node_tree.nodes if o.type == 'GROUP_OUTPUT' and o.is_active_output for s in o.inputs if s.identifier == out.identifier]
            elif n.type == 'GROUP_INPUT' and inside: todo += [(s, inside[:-1]) for s in inside[-1].inputs if s.identifier == out.identifier]
            else:
                if n.type in ('TEX_IMAGE', 'TEX_ENVIRONMENT', 'IMAGE'): found.append((n.image, n))
                todo += [(s, inside) for s in n.inputs if not unused(n, s)]
    return found


def _files(image, user, frame):
    """The files a render of this frame reads for a picture."""
    path = bpy.path.abspath(image.filepath, library=image.library)
    if image.source == 'TILED':
        return [path.replace('<UDIM>', str(t.number)).replace('<UVTILE>', f'u{(t.number - 1001) % 10 + 1}_v{(t.number - 1001) // 10 + 1}') for t in image.tiles]
    if image.source == 'SEQUENCE':
        long = max(1, user.frame_duration); at = frame - user.frame_start + 1
        at = (at - 1) % long + 1 if user.use_cyclic else min(max(at, 1), long)
        folder, name = os.path.split(path); digits = list(re.finditer(r'\d+', os.path.splitext(name)[0]))
        if digits: a, z = digits[-1].span(); path = os.path.join(folder, name[:a] + str(at + user.frame_offset).zfill(z - a) + name[z:])
    return [path]


def _lost_files(sc, composited=True):
    """A finding for each picture file that the render asks for (materials of what is drawn, the world, the lamps, the compositor) and that is
    not on the disk, for a picture node that reaches the output with no picture, and for each linked file that is gone."""
    engine = 'CYCLES' if sc.render.engine == 'CYCLES' else 'EEVEE'
    drawn = _drawn(sc, unseen=True)                                   # a card the camera does not see still lights the scene
    trees = [m.node_tree for m in sorted({m for _, mats, _t in drawn for m in mats}, key=lambda m: m.name)] + ([sc.world.node_tree] if sc.world else [])
    trees += [o.data.node_tree for o in sorted({o for o, _m, t in drawn if t == 'LIGHT'}, key=lambda o: o.name) if getattr(o.data, 'use_nodes', True)]
    ends = [(t, t.get_output_node(engine) or t.get_output_node('ALL')) for t in trees if t]
    comp = getattr(sc, 'compositing_node_group', None)
    if composited and comp and sc.render.use_compositing: ends += [(comp, n) for n in comp.nodes if n.type == 'GROUP_OUTPUT' and n.is_active_output]
    lost, bare = {}, set()
    for tree, end in ends:
        for image, node in _pictures(tree, end):
            if image is None:
                if tree != comp: bare.add(tree.name if tree.name != 'Shader Nodetree' else next((m.name for m in bpy.data.materials if m.node_tree == tree), 'the world or a lamp'))
                continue
            if image.packed_file or image.source not in ('FILE', 'TILED', 'SEQUENCE', 'MOVIE'): continue
            gone = [p for p in _files(image, getattr(node, 'image_user', node), sc.frame_current) if not os.path.isfile(p)]
            if gone: lost[image.name] = gone[0], not bpy.data.filepath and image.filepath.startswith('//')
    found = [must(f'the picture file of "{name}" is missing: {path}' + (' (a // path counts from the .blend file: save the file first)' if unsaved else ''),
                  'What uses it renders purple. Put the file back, point the picture to where it is, or pack it') for name, (path, unsaved) in sorted(lost.items())]
    found += [must(f'a picture node in "{name}" has no picture chosen', 'It renders purple. Choose the picture, or take the node out') for name in sorted(bare)]
    for lib in bpy.data.libraries:
        path = bpy.path.abspath(lib.filepath, library=lib.parent)
        if not lib.packed_file and not os.path.isfile(path): found.append(should(f'the linked file "{lib.name}" is missing: {path}', 'What this file takes from it is not here. Put the file back or point the link to where it is'))
    return found


def _inside(a, w, h, back=0.5):
    """The picture as large as it goes in a w x h panel, in its own shape."""
    k = min(w / a.shape[1], h / a.shape[0]); W, H = max(1, round(a.shape[1] * k)), max(1, round(a.shape[0] * k))
    out = np.full((h, w, 3), back, np.float32); x, y = (w - W) // 2, (h - H) // 2; out[y:y + H, x:x + W] = fit(a[..., :3], W, H)
    return out


def _apart(things):
    """How many things stand apart: parts with one root are one, and so are boxes that reach into each other."""
    roots = {}
    for o in things:
        top = o
        while top.parent: top = top.parent
        roots.setdefault(top, []).append(o)
    boxes = _corners(things); groups = [_box(p) for p in ([q for o in g for q in boxes.get(o.name_full, ())] for g in roots.values()) if p]
    merged = []
    for lo, hi in groups:
        while True:
            hit = next((k for k, (a, b) in enumerate(merged) if all(lo[i] <= b[i] and a[i] <= hi[i] for i in range(3))), None)
            if hit is None: break
            a, b = merged.pop(hit); lo, hi = _box([lo, hi, a, b])
        merged.append((lo, hi))
    return len(merged)


def _narrow(sc, subject, cell, H, left, named, masks, heavy):
    """The views of the sheet that are there only when they have something to answer: (panels, their words, findings). One that cannot be
    drawn never ends the sheet: its panel says why. heavy: why the scene is too large for the views that copy or redraw all, or ''."""
    panels, words, found = [], [], []; shown = _shown(sc); why_not = ''
    def blank(why): 
        text = finding.caption(why, cell)[:H]; return np.vstack([text, np.full((H - len(text), cell, 3), 0.5, np.float32)])
    def attempt(word, draw, asked):
        try:
            for w, panel, f in draw(): panels.append(panel); words.append(w); found.extend(f)
        except Exception as e:
            why = f'the sheet left out the {word}: {e}'; panels.append(blank(why)); words.append(word); found.append((should if asked else note)(why))
    things = [o for o in shown if o not in left]; named = [named] if isinstance(named, str) else named
    def black(): a, _, f = _blackout(sc, cell, subject, left); yield 'blackout', fit(a, cell, H), f
    def above():
        a, _, f, said = _top(sc, max(cell, H), left); yield 'from above, with the camera', _inside(a, cell, H), f
    def colours():
        flat, _, legend, _, f = _regions(sc, cell, named, 'material', 0.005, legend=cell)
        if len(legend) > 12: legend = legend[:12] + [finding.caption(f'and {len(legend) - 12} more: call review.regions()', cell)]
        yield 'colour regions, by material', _inside(flat, cell, H), f
        yield 'what each colour is', _inside(np.vstack(legend) if legend else blank('nothing to name'), cell, H, 0.12), []
    if heavy:
        if len(things) > 1 or named:
            why = f'{heavy}: the sheet left out the blackout, the view from above and the colour regions. Call review.blackout(), review.top_with_camera() and review.regions() on their own'
            panels.append(blank(why)); words.append('left out'); found.append((should if named else note)(why + (f'; regions={list(named)} was not checked' if named else '')))
    else:
        materials = {s.material for o in shown for s in o.material_slots if s.material}
        layout = len(things) > 1 and _apart(things) > 1
        if layout: attempt('blackout', black, False); attempt('view from above', above, False)
        else: why_not = 'no blackout or top view: ' + ('one thing only' if len(things) <= 1 else 'one group only')
        if named or len(materials) > 2: attempt('colour regions', colours, bool(named))
    if isinstance(masks, tuple) and len(masks) == 2 and isinstance(masks[0], bpy.types.Object) and isinstance(masks[1], str): masks = [masks]      # one pair, its brackets forgotten
    for pair in masks:
        try: obj, name = pair
        except (TypeError, ValueError):
            why = f'the sheet left out a mask: masks= takes (object, name) pairs, not {pair!r:.60}'; panels.append(blank(why)); words.append('mask'); found.append(should(why)); continue
        def one(obj=obj, name=name):
            with tempfile.TemporaryDirectory() as d:
                v = mask(obj, name, os.path.join(d, 'mask.png'), cell=cell // 2, columns=3); yield f'mask "{name}"', _inside(load(v), cell, H), v.findings
        attempt(f'mask "{name}"', one, True)
    return panels, words, found, why_not


def _thumbnails(pic, cell, H):
    """The picture at true thumbnail sizes, smaller only when the panel itself is small."""
    thumb = np.full((H, cell, 3), 0.5, np.float32); x = pad = cell // 24; small = min(1, cell / 400)
    for w, step in ((160, 184), (96, 120), (48, 0)):
        w = round(w * small); h = round(w * H / cell); thumb[pad:pad + h, x:x + w] = fit(pic, w, h)[..., :3]; x += round(step * small)
    return thumb


def _all_in(sc, cam, points, m=-0.005):
    """Are they all in front of the camera and inside the frame, at least m of its size from the edge?"""
    from bpy_extras.object_utils import world_to_camera_view
    return all(q.z > 0 and m <= q.x <= 1 - m and m <= q.y <= 1 - m for q in (world_to_camera_view(sc, cam, p) for p in points))


def _points(objects):
    """{name: points of the thing in the world}, as the render has it: of each mesh the points that reach furthest to 26 sides and an even
    sample of the rest, with all that an instance brings in; of what has no mesh, the corners of its box."""
    mine = {o.name_full for o in objects}; out, done = {}, {}
    sides = np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z], np.float32)
    for i in bpy.context.evaluated_depsgraph_get().object_instances:
        ob = i.object; owner = (i.parent if i.is_instance else ob).original.name_full
        if owner not in mine or ob.type not in SEEN: continue
        key = ob.data.as_pointer() if ob.data is not None else ob.as_pointer()
        if key not in done:
            me = ob.to_mesh() if ob.type in ('MESH', 'CURVE', 'FONT', 'SURFACE', 'META') else None
            if me is not None and len(me.vertices):
                co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
                done[key] = np.unique(np.vstack([co[np.argmax(co @ sides.T, 0)], co[::max(1, len(co) // 64)]]), axis=0)
            else: done[key] = np.array([list(c) for c in ob.bound_box], np.float32)
            if me is not None: ob.to_mesh_clear()
        M = np.array(i.matrix_world, np.float32); out.setdefault(owner, []).append(done[key] @ M[:3, :3].T + M[:3, 3])
    return {k: np.vstack(v) for k, v in out.items()}


def _frame(sc, cam):
    """(left, right, bottom, top) of the camera's frame: for a perspective camera per metre of depth, for an orthographic one in metres."""
    P = cam.data.view_frame(scene=sc); f = (lambda v, i: v[i]) if cam.data.type == 'ORTHO' else (lambda v, i: v[i] / -v.z)
    x, y = [f(v, 0) for v in P], [f(v, 1) for v in P]; return min(x), max(x), min(y), max(y)


def _inside_frame(q, frame, ortho, near, m=-0.005):
    """Which of these points, given in the camera's own axes, are in front of it and in the frame, at least m of its size from the edge."""
    L, R, B, T = frame; dx, dy = (R - L) * m, (T - B) * m; d = -q[:, 2]; k = 1.0 if ortho else np.maximum(d, 1e-9)
    return (d > near) & (q[:, 0] >= (L + dx) * k) & (q[:, 0] <= (R - dx) * k) & (q[:, 1] >= (B + dy) * k) & (q[:, 1] <= (T - dy) * k)


def _needed(q, e, frame, near, m=0.02):
    """The factor on the camera's distance from the turning point at which all of q is inside the frame, or None when none does it. q: the
    points from the turning point, e: the camera from it, both in the camera's axes. Every edge of the frame is linear in the factor."""
    L, R, B, T = frame; L, R, B, T = L + (R - L) * m, R - (R - L) * m, B + (T - B) * m, T - (T - B) * m
    low, high = 1.0, np.inf
    for a, b in ((-e[0] - R * e[2], -q[:, 0] - R * q[:, 2]), (e[0] + L * e[2], q[:, 0] + L * q[:, 2]), (-e[1] - T * e[2], -q[:, 1] - T * q[:, 2]),
                 (e[1] + B * e[2], q[:, 1] + B * q[:, 2]), (-e[2], -near * 1.5 - q[:, 2])):
        if abs(a) < 1e-9:
            if (b < 0).any(): return None
        elif a < 0: low = max(low, float((b / a).max()))
        else: high = min(high, float((b / a).min()))
    return low if low <= high * (1 + 1e-6) else None


def _first_hit(origin, target, ignore=()):
    """(object, point) of the first thing of the picture on the straight line, or (None, None). What does not render, what the camera does
    not see and `ignore` are passed through."""
    sc, dg = bpy.context.scene, bpy.context.evaluated_depsgraph_get(); way = target - origin; left = way.length
    if left < 1e-6: return None, None
    way.normalize(); at = origin.copy()
    for _ in range(64):
        hit, point, _n, _i, ob, _m = sc.ray_cast(dg, at, way, distance=left)
        if not hit: break
        if not ob.original.hide_render and ob.original.visible_camera and ob.original not in ignore and not _only_volume(ob.original): return ob.original, point
        step = (point - at).length + 1e-4; at = at + way * step; left -= step
        if left <= 0: break
    return None, None


def _turned(subject, cam, cell, H, walls=(), things=(), step=True, given=True):
    """The same shot with the camera carried 90, 180 and 270 degrees round the subject. A piece of the set that would then stand between the
    camera and the subject (the back of a sweep, a wall) is left out of that shot. What of `things` the shot holds whole should stay whole:
    the camera steps back (an orthographic one widens), by one factor for all three, and the focus goes with it. It stops in front of what
    stands in its way, and when the step would show less of the subject than no step, it is not taken. What the shot cuts on purpose does not
    count. given=False (no subject= was named): what stands many times its own size away from the largest thing in the shot does not count
    either. -> (the pictures, words about it or '')."""
    sc = bpy.context.scene; data = cam.data; ortho = data.type == 'ORTHO'; out = []; angles = (90, 180, 270); walls = list(walls)
    bpy.context.view_layer.update(); M = cam.matrix_world.copy(); R = M.to_3x3().normalized(); eye = M.translation.copy(); frame = _frame(sc, cam); near = data.clip_start
    with _as_rendered():
        points = _points(things) if data.type != 'PANO' else {}
        own = np.array(R.transposed()); seen = lambda p: (p - np.array(eye, np.float32)) @ own.T
        held = {n: p for n, p in points.items() if _inside_frame(seen(p), frame, ortho, near).all()}
        if held and not given:                              # the group that fills most of the shot is what it is of; what is far from it is not
            area = {n: float(np.prod(np.ptp(seen(p)[:, :2] / (1 if ortho else -seen(p)[:, 2:3]), axis=0))) for n, p in held.items()}
            mid = {n: (p.max(0) + p.min(0)) / 2 for n, p in held.items()}; size = {n: float(np.linalg.norm(np.ptp(p, axis=0))) for n, p in held.items()}
            def near_to(n): return [m for m in held if np.linalg.norm(mid[m] - mid[n]) <= 4 * max(size[n], size[m] if size[m] < 2 * size[n] else 0)]
            names = sorted(held); big = max(names, key=lambda n: sum(area[m] for m in near_to(n)))
            held = {n: held[n] for n in near_to(big)}
        P = np.vstack(list(held.values())) if held else np.zeros((0, 3), np.float32)
        middle = P if len(P) else np.vstack(list(points.values())) if points else np.array([o.matrix_world.translation for o in subject], np.float32)
        c = Vector(((middle.max(0) + middle.min(0)) / 2).tolist()); e = np.array(R.transposed() @ (eye - c))
        turn = {a: Matrix.Rotation(math.radians(a), 3, 'Z') for a in angles}
        q = {a: (P - np.array(c, np.float32)) @ np.array((R.transposed() @ turn[a].transposed())).T for a in angles}
        stand = lambda a, k, back: c + turn[a] @ (eye - c) * k + turn[a] @ R.col[2] * back      # where the camera is; back: along its own axis
        factor, back, wide, cut = 1.0, 0.0, 1.0, False
        if step and len(P) and ortho:
            back = max(0.0, max(float(q[a][:, 2].max()) for a in angles) - float(e[2]) + near * 1.5)
            L, Rr, B, T = frame
            for a in angles:
                x, y = q[a][:, 0] - e[0], q[a][:, 1] - e[1]
                wide = max(wide, float(x.max()) / (Rr * 0.96) if Rr > 0 else 1, float(x.min()) / (L * 0.96) if L < 0 else 1,
                           float(y.max()) / (T * 0.96) if T > 0 else 1, float(y.min()) / (B * 0.96) if B < 0 else 1)
        elif step and len(P) and e[2] > 0:
            need = [_needed(q[a], e, frame, near) for a in angles]
            if any(k is None for k in need): cut = True
            else: factor = max(need)
        if factor > 1 or back > 0:                  # a wall that is not known as the set stays where it is: the camera stops in front of it
            own_things = [o for o in sc.objects if o.name_full in held]
            for a in angles:
                end = stand(a, factor, back); way = end - c; ob, point = _first_hit(c, end, walls + own_things)
                if ob is None: continue
                share = max(0.0, (point - c).length - max(near * 2, 0.05)) / way.length
                factor, back, cut = max(1.0, factor * share), back * share, True
        plain = sum((o.matrix_world.translation for o in subject), Vector()) / max(1, len(subject))   # where a turn with no step goes round
        def count(a, about, k, b, w):
            """How many of a sample of the subject's points the camera would see from there."""
            t = turn[a]; at = about + t @ (eye - about) * k + t @ R.col[2] * b; some = slice(None, None, max(1, len(P) // 200))
            local = (P[some] - np.array(about, np.float32)) @ np.array((R.transposed() @ t.transposed())).T - np.array(R.transposed() @ (eye - about)) * k - np.array((0, 0, b))
            inside = _inside_frame(local, [x * w for x in frame] if ortho else frame, ortho, near, 0.0)
            hidden = [o for o in walls if _between(o, at, about)]; n = 0
            for p, ok in zip(P[some], inside):
                if not ok: continue
                p = Vector(p.tolist()); ob, point = _first_hit(at, p, hidden); n += ob is None or ob.name_full in held or (point - p).length < 0.05
            return n
        if step and len(P):                           # never less of the subject than a turn with no step shows
            if any(count(a, c, factor, back, wide) < count(a, plain, 1, 0, 1) for a in angles):
                c, factor, back, wide, cut = plain, 1.0, 0.0, 1.0, True
                e = np.array(R.transposed() @ (eye - c))
                q = {a: (P - np.array(c, np.float32)) @ np.array((R.transposed() @ turn[a].transposed())).T for a in angles}
        elif not step:
            c = plain
        if step and len(P):
            for a in angles:
                local = q[a] - e * factor - np.array((0, 0, back))
                if not _inside_frame(local, [x * wide for x in frame] if ortho else frame, ortho, near).all(): cut = True
        depth = max([float((e * factor + np.array((0, 0, back)) - q[a])[:, 2].max()) for a in angles] if len(P) else [0.0])
    dof = getattr(data, 'dof', None); focus = dof.focus_distance if dof else 0; scale = data.ortho_scale; reach = (eye - c).length
    moves = ('location', 'rotation_euler', 'rotation_quaternion', 'rotation_axis_angle', 'scale')
    kept = ([(cam, k) for k in moves] + [(data, 'ortho_scale'), (data, 'clip_end')] + ([(dof, 'focus_distance')] if dof else [])   # the numbers themselves: setting matrix_world
            + [(x, 'mute') for x in cam.constraints])                                                                             # back would not give them back exactly
    with _unanimated([cam, data], moves + ('ortho_scale', 'dof.focus_distance', 'clip_end')), _kept(kept):
        for x in cam.constraints: x.mute = True             # a camera that is held in place could not be carried round
        if depth * 1.05 > data.clip_end: data.clip_end = depth * 1.05
        for a in angles:
            m = Matrix.Translation(c) @ Matrix.Rotation(math.radians(a), 4, 'Z') @ Matrix.Translation(-c) @ M
            m.translation = stand(a, factor, back); cam.matrix_world = m
            if ortho: data.ortho_scale = scale * wide
            if dof and dof.use_dof and not dof.focus_object: dof.focus_distance = focus + reach * (factor - 1) + back
            bpy.context.view_layer.update()
            with _unanimated(walls), _kept([(o, 'hide_render') for o in walls]):
                at = cam.matrix_world.translation
                for o in walls:
                    if _between(o, at, c): o.hide_render = True
                out.append(fit(shoot(cell, 24), cell, H)[..., :3])
    bpy.context.view_layer.update()
    said = f'view {wide:.1f} times as wide' if wide >= 1.05 else f'camera {factor:.1f} times as far' if factor >= 1.05 else ''
    if max(factor, wide) > 2 and not given: said += ' (give subject=)'
    if cut: said += ('; ' if said else '') + 'the subject is still cut'
    elif step and points and not len(P): said = 'cut in the shot'
    return out, said


def _corners(objects):
    """{name: the corners of its boxes in the world}, with what the modifiers make and everything an instance brings in. Empty ones are left out."""
    dg = bpy.context.evaluated_depsgraph_get(); mine = {o.name_full for o in objects}; P = {}
    for i in dg.object_instances:
        owner = (i.parent if i.is_instance else i.object).original.name_full
        if owner in mine and i.object.type in SEEN: P.setdefault(owner, []).extend(i.matrix_world @ Vector(p) for p in i.object.bound_box)
    for o in objects:      # hidden in the window, seen in the render
        if o.name_full not in P and o.type in SEEN: P[o.name_full] = [o.matrix_world @ Vector(p) for p in o.bound_box]
    return P


def _box(points): return tuple(Vector(f(p[i] for p in points) for i in range(3)) for f in (min, max))


def _between(wall, eye, centre):
    """Does the straight line from the eye to the centre pass through this object? Asked of the object as it is evaluated."""
    ev = wall.evaluated_get(bpy.context.evaluated_depsgraph_get()); M = ev.matrix_world
    if wall.type != 'MESH' or abs(M.determinant()) < 1e-12: return False
    a, b_ = M.inverted() @ eye, M.inverted() @ centre
    return ev.ray_cast(a, (b_ - a).normalized(), distance=(b_ - a).length)[0]


def _bounds(subject):
    """(lowest corner, highest corner) of all of them together."""
    P = [p for ps in _corners(subject).values() for p in ps]
    if not P: raise ValueError('nothing to look at: no visible mesh, curve, text or instance')
    return _box(P)


def _framed(like):
    """(centre, size, lowest point) that an earlier sheet of views() framed. Says so when it was made in another way than this one will be."""
    was = finding.marked(like)
    if not was or 'frame' not in was: raise ValueError(f'{like} does not say what it framed: only a sheet made by review.views does')
    other = finding.apart(was, finding.stamp())
    if other: print(f'  LOOK   {like} was made in another way, so not every difference is in the model: ' + '; '.join(other))
    *c, size, low = was['frame']
    return Vector(c), size, low


def views(path, subject=None, cell=400, names=tuple(VIEWS), like=None, clay=False, samples=24, alone=None):
    """The subject from the named cameras (VIEWS), side by side, each at the same distance and lens. The place and size that were framed are
    kept in the PNG: like=<an earlier sheet> uses them again, so that a subject that grew or moved shows it, and two sheets can be laid over
    each other. clay: in plain grey. alone: hide everything else that shows, so that no wall or floor stands before the camera; lamps and
    the world stay. That is what happens when a subject is given; alone=False keeps its surroundings. Border, pixel shape, compositor and
    video strips are left out of these renders. The scene and its settings are left as they were, also when a render fails. Returns the path."""
    sc, r, vl = bpy.context.scene, bpy.context.scene.render, bpy.context.view_layer; vl.update()
    wrong = [n for n in names if n not in VIEWS]
    if wrong: raise ValueError(f'no view is named {", ".join(wrong)}. There are {", ".join(VIEWS)}')
    alone = bool(subject) if alone is None else alone
    subject = [o for o in (subject or sc.objects) if _shows(o)]; others = [o for o in sc.objects if alone and _shows(o) and o not in subject]
    if like: c, size, low = _framed(like)
    else: lo, hi = _bounds(subject); c, size, low = (lo + hi) / 2, max((hi - lo).length / 2, 1e-4), lo.z
    plain = {'resolution_x': cell, 'resolution_y': cell, 'pixel_aspect_x': 1, 'pixel_aspect_y': 1, 'use_border': False, 'use_compositing': False, 'use_sequencer': False, 'use_multiview': False}
    d = bpy.data.cameras.new('review view'); cam = bpy.data.objects.new('review view', d); grey_clay = _override((.55, .55, .55), False) if clay else None; panels = []
    d.lens, d.sensor_width = 70, 36; away = size * 1.05 / math.sin(d.angle / 2); d.clip_start, d.clip_end = away / 100, away * 100
    with _marker_cameras_off(sc), _kept([(r, k) for k in plain] + [(sc, 'camera'), (vl, 'material_override')] + [(o, 'hide_render') for o in others]):
        try:
            sc.collection.objects.link(cam); sc.camera = cam
            for k, v in plain.items(): setattr(r, k, v)
            for o in others: o.hide_render = True
            if clay: vl.material_override = grey_clay
            for n in names:
                cam.location, cam.rotation_euler = _stand(n, c, low + .02 * size, away); vl.update()
                panels.append(fit(shoot(cell, samples), cell, cell)[..., :3])
        finally:
            sc.camera = None; bpy.data.objects.remove(cam); bpy.data.cameras.remove(d)
            if clay: vl.material_override = None; bpy.data.materials.remove(grey_clay)
    said = {**finding.stamp(shown=subject if alone else None), 'views': list(names), 'frame': [round(x, 6) for x in (*c, size, low)]}
    heads = [finding.caption(n, cell) for n in names]; high = max(len(h) for h in heads)       # a long name takes two lines in a narrow panel
    heads = [np.vstack([h, np.full((high - len(h), cell, 3), h[0, 0], h.dtype)]) for h in heads]
    save(np.vstack([np.hstack(heads), np.hstack(panels), finding.caption(said, cell * len(panels))]), path); finding.mark(path, said)
    print(f'Views: {path} ({", ".join(names)})'); return path


def _stand(name, c, ground, away):
    """Where the camera of a named view stands, and its turn."""
    turn, up = (None if a is None else math.radians(a) for a in _MASK_VIEWS[name])
    if up is None: up = math.asin(max(-1, min(1, (ground - c.z) / away)))
    way = Vector((math.sin(turn) * math.cos(up), -math.cos(turn) * math.cos(up), math.sin(up)))
    return c + way * away, (math.pi / 2 - up, 0, turn)


# ------------------------------------------------------------------ the narrow views: one question each, one picture each

class View(str):
    """The path of a view's picture, with .findings: what the view found wrong (finding.py). Give them to finding.first or review.sheet."""
    def __new__(cls, path, findings=()): v = super().__new__(cls, path); v.findings = list(findings); return v


def _out(path, name):
    if path: return os.path.abspath(path)
    f, path = tempfile.mkstemp(prefix=f'review-{name}-', suffix='.png'); os.close(f); return path


def _write(path, rows, words, findings, check, said=None):
    """Lay the rows (pictures of one width) over each other with the words and the stamp below, save, print what was found."""
    said = said or finding.stamp(); w = rows[0].shape[1]
    save(np.vstack([r[..., :3] for r in rows] + [finding.caption(words, w), finding.caption(said, w)]), path); finding.mark(path, said)
    finding.about(findings, '', check); print(f'{words.split(":")[0]}: {path}'); finding.show(findings, '  ')
    return View(path, findings)


@contextlib.contextmanager
def _on(scene):
    """Work in this scene, which need not be the one the window shows."""
    if scene is None or scene == bpy.context.scene: yield bpy.context.scene
    else:
        with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0]): yield scene


def _shot_camera(sc):
    """The camera of the shot. Every view that looks through it asks here first, so that a scene without one is told the same thing."""
    cam = _camera(sc)
    if cam is None: raise ValueError('the scene has no camera: this view looks through the one that will take the picture (studio.camera(objects) of blender-lighting-render makes one)')
    return cam


def _lens(sc):
    """A camera that stands and sees as the one of the scene does, without focus blur, so that shapes have edges."""
    cam = _shot_camera(sc)
    bpy.context.view_layer.update(); d = cam.data.copy(); d.name = 'review lens'
    if hasattr(d, 'dof'): d.dof.use_dof = False
    own = bpy.data.objects.new('review lens', d); loc, turn, _ = cam.matrix_world.decompose(); own.location = loc; own.rotation_mode = 'QUATERNION'; own.rotation_quaternion = turn
    return own


@contextlib.contextmanager
def _unanimated(objects, paths=('hide_render',)):
    """Keys, drivers and strips on hide_render (or on `paths`) would take back, at the render itself, what a view has set. Quiet for a while."""
    muted, strips = [], []
    for o in objects:
        ad = o.animation_data
        if not ad: continue
        curves = list(ad.drivers) + [c for layer in getattr(ad.action, 'layers', ()) for s in layer.strips for bag in s.channelbags for c in bag.fcurves]
        muted += [c for c in curves if c.data_path in paths and not c.mute]
        if ad.use_nla and len(ad.nla_tracks): strips.append(ad)
    try:
        for c in muted: c.mute = True
        for ad in strips: ad.use_nla = False
        yield
    finally:
        for c in muted: c.mute = False
        for ad in strips: ad.use_nla = True


@contextlib.contextmanager
def _through(sc):
    """The scene ready to be drawn for its shapes: seen as by its camera, with nothing laid over the picture. Everything is put back."""
    r, vl = sc.render, bpy.context.view_layer
    plain = {'use_compositing': False, 'use_sequencer': False, 'use_multiview': False, 'use_motion_blur': False, 'use_freestyle': False}   # a border stays: the render has it too
    with _marker_cameras_off(sc), _unanimated(sc.objects), _kept([(r, k) for k in plain] + [(sc, 'camera'), (vl, 'material_override')] + [(o, k) for o in sc.objects for k in ('hide_render', 'is_holdout')]):
        cam = _lens(sc); made = []
        try:
            for k, v in plain.items(): setattr(r, k, v)
            sc.collection.objects.link(cam); sc.camera = cam; vl.update()
            for o in sc.objects:
                if _only_volume(o) and not o.hide_render: o.hide_render = True        # painted solid, a fog would hide all that is in it
            def paint(colour, emission): made.append(_override(colour, emission)); vl.material_override = made[-1]
            yield cam, paint
        finally:
            sc.camera = None; vl.material_override = None; d = cam.data; bpy.data.objects.remove(cam); bpy.data.cameras.remove(d)
            for m in made: bpy.data.materials.remove(m)


def _there():
    """The objects of this view layer that are in no collection that is off for the render or left out."""
    def walk(c):
        if c.exclude or c.collection.hide_render: return
        yield from c.collection.objects
        for k in c.children: yield from walk(k)
    return set(walk(bpy.context.view_layer.layer_collection))


def _shown(sc):
    """What the camera will see in a render of this view layer: not what is switched off, in a collection that is off or left out, or invisible
    to the camera (a card that only blocks light)."""
    there = _there()
    return [o for o in sc.objects if _shows(o) and o in there and getattr(o, 'visible_camera', True) and not _only_volume(o)]


def _alpha(sc, these, width, hold=()):
    """Where `these` are on the frame, as 0 to 1. `hold`: of these, the ones that hide what is behind them and do not count themselves. Called
    inside _through, which puts the flags of every object back."""
    these, hold = set(these), set(hold)
    for o in sc.objects:                                    # all of them: what an earlier call hid must be able to come back
        if o.type not in SEEN and o.type != 'EMPTY': continue                   # the lamps stay as they are
        for k, v in (('hide_render', o not in these or _only_volume(o)), ('is_holdout', o in hold)):
            if getattr(o, k) != v: setattr(o, k, v)
    return shoot(width, 4, True)[..., 3]


def _slab(o, lo, hi):
    """'floor' for a thing that is flat and lies level, 'wall' for a thin one that stands upright, else None."""
    d = list(o.dimensions); k = min(range(3), key=lambda i: d[i]); most = max(d)
    if most <= 0: return None
    up = abs(o.matrix_world.to_3x3().col[k].normalized().z)
    return 'floor' if up > 0.8 and d[k] < 0.25 * most else 'wall' if up < 0.3 and d[k] < 0.08 * most else None


def _holds(box, p): return all(box[0][i] <= p[i] <= box[1][i] for i in range(3))


def _rays(sc, xs, ys):
    """The camera's rays through these places of the frame that is rendered (0 to 1, from left and from below): [(from, direction)]."""
    cam = _camera(sc); r = sc.render; M = cam.matrix_world; eye = M.translation; way = -(M.to_3x3() @ Vector((0, 0, 1))).normalized()
    tr, br, bl, tl = [M @ v for v in cam.data.view_frame(scene=sc)]
    x0, x1, y0, y1 = (r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y) if r.use_border else (0, 1, 0, 1)
    out = []
    for x, y in zip(xs, ys):
        p = bl + (br - bl) * (x0 + (x1 - x0) * x) + (tl - bl) * (y0 + (y1 - y0) * y)
        d = way if cam.data.type == 'ORTHO' else (p - eye).normalized()
        start = p - way * (p - eye).dot(way) if cam.data.type == 'ORTHO' else eye
        out.append((start + d * (cam.data.clip_start / max(d.dot(way), 1e-6)), d))
    return out


def _hits(o, rays):
    """Which of these rays meet the object as it is evaluated."""
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); M = ev.matrix_world
    if o.type != 'MESH' or abs(M.determinant()) < 1e-12 or not len(ev.data.polygons): return np.zeros(len(rays), bool)
    inv = M.inverted(); turn = inv.to_3x3()
    return np.array([ev.ray_cast(inv @ a, (turn @ d).normalized())[0] for a, d in rays])


def _touch(a, b_, gap): return all(a[0][i] <= b_[1][i] + gap and b_[0][i] <= a[1][i] + gap for i in range(3))


def _set_pieces(sc, subject=()):
    """The ground, sweep, walls, ceiling and sky of the scene: things large beside what stands in them that run along the bottom or top of the
    frame or down both sides, upright walls at a side or behind everything, a floor under everything, and what lies flat on a floor. Flat pieces
    of one material that touch (planks, tiles) are judged as one. With no subject given, only a thing that is flat, or that the camera or most
    other things stand inside, can be set, so that the body of a portrait is not. A rule of thumb, by rays from the camera: the blackout, the
    view from above and the sheet say what they took, and ground= overrules it."""
    with _as_rendered():
        shown = _shown(sc); boxes = {n: _box(p) for n, p in _corners(shown).items()}; there = [o for o in shown if o.name_full in boxes]
        if len(there) < 2: return []
        box = {o: boxes[o.name_full] for o in there}; kind = {o: _slab(o, *box[o]) for o in there}; subject = set(subject)
        # flat pieces of one material that touch are one floor or wall
        unit = {o: [o] for o in there}; flat = [o for o in there if kind[o] and o not in subject and o.type == 'MESH' and any(s.material for s in o.material_slots)]
        for i, a in enumerate(flat):
            for c in flat[i + 1:]:
                if unit[a] is unit[c] or kind[a] != kind[c] or {s.material for s in a.material_slots} != {s.material for s in c.material_slots}: continue
                if _touch(box[a], box[c], 0.01 * max(box[a][1] - box[a][0])):
                    unit[a].extend(unit[c])
                    for x in unit[c]: unit[x] = unit[a]
        whole = {o: _box([p for m in unit[o] for p in box[m]]) for o in there}
        size = {o: max(whole[o][1] - whole[o][0]) for o in there}
        own = [size[o] for o in subject if o in size]
        base = max(own) if own else float(np.median([size[o] for o in there if not kind[o]] or list(size.values())))
        ref = 1.5 * base if own else 3 * base; eye = _camera(sc).matrix_world.translation
        middles = {o: (box[o][0] + box[o][1]) / 2 for o in there}
        def inside(o):
            others = [middles[x] for x in there if x != o]
            return _holds(box[o], eye) or sum(_holds(box[o], p) for p in others) >= 0.8 * len(others)
        big = [o for o in there if o not in subject and (kind[o] and size[o] > 1.5 * base or size[o] > ref and (own or inside(o)))]
        big.sort(key=lambda o: -size[o]); out, done = [], set()
        n = 64; along = (np.arange(n) + 0.5) / n; edge = np.full(n, 0.012); gx, gy = np.meshgrid((np.arange(24) + 0.5) / 24, (np.arange(24) + 0.5) / 24)
        sides = [_rays(sc, along, edge), _rays(sc, along, 1 - edge), _rays(sc, edge, along), _rays(sc, 1 - edge, along)]; all_over = _rays(sc, gx.ravel(), gy.ravel())
        def covers(group, rays): return np.any([_hits(o, rays) for o in group], 0).mean()
        for o in big:
            if o in done: continue
            group = unit[o]; done.update(group); lo, hi = whole[o]
            bottom, top, lside, rside = (covers(group, s) for s in sides)
            others = [x for x in there if x not in group]
            if bottom > 0.6 or top > 0.6 or lside > 0.6 and rside > 0.6: out += group
            elif kind[o] == 'floor':                                    # the ground under everything, though it ends inside the frame
                things = [x for x in others if not kind[x]]; tol = 0.02 * max(hi.z - lo.z, base)
                if things and all(box[x][0].z >= lo.z - tol for x in others) and \
                        sum(lo.x <= middles[x].x <= hi.x and lo.y <= middles[x].y <= hi.y and box[x][0].z >= hi.z - tol for x in things) >= 0.5 * len(things): out += group
            elif kind[o] == 'wall':
                if lside > 0.6 or rside > 0.6: out += group
                elif covers(group, all_over) > 0.08:                    # a back wall touches no edge: everything else stands before it
                    d = list(o.dimensions); axis = o.matrix_world.to_3x3().col[min(range(3), key=lambda i: d[i])].normalized()
                    mid = (lo + hi) / 2; side = 1 if (eye - mid).dot(axis) > 0 else -1
                    if all((middles[x] - mid).dot(axis) * side > 0 for x in others if not kind[x]): out += group
        out += [o for o in there if o not in out and o not in subject and o.get('environment') in ('ground', 'patch', 'backdrop')]     # marked as what stands round the subject (blender-environments)
        floors = [o for o in out if kind.get(o) == 'floor']
        for o in there:                                                 # a rug, a mat, a painted line: it lies on the floor and belongs to it
            if o in out or o in subject or kind[o] != 'floor': continue
            lo, hi = box[o]; long = max(hi.x - lo.x, hi.y - lo.y)
            if hi.z - lo.z <= 0.03 * long and any(long > 0.15 * size[f] and abs(lo.z - whole[f][1].z) <= 0.01 * long and
                                                  whole[f][0].x <= middles[o].x <= whole[f][1].x and whole[f][0].y <= middles[o].y <= whole[f][1].y for f in floors): out.append(o)
    return out


def _grow(m, k):
    """The mask, k pixels wider on every side."""
    out = m.copy()
    for axis in (0, 1):
        a = out.copy()
        for d in range(1, k + 1):
            lo = [slice(None)] * 2; hi = [slice(None)] * 2; lo[axis], hi[axis] = slice(d, None), slice(None, -d)
            a[tuple(lo)] |= out[tuple(hi)]; a[tuple(hi)] |= out[tuple(lo)]
        out = a
    return out


def _names(objs, most=6): return ', '.join(sorted(o.name for o in objs)[:most]) + (f' and {len(objs) - most} more' if len(objs) > most else '')


# ---- clay
def _lamps_of(sc): return [o for o in sc.objects if o.type == 'LIGHT' and not o.hide_render]


@contextlib.contextmanager
def _scatter_off(sc, keep=()):
    """Without what is scattered: what an object brings in ten or more instances of (a particle system, geometry nodes), collections instanced
    ten or more times, and objects that share one mesh with at least nine others (build.scatter). keep: never taken out. Yields their names."""
    dg = bpy.context.evaluated_depsgraph_get(); count = collections.Counter(i.parent.original for i in dg.object_instances if i.is_instance)
    keep = set(_with_children(keep)); shared = {}
    for o in sc.objects:
        if o in keep or not _shows(o): continue
        if o.type == 'MESH': shared.setdefault(o.data, []).append(o)
        elif o.type == 'EMPTY' and o.instance_collection: shared.setdefault(o.instance_collection, []).append(o)
    many = [o for g in shared.values() if len(g) >= 10 for o in g]
    parents = [o for o, n in count.items() if n >= 10 and o not in keep and o not in many and not (o.type == 'EMPTY' and o.instance_collection)]
    mods = [m for o in parents for m in o.modifiers if m.type in ('NODES', 'PARTICLE_SYSTEM')]
    names = [f'{o.name} ({count[o]:,} instances)' for o in parents] + sorted(o.name for o in many)
    with _unanimated(many), _kept([(m, 'show_render') for m in mods] + [(o, 'instance_type') for o in parents] + [(o, 'hide_render') for o in many]):
        for m in mods: m.show_render = False
        for o in parents: o.instance_type = 'NONE'
        for o in many: o.hide_render = True
        yield names


def _glows(sc):
    for m in {s.material for o in _shown(sc) for s in o.material_slots if s.material and s.material.node_tree}:
        for n in m.node_tree.nodes:
            if n.type == 'EMISSION' and m.node_tree.nodes: return True
            if n.type == 'BSDF_PRINCIPLED' and n.inputs['Emission Strength'].default_value > 0 and max(list(n.inputs['Emission Color'].default_value)[:3]) > 0: return True
    return False


def _culls(m, engine):
    """A material that is not seen from behind, as the ink of an outline is not: its faces turned away must stay so in a flat colour."""
    return bool(m and m.use_backface_culling and (engine.startswith('BLENDER_EEVEE') or m.node_tree and any(l.from_socket.name == 'Backfacing' for l in m.node_tree.links)))


def _clear_behind(material, only=None):
    """See through the faces of this override material where they are seen from behind (only: where this face attribute is 1 too, and then
    only the camera meets those faces at all: an outline shell in the mesh would keep light, of the sun and of the sky, from all inside it)."""
    nt = material.node_tree; out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'); was = out.inputs[0].links[0].from_socket
    back = nt.nodes.new('ShaderNodeNewGeometry').outputs['Backfacing']; mix = nt.nodes.new('ShaderNodeMixShader'); clear = nt.nodes.new('ShaderNodeBsdfTransparent')
    if only:
        a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = only; both = nt.nodes.new('ShaderNodeMath'); both.operation = 'MULTIPLY'
        other = nt.nodes.new('ShaderNodeMath'); other.operation = 'SUBTRACT'; other.inputs[0].default_value = 1.0
        nt.links.new(nt.nodes.new('ShaderNodeLightPath').outputs['Is Camera Ray'], other.inputs[1])
        either = nt.nodes.new('ShaderNodeMath'); either.operation = 'MAXIMUM'; nt.links.new(back, either.inputs[0]); nt.links.new(other.outputs[0], either.inputs[1]); back = either.outputs[0]
        nt.links.new(back, both.inputs[0]); nt.links.new(a.outputs['Fac'], both.inputs[1]); back = both.outputs[0]
    nt.links.new(back, mix.inputs[0]); nt.links.new(was, mix.inputs[1]); nt.links.new(clear.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs[0])
    return material


def _outlines(objects, engine):
    """The modifiers that put an outline shell round these objects: a flipped solidify whose material is not seen from behind."""
    out = []
    for o in objects:
        for m in getattr(o, 'modifiers', ()):
            if m.type == 'SOLIDIFY' and m.use_flip_normals and m.show_render and 0 <= m.material_offset < len(o.material_slots) and _culls(o.material_slots[m.material_offset].material, engine): out.append(m)
    return out


def _clay(sc, width, samples, scatter=True, keep=(), left=None):
    """(picture, findings, words for the picture). The picture is in plain grey under the scene's lamps. left: the set, when it was looked
    for already."""
    said, found = [], []
    with contextlib.nullcontext([]) if scatter else _scatter_off(sc, keep) as gone:
        shells = _outlines(sc.objects, sc.render.engine)
        with _kept([(m, 'show_render') for m in shells]), _through(sc) as (cam, paint):
            for m in shells: m.show_render = False
            paint((0.55, 0.55, 0.55), False); _clear_behind(bpy.context.view_layer.material_override, only='ink_shell')
            a = shoot(width, samples)
            def dim(): on = fit(_alpha(sc, _shown(sc), width)[..., None], a.shape[1], a.shape[0])[..., 0] > 0.5; return bool(on.any()) and np.percentile(a[..., :3][on], 98) < 0.3
            sun = None; d = None
            def darker():                                   # lamps set for flat colours can burn grey to white, and no form is left
                nonlocal left
                bright = a[..., :3].max(-1) > 0.9
                if not bright.any(): return 0.0
                if left is None:                            # a lit wall or a lamp at the ceiling is not what the clay is looked at for
                    try: left = [] if _weight()[0] > HEAVY or _weight()[1] > HEAVY_FACES else _set_pieces(sc)
                    except Exception: left = []
                every = _shown(sc); rest = [o for o in every if o not in left]
                with _through(sc) as (_, ink):              # its own block: the redraws must not find the set still cut out
                    ink((0, 0, 0), True); on = fit(_alpha(sc, every, width, hold=left if rest else ())[..., None], a.shape[1], a.shape[0])[..., 0] > 0.5
                stops = 0.0
                if not on.any() or bright[on].mean() <= 0.05: return 0.0
                picture = a
                while (np.median(picture[..., :3][on]) > 0.9 or (picture[..., :3][on].min(-1) > 0.98).mean() > 0.02) and stops > -9:
                    sc.view_settings.exposure -= 1.5; darker_still = redraw()
                    if np.median(darker_still[..., :3][on]) < 0.35: sc.view_settings.exposure += 1.5; break       # form is lost in the dark too
                    stops -= 1.5; picture = darker_still
                return stops
            def redraw():
                with _through(sc) as (_, again):
                    again((0.55, 0.55, 0.55), False); _clear_behind(bpy.context.view_layer.material_override, only='ink_shell')
                    for m in shells: m.show_render = False
                    return shoot(width, samples)
            try:
                if np.percentile(a[..., :3], 98) < 0.6 and not _lamps_of(sc) and dim():      # a toon scene carries its light in its materials
                    d = bpy.data.lights.new('review sun', 'SUN'); d.energy = 3.0; sun = bpy.data.objects.new('review sun', d)
                    sc.collection.objects.link(sun); sun.rotation_euler = (math.radians(50), 0, math.radians(-35)); a = shoot(width, samples)
                    flat = dim()
                    if flat: d.use_shadow = False; a = shoot(width, samples)     # a closed room: no sun gets in
                    said.append('a sun added' + (' that casts no shadow' if flat else '') + ', for the scene has no lamp')
                    found.append(note(f'the clay view is lit by a sun that is not in the scene ({said[-1]})' + ('; glowing meshes give no light in clay' if _glows(sc) else ''), 'Judge form from it, not light and shadow'))
                with _kept([(sc.view_settings, 'exposure')]):       # the added sun is still there
                    stops = darker()
                    if stops: a = redraw(); said.append(f'exposure {stops:g} stops for this picture, for the lamps burn grey to white')
            finally:
                if sun: bpy.data.objects.remove(sun); bpy.data.lights.remove(d)
    if gone: said.append('left out as scatter: ' + ', '.join(gone[:5]) + (f' and {len(gone) - 5} more' if len(gone) > 5 else ''))
    if a[..., :3].max() < 0.02: found.append(should(f'the clay view is black: its brightest point is {a[..., :3].max():.3f}', 'Nothing lights what the camera sees, so no form can be judged' + ('; glowing meshes give no light in clay' if _glows(sc) else '')))
    return a[..., :3], found, said


def clay(scene=None, path=None, scatter=True, width=1000, samples=24, keep=()):
    """The shot in plain grey, under the scene's own lamps: form, density and gaps, without the help of colour. A scene without any lamp (a
    toon scene) gets a sun for this picture, and the picture says so. Glowing meshes give no light here. scatter=False takes out what is
    scattered (instances and shared meshes by the ten or more), to see the ground it stands on; the picture names what was taken, and keep=
    (objects) holds back a hero or a tree whose leaves are instances. One picture; returns its path."""
    with _on(scene) as sc:
        _shot_camera(sc)
        a, found, said = _clay(sc, width, samples, scatter, _listed(keep))
        return _write(_out(path, 'clay'), [a], '; '.join(['Clay: form and density'] + said), found, 'review.clay')


# ---- blackout
def _listed(objs): return [objs] if isinstance(objs, bpy.types.Object) else list(objs or ())


def _blackout(sc, width, subject, ground):
    _shot_camera(sc)
    asked = _listed(subject); subject = [o for o in _with_children(asked) if _shows(o)]
    if asked and not subject: raise ValueError(f'the subject ({_names(asked)}) and its children have nothing that shows in a render: give the meshes')
    ground = ground if ground == 'auto' else _listed(ground)
    left = _set_pieces(sc, subject) if ground == 'auto' else ground
    every = _shown(sc); black = [o for o in every if o not in left]; found = []; behind = [o for o in every if o in left]
    with _through(sc) as (cam, paint):
        paint((0, 0, 0), True)
        a = _alpha(sc, every, width, hold=behind)            # the set still hides what stands behind it
        seen = _alpha(sc, every, width, hold=behind + [o for o in black if o not in subject]) if subject else None
    if a.max() < 0.5: found.append(should('the blackout view is empty: no shape is in the frame', 'Look at where the camera points, and at what was left out as ground'))
    elif a.mean() > 0.9: found.append(should(f'black covers {a.mean():.0%} of the frame, so no shape reads' + ('' if left else '; no set was found'), 'Leave the ground and the walls grey (ground=), or give the shapes open space behind them'))
    if subject:
        m = seen > 0.5
        if m.sum() < 4: found.append(should(f'nothing of the subject ({_names(subject)}) shows in the frame', 'It is outside the frame or wholly behind something'))
        else:
            ring = _grow(m, max(2, width // 200)) & ~m
            merged = float((a[ring] > 0.5).mean()) if ring.any() else 0.0
            if merged > 0.5: found.append(should(f'the subject merges with what is around it: {merged:.0%} of its outline runs into other black shapes' + ('' if left else '; no set was found'), 'Move it into open space, move the camera, or move what stands behind it'))
    return np.repeat((0.5 * (1 - a))[..., None], 3, 2).astype(np.float32), left, found


def blackout(scene=None, path=None, subject=None, ground='auto', width=1000):
    """Every object black on grey, as the camera sees it: can the shapes be told apart before any light or colour? The ground, sweep and walls
    stay grey (ground='auto' takes them by a rule of thumb and names them on the picture; a list names them; None or [] blacks everything).
    subject: its objects; then it is a finding when most of its outline runs into other shapes. One picture; returns its path."""
    with _on(scene) as sc:
        a, left, found = _blackout(sc, width, subject, ground)
        return _write(_out(path, 'blackout'), [a], 'Blackout: every shape black on grey' + (f'; left grey as the set: {_names(left)}' if left else ''), found, 'review.blackout')


# ---- a twin of the geometry in a scene of its own
def _ids():
    return {x for p in bpy.data.bl_rna.properties if p.type == 'COLLECTION' and p.identifier not in ('window_managers', 'screens', 'workspaces') for x in getattr(bpy.data, p.identifier)
            if x.name != 'Render Result'}


def _discard(before):
    new = _ids() - before
    if new: bpy.data.batch_remove(new)


@contextlib.contextmanager
def _as_rendered():
    """What the window hides but the render shows is shown for a while, and modifiers work as they will in the render, so that what is read
    from the scene is what will be in the picture. Everything is put back."""
    sc, vl = bpy.context.scene, bpy.context.view_layer
    def layers(c): yield c; yield from (x for k in c.children for x in layers(k))
    cols = [c for c in layers(vl.layer_collection) if c.hide_viewport and not c.collection.hide_render]
    data = [c.collection for c in layers(vl.layer_collection) if c.collection.hide_viewport and not c.collection.hide_render]
    objs = [o for o in sc.objects if not o.hide_render and (o.hide_viewport or o.hide_get())]
    mods = [(o, m) for o in sc.objects for m in o.modifiers if m.show_viewport != m.show_render]
    levels = [m for o in sc.objects for m in o.modifiers if m.type in ('SUBSURF', 'MULTIRES') and m.levels != m.render_levels]
    eyes = [o for o in objs if o.hide_get()]
    with _kept([(c, 'hide_viewport') for c in cols + data + objs] + [(m, 'show_viewport') for _, m in mods] + [(m, 'levels') for m in levels]):
        try:
            for c in cols + data + objs: c.hide_viewport = False
            for o in eyes: o.hide_set(False)
            for _, m in mods: m.show_viewport = m.show_render
            for m in levels: m.levels = m.render_levels
            vl.update(); yield
        finally:
            for o in eyes: o.hide_set(True)


def _bare(mesh):
    """A copy with the points, the faces and their material numbers only: a dense sculpt carries layers a flat colour has no use for."""
    n, loops = len(mesh.polygons), len(mesh.loops)
    co = np.empty(len(mesh.vertices) * 3, np.float32); mesh.vertices.foreach_get('co', co)
    at = np.empty(loops, np.int32); mesh.loops.foreach_get('vertex_index', at)
    start, count, which = np.empty(n, np.int32), np.empty(n, np.int32), np.empty(n, np.int32)
    mesh.polygons.foreach_get('loop_start', start); mesh.polygons.foreach_get('loop_total', count); mesh.polygons.foreach_get('material_index', which)
    out = bpy.data.meshes.new('review twin'); out.vertices.add(len(co) // 3); out.loops.add(loops); out.polygons.add(n)
    out.vertices.foreach_set('co', co); out.loops.foreach_set('vertex_index', at); out.polygons.foreach_set('loop_start', start)
    for m in mesh.materials: out.materials.append(m)
    out.polygons.foreach_set('material_index', which); out.update(calc_edges=True)
    return out


def _twin(wanted, bare=False):
    """The geometry of these objects as the render has it, as plain meshes: [(mesh, matrix, name, owner)] and the names of what has no mesh
    to give (hair curves, point clouds, volumes, drawn lines) or no faces. bare: points, faces and material numbers only. name: the object the geometry is of; owner: the object of the scene that brings it. Instances
    share their mesh. The meshes are new in bpy.data: the caller discards them. The materials are the scene's own."""
    missed = {f'{o.name} (drawn lines)' for o in wanted if _drawn_lines(o)} | {f'{o.name} (volume only)' for o in wanted if _only_volume(o)}
    wanted = [o for o in wanted if not _drawn_lines(o) and not _only_volume(o)]
    mine = {o.name_full for o in wanted}; out, shared, gave = [], {}, set()
    for o in wanted:
        if o.mode == 'EDIT': o.update_from_editmode()
    with _as_rendered():
        dg = bpy.context.evaluated_depsgraph_get()
        for i in dg.object_instances:
            ob = i.object; owner = (i.parent if i.is_instance else ob).original; src = ob.original
            if owner.name_full not in mine or not i.is_instance and not i.show_self: continue
            if i.is_instance and owner.instance_type == 'COLLECTION' and src.hide_render: continue
            if ob.type in ('CURVES', 'POINTCLOUD', 'VOLUME'): missed.add(owner.name); continue
            if ob.type not in SEEN: continue
            made = i.is_instance and src == owner                   # geometry that a modifier instances: the object asked is the host, its data is not
            mats = [] if made else [s.material.original if s.material else None for s in ob.material_slots]
            key = (ob.data.as_pointer(), src.name_full) if i.is_instance else None
            if not i.is_instance and ob.type == 'MESH' and not src.modifiers and not src.data.shape_keys: key = (ob.data.as_pointer(), tuple(mats))   # a scatter of one mesh
            me = shared.get(key) if key else None
            if me is None:
                if bare and not made and ob.type == 'MESH': me = _bare(ob.data)
                else:
                    temp = ob.to_mesh() if made else ob.to_mesh(preserve_all_data_layers=True, depsgraph=dg)        # the second gives the host's mesh for made ones
                    if temp is None: continue
                    me = _bare(temp) if bare else temp.copy(); ob.to_mesh_clear()
                for k, m in enumerate(mats[:len(me.materials)]): me.materials[k] = m
                for k, m in enumerate(me.materials):
                    if m and m.is_evaluated: me.materials[k] = m.original
                if key: shared[key] = me
            if len(me.polygons): out.append((me, i.matrix_world.copy(), src.name, owner)); gave.add(owner.name_full)
        missed |= {f'{o.name} (no faces as read here)' for o in wanted if o.name_full not in gave and o.type == 'MESH' and any(m.type == 'NODES' and m.show_render for m in o.modifiers)}
        for o in wanted:
            if any(m.type == 'PARTICLE_SYSTEM' and m.show_render and m.particle_system.settings.type == 'HAIR' and m.particle_system.settings.render_type == 'PATH' for m in o.modifiers): missed.add(f'{o.name} (particle hair)')
    return out, sorted(missed)


def _place(stage, mesh, matrix, name='review twin'):
    o = bpy.data.objects.new(name, mesh); stage.collection.objects.link(o); o.matrix_world = matrix; return o


@contextlib.contextmanager
def _stage(like, width, height, view=None):
    """A scene of its own to draw in, thrown away afterwards with everything made meanwhile, so the scene at work is never touched.
    view=None: colours come out as they are given (Standard view); view='own': the view transform, look and exposure of `like`."""
    before = _ids(); st = bpy.data.scenes.new('review stage')
    try:
        with bpy.context.temp_override(scene=st, view_layer=st.view_layers[0]):
            r = st.render; r.engine = like.render.engine if like.render.engine in ('CYCLES', 'BLENDER_EEVEE') else 'CYCLES'
            r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100; r.film_transparent = True; r.dither_intensity = 0
            if r.engine == 'CYCLES': st.cycles.device, st.cycles.samples, st.cycles.use_denoising = like.cycles.device, 24, False
            if view == 'own':
                for k in ('view_transform', 'look', 'exposure', 'gamma'): setattr(st.view_settings, k, getattr(like.view_settings, k))
                st.display_settings.display_device = like.display_settings.display_device
            else: st.view_settings.view_transform = 'Standard'
            yield st
    finally: _discard(before)


def _draw(stage, samples=None, behind=0.32):
    """Render the stage and lay it over a plain colour. Returns (picture, where something is)."""
    r = stage.render
    with tempfile.TemporaryDirectory() as d:
        r.image_settings.file_format, r.image_settings.color_mode = 'PNG', 'RGBA'; r.filepath = os.path.join(d, 'twin.png')
        if samples:
            if r.engine == 'CYCLES': stage.cycles.samples = samples
            else: stage.eevee.taa_render_samples = samples
        bpy.ops.render.render(write_still=True); a = load(r.filepath)
    al = a[..., 3:]
    return a[..., :3] * al + np.asarray(behind, np.float32) * (1 - al), al[..., 0]


def _linear(v): return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


# ---- colour regions
def _colour(k):
    """The k-th flat colour, far from the ones before it."""
    first = [(.90, .16, .16), (.10, .62, .20), (.12, .35, .92), (.98, .82, .08), (.80, .20, .82), (.05, .78, .82), (.98, .50, .05), (.55, .90, .30), (.45, .25, .08), (.98, .60, .75), (.40, .10, .55), (.04, .35, .32)]
    if k < len(first): return first[k]
    return tuple(round(float(x), 3) for x in colorsys.hsv_to_rgb((k * 0.618034) % 1, 0.45 + 0.5 * (k % 2), 0.95 - 0.35 * (k // 3 % 2)))


def _see_through(m):
    """Can something be seen through or past a face of this material: glass, water, a leaf cut out by its alpha? Node groups are opened."""
    if not m or not m.node_tree: return False
    def value(socket, outer):                                  # the number a socket holds, None when nodes make it
        if not socket.is_linked: return socket.default_value
        link = socket.links[0]
        if link.from_node.type != 'GROUP_INPUT' or not outer: return None
        return value(next(x for x in outer[-1].inputs if x.identifier == link.from_socket.identifier), outer[:-1])
    def walk(tree, outer):
        for n in tree.nodes:
            if n.type == 'GROUP' and n.node_tree and walk(n.node_tree, outer + [n]): return True
            if n.type in ('BSDF_GLASS', 'BSDF_REFRACTION') or n.type == 'BSDF_TRANSPARENT' and not m.use_backface_culling: return True
            if n.type == 'BSDF_PRINCIPLED':
                t, a = value(n.inputs['Transmission Weight'], outer), value(n.inputs['Alpha'], outer)
                if t is None or t > 0 or a is None or a < 1: return True
        return False
    return walk(m.node_tree, [])


def _regions(sc, width, named, by, min_share, legend=None):
    if by not in ('material', 'object', 'collection'): raise ValueError(f'regions are told apart by material, object or collection, not by "{by}"')
    named = {named: min_share} if isinstance(named, str) else dict(named) if isinstance(named, dict) else {n: min_share for n in named or ()}
    r = sc.render; w = width; h = max(1, round(width * r.resolution_y * r.pixel_aspect_y / (r.resolution_x * r.pixel_aspect_x)))
    before = _ids(); keys = []
    try:
        lens = _lens(sc); shown = _shown(sc)
        users = collections.Counter(o.data for o in sc.objects if o.type == 'MESH') if by == 'object' else {}
        scattered = {o.name_full for o in sc.objects if o.type == 'MESH' and users.get(o.data, 0) >= 10}
        lines = [o for o in sc.objects if _drawn_lines(o)]; fogs = [o for o in sc.objects if _shows(o) and _only_volume(o)]
        parts, missed = _twin(shown + lines + fogs, bare=True)
        blind = any(m.endswith('(no faces as read here)') for m in missed)     # its material is not known either
        def region(me_material, src, owner):
            if by == 'material': return me_material.name if me_material else 'no material'
            if by == 'collection': return owner.users_collection[0].name
            return re.sub(r'\.\d{3,}$', '', src) if src in scattered else src      # a scatter is one region, not one for each copy
        used = {region(s.material.original if s.material else None, o.name, o) for o in shown + fogs for s in o.material_slots} | {region(m, o.name, o) for o in lines for m in list(o.data.materials) or [None]} | {region(m, src, owner) for me, _, src, owner in parts for m in list(me.materials) or [None]}
        if by != 'material': used |= {region(None, o.name, o) for o in lines + fogs}
        through = sorted({m.name for me, *_ in parts for m in me.materials if _see_through(m)})
        with _stage(sc, w, h) as st:
            st.render.pixel_aspect_x, st.render.pixel_aspect_y = 1, 1; st.render.filter_size = 0.01
            for k in ('use_border', 'use_crop_to_border', 'border_min_x', 'border_max_x', 'border_min_y', 'border_max_y'): setattr(st.render, k, getattr(r, k))
            if st.render.engine == 'CYCLES': st.cycles.filter_width = 0.01; st.cycles.transparent_max_bounces = 32
            st.collection.objects.link(lens); st.camera = lens; flat, done, own = {}, {}, {}
            for me, M, src, owner in parts:
                mats = own.setdefault(me, list(me.materials))       # as they were, before this mesh is painted for a first region
                names = tuple((region(m, src, owner), _culls(m, st.render.engine)) for m in mats or [None])
                if (me, names) not in done:
                    twin = me.copy() if me in own and any(k[0] == me for k in done) else me
                    for k, (n, culls) in enumerate(names):
                        if n not in keys: keys.append(n)
                        if (n, culls) not in flat:
                            m = _override(tuple(float(x) for x in _linear(np.array(_colour(keys.index(n))))), True)
                            flat[n, culls] = _clear_behind(m) if culls else m
                        if k < len(twin.materials): twin.materials[k] = flat[n, culls]
                        else: twin.materials.append(flat[n, culls])
                    done[me, names] = twin
                _place(st, done[me, names], M)
            if len(keys) > 80: raise ValueError(f'{len(keys)} regions are more than flat colours can tell apart: use by="collection" or by="material"' if by == 'object' else f'{len(keys)} {by}s are more than flat colours can tell apart' + (': use by="collection"' if by == 'material' else ''))
            pic, al = _draw(st, 1, behind=0.5)
        counts = {n: float(((np.abs(pic - np.array(_colour(k), np.float32)).max(-1) < 0.02) & (al > 0.5)).mean()) for k, n in enumerate(keys)}
    finally: _discard(before)
    found = []
    doubt = '; '.join(([f'not drawn here: {", ".join(missed)}'] if missed else []) + ([f'{", ".join(through[:4])} can be seen through, and is solid here'] if through else []))
    for n, least in named.items():
        share = counts.get(n, 0.0)
        if share >= least: continue
        there = f'Those seen are: {", ".join(sorted(counts)[:12]) or "none"}{" and more" if len(counts) > 12 else ""}'
        seen = f'the region "{n}" covers {share:.1%} of the frame; the brief names it and it should cover {least:.1%}' if n in counts else f'the region "{n}" is not in the picture: no {by} of that name is seen'
        if doubt and (n in used or blind): found.append(should(f'{seen}. This view may be wrong about it ({doubt})', 'Look for it in the picture itself' + ('' if n in counts else '. ' + there)))
        else: found.append(must(f'the region "{n}" covers {share:.1%} of the frame; the brief names it and it should cover {least:.1%}' if n in counts else f'the region "{n}" is not in the picture: no {by} of that name is seen',
                                'Bring it into the view, or make it larger' if n in counts else there))
    if missed: found.append(note(f'not drawn in the region view: {", ".join(missed)}'))
    if len(keys) > 30: found.append(note(f'{len(keys)} regions: some flat colours look alike, so read the shares and names in the key rather than the colours'))
    rows = []
    for k, n in sorted(enumerate(keys), key=lambda kn: -counts[kn[1]]):
        if counts[n] < 0.0005 and n not in named: continue
        words = finding.caption(f'{n}  {counts[n]:.1%}', (legend or 2 * pic.shape[1]) - 40); chip = np.full((len(words), 40, 3), words[0, 0], np.float32); chip[4:-4, 8:32] = _colour(k)
        rows.append(np.hstack([chip, words]))
    return pic, (pic.shape[1], pic.shape[0]), rows, counts, found


def regions(scene=None, path=None, named=None, by='material', width=700, min_share=0.005):
    """The picture beside the same shot in one flat colour for each material (by='object' or 'collection' for those), with the share of the
    frame that each covers: which areas does each one really take? named: the regions the brief asks for, as names, or {name: least share
    of the frame}; one that covers less is a must fix. One picture; returns its path."""
    with _on(scene) as sc:
        _shot_camera(sc)
        flat, (w, h), legend, counts, found = _regions(sc, width, named, by, min_share)
        with _marker_cameras_off(sc), _kept([(sc, 'camera'), (sc.render, 'use_multiview')]):
            sc.camera = _camera(sc) or sc.camera; sc.render.use_multiview = False
            beauty = fit(shoot(width, 32), w, h)[..., :3]
        v = _write(_out(path, 'regions'), [np.hstack([beauty, flat]), *legend], f'Colour regions: by {by}', found, 'review.regions')
        v.shares = counts; return v


# ---- one mask, on its model
def _values(obj, mesh, name, channel, groups):
    """The named mask of this mesh, one number for each corner of each face."""
    loops = np.empty(len(mesh.loops), np.int64); mesh.loops.foreach_get('vertex_index', loops)
    a = mesh.attributes.get(name)
    if a is None or name in groups:
        if name not in groups and name not in obj.vertex_groups:
            have = groups + [x.name for x in mesh.attributes if not x.name.startswith('.') and x.name not in ('position', 'sharp_face')]
            raise ValueError(f'{obj.name} has no vertex group or attribute called "{name}". It has: {", ".join(have) or "none"}')
        w = np.zeros(len(mesh.vertices)); k = groups.index(name) if name in groups else -1     # the numbers of the mesh as the modifiers leave it
        for v in mesh.vertices:
            for e in v.groups:
                if e.group == k: w[v.index] = e.weight
        return w[loops]
    n = len(a.data)
    if a.data_type in ('FLOAT_COLOR', 'BYTE_COLOR'):
        c = np.empty(n * 4, np.float32); a.data.foreach_get('color', c); c = c.reshape(n, 4)
        v = c[:, 'rgba'.index(channel)] if channel else c[:, :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    elif a.data_type in ('FLOAT', 'INT', 'INT8', 'BOOLEAN'):
        v = np.empty(n, bool if a.data_type == 'BOOLEAN' else np.int32 if a.data_type.startswith('INT') else np.float32); a.data.foreach_get('value', v)
    else: raise ValueError(f'"{name}" holds {a.data_type}, which is no mask: a mask is a number or a colour on each point, face or corner')
    v = np.asarray(v, np.float64)
    if a.domain == 'POINT': return v[loops]
    if a.domain == 'CORNER': return v
    if a.domain == 'FACE': total = np.empty(len(mesh.polygons), np.int64); mesh.polygons.foreach_get('loop_total', total); return np.repeat(v, total)
    raise ValueError(f'"{name}" lies on the edges; a mask lies on points, faces or corners')


def _mask_words(v, areas, corners, mean):
    """What the caption says of a mask. Where a fair share of the surface is near 0.5, as in a map painted with three meanings (toon.paint's,
    also one that subdivision or a soft border has blended), it gives black, mid grey and white by bands: one share of white would read a map
    with no white on it as partly white. Any other mask is told by its mean value."""
    c = np.clip(v, 0, 1)[corners]; w = np.repeat(areas[:, None] / 3, 3, 1); whole = max(float(w.sum()), 1e-30)
    share = lambda where: float(w[where].sum()) / whole
    if share(np.abs(c - 0.5) <= 0.05) > 0.15: return f'black on {share(c < 0.25):.0%}, mid grey on {share((c >= 0.25) & (c <= 0.75)):.0%}, white on {share(c > 0.75):.0%} of its surface'
    return f'mean value {mean:.0%}'


def _mask_faults(v, areas, corners, obj, name):
    """Judge a mask by its values on the surface, each triangle by its size, so that a dense patch does not outweigh a large flat one."""
    seen = v[np.unique(corners)]; lo, hi = float(seen.min()), float(seen.max())
    mean = float((np.clip(v, 0, 1)[corners].mean(1) * areas).sum() / max(areas.sum(), 1e-30)); what = f'{obj}: the mask "{name}"'
    found = []
    if hi <= 0.02: found.append(must(f'{what} is all black: its highest value is {hi:.3f}', 'It selects nothing. Look at the points or the rule that fill it'))
    elif lo >= 0.98: found.append(must(f'{what} is all white: its lowest value is {lo:.3f}', 'It selects everything. Look at the points or the rule that fill it'))
    elif hi - lo < 0.05: found.append(should(f'{what} is one even grey, from {lo:.2f} to {hi:.2f}', 'It mixes the same amount everywhere'))
    elif mean < 0.005 or mean > 0.995: found.append(should(f'{what} is almost all {"black" if mean < 0.5 else "white"}: white on {mean:.2%} of the surface', 'A stray point or two is no mask: look at the points or the rule that fill it'))
    if lo < -0.001 or hi > 1.001: found.append(should(f'{what} runs from {lo:.2f} to {hi:.2f}, outside 0 to 1', 'A mix takes only 0 to 1, and the view shows it clipped: map the range first'))
    return mean, found


def mask(obj, name, path=None, names=('front', 'side', 'back', 'three-quarter', 'top'), cell=400, channel=None, columns=None):
    """One mask alone, in black and white on the model, before it mixes anything: a vertex group, a colour attribute or a named attribute of
    the mesh as the modifiers leave it. A pixel shows the value itself (0 black, 1 white). channel: 'r', 'g', 'b' or 'a' of a colour, else
    its brightness. A mask that is all black or all white is a must fix. One picture with a view from each of `names`; returns its path."""
    if obj.type != 'MESH': raise ValueError(f'{obj.name} is a {obj.type.lower()}: a mask lives on a mesh')
    wrong = [n for n in names if n not in _MASK_VIEWS]
    if wrong: raise ValueError(f'no view is named {", ".join(wrong)}. There are {", ".join(_MASK_VIEWS)}')
    sc = bpy.context.scene; before = _ids(); panels = []
    try:
        if obj.mode == 'EDIT': obj.update_from_editmode()
        shells = _outlines([obj], 'BLENDER_EEVEE')
        with _kept([(m, 'show_render') for m in shells]):
            for m in shells: m.show_render = False              # an outline shell would wrap the mask in a copy of itself
            with _as_rendered():
                ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get()).copy(); ev.to_mesh_clear()
                M = obj.matrix_world.copy(); groups = [g.name for g in ev.vertex_groups]
        if not len(me.polygons): raise ValueError(f'{obj.name} has no faces to show a mask on')
        v = _values(obj, me, name, channel, groups); me.calc_loop_triangles(); n = len(me.loop_triangles)
        corners = np.empty(n * 3, np.int64); me.loop_triangles.foreach_get('loops', corners); corners = corners.reshape(n, 3)
        co = np.array([M @ p.co for p in me.vertices]); tri = np.empty(n * 3, np.int64); me.loop_triangles.foreach_get('vertices', tri); P = co[tri.reshape(n, 3)]
        areas = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2
        mean, found = _mask_faults(np.nan_to_num(v), areas, corners, obj.name, name); words = _mask_words(np.nan_to_num(v), areas, corners, mean)
        g = obj.vertex_groups.get(name)
        if g and obj.type == 'MESH' and (np.nan_to_num(v).max() <= 0.02) and any(e.group == g.index and e.weight > 0.02 for p in obj.data.vertices for e in p.groups):
            found = [should(f'{obj.name}: a modifier removed the mask "{name}": the group has weights, and the mesh as rendered has none', 'Apply the modifier first and paint after, or fill the group again behind it')]
        normal = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-30)[:, None]
        ways = [np.array(_stand(n, Vector(), 0, 1.0)[0]) for n in names]
        seen = np.any([normal @ (w / np.linalg.norm(w)) > 0.1 for w in ways], 0); white = np.clip(np.nan_to_num(v), 0, 1)[corners].mean(1) * areas
        if white[~seen].sum() > 0.5 * white.sum() > 0: found.append(note(f'{obj.name}: most of the white of "{name}" faces away from every view shown ({", ".join(names)})', 'Give names= views that see it'))
        grey_ = _linear(np.clip(np.nan_to_num(v), 0, 1)); paint = me.color_attributes.new('review mask', 'FLOAT_COLOR', 'CORNER')
        paint.data.foreach_set('color', np.column_stack([grey_, grey_, grey_, np.ones_like(grey_)]).astype(np.float32).ravel()); shown = paint.name
        lo, hi = _box([Vector(p) for p in co]); c, size = (lo + hi) / 2, max((hi - lo).length / 2, 1e-4)
        with _stage(sc, cell, cell) as st:
            m = _override((0, 0, 0), True); a = m.node_tree.nodes.new('ShaderNodeAttribute'); a.attribute_name = shown
            m.node_tree.links.new(a.outputs['Color'], next(x for x in m.node_tree.nodes if x.type == 'EMISSION').inputs[0])
            st.view_layers[0].material_override = m; _place(st, me, M)
            cam = _camera_for(st, size)
            for view in names:
                cam.location, cam.rotation_euler = _stand(view, c, lo.z + .02 * size, cam['away']); bpy.context.view_layer.update()
                panels.append(_draw(st, 8, behind=(0.22, 0.32, 0.50))[0])
    finally: _discard(before)
    columns = columns or len(panels); cells = _headed(panels, names)
    while len(cells) % columns: cells.append(np.zeros_like(cells[0]))
    v_ = _write(_out(path, 'mask'), [np.hstack(cells[i:i + columns]) for i in range(0, len(cells), columns)], f'Mask: "{name}" of {obj.name}, {words}', found, 'review.mask')
    v_.share = mean; return v_


def _camera_for(stage, size):
    """A camera of the named views (70 mm, as review.views) that holds a ball of this radius. cam['away']: how far it stands."""
    d = bpy.data.cameras.new('review view'); d.lens, d.sensor_width = 70, 36; away = size * 1.05 / math.sin(d.angle / 2); d.clip_start, d.clip_end = away / 100, away * 100
    cam = bpy.data.objects.new('review view', d); stage.collection.objects.link(cam); stage.camera = cam; cam['away'] = away
    return cam


# ---- the top view with the camera's wedge
def _line(a, p, q, colour, thick):
    """Draw a straight line from p to q, (column, row), on the picture."""
    n = int(max(abs(q[0] - p[0]), abs(q[1] - p[1]), 1)) + 1; h, w = a.shape[:2]
    for x, y in zip(np.linspace(p[0], q[0], n), np.linspace(p[1], q[1], n)):
        x0, y0 = int(x) - thick // 2, int(y) - thick // 2
        if x0 + thick > 0 and y0 + thick > 0 and x0 < w and y0 < h: a[max(y0, 0):y0 + thick, max(x0, 0):x0 + thick] = colour


def _hull(points):
    """The outline round these (x, y) points, in order."""
    P = sorted(set((round(float(x), 6), round(float(y), 6)) for x, y in points))
    def half(seq):
        out = []
        for p in seq:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0: out.pop()
            out.append(p)
        return out[:-1]
    return half(P) + half(P[::-1]) if len(P) > 2 else P


def _by_height(low, high):
    """A flat material that holds the height of each point: red from the lowest to the highest, green the same eight times over."""
    m = _override((0, 0, 0), True); nt = m.node_tree; out = next(n for n in nt.nodes if n.type == 'EMISSION')
    part = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(nt.nodes.new('ShaderNodeNewGeometry').outputs['Position'], part.inputs[0])
    def math_(op, a, b_=None):
        n = nt.nodes.new('ShaderNodeMath'); n.operation = op
        for i, x in enumerate((a, b_)):
            if x is None: continue
            if isinstance(x, (int, float)): n.inputs[i].default_value = x
            else: nt.links.new(x, n.inputs[i])
        return n.outputs[0]
    h = math_('DIVIDE', math_('SUBTRACT', part.outputs['Z'], float(low)), float(high - low)); h = math_('MINIMUM', math_('MAXIMUM', h, 0.0), 1.0)
    both = nt.nodes.new('ShaderNodeCombineColor'); nt.links.new(h, both.inputs[0]); nt.links.new(math_('FRACT', math_('MULTIPLY', h, 8.0)), both.inputs[1])
    nt.links.new(both.outputs[0], out.inputs[0]); return m


def _plan(x):
    """From the picture of _by_height: greys that rise with height, with a dark line wherever the height jumps. Nothing there is black."""
    h, fine, on = x[..., 0], x[..., 1], x[..., 3] > 0.5
    edge = np.zeros(h.shape, bool)
    for axis in (0, 1):
        turn = lambda d: d - np.round(d)                                    # the fine channel wraps round
        ahead = turn(np.roll(fine, -1, axis) - fine); back = turn(fine - np.roll(fine, 1, axis))
        edge |= (np.abs(ahead - back) > 0.06) | (np.abs(np.roll(h, -1, axis) - h) > 0.04) | (on != np.roll(on, -1, axis))
    g = np.where(edge, 0.3, 1.0) * (0.3 + 0.6 * h) * on
    return np.repeat(g[..., None], 3, 2).astype(np.float32)


def _top(sc, width, ground):
    """(picture, names of what is outside the frame, findings, words for the picture)."""
    from bpy_extras.object_utils import world_to_camera_view
    cam = _shot_camera(sc)
    left = _set_pieces(sc) if ground == 'auto' else _listed(ground)
    bpy.context.view_layer.update(); shown = _shown(sc); corners = _corners(shown); names = {o.name_full for o in shown if o not in left}
    things = {n: p for n, p in corners.items() if n in names} or corners
    if not things: raise ValueError('nothing to look at: no visible mesh, curve, text or instance')
    M = cam.matrix_world; eye = M.translation.copy(); way = -(M.to_3x3() @ Vector((0, 0, 1))).normalized()
    every = [p for ps in things.values() for p in ps]; outside = []
    for n, ps in things.items():
        q = [world_to_camera_view(sc, cam, p) for p in ps]
        ahead = [v for v in q if v.z > 0]
        if not ahead or len(ahead) == len(q) and (all(v.x < 0 for v in q) or all(v.x > 1 for v in q) or all(v.y < 0 for v in q) or all(v.y > 1 for v in q)): outside.append(n)
    # a long wall behind the camera is set too, though no frame edge can show it
    wide = {n: max(b_ - a_ for a_, b_ in zip(*_box(p))) for n, p in corners.items()}; usual = float(np.median([wide[n] for n in things]))
    walls = [o for o in shown if o.name_full in outside and o not in left and wide[o.name_full] > 1.5 * usual and _slab(o, *_box(corners[o.name_full])) == 'wall']
    left = list(left) + walls; outside = [n for n in outside if n not in {o.name_full for o in walls}]
    frame = [M @ v for v in cam.data.view_frame(scene=sc)]; far = max(max((p - eye).dot(way) for p in every), 1e-3)       # depth along the view, not along a corner ray
    if cam.data.type == 'ORTHO': wedge = frame + [p + way * far for p in frame]
    else: wedge = [eye] + [eye + (p - eye) * (far / max((p - eye).dot(way), 1e-9)) for p in frame]
    lo, hi = _box(every + [eye]); a_, b_ = _box(every + [eye] + wedge); cx, cy = (a_.x + b_.x) / 2, (a_.y + b_.y) / 2; span = max(b_.x - a_.x, b_.y - a_.y, 1e-3) * 1.08
    top_z = max(hi.z, max(p.z for ps in corners.values() for p in ps))
    # what would hide the plan from above: a level thing above the camera that covers most of it and carries nothing (a ceiling; a table top or a
    # floor does not qualify), and a room or roof the camera stands in
    bx = {n: _box(p) for n, p in corners.items()}; objs = [o for o in shown if o.name_full in bx]
    def covers(n, rest):
        if not rest: return False
        a, b = _box([p for m in rest for p in corners[m]]); w = lambda i: max(0.0, min(bx[n][1][i], b[i]) - max(bx[n][0][i], a[i])) / max(b[i] - a[i], 1e-9)
        return w(0) * w(1) > 0.5
    def carries(n):
        lo_, hi_ = bx[n]; tol = 0.02 * max(hi_.x - lo_.x, hi_.y - lo_.y) + 1e-6
        return any(abs(a.z - hi_.z) <= tol and a.x < hi_.x and b_.x > lo_.x and a.y < hi_.y and b_.y > lo_.y for m, (a, b_) in bx.items() if m != n)
    lids = [o for o in objs if _slab(o, *bx[o.name_full]) == 'floor' and covers(o.name_full, [n for n in things if n != o.name_full])
            and eye.z < bx[o.name_full][0].z and not carries(o.name_full)
            and bx[o.name_full][0].z > np.median([(bx[n][0].z + bx[n][1].z) / 2 for n in things if n != o.name_full])]
    rooms = [o for o in objs if o not in lids and _slab(o, *bx[o.name_full]) != 'floor' and _holds(bx[o.name_full], eye) and covers(o.name_full, [n for n in things if n != o.name_full])]
    cut = None
    if rooms:
        inner = [bx[n][1].z for n in things if n not in {o.name_full for o in rooms + lids}]; cut = max(inner + [eye.z]) + 0.02 * max(span, 1e-3) / 10
        cut = min([cut] + [bx[o.name_full][0].z - 1e-4 for o in lids])
    gone = {o.name_full for o in list(lids) + rooms}
    low = lo.z; high = max([p.z for n, ps in things.items() if n not in gone for p in ps] + [low + 1e-3])
    before = _ids(); r = sc.render; v = sc.view_settings
    keep = [(r, k) for k in ('resolution_x', 'resolution_y', 'pixel_aspect_x', 'pixel_aspect_y', 'use_border', 'filter_size', 'dither_intensity')] + \
        [(v, k) for k in ('view_transform', 'look', 'exposure', 'gamma', 'use_curve_mapping')] + ([(sc.cycles, 'filter_width')] if hasattr(sc, 'cycles') else [])
    with _kept(keep):
        try:
            with _through(sc) as (lens, paint):
                d = lens.data; d.type = 'ORTHO'; d.ortho_scale = span; d.shift_x = d.shift_y = 0
                height = top_z + span; lens.location = (cx, cy, height); lens.rotation_quaternion = (1, 0, 0, 0)
                d.clip_start, d.clip_end = (height - cut if cut is not None else span / 1000), (height - lo.z) + span * 10
                r.resolution_x = r.resolution_y = width; r.pixel_aspect_x = r.pixel_aspect_y = 1; r.use_border = False
                r.filter_size = 0.01; r.dither_intensity = 0
                if hasattr(sc, 'cycles'): sc.cycles.filter_width = 0.01
                v.view_transform = 'Raw'; v.look = 'None'; v.exposure, v.gamma, v.use_curve_mapping = 0, 1, False
                bpy.context.view_layer.material_override = _by_height(low, high)
                for o in lids: o.hide_render = True
                bpy.context.view_layer.update()
                x = shoot(width, 1, True)
                a = _plan(x)                                          # lighter is higher, and every step in height has its line: no lamp needed
                if left:                                              # the set darker, so that what stands on it reads
                    on = _alpha(sc, [o for o in _shown(sc) if o not in left], width)[..., None]; a *= 0.5 + 0.5 * np.clip(on, 0, 1)
        finally: _discard(before)
    h, w = a.shape[:2]; px = lambda x, y: (w / 2 + (x - cx) / span * w, h / 2 - (y - cy) / span * h); orange = (1.0, 0.45, 0.0); thick = max(2, w // 250)
    round_ = _hull([(p.x, p.y) for p in wedge])
    for p, q in zip(round_, round_[1:] + round_[:1]): _line(a, px(*p), px(*q), orange, thick)
    e = px(eye.x, eye.y); _line(a, (e[0] - thick * 2, e[1]), (e[0] + thick * 2, e[1]), orange, thick * 4)
    found = [note(f'{len(outside)} of {len(things)} objects stand wholly outside the frame: {", ".join(sorted(outside)[:6])}{" and more" if len(outside) > 6 else ""}', 'Keep them for their shadows and reflections, or do not spend work on them')] if outside else []
    said = ([f'darkened as the set: {_names(left)}'] if left else []) + ([f'cut away: {_names(lids)}'] if lids else []) + ([f'cut open {cut:.3g} m up, to see into {_names(rooms)}'] if rooms else [])
    return a, outside, found, said


def top_with_camera(scene=None, path=None, width=1000, ground='auto'):
    """The layout from straight above, lighter for higher with a line at every step, with the camera (orange square) and the outline of what it sees: what is built outside it, and
    why? The set (ground='auto' or a list, as in blackout) does not decide the framing. A ceiling is left out, and a room or roof that the
    camera stands in is cut open; the picture says so. One picture, +Y up; returns its path; .outside names the objects wholly outside the
    frame (one behind a wall is inside it)."""
    with _on(scene) as sc:
        a, outside, found, said = _top(sc, width, ground)
        v = _write(_out(path, 'top'), [a], '; '.join(['Top view: the camera is the orange square, its view the orange outline'] + said), found, 'review.top_with_camera')
        v.outside = sorted(outside); return v


# ---- stages, a line-up, three lights: on a stage with lamps of their own
def _lamps(stage, which='soft'):
    """A plain light to judge form and material by, the same each time: 'soft' a broad sun from the front left with a grey sky, 'hard' a
    small sun low from one side, 'back' a sun from behind and above with little else."""
    rig = {'soft': ([(-35, 45, 2.5, 60)], 0.45), 'hard': ([(80, 18, 2.8, 0.5)], 0.04), 'back': ([(150, 35, 3.0, 5), (-30, 20, 0.5, 60)], 0.08)}      # white paint must not burn out
    suns, sky = rig[which]; made = []
    w = bpy.data.worlds.new('review sky'); w.use_nodes = True if hasattr(w, 'use_nodes') and not w.use_nodes else w.use_nodes
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (1, 1, 1, 1); bg.inputs[1].default_value = sky; stage.world = w
    for turn, up, strength, soft in suns:
        d = bpy.data.lights.new('review sun', 'SUN'); d.energy, d.angle = strength, math.radians(soft)
        o = bpy.data.objects.new('review sun', d); stage.collection.objects.link(o); o.rotation_euler = (math.radians(90 - up), 0, math.radians(turn)); made.append(o)
    return made


def _extent(parts):
    """(lowest, highest) corner of twin parts, from their points: the box round the box of a tilted thing is larger than the thing."""
    lows, highs, done = [], [], {}
    for me, M, *_ in parts:
        co = done.get(me)
        if co is None: co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = done[me] = co.reshape(-1, 3)
        A = np.array(M, np.float64); P = co @ A[:3, :3].T + A[:3, 3]; lows.append(P.min(0)); highs.append(P.max(0))
    return Vector(np.min(lows, 0)), Vector(np.max(highs, 0))


def _with_children(objs):
    out = {}
    for o in [objs] if isinstance(objs, bpy.types.Object) else objs:
        for x in (o, *o.children_recursive): out[x] = True
    return list(out)


def _headed(panels, words, width_of=None):
    heads = [finding.caption(w, p.shape[1]) for w, p in zip(words, panels)]; high = max(len(x) for x in heads)
    return [np.vstack([np.vstack([x, np.full((high - len(x), x.shape[1], 3), x[0, 0], x.dtype)]), p]) for x, p in zip(heads, panels)]


def _not_drawn(missed, found):
    """The words for the picture, and a finding, about what has no mesh to copy."""
    if not missed: return ''
    words = f'not drawn: {", ".join(sorted(missed))}'; found.append(note(words)); return '; ' + words


def stages(builder, path=None, names=('blocks', 'planes', 'softened', 'finished'), view='three-quarter', cell=400, clay=True):
    """The stages of one model side by side, in one row, from one camera and under one light: did each step add what it should? builder:
    a function that is called with each name and builds that stage (it returns its objects, or None for all it made; what it makes is removed
    again), or a list of object lists that are there already, one for each name. What the builder changes in objects that were there before
    stays changed. One picture; returns its path."""
    if view not in VIEWS: raise ValueError(f'no view is named {view}. There are {", ".join(VIEWS)}')
    sc = bpy.context.scene; before = _ids(); panels, found = [], []
    try:
        groups = []
        if callable(builder):
            with _kept([(sc, 'camera'), (sc, 'world')]):
                for n in names:
                    had = set(sc.objects); made = builder(n)
                    if isinstance(made, dict): made = list(made.values())
                    made = [x for m in ([made] if isinstance(made, bpy.types.Object) else made or ()) for x in (m if isinstance(m, (list, tuple)) else [m]) if isinstance(x, bpy.types.Object)]
                    groups.append(_with_children(made) if made else [o for o in sc.objects if o not in had])
        else:
            groups = [_with_children(g) for g in builder]
            if len(groups) != len(names): raise ValueError(f'{len(groups)} stages and {len(names)} names: give one name to each')
        bpy.context.view_layer.update(); twins = []; gone = set()
        for n, g in zip(names, groups):
            parts, missed = _twin([o for o in g if _shows(o) or _drawn_lines(o)]); gone.update(missed)
            if not parts: raise ValueError(f'the stage "{n}" has nothing with faces to show')
            twins.append(parts)
        boxes = [_extent(p) for p in twins]; size = max(max((hi - lo).length / 2 for lo, hi in boxes), 1e-4)
        for parts, (lo, hi) in zip(twins, boxes):
            with _stage(sc, cell, cell) as st:
                _lamps(st); cam = _camera_for(st, size)
                if clay: st.view_layers[0].material_override = _override((.55, .55, .55), False)
                for me, M, *_ in parts: _place(st, me, M)
                c = (lo + hi) / 2; cam.location, cam.rotation_euler = _stand(view, c, lo.z + .02 * size, cam['away']); bpy.context.view_layer.update()
                panels.append(_draw(st)[0])
    finally: _discard(before)
    return _write(_out(path, 'stages'), [np.hstack(_headed(panels, names))], f'Stages: {view}, one scale' + _not_drawn(gone, found), found, 'review.stages')


def _figure(stage, height=1.75):
    """A plain person for scale: head, body and two legs, this tall, standing at the origin of the stage."""
    bm = bmesh.new()
    def part(radius, z0, z1, x=0.0, r2=None):
        M = Matrix.Translation((x, 0, (z0 + z1) / 2 * height))
        bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=radius * height, radius2=(radius if r2 is None else r2) * height, depth=(z1 - z0) * height, matrix=M)
    part(.035, 0, .47, -.045); part(.035, 0, .47, .045); part(.065, .46, .82, r2=.09); part(.022, .45, .81, -.115); part(.022, .45, .81, .115); part(.028, .80, .87)
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=.075 * height, matrix=Matrix.Translation((0, 0, height * .925)))
    me = bpy.data.meshes.new('review figure'); bm.to_mesh(me); bm.free(); grey_ = bpy.data.materials.new('review figure'); grey_.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.12, .12, .12, 1); me.materials.append(grey_); return me


def _items(objects):
    if isinstance(objects, dict): pairs = list(objects.items())
    else: pairs = [((o if isinstance(o, bpy.types.Object) else o[0]).name, o) for o in objects]
    return [(n, _with_children(o)) for n, o in pairs]


def lineup(objects, path=None, figure=True, clay=False, height=480, widest=2400):
    """Several models on one ground at their real relative size, seen from the front without perspective: do they belong to one world? objects:
    a list of objects (each with its children) or of object lists, or {name: objects}. figure: a person of 1.75 m stands first, for scale.
    One picture, each with its height; returns its path. The scene is not touched."""
    items = _items(objects)
    if not items: raise ValueError('nothing to line up')
    sc = bpy.context.scene; before = _ids(); found = []; panels, words = [], []
    try:
        bpy.context.view_layer.update(); placed = []; gone = set()
        if figure: fm = _figure(None); placed.append(('person, 1.75 m', [(fm, Matrix.Identity(4))]))
        for name, objs in items:
            parts, missed = _twin([o for o in objs if _shows(o) or _drawn_lines(o)]); gone.update(missed)
            if not parts: raise ValueError(f'"{name}" has nothing with faces to show')
            placed.append((name, [(me, M) for me, M, *_ in parts]))
        boxes = [_extent(p) for _, p in placed]; tall = max(max(hi.z - lo.z for lo, hi in boxes), 1e-4); wide = [max(hi.x - lo.x, tall * .12) * 1.2 for lo, hi in boxes]
        per_m = min(height / (tall * 1.18), widest / sum(wide)); H = height; view_h = H / per_m
        metres = lambda v: f'{v:,.0f} m' if v >= 1000 else f'{v:.3g} m'
        for k, ((name, parts), (lo, hi), w) in enumerate(zip(placed, boxes, wide)):
            W = max(130, round(w * per_m))
            with _stage(sc, W, H) as st:
                _lamps(st)
                if clay: st.view_layers[0].material_override = _override((.55, .55, .55), False)
                shift = Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
                for me, M in parts: _place(st, me, shift @ M)
                d = bpy.data.cameras.new('review lineup'); d.type, d.sensor_fit, d.ortho_scale = 'ORTHO', 'VERTICAL', view_h
                far = max((h_ - l_).length for l_, h_ in boxes) * 2 + view_h; d.clip_start, d.clip_end = far / 1000, far * 4
                cam = bpy.data.objects.new('review lineup', d); st.collection.objects.link(cam); st.camera = cam
                cam.location, cam.rotation_euler = (0, -far, view_h * .44), (math.pi / 2, 0, 0); bpy.context.view_layer.update()
                pic = _draw(st)[0]
            ground = min(H - 2, round(H * (0.5 + .44))); pic[ground:ground + 2] = 0.08; panels.append(pic)
            words.append(name if figure and k == 0 else f'{name}, {metres(hi.z - lo.z)}')
        real = [(n, hi.z - lo.z) for (n, _), (lo, hi) in list(zip(placed, boxes))[1 if figure else 0:]]
        small, big = min(real, key=lambda x: x[1]), max(real, key=lambda x: x[1])
        if big[1] > 20 * max(small[1], 1e-9): found.append(note(f'"{big[0]}" is {big[1] / max(small[1], 1e-9):.0f} times as tall as "{small[0]}"', 'If that is not meant, one of them was made in another unit'))
    finally: _discard(before)
    return _write(_out(path, 'lineup'), [np.hstack(_headed(panels, words))], 'Line-up: one ground, one scale, from the front' + _not_drawn(gone, found), found, 'review.lineup')


def _test_bodies(material, size):
    """A ball and an upright trunk, each `size` across and with this material, as (name, mesh, matrix)."""
    out = []
    for name in ('ball', 'trunk'):
        bm = bmesh.new()
        if name == 'ball': bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=size / 2, calc_uvs=True)
        else: bmesh.ops.create_cone(bm, cap_ends=True, segments=64, radius1=size / 4, radius2=size / 4, depth=size, calc_uvs=True)
        for f in bm.faces: f.smooth = len(f.verts) <= 4
        me = bpy.data.meshes.new(f'review {name}'); bm.to_mesh(me); bm.free(); me.materials.append(material); out.append((name, [(me, Matrix.Translation((0, 0, size / 2)))]))
    return out


def three_lights(thing, path=None, cell=400, view='three-quarter', size=1.0):
    """One material under a soft, a hard and a back light, before it is accepted. thing: an object (with its children), or a material, which is
    then shown on a ball and on a trunk `size` metres across. The view transform and exposure are the scene's. A surface that burns out or goes
    black in most of a panel is a should fix. One picture; returns its path."""
    if view not in VIEWS: raise ValueError(f'no view is named {view}. There are {", ".join(VIEWS)}')
    sc = bpy.context.scene; before = _ids(); rows, found, gone = [], [], []
    try:
        bpy.context.view_layer.update()
        if isinstance(thing, bpy.types.Material): bodies, label = _test_bodies(thing, size), thing.name
        else:
            asked = _listed(thing); label = _names(asked, 3)
            parts, gone = _twin([o for o in _with_children(asked) if _shows(o) or _drawn_lines(o)])
            if not parts: raise ValueError(f'{label} has nothing with faces to show')
            bodies = [(label, [(me, M) for me, M, *_ in parts])]
        for body, parts in bodies:
            lo, hi = _extent(parts); c, half = (lo + hi) / 2, max((hi - lo).length / 2, 1e-4); panels = []
            for light in ('soft', 'hard', 'back'):
                with _stage(sc, cell, cell, view='own') as st:
                    _lamps(st, light); cam = _camera_for(st, half)
                    for me, M in parts: _place(st, me, M)
                    cam.location, cam.rotation_euler = _stand(view, c, lo.z + .02 * half, cam['away']); bpy.context.view_layer.update()
                    pic, al = _draw(st)
                on = al > 0.5; px = pic[on].max(-1) if on.any() else np.zeros(1)
                hot, dark = float((px > 0.996).mean()), float((px < 0.012).mean())
                if hot > 0.2: found.append(should(f'{label} burns out under the {light} light: {hot:.0%} of the {body} is at the maximum', 'Lower the base colour, the emission or the exposure'))
                if dark > 0.8 or light == 'soft' and dark > 0.5: found.append(should(f'{label} is black under the {light} light: {dark:.0%} of the {body}', 'A surface with no light in it shows nothing of itself: raise the base colour, or roughen a dark metal'))
                panels.append(pic)
            rows.append(np.hstack(_headed(panels, [f'{body}: {k} light' for k in ('soft', 'hard', 'back')])))
    finally: _discard(before)
    return _write(_out(path, 'lights'), rows, f'Three lights: {label}' + _not_drawn(gone, found), found, 'review.three_lights')


def _even(rgb, ask):
    """Where, among `ask`, a whole area is one colour. Areas are grown from pixel to like pixel, so a slope of tones, however gentle, is one
    area with many values in it, and two flat colours side by side are two areas. Looked at on every few pixels."""
    out = np.zeros(ask.shape, bool)
    if not ask.any(): return out
    k = max(1, rgb.shape[1] // 360); small = rgb[::k, ::k]; like = ask[::k, ::k]; H, W = like.shape
    values = np.round(small * 255).astype(np.int16).reshape(-1, 3); free = bytearray(like.ravel().astype(np.uint8).tobytes()); v = values.tolist(); flat = np.zeros(H * W, bool)
    for start in np.flatnonzero(like.ravel()).tolist():
        if not free[start]: continue
        free[start] = 0; area = [start]
        for i in area:                                     # it grows while it is walked
            a, b, c = v[i]
            for j in (i - W, i + W, i - 1 if i % W else -1, i + 1 if (i + 1) % W else -1):
                if 0 <= j < H * W and free[j] and abs(v[j][0] - a) <= 3 and abs(v[j][1] - b) <= 3 and abs(v[j][2] - c) <= 3: free[j] = 0; area.append(j)
        if len(area) >= max(12, H * W // 1000) and np.ptp(np.percentile(values[area], (3, 97), axis=0), axis=0).max() <= 4: flat[area] = True
    big = np.repeat(np.repeat(flat.reshape(H, W), k, 0), k, 1)[:ask.shape[0], :ask.shape[1]]; out[:big.shape[0], :big.shape[1]] = big
    for axis in (0, 1): out = np.logical_or.reduce([np.roll(out, n, axis) for n in range(-k, k + 1)])      # and the pixels between those
    return ask & out


def measure(pic, mask=None, solid=None):
    """Numbers that catch what the eye forgives when it is tired. They are prompts to look, not a score.
    A fault is a finding with its severity; what is in order is plain text."""
    rgb, g, out = pic[..., :3], grey(pic), []
    def say(ok, seen, fix='', how=should): out.append((bool(ok), seen if ok else how(seen, fix)))
    # burnt: a channel at the maximum with a second one near it. Let off: a truly saturated colour (the other two well below), an area of one
    # even colour that is not white (a colour that was chosen so: a burnt area grows out of brighter and darker tones), and a colour behind
    # everything (solid: where any object is), which is a backdrop
    low, mid, top = np.moveaxis(np.sort(rgb, -1), -1, 0); full = top > 0.996
    off = (mid < 0.7) | ((low < 0.9) & _even(rgb, full & (mid >= 0.7) & (low < 0.9)))
    if solid is not None: off = off | ((solid < 0.5) & (low < 0.9))
    seen = pic[..., 3] > 0.5 if pic.shape[-1] == 4 else np.ones(g.shape, bool)          # what is transparent is not black
    hot, black, let = float((full & ~off).mean()), float(((top < 0.012) & seen).mean()), float((full & off).mean())
    say(hot < 0.02, f'{hot:.1%} of the picture is burnt out to white or near it', 'lower the exposure or the key, unless it is a plain white backdrop')
    if let >= 0.02: say(False, f'{let:.1%} of the picture has a channel at the maximum, in a saturated, even or backdrop colour', 'detail may be lost there: look', note)
    if rgb.max() < 0.02: out.append((False, must(f'the picture is black: its brightest point is {rgb.max():.3f}', 'Nothing lights what the camera sees. Look for a lamp behind a wall or with no strength, and for a camera inside something')))
    else: say(black < 0.05, f'{black:.1%} is pure black', 'lift the shadows with fill or world light')
    lo, hi = np.percentile(g, 2), np.percentile(g, 98)
    say(hi - lo > 0.45, f'tones run from {lo:.2f} to {hi:.2f}', 'flat, needs a real dark and a real light')
    mx, mn = rgb.max(-1), rgb.min(-1); sat = np.where(mx > 0.02, (mx - mn) / np.maximum(mx, 1e-4), 0)
    loud = float((sat > 0.85).mean())
    say(loud < 0.25, f'{loud:.0%} is very saturated', 'keep full strength colour for the focal point')
    if mask is not None and mask.any() and mask.min() < 0.5:
        m = mask > 0.5; ys, xs = np.where(m); h, w = m.shape
        room = min(xs.min() / w, 1 - (xs.max() + 1) / w, ys.min() / h, 1 - (ys.max() + 1) / h)
        say(room > 0.02, f'closest edge of the frame is {room:.0%} away', 'the subject touches or leaves the frame')
        area = float(m.mean()); say(0.12 < area < 0.8, f'the subject fills {area:.0%} of the frame', how=note)
        import_ring = np.zeros_like(m); k = max(2, w // 90)
        for dy, dx in ((k, 0), (-k, 0), (0, k), (0, -k)): import_ring |= np.roll(m, (dy, dx), (0, 1))
        outside, inside = import_ring & ~m, m & np.roll(~m, (k, k), (0, 1)) | m & np.roll(~m, (-k, -k), (0, 1))
        if outside.any() and inside.any():
            gap = float(np.abs(rgb[inside].mean(0) - rgb[outside].mean(0)).max())
            say(gap > 0.10, f'the subject differs from what is behind it by {gap:.2f}', 'it melts into the background, so change one of them or add a rim light')
    finding.about([t for ok, t in out if not ok], '', 'review.measure'); return out


def _command():
    args, path = finding.arguments(); out = os.path.abspath((args or ['review.png'])[0]); notes = finding.run(lambda: sheet(out))
    there = finding.saved(path, notes) if path else True; bad = finding.must_fix(notes); sys.stdout.flush()
    if bad or not there: sys.exit(1 if bad else 2)            # as finding.command does: 1 for a must fix (a black picture), 2 for a file that is not there


if __name__ == '__main__': _command()
