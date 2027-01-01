"""The look file: the cel look as data, in a JSON file beside the .glb, so that an engine can rebuild what a file does not hold.

    import look
    look.write(meshes, 'fish.look.json', glb='fish.glb')      # toon.look(meshes, 'fish.look.json') does the same
    look.report('fish.look.json', 'fish.glb')['notes']        # the reader and validator: plain Python, no Blender

Format "blender-art-skills/look", version 1.0. Lengths are metres, directions are in glTF axes (+Y up), colours are sRGB '#rrggbb' that are
turned into linear light before any mixing. With L the direction to the light, n the normal (negated on a back face of a double-sided
material), v the direction to the eye, h = normalise(L + v) and S(x, e, s) = smoothstep from e - s/2 to e + s/2:

    lit = n.L
    tone = S(lit, at, soft); with 'cast': min(tone, S(lit, cast.at, cast.soft))
    colour = mix(shadow, base, tone)                     with a picture: base is the picture, shadow is picture x shade_multiply
    deep:       colour = mix(deep.colour, colour, S(lit, deep.at, deep.soft))
    fade:       u = clamp((height - from) / (to - from), 0, 1); colour = mix(colour, fade.colour, u*u*(3 - 2u))
    highlight:  colour = mix(colour, highlight.colour, strength * S(n.h, edge, soft))
    rim:        colour = mix(colour, rim.colour, strength * S(1 - n.v, edge, soft) * S(lit, 0, 0.2))

The writer reads the node trees, the modifiers and the meshes, never the arguments of toon.toon: a value changed by hand is the value in the
file. Every constant that reaches a material's output is a field or must be what the kit sets; otherwise the entry is 'unread' and says why.

The same file sits in blender-cel-shading (the source) and blender-character-animation, whose motion.export_gltf writes it; edit the source
and run `python tools/package.py sync`. Only write() needs Blender.
"""
import json, math, os, re, struct
import finding, leaving
from finding import must, should, note

FORMAT, VERSION = 'blender-art-skills/look', '1.0'
NOT_CARRIED = ('band', 'paint', 'brush', 'hatch', 'dots', 'tapered_lines', 'uneven_scale', 'creases', 'cast_by_others', 'world_light', 'other_lamps',
               'sky', 'light_follows', 'strength', 'animation')
WORKING = 'Linear Rec.709'
VIEW = {'transform': 'Standard', 'look': 'None', 'exposure': 0, 'gamma': 1, 'display': 'sRGB', 'working_space': WORKING}      # what the colours are true under
COLOUR = re.compile(r'#[0-9a-fA-F]{6}')


def beside(glb):
    """The name of the look file that belongs to a .glb: fish.glb -> fish.look.json."""
    return os.path.splitext(glb)[0] + '.look.json'


# ------------------------------------------------------------------ reading a .glb (plain Python)
def gltf(path):
    """The JSON of a .glb or .gltf."""
    with open(path, 'rb') as f: data = f.read()
    return json.loads(data[20:20 + struct.unpack('<I', data[12:16])[0]] if data[:4] == b'glTF' else data)


def node_paths(doc):
    """[path of names from a root] for every node, in the order of the file. A file whose nodes form a loop is cut where it repeats."""
    nodes = doc.get('nodes', []); parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}
    def path(i):
        out, seen = [], set()
        while i is not None and i not in seen:
            seen.add(i); out.append(nodes[i].get('name', f'node {i}')); i = parent.get(i)
        return out[::-1]
    return [path(i) for i in range(len(nodes))]


def used(doc):
    """[(material index or None, node path, primitive number)] for every part that a node draws."""
    paths = node_paths(doc); meshes = doc.get('meshes', [])
    return [(p.get('material'), paths[i], k) for i, n in enumerate(doc.get('nodes', [])) if 'mesh' in n
            for k, p in enumerate(meshes[n['mesh']].get('primitives', []))]


def material_name(doc, i): return doc['materials'][i].get('name', f'material {i}')


def _turn(q, v):
    """v turned by the quaternion (x, y, z, w)."""
    x, y, z, w = q
    t = (2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0]))
    return [v[0] + w * t[0] + y * t[2] - z * t[1], v[1] + w * t[1] + z * t[0] - x * t[2], v[2] + w * t[2] + x * t[1] - y * t[0]]


def node_turn(doc, path, v):
    """A direction given in the axes of the node at `path`, in world axes, as the file stands. Nodes written as a matrix are not read."""
    paths = node_paths(doc); nodes = doc.get('nodes', [])
    for k in range(len(path), 0, -1):
        n = nodes[paths.index(path[:k])]
        if 'matrix' in n: raise ValueError(f'node {n.get("name")} is written as a matrix')
        v = _turn(n.get('rotation', (0, 0, 0, 1)), v)
    return v


# ------------------------------------------------------------------ the validator (plain Python)
def load(path):
    """The look file as a dictionary. Raises ValueError with one sentence when it is not one."""
    try:
        with open(path, encoding='utf-8') as f: d = json.load(f)
    except (ValueError, RecursionError) as e: raise ValueError(f'{path} is not JSON that can be read: {type(e).__name__}: {str(e)[:120]}')
    if not isinstance(d, dict) or d.get('format') != FORMAT: raise ValueError(f'{path} is not a look file: "format" is not "{FORMAT}"')
    if str(d.get('version', '')).split('.')[0] != VERSION.split('.')[0]: raise ValueError(f'{path} is version {d.get("version")!r}; this reads version {VERSION.split(".")[0]}.x')
    return d


def _num(v):
    if not isinstance(v, (int, float)) or isinstance(v, bool): return False
    try: return math.isfinite(v)
    except OverflowError: return False                       # a whole number with more digits than any float holds


def _rule(low=None, high=None, above=False, whole=False):
    def ok(v): return _num(v) and (low is None or (v > low if above else v >= low)) and (high is None or v <= high) and (not whole or float(v).is_integer())
    ok.said = ('a whole number' if whole else 'a number') + ('' if low is None else f' {"over" if above else "from"} {low:g}') + ('' if high is None else f' to {high:g}')
    return ok


def _is(kind, said):
    def ok(v): return isinstance(v, kind) and (kind is not str or bool(v))
    ok.said = said
    return ok


def _colour(v): return isinstance(v, str) and bool(COLOUR.fullmatch(v))
_colour.said = "a colour '#rrggbb'"
def _path(v): return isinstance(v, list) and bool(v) and all(isinstance(x, str) for x in v)
_path.said = 'a list of node names'
def _three(v): return isinstance(v, list) and len(v) == 3 and all(_num(x) for x in v)
_three.said = 'three numbers'
def _factors(v): return _three(v) and all(0 <= x <= 1 for x in v)
_factors.said = 'three numbers from 0 to 1'
def _carried(v): return isinstance(v, list) and all(x in NOT_CARRIED for x in v)
_carried.said = 'a list from: ' + ', '.join(NOT_CARRIED)
def _flag(v): return isinstance(v, bool)
_flag.said = 'true or false'
def _words(v): return isinstance(v, list) and all(isinstance(x, str) for x in v)
_words.said = _carried.said
def _file(v): return v is None or (isinstance(v, str) and bool(v))
_file.said = 'a file name or null'
def _follows(v): return v is None or _path(v)
_follows.said = 'null or a list of node names'
def _px(v): return v is None or (_num(v) and v > 0)
_px.said = 'null or a number over 0'

TEXT, LIST, MAP = _is(str, 'text'), _is(list, 'a list'), _is(dict, 'an object')
AT, SOFT, SHARE = _rule(-1, 1), _rule(0, 2, above=True), _rule(0, 1)
TOP = {'format': TEXT, 'version': TEXT, 'for': _file, 'view': MAP, 'picture': MAP, 'lights': MAP, 'materials': LIST, 'outlines': LIST, 'not_carried': _words}
PARTS = {'toon': {'at': AT, 'soft': SOFT, 'light': TEXT, 'base_picture': _flag, 'not_carried': _words}, 'ink': {'colour': _colour}, 'file': {}, 'unread': {'why': TEXT}}
LAYERS = {'cast': {'at': AT, 'soft': SOFT}, 'deep': {'colour': _colour, 'at': AT, 'soft': SOFT}, 'fade': {'colour': _colour, 'from': _rule(), 'to': _rule()},
          'highlight': {'colour': _colour, 'strength': SHARE, 'edge': AT, 'soft': SOFT}, 'rim': {'colour': _colour, 'strength': SHARE, 'edge': SHARE, 'soft': SOFT}}
OUTLINE = {'node': _path, 'colour': _colour, 'in_mesh': _flag, 'width_m': _rule(0, above=True), 'width_px': _px, 'not_carried': _words}


def _fields(d, rules, where, N):
    """Every field of `rules` must be in d and fit; says which does not. True when all do."""
    good = True
    if not isinstance(d, dict): N.append(must(f'wrong in the look file: {where} is not an object', 'Write the file again (toon.look)')); return False
    for k, rule in rules.items():
        if k not in d: good = False; N.append(must(f'missing in the look file: {where} has no "{k}"', 'Write the file again (toon.look)'))
        elif not rule(d[k]): good = False; N.append(must(f'wrong in the look file: {where} "{k}" is {json.dumps(d[k])[:60]}, not {rule.said}', 'Write the file again, or correct the value'))
    return good


def validate(d, glb=None):
    """The findings on a look file (a dictionary from load), held against the .glb it belongs to when one is given."""
    N = []
    _fields(d, TOP, 'the file', N)
    minor = str(d.get('version', '')).split('.')[1:2]; later = bool(minor) and minor[0].isdigit() and int(minor[0]) > int(VERSION.split('.')[1])
    def unknown(words, where):                               # a later 1.x may add words to the closed lists: that is no fault of the file
        new = [w for w in words if w not in NOT_CARRIED] if _words(words) else []
        if new: N.append((note if later else must)(f'unknown in the look file: {where} not_carried holds {", ".join(new[:4])}', f'The words are {", ".join(NOT_CARRIED)}'))
    unknown(d.get('not_carried'), 'the file')
    view = d.get('view') if isinstance(d.get('view'), dict) else {}
    if _fields(view, {'transform': TEXT, 'look': TEXT, 'display': TEXT, 'working_space': TEXT, 'exposure': _rule(), 'gamma': _rule()}, 'view', N):
        off = [f'{k} {view[k]}' for k, v in VIEW.items() if view[k] != v]
        if off: N.append(should(f'the colours were not chosen under the plain view ({", ".join(off)}): an engine that draws them plainly will not match the render', 'Use toon.setup() and write the file again'))
    if isinstance(d.get('picture'), dict): _fields(d['picture'], {'width': _rule(0, above=True, whole=True), 'height': _rule(0, above=True, whole=True)}, 'picture', N)
    lights = d.get('lights') if isinstance(d.get('lights'), dict) else {}
    for name, l in lights.items():
        if not _fields(l, {'towards': _three, 'follows': _follows}, f'light {name}', N): continue
        if abs(math.hypot(*l['towards']) - 1) > 1e-3: N.append(must(f'wrong in the look file: light {name} "towards" is not of length 1', 'Normalise the direction'))
    mats = [m for m in (d.get('materials') if isinstance(d.get('materials'), list) else []) if isinstance(m, dict)]
    if isinstance(d.get('materials'), list) and len(mats) != len(d['materials']): N.append(must('wrong in the look file: an entry of materials is not an object', 'Write the file again'))
    for m in mats:
        where = f'material {m.get("name")}'
        if not _fields(m, {'name': TEXT, 'kind': TEXT, 'parts': LIST}, where, N): continue
        if m['kind'] not in PARTS: N.append((note if later else must)(f'unknown in the look file: {where} is of kind "{m["kind"]}"', f'The kinds are {", ".join(PARTS)}')); continue
        _fields(m, PARTS[m['kind']], where, N)
        for p in m['parts']: _fields(p, {'node': _path, 'primitive': _rule(0, whole=True)}, f'a part of {where}', N)
        if m['kind'] == 'unread': N.append(should(f'{where} is a toon material that could not be read: {m.get("why")}', 'Make it with toon.toon, or rebuild it in the engine by hand'))
        if m['kind'] == 'file' and 'strength' in m: _fields(m, {'strength': _rule(0)}, where, N)
        if m['kind'] == 'file' and 'why' in m: N.append(should(f'{where} does not arrive in the .glb as it looks: {m["why"]}', 'Bake it to a picture, or rebuild it in the engine by hand'))
        unknown(m.get('not_carried'), where)
        if m['kind'] != 'toon': continue
        if m.get('base_picture') is True: _fields(m, {'shade_multiply': _factors}, where, N)
        else: _fields(m, {'base': _colour, 'shadow': _colour}, where, N)
        for layer, rules in LAYERS.items():
            if layer in m and _fields(m[layer], rules, f'{where} {layer}', N) and layer == 'fade' and m[layer]['from'] == m[layer]['to']:
                N.append(must(f'wrong in the look file: {where} fade runs "from" {m[layer]["from"]} "to" the same height', 'Leave the fade out'))
        if isinstance(m.get('light'), str) and m['light'] not in lights: N.append(must(f'missing in the look file: {where} is lit by "{m["light"]}", which is not in lights', 'Write the file again'))
    names = [m['name'] for m in mats if isinstance(m.get('name'), str)]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice: N.append(must(f'wrong in the look file: two entries are named {", ".join(twice[:4])}', 'Write the file again'))
    outlines = d.get('outlines') if isinstance(d.get('outlines'), list) else []
    drawn_ = []
    for o in outlines:
        where = f'outline of {"/".join(o["node"]) if isinstance(o, dict) and _path(o.get("node")) else "?"}'
        if isinstance(o, dict) and 'why' in o:               # a line that is there and that no field can describe
            if _fields(o, {'node': _path, 'why': TEXT}, where, N): N.append(should(f'the {where} could not be read: {o["why"]}', 'Draw that line in the engine by hand, or make it with toon.ink')); drawn_.append(o['node'])
            continue
        if not _fields(o, OUTLINE, where, N): continue
        drawn_.append(o['node']); unknown(o['not_carried'], where)
        if 'width_blender_m' in o: _fields(o, {'width_blender_m': _rule(0, above=True)}, where, N)
    twice = sorted({'/'.join(n) for n in drawn_ if drawn_.count(n) > 1})
    if twice: N.append(must(f'wrong in the look file: two outlines for the node {", ".join(twice[:4])}', 'Write the file again'))
    kept = d.get('not_carried')
    if isinstance(kept, list) and kept and _words(kept): N.append(note(f'the scene has what the file leaves out: {", ".join(kept)}'))
    if glb is not None and not any(n.severity == 'must fix' for n in N): _against(d, mats, outlines, gltf(glb), glb, N)
    return finding.about(N, '', 'look.validate')


def match(d, doc):
    """{(node path as a tuple, primitive): material entry or None} for every part of the .glb that has a material: by name when exactly one
    material and one entry have it, else by the parts the entry lists. Never by a number of the file's material list."""
    mats = d['materials']; out = {}
    names = [material_name(doc, i) for i in range(len(doc.get('materials', [])))]
    for i, path, k in used(doc):
        if i is None: continue
        named = [m for m in mats if m['name'] == names[i]]
        if len(named) == 1 and names.count(names[i]) == 1: hit = named
        else: hit = [m for m in mats if {'node': path, 'primitive': k} in m['parts']]
        out[(tuple(path), k)] = hit[0] if len(hit) == 1 else None
    return out


def _against(d, mats, outlines, doc, glb, N):
    found = match(d, doc); paths = node_paths(doc); where = used(doc)
    if d['for'] is not None and d['for'] != os.path.basename(glb): N.append(should(f'the look file was written for {d["for"]}, and is held against {os.path.basename(glb)}', 'Write it again beside this file, or check that the pair belong together'))
    there = {material_name(doc, i) for i, _, _ in where if i is not None}; listed = {id(e) for e in found.values() if e is not None}
    spare = sorted(e['name'] for e in mats if e['name'] not in there and id(e) not in listed)
    if spare: N.append(should(f'the look file has an entry for {", ".join(spare[:4])}, which the .glb does not use', 'Write the look file again beside this .glb'))
    lost = sorted({material_name(doc, i) for i, path, k in where if i is not None and found[(tuple(path), k)] is None})
    if lost: N.append(must(f'no entry for the material {", ".join(lost[:4])} of the .glb, or more than one', 'Write the look file again beside this .glb'))
    bare = sorted({'/'.join(path) for i, path, k in where if i is None})
    if bare: N.append(should(f'{", ".join(bare[:4])} has no material in the .glb: the engine draws its own', 'Give it a material before the export'))
    ink = set()
    for i, path, k in where:
        e = found.get((tuple(path), k))
        if e is None: continue
        if e['parts'] and {'node': path, 'primitive': k} not in e['parts']:
            N.append(should(f'the entry {e["name"]} does not list the part {"/".join(path)} {k} that uses it: names may be swapped, or the look file is old', 'Write the look file again beside this .glb'))
        if e['kind'] == 'ink': ink.add((tuple(path), e['colour'].lower()))
        if e['kind'] == 'toon' and e['base_picture'] and 'emissiveTexture' not in doc['materials'][i]:
            N.append(must(f'no picture in the .glb for {e["name"]}, whose lit colour is a picture', 'Export again with the picture in place, and write the look file beside it'))
    told = {tuple(o['node']): o for o in outlines}
    undrawn = sorted({'/'.join(p) for p, _ in ink if p not in told}); flat_ = sorted({'/'.join(p) for p, _ in ink if p in told and told[p].get('in_mesh') is False})
    if undrawn: N.append(should(f'the .glb holds an ink shell on {", ".join(undrawn[:4])} with no outline in the look file', 'Write the look file again beside this .glb'))
    if flat_: N.append(should(f'the .glb holds an ink shell on {", ".join(flat_[:4])}, and the look file says to draw that line too', 'Write the look file again beside this .glb'))
    for o in outlines:
        name = '/'.join(o['node'])
        if paths.count(o['node']) != 1: N.append(must(f'the outline node {name} is {"not in the .glb" if o["node"] not in paths else "in the .glb twice"}', 'Write the look file again beside this .glb, and give objects names of their own'))
        elif o.get('in_mesh'):
            colours = [c for p, c in ink if list(p) == o['node']]
            if not colours: N.append(must(f'no ink part in the .glb for the outline of {name}, said to be in the mesh', 'Export again, then write the look file'))
            elif o['colour'].lower() not in colours: N.append(should(f'the outline of {name} is {o["colour"]} and its ink material {colours[0]}', 'The outline colour is the one to draw'))
    for l in d['lights'].values():
        if l.get('follows') is not None and paths.count(l['follows']) != 1: N.append(must(f'the node {"/".join(l["follows"])} that a light follows is not in the .glb once', 'Write the look file again beside this .glb'))


def report(path, glb=None):
    """Read and check a look file: {'materials': {name: kind}, 'outlines': count, 'not_carried': [...], 'notes': findings}. Plain Python."""
    try: d = load(path)
    except (OSError, ValueError) as e:
        return {'materials': {}, 'outlines': 0, 'not_carried': [], 'notes': finding.about([must(f'the look file cannot be read: {e}', 'Write it again (toon.look)')], os.path.basename(path), 'look.validate')}
    try: N = validate(d, glb)
    except Exception as e:                                   # a build step or an importer calls this: whatever a broken file does, it gets a finding and no crash
        N = finding.about([must(f'the .glb cannot be held against the look file: {type(e).__name__}: {str(e)[:200]}', 'Export again')], '', 'look.validate')
    finding.about(N, '', 'look.validate')
    for n in N: n.object = n.object or os.path.basename(path)
    mats, lines, left = (d.get(k) if isinstance(d.get(k), list) else [] for k in ('materials', 'outlines', 'not_carried'))
    return {'materials': {m['name']: m.get('kind') for m in mats if isinstance(m, dict) and isinstance(m.get('name'), str)},
            'outlines': len(lines), 'not_carried': [w for w in left if isinstance(w, str)], 'notes': N}


# ------------------------------------------------------------------ reading the materials (needs Blender)
class _Unread(Exception):
    """This material is not wired or set as the kit does it; the sentence says where."""


def _no(node, what): raise _Unread(f'node "{node.name}": {what}')


def _from(node, i):
    """What feeds input i: (node, output name) through reroutes, or (None, the value typed in)."""
    s = node.inputs[i]
    if not s.is_linked:
        v = getattr(s, 'default_value', None)
        return None, tuple(v) if hasattr(v, '__len__') else v
    l = s.links[0]
    while True:
        if l.is_muted: _no(node, f'the link into "{s.name}" is muted')
        if l.from_node.type != 'REROUTE': break
        if not l.from_node.inputs[0].is_linked: _no(node, 'an input hangs on an empty reroute')
        l = l.from_node.inputs[0].links[0]
    if l.from_node.mute: _no(l.from_node, 'is muted')
    return l.from_node, l.from_socket.name


def _node(at, i, kind, output=None, **props):
    n, o = _from(at, i)
    if n is None or n.bl_idname != 'ShaderNode' + kind or (output and o != output) or any(getattr(n, k) != v for k, v in props.items()):
        _no(at, f'input {i} ("{at.inputs[i].name}") is not fed by the {kind} the kit puts there')
    return n


def _value(node, i):
    n, v = _from(node, i)
    if n is not None: _no(node, f'input "{node.inputs[i].name}" is wired where the kit has a plain value')
    return v


def _fixed(node, i, want):
    v = _value(node, i)
    got = v if isinstance(v, tuple) else (v,); want_ = want if isinstance(want, tuple) else (want,)
    if len(got) < len(want_) or any(abs(a - b) > 1e-5 for a, b in zip(got, want_)):
        _no(node, f'input "{node.inputs[i].name}" is {", ".join(f"{x:g}" for x in got)}, the kit sets {", ".join(f"{x:g}" for x in want_)}')


def _math(at, i, op):
    n = _node(at, i, 'Math', operation=op)
    if n.use_clamp: _no(n, 'clamps its result')
    return n


def _step(at, i):
    """A MapRange used as a smooth step at input i: (node, edge, width)."""
    n = _node(at, i, 'MapRange', data_type='FLOAT', interpolation_type='SMOOTHSTEP')
    _fixed(n, 3, 0.0); _fixed(n, 4, 1.0); lo, hi = _value(n, 1), _value(n, 2)
    edge, soft = round((lo + hi) / 2, 6), round(hi - lo, 6)
    if not 0 < soft <= 2: _no(n, f'its edge is {soft:g} wide; the file holds widths over 0, to 2')
    return n, edge, soft


def _within(n, what, value, low, high):
    if not low - 1e-6 <= value <= high + 1e-6: _no(n, f'{what} is {value:g}; the file holds {low:g} to {high:g}')
    return min(max(value, low), high)


def _encode(x): return 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055


def _hex(node, rgb):
    """A colour typed into a node (linear light) as '#rrggbb'. Outside 0 to 1 is not clipped: the material is unread."""
    if any(not -1e-6 <= x <= 1 + 1e-6 for x in rgb[:3]): _no(node, f'the colour {", ".join(f"{x:g}" for x in rgb[:3])} is outside 0 to 1')
    return '#%02x%02x%02x' % tuple(round(_encode(min(max(x, 0.0), 1.0)) * 255) for x in rgb[:3])


def _colour_in(node, i): return _hex(node, _value(node, i))


def _mix(at, i, blend='MIX'):
    n = _node(at, i, 'Mix', data_type='RGBA', blend_type=blend)
    if n.clamp_result or not n.clamp_factor: _no(n, 'its clamp settings are not the kit\'s')
    return n


def _same(a, b):
    """Two sockets are fed by the same output."""
    return a[0] is not None and b[0] is not None and a[0] == b[0] and a[1] == b[1]


def _geometry(at, i, output):
    n = _node(at, i, 'NewGeometry', output); return n


def _normalised(at, i):
    n = _node(at, i, 'VectorMath', operation='NORMALIZE'); return n


def _light(nt, combine):
    """The object a light direction is read off: three drivers on the CombineXYZ node, one for each row of its world matrix."""
    drivers = nt.animation_data.drivers if nt.animation_data else []
    lamp = set()
    for i in range(3):
        if combine.inputs[i].is_linked: _no(combine, 'the light direction is wired, not driven by a light empty')
        d = next((c for c in drivers if c.data_path == f'nodes["{combine.name}"].inputs[{i}].default_value'), None)
        v = d.driver.variables[0] if d and not d.mute and d.driver.type == 'SCRIPTED' and d.driver.expression == 'v' and len(d.driver.variables) == 1 else None
        if v is None or v.name != 'v' or v.type != 'SINGLE_PROP' or v.targets[0].data_path != f'matrix_world[2][{i}]' or v.targets[0].id is None:
            _no(combine, 'the light direction is not read off a light empty the way toon.light does it')
        lamp.add(v.targets[0].id)
    if len(lamp) != 1: _no(combine, 'the three parts of the light direction come from different objects')
    return lamp.pop()


def _lit(step, out):
    """Walk back from the value that a step reads to n.L, noting paint and brush, which the file leaves out. Returns the light object."""
    at, i = step, 0
    for _ in range(3):
        n, o = _from(at, i)
        if n is not None and n.bl_idname == 'ShaderNodeVectorMath': break
        add = _math(at, i, 'ADD'); extra = _math(add, 1, 'MULTIPLY'); sub = _math(extra, 0, 'SUBTRACT'); src, _ = _from(sub, 0)
        kind = {'ShaderNodeAttribute': 'paint', 'ShaderNodeTexNoise': 'brush'}.get(getattr(src, 'bl_idname', ''))
        if not kind: _no(add, 'adds something to the light that the kit does not')
        _fixed(extra, 1, 2.0 if kind == 'paint' else 0.5); _fixed(sub, 1, 0.5); out.add(kind); at, i = add, 0
    dot = _node(at, i, 'VectorMath', 'Value', operation='DOT_PRODUCT'); _geometry(dot, 0, 'Normal')
    L = _normalised(dot, 1); combine = _node(L, 0, 'CombineXYZ')
    return _light(step.id_data, combine)


def _is_cast(at, i):
    """The second step of cast=True: a white diffuse surface, as Eevee lights it, turned to grey. Returns (edge, width) of that step."""
    n, edge, soft = _step(at, i); bw = _node(n, 0, 'RGBToBW'); s2r = _node(bw, 0, 'ShaderToRGB', 'Color'); bsdf = _node(s2r, 0, 'BsdfDiffuse')
    _fixed(bsdf, 0, (1.0, 1.0, 1.0)); _fixed(bsdf, 1, 0.0)
    if bsdf.inputs['Normal'].is_linked: _no(bsdf, 'has a normal wired in')
    return edge, soft


def _output(mat):
    """The Material Output that Eevee draws. It must have a surface."""
    out = mat.node_tree.get_output_node('EEVEE') if mat.node_tree else None
    if out is None or not out.inputs['Surface'].links or out.inputs['Surface'].links[0].is_muted: raise _Unread('the output that Eevee draws has no surface')
    return out


def _other_output(mat):
    """Does Eevee draw another output than the one leaving.drawn reads (the active one, or the first with a surface)?"""
    nt = mat.node_tree
    if not nt: return False
    outs = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.inputs['Surface'].links]
    seen = next((n for n in outs if n.is_active_output), outs[0] if outs else None)
    return seen is not None and nt.get_output_node('EEVEE') != seen


def _see_through(image):
    """Does a picture have any point that is not fully opaque, and does Blender take that into its colour?"""
    if image.channels != 4 or image.alpha_mode == 'NONE': return False
    import numpy as np
    a = np.empty(len(image.pixels), np.float32); image.pixels.foreach_get(a)
    return bool(a.size) and float(a[3::4].min()) < 1 - 1 / 255


def read_toon(mat):
    """What a toon material of the kit is set to, read from its nodes: (entry without name and parts, light object). Raises _Unread."""
    nt = mat.node_tree; out = _output(mat)
    for s in ('Volume', 'Displacement'):
        if out.inputs[s].is_linked: _no(out, f'has something wired to {s}')
    em = _node(out, 0, 'Emission'); _fixed(em, 1, 1.0)
    e, left, layers = {}, set(), {}
    order = ('rim', 'highlight', 'band', 'texture', 'fade', 'deep'); done = -1; at, i = em, 0
    while True:
        mix = _mix(at, i); factor, fo = _from(mix, 0)
        if factor is None: _no(mix, 'its factor is a plain value')
        layer = None
        if factor.bl_idname == 'ShaderNodeMath' and factor.operation == 'MULTIPLY':
            first, _ = _from(factor, 0)
            if first is not None and first.bl_idname == 'ShaderNodeMath' and first.operation == 'MULTIPLY': layer = 'rim'
            elif first is not None and first.bl_idname == 'ShaderNodeMapRange':
                src, _ = _from(first, 0); kind = getattr(src, 'bl_idname', '')
                if kind == 'ShaderNodeVectorMath': layer = 'highlight'
                elif kind == 'ShaderNodeSeparateXYZ': layer = 'fade'
                elif kind == 'ShaderNodeMath' and src.operation == 'SUBTRACT': layer = 'band' if factor.inputs[1].is_linked else 'texture'
        elif factor.bl_idname == 'ShaderNodeMapRange':
            # deep and the base mix both have a step as their factor: the base mix is the one with no mix behind it
            n, _ = _from(mix, 7)
            if n is not None and n.bl_idname == 'ShaderNodeMix' and n.blend_type == 'MIX': layer = 'deep'
        if layer is None: break
        if order.index(layer) <= done: _no(mix, f'a second or misplaced {layer} layer')
        done = order.index(layer); layers[layer] = (mix, factor)
        at, i = mix, (7 if layer == 'deep' else 6)
    base = mix
    f, _ = _from(base, 0)
    if f.bl_idname == 'ShaderNodeMath' and f.operation == 'MINIMUM':
        if f.use_clamp: _no(f, 'clamps its result')
        tone, at_, soft = _step(f, 0); e['cast'] = _is_cast(f, 1)
    elif f.bl_idname == 'ShaderNodeMapRange': tone, at_, soft = _step(base, 0)
    else: _no(base, 'its factor is not a tone of the kit')
    lamp = _lit(tone, left); lit = _from(tone, 0)
    e.update(at=_within(tone, '"at"', at_, -1, 1), soft=soft)
    img, socket = _from(base, 7)
    if img is None: e.update(base=_colour_in(base, 7), shadow=_colour_in(base, 6), base_picture=False)
    else:
        if img.bl_idname != 'ShaderNodeTexImage' or socket != 'Color' or img.image is None or img.inputs[0].is_linked or img.projection != 'FLAT': _no(base, 'the lit colour is not a plain picture placed by UVs')
        if img.image.colorspace_settings.name != 'sRGB': _no(img, f'its picture is read as {img.image.colorspace_settings.name}, not sRGB')
        if _see_through(img.image): _no(img, 'its picture is partly see-through, and Blender darkens the colour there: the file has no field for that')
        k = _mix(base, 6, 'MULTIPLY'); _fixed(k, 0, 1.0)
        if not _same(_from(k, 6), _from(base, 7)): _no(k, 'the shaded colour is not made from the same picture')
        mul = _value(k, 7)[:3]
        e.update(base_picture=True, shade_multiply=[round(_within(k, 'a shade factor', x, 0, 1), 6) for x in mul])
    if 'deep' in layers:
        mix, _ = layers['deep']; n, a, s = _step(mix, 0)
        if not _same(_from(n, 0), lit): _no(n, 'reads another light value than the shadow edge')
        e['deep'] = {'colour': _colour_in(mix, 6), 'at': _within(n, '"at"', a, -1, 1), 'soft': s}
    if 'fade' in layers:
        mix, factor = layers['fade']; n, _, _ = _step_any(factor, 0); _fixed(factor, 1, 1.0)
        sep = _node(n, 0, 'SeparateXYZ', 'Z'); _geometry(sep, 0, 'Position')
        lo, hi = round(_value(n, 1), 6), round(_value(n, 2), 6)
        if lo != hi: e['fade'] = {'colour': _colour_in(mix, 7), 'from': lo, 'to': hi}
    if 'texture' in layers:
        mix, factor = layers['texture']; n, _ = _from(factor, 0); d, _ = _from(n, 0); mark, _ = _from(d, 1)
        left.add('dots' if getattr(mark, 'operation', '') == 'SQRT' else 'hatch')
    if 'band' in layers: left.add('band')
    if 'highlight' in layers:
        mix, factor = layers['highlight']; n, a, s = _step(factor, 0); dot = _node(n, 0, 'VectorMath', 'Value', operation='DOT_PRODUCT'); _geometry(dot, 0, 'Normal')
        half = _normalised(dot, 1); add = _node(half, 0, 'VectorMath', operation='ADD'); L = _normalised(add, 0); _geometry(add, 1, 'Incoming')
        if _light(nt, _node(L, 0, 'CombineXYZ')) != lamp: _no(L, 'the highlight takes another light than the shadow')
        e['highlight'] = {'colour': _colour_in(mix, 7), 'strength': round(_within(factor, 'its strength', _value(factor, 1), 0, 1), 6), 'edge': _within(n, 'its edge', a, -1, 1), 'soft': s}
    if 'rim' in layers:
        mix, factor = layers['rim']; both = _math(factor, 0, 'MULTIPLY'); n, a, s = _step(both, 0)
        inv = _math(n, 0, 'SUBTRACT'); _fixed(inv, 0, 1.0); dot = _node(inv, 1, 'VectorMath', 'Value', operation='DOT_PRODUCT'); _geometry(dot, 0, 'Normal'); _geometry(dot, 1, 'Incoming')
        gate, ga, gs = _step(both, 1); _fixed(gate, 1, -0.1); _fixed(gate, 2, 0.1)
        if not _same(_from(gate, 0), lit): _no(gate, 'reads another light value than the shadow edge')
        e['rim'] = {'colour': _colour_in(mix, 7), 'strength': round(_within(factor, 'its strength', _value(factor, 1), 0, 1), 6), 'edge': _within(n, 'its edge', a, 0, 1), 'soft': s}
    e['not_carried'] = sorted(left)
    return e, lamp


def _step_any(at, i):
    """A smooth step whose width may run either way (a fade can run downward)."""
    n = _node(at, i, 'MapRange', data_type='FLOAT', interpolation_type='SMOOTHSTEP'); _fixed(n, 3, 0.0); _fixed(n, 4, 1.0)
    return n, _value(n, 1), _value(n, 2)


def read_ink(mat):
    """The colour of an ink line material: an emission seen from the front, nothing from behind."""
    out = _output(mat)
    mix = _node(out, 0, 'MixShader'); _geometry(mix, 0, 'Backfacing'); em = _node(mix, 1, 'Emission'); _fixed(em, 1, 1.0); _node(mix, 2, 'BsdfTransparent')
    return _colour_in(em, 0)


def _unheld(mat):
    """Why the .glb does not hold the look of a material that the file calls 'file', or None."""
    nodes = leaving._graph(mat)
    if any(n.type.startswith('TEX_') and n.type not in ('TEX_IMAGE', 'TEX_COORD') for n in nodes): return 'its colour or surface is made by procedural nodes, which a .glb does not hold'
    return None


def _entry(mat):
    """One material's entry, without its parts. A toon entry holds its light object under 'light'; build() turns that into a key."""
    if _other_output(mat): return {'name': mat.name, 'kind': 'unread', 'why': 'Eevee draws another Material Output than the active one with a surface'}
    kind = leaving.drawn(mat)
    try:
        if kind == 'toon':
            e, lamp = read_toon(mat)
            return {'name': mat.name, 'kind': 'toon', 'light': lamp, **e}
        if kind == 'ink': return {'name': mat.name, 'kind': 'ink', 'colour': read_ink(mat)}
    except _Unread as why: return {'name': mat.name, 'kind': 'unread', 'why': str(why)}
    if kind == 'mixed': return {'name': mat.name, 'kind': 'unread', 'why': 'a surface that the renderer shades with a toon branch mixed in'}
    e = {'name': mat.name, 'kind': 'file'}
    why = _unheld(mat)
    for n in leaving._graph(mat):
        if n.type == 'BACKGROUND':                           # toon.flat; a wire into it makes leaving.drawn call it something else
            s, c = n.inputs['Strength'], n.inputs['Color']
            if s.is_linked: why = 'the strength of its flat colour is wired, and a .glb holds none'
            elif abs(s.default_value - 1) > 1e-6: e['strength'] = round(s.default_value, 6)
            if not c.is_linked and max(c.default_value[:3]) > 1 + 1e-6: why = 'its flat colour is over 1, which a .glb does not hold'
    if why: e['why'] = why
    return e


def drawn(objects):
    """Do these objects carry anything a look file is for: a toon material, or an outline?"""
    return any(leaving.drawn(s.material) in ('toon', 'ink') for o in objects for s in getattr(o, 'material_slots', ()) if s.material) or any(_modifier(o) for o in objects)


# ------------------------------------------------------------------ outlines and lights (needs Blender)
def _outward(m):
    """How far a Solidify modifier grows past the surface, along the normals."""
    return max(0.0, m.thickness * (m.offset + 1) / 2, m.thickness * (m.offset - 1) / 2)


def _modifier(o):
    """The Solidify modifier that draws an outline, and its material: the widest one, when there are several."""
    found = []
    for m in getattr(o, 'modifiers', ()):
        if m.type != 'SOLIDIFY' or not m.use_flip_normals or not m.show_render or not _outward(m) or not o.material_slots: continue
        slot = o.material_slots[min(m.material_offset, len(o.material_slots) - 1)]
        if slot.material and leaving.drawn(slot.material) == 'ink': found.append((_outward(m), len(found), m, slot.material))
    return max(found)[2:] if found else None


def _weights(o, m):
    """(smallest, largest) share of its width that a Solidify modifier's vertex group leaves."""
    g = o.vertex_groups.get(m.vertex_group) if m.vertex_group and o.type == 'MESH' else None
    if g is None: return 1.0, 1.0
    w = [next((x.weight for x in v.groups if x.group == g.index), 0.0) for v in o.data.vertices] or [1.0]
    low, high = (1 - max(w), 1 - min(w)) if m.invert_vertex_group else (min(w), max(w))
    k = m.thickness_vertex_group
    return k + low * (1 - k), k + high * (1 - k)


def _scale(sizes):
    """(mean, is it uneven) of the three sizes of a scale."""
    s = [abs(x) for x in sizes]
    return sum(s) / 3, max(s) > min(s) * 1.01


def _node_world(doc, paths, i):
    """(the three sizes of its scale, its place) of node i of a .glb in world axes, from the translations, rotations and scales above it."""
    nodes = doc['nodes']; index = {tuple(p): k for k, p in enumerate(paths)}
    axes = [[1, 0, 0], [0, 1, 0], [0, 0, 1], [0, 0, 0]]; points = [True] * 4
    for n in (nodes[index[tuple(paths[i][:k])]] for k in range(len(paths[i]), 0, -1)):
        if 'matrix' in n:
            M = n['matrix']; axes = [[sum(M[c * 4 + r] * v[c] for c in range(3)) + (M[12 + r] if j == 3 else 0) for r in range(3)] for j, v in enumerate(axes)]
            continue
        s, q, t = n.get('scale', (1, 1, 1)), n.get('rotation', (0, 0, 0, 1)), n.get('translation', (0, 0, 0))
        axes = [_turn(q, [v[a] * s[a] for a in range(3)]) for v in axes]
        axes[3] = [axes[3][a] + t[a] for a in range(3)]
    return [math.hypot(*v) for v in axes[:3]], axes[3]


def _shell(mesh):
    """The outline that ink_mesh put in a mesh, measured in the mesh's own units so that a scaled object does not look tapered:
    (how far its points stand off the skin, does that vary, ink material), or None."""
    from mathutils.bvhtree import BVHTree
    slots = {i for i, m in enumerate(mesh.materials) if m and leaving.drawn(m) == 'ink'}
    shell = [p for p in mesh.polygons if p.material_index in slots]; skin = [p for p in mesh.polygons if p.material_index not in slots]
    if not shell or not skin: return None
    co = [v.co.copy() for v in mesh.vertices]
    tree = BVHTree.FromPolygons(co, [tuple(p.vertices) for p in skin])
    d = sorted(tree.find_nearest(co[i])[3] for i in {i for p in shell for i in p.vertices})
    mat = mesh.materials[shell[0].material_index]
    off = [x for x in d if x > 1e-6 * max(1e-9, d[-1])]      # a group can leave most of the points with no line at all
    if not off: return None
    return off[len(off) // 2], d[int(len(d) * .05)] < .5 * d[int(len(d) * .95)], mat


def _pixels(scene, at, width):
    """How wide a line of `width` metres at the point `at` is in the rendered picture, or None."""
    from bpy_extras.object_utils import world_to_camera_view
    cam = scene.camera
    if not cam or cam.data.type == 'PANO': return None
    right = cam.matrix_world.to_3x3().col[0].normalized()
    a, b = world_to_camera_view(scene, cam, at), world_to_camera_view(scene, cam, at + right * width)
    if cam.data.type == 'PERSP' and a.z <= 0: return None
    px = abs(b.x - a.x) * (scene.render.resolution_x * scene.render.resolution_percentage // 100)
    return round(px, 3) if px > 0 else None


def _thickness_moves(o):
    return any(path.startswith('modifiers[') for path in _animated(o))


def _outline(o, scene, depsgraph, node=None):
    """The outline of one object, without its node path: {'why': ...} when there is one that cannot be described, None when there is none.
    node: (sizes of the world scale, place) of the node of the .glb that draws it, when that is not where the object is."""
    shell = None
    mod = _modifier(o)
    if o.type == 'MESH' and 'ink_shell' in o.data.attributes:
        shell = _shell(o.data)
        if shell is None: return {'why': 'the mesh holds an ink shell that cannot be measured'}
    elif not mod: return None
    sizes, at = ([abs(x) for x in o.matrix_world.to_scale()], o.matrix_world.translation)
    if node: sizes, at = node
    mean, uneven = _scale(sizes); left = ['uneven_scale'] if uneven else []
    if shell:
        width, tapered, mat = shell; seen = width
        if 'ink_mesh_taper' in o: tapered = o['ink_mesh_taper'][0] < .95 * o['ink_mesh_taper'][1]
        if any(m.type != 'ARMATURE' and m.show_render for m in o.modifiers):
            ev = o.evaluated_get(depsgraph); me = ev.to_mesh()
            try: after = _shell(me); seen = after[0] if after else width
            finally: ev.to_mesh_clear()
        in_mesh = True
    else:
        m, mat = mod; low, high = _weights(o, m); tapered = low < .95 * high
        width = seen = _outward(m) * high; in_mesh = False
    try: colour = read_ink(mat)
    except _Unread as why: return {'why': f'the ink material {mat.name}: {why}'}
    width, seen = width * mean, seen * mean
    if width <= 0: return None
    out = {'colour': colour, 'in_mesh': in_mesh, 'width_m': round(width, 6)}
    if abs(seen - width) > .02 * width and seen > 0: out['width_blender_m'] = round(seen, 6)
    out['width_px'] = _pixels(scene, at, seen)
    out['not_carried'] = sorted(left + (['tapered_lines'] if tapered else []))
    return out


def _yup(v): return [v[0], v[2], -v[1]]


def _round3(v): return [round(x, 6) + 0.0 for x in v]


def _lamp(lamp, doc, paths):
    """(the light's entry, what is left out of it). A parented light turns with its parent when the .glb has that node."""
    from mathutils import Vector
    d = lamp.matrix_world.to_3x3().col[2].normalized()
    out = {'towards': _round3(_yup(d)), 'follows': None}
    p = lamp.parent; held = ['light_follows'] if len(lamp.constraints) else []
    if p is None: return out, held
    if doc is None: return out, ['light_follows']
    bone = p.pose.bones.get(lamp.parent_bone) if lamp.parent_type == 'BONE' and p.type == 'ARMATURE' else None
    name = bone.name if bone else p.name
    at = [q for q in paths if q[-1] == name and (not bone or p.name in q[:-1])]
    if len(at) != 1: return out, ['light_follows']
    if bone:                                                 # the direction as it stands with the bone at rest, which is how the file holds the node
        posed = (p.matrix_world @ bone.matrix).to_3x3().normalized(); rest = (p.matrix_world @ bone.bone.matrix_local).to_3x3().normalized()
        d = (rest @ posed.inverted() @ d).normalized()
    want = _yup(d)
    try: axes = [node_turn(doc, at[0], list(a)) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
    except ValueError: return out, ['light_follows']
    local = Vector([sum(x * y for x, y in zip(a, want)) for a in axes]).normalized()
    return {'towards': _round3(local), 'follows': at[0]}, held


def _rendered(scene):
    """The objects that a render of the current view layer sees: not hidden for renders, and not only in collections that are."""
    import bpy
    def walk(lc):
        if lc.exclude or lc.collection.hide_render: return
        yield from lc.collection.objects
        for c in lc.children: yield from walk(c)
    return [o for o in dict.fromkeys(walk(bpy.context.view_layer.layer_collection)) if not o.hide_render]


def _suns(scene): return [o for o in _rendered(scene) if o.type == 'LIGHT' and o.data.type == 'SUN' and o.data.energy * o.data.diffuse_factor > 0]


def _cast(entry, lamp, scene):
    """Turn the step on the sun's light into a value of n.L. One sun facing along the light, or the edge is not one number."""
    edge, width = entry['cast']; suns = _suns(scene)
    if len(suns) != 1: return f'it waits for a cast shadow and the scene has {len(suns)} suns, not one: {"it renders all in shadow" if not suns else "the edge is not one number"}'
    sun = suns[0]
    if sun.matrix_world.to_3x3().col[2].normalized().dot(lamp.matrix_world.to_3x3().col[2].normalized()) < 0.9999: return 'the sun that casts its shadows does not face along its light'
    if sun.data.angle > 1e-3: return f'its sun has an angle of {math.degrees(sun.data.angle):.3g} degrees, which softens the cast edge: the kit sets 0'
    linking = getattr(sun, 'light_linking', None)
    if linking and linking.receiver_collection: return 'its sun is linked to some objects only (light linking)'
    c = sun.data.color
    energy = sun.data.energy * sun.data.diffuse_factor * 2 ** getattr(sun.data, 'exposure', 0) * (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2])
    at, soft = edge * math.pi / energy, width * math.pi / energy
    if not (-1 <= at <= 1 and 0 < soft <= 2): return f'the sun is so weak that the cast-shadow edge is at {at:.3g}, outside -1 to 1'
    entry['cast'] = {'at': round(at, 6), 'soft': round(soft, 6)}
    return None


def _world_lights(scene):
    w = scene.world
    if not w or not w.node_tree: return False
    back = next((n for n in w.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if back is None: return True
    s, c = back.inputs['Strength'], back.inputs['Color']
    return s.is_linked or c.is_linked or (s.default_value > 0 and max(c.default_value[:3]) > 0)


def _chain(o):
    """Node names of an object as the exporter nests them, when there is no file to read them from."""
    out = [o.name]
    while o.parent:
        if o.parent_type == 'BONE' and o.parent.type == 'ARMATURE':
            b = o.parent.data.bones.get(o.parent_bone)
            while b: out.insert(0, b.name); b = b.parent
        o = o.parent; out.insert(0, o.name)
    return out


# ------------------------------------------------------------------ writing
def _blender_place(node):
    """A node's scale sizes and place, from glTF axes (+Y up) to Blender's."""
    from mathutils import Vector
    (x, y, z), p = node
    return [x, z, y], Vector((p[0], -p[2], p[1]))


def _animated(idblock):
    """The data paths that something moves on an object, a node tree or a light: its action, the strips of its NLA tracks, and its drivers.
    The drivers that toon.light puts on a material to read the light's direction are the kit's own and are left out."""
    ad = getattr(idblock, 'animation_data', None)
    if not ad: return []
    actions = [ad.action] if ad.action else []
    actions += [s.action for t in ad.nla_tracks if not t.mute for s in t.strips if s.action and not s.mute]
    paths = [c.data_path for a in actions for layer in a.layers for strip in layer.strips for bag in strip.channelbags for c in bag.fcurves]
    def kit(d): return d.driver.expression == 'v' and len(d.driver.variables) == 1 and d.driver.variables[0].targets[0].data_path.startswith('matrix_world[2]')
    return paths + [d.data_path for d in ad.drivers if not d.mute and not kit(d)]


def build(objects, glb=None):
    """The look of these objects as the dictionary that write() saves. glb: the .glb they were exported to; with it the entries are those of
    the file's materials, with the parts that use them, and node paths are the file's."""
    import bpy
    objects = [objects] if hasattr(objects, 'type') else list(objects)
    space = bpy.data.colorspace.working_space
    if space != WORKING: raise ValueError(f'the look file holds colours in {WORKING}, and this .blend works in {space}: its node colours would be read wrongly')
    scene = bpy.context.scene; bpy.context.view_layer.update(); depsgraph = bpy.context.evaluated_depsgraph_get()
    mats = {}
    for o in objects:
        for s in getattr(o, 'material_slots', ()):
            if s.material:
                if mats.setdefault(s.material.name, s.material) != s.material: raise ValueError(f'two materials are called {s.material.name} (one is linked from another file): give one of them a name of its own')
    doc = gltf(glb) if glb else None; paths = node_paths(doc) if doc else []
    entries = []
    if doc:
        where = used(doc)
        for name in sorted({material_name(doc, i) for i, _, _ in where if i is not None}):
            if name not in mats: continue                   # not among the objects given: the validator says so
            e = _entry(mats[name])
            e['parts'] = [{'node': p, 'primitive': k} for i, p, k in where if i is not None and material_name(doc, i) == name]
            if e['kind'] == 'file' and 'why' not in e and len(leaving._graph(mats[name])) > 1:
                if any(leaving.arrives(doc['materials'][i]) == 'blank' for i, _, _ in where if i is not None and material_name(doc, i) == name): e['why'] = 'its nodes arrive in the .glb as plain white'
            entries.append(e)
    else:
        for name in sorted(mats):
            if leaving.drawn(mats[name]) == 'ink' and not any('ink_shell' in getattr(o.data, 'attributes', {}) and name in o.data.materials for o in objects): continue
            entries.append({**_entry(mats[name]), 'parts': []})
    left = set()
    for e in entries:
        if e['kind'] != 'toon' or 'cast' not in e: continue
        why = _cast(e, e['light'], scene)
        if why:
            for k in [k for k in e if k not in ('name', 'parts')]: del e[k]
            e.update(kind='unread', why=why); continue
        left.add('cast_by_others')
        if _world_lights(scene): left.add('world_light')
        if any(o.type == 'LIGHT' and o.data.type != 'SUN' and o.data.energy > 0 for o in _rendered(scene)): left.add('other_lamps')
    lights, keys, lamps = {}, {}, []
    for e in entries:                                        # two lights can share a name (one linked from another file): each gets a key of its own
        if e['kind'] != 'toon': continue
        lamp = e['light']
        if lamp not in keys:
            key = lamp.name if not lamp.library else f'{lamp.name} ({os.path.basename(lamp.library.filepath)})'
            n = 2
            while key in keys.values(): key = f'{lamp.name} {n}'; n += 1
            keys[lamp] = key; lamps.append(lamp)
            lights[key], lost = _lamp(lamp, doc, paths); left.update(lost)
        e['light'] = keys[lamp]
    outlines = []
    for o in objects:
        if doc:
            for i, q in enumerate(paths):
                if q[-1] != o.name or 'mesh' not in doc['nodes'][i]: continue
                line = _outline(o, scene, depsgraph, None if 'skin' in doc['nodes'][i] else _blender_place(_node_world(doc, paths, i)))
                if not line: continue
                if line.get('in_mesh') is False and any(material_name(doc, p['material']).startswith('ink ') for p in doc['meshes'][doc['nodes'][i]['mesh']]['primitives'] if 'material' in p):
                    line['in_mesh'] = True                   # Apply Modifiers wrote the shell into the file: drawing it again would double it
                outlines.append({'node': q, **line})
        else:
            line = _outline(o, scene, depsgraph)
            if line: outlines.append({'node': _chain(o), **line})
    for e in entries: left.update(e.get('not_carried', ())); 'strength' in e and left.add('strength')
    for line in outlines: left.update(line.get('not_carried', ()))
    names = {q[-1] for q in paths}
    if any(c.type == 'CURVE' and c.data.materials and c.data.materials[0] and c.data.materials[0].name.startswith('line ') and c.name not in names for o in objects for c in o.children): left.add('creases')
    w = scene.world
    if w and w.node_tree and any(n.type == 'VALTORGB' for n in w.node_tree.nodes): left.add('sky')
    suns = _suns(scene) if any('cast' in e for e in entries) else []
    if any(_animated(m.node_tree) for m in mats.values()) or any(_animated(x) for l in lamps for x in (l,)) or any(_animated(x) for s in suns for x in (s, s.data)) or any(_thickness_moves(o) for o in objects): left.add('animation')
    v, r = scene.view_settings, scene.render
    return {'format': FORMAT, 'version': VERSION, 'for': os.path.basename(glb) if glb else None,
            'view': {'transform': v.view_transform, 'look': v.look, 'exposure': round(v.exposure, 6), 'gamma': round(v.gamma, 6), 'display': scene.display_settings.display_device, 'working_space': space},
            'picture': {'width': r.resolution_x * r.resolution_percentage // 100, 'height': r.resolution_y * r.resolution_percentage // 100},
            'lights': lights, 'materials': entries, 'outlines': outlines, 'not_carried': sorted(left)}


def write(objects, path, glb=None, quiet=False):
    """Write the look of these objects to `path` and check it: returns report(path, glb) with 'path'. glb: the .glb beside it; left out, the
    file of the same name (fish.look.json: fish.glb) is read when it is there. A file at `path` is written over, whole or not at all."""
    if glb is None:
        stem = path[:-len('.look.json')] if path.endswith('.look.json') else os.path.splitext(path)[0]
        glb = next((stem + x for x in ('.glb', '.gltf') if os.path.isfile(stem + x)), None)
    text = json.dumps(build(objects, glb), indent=1, ensure_ascii=False, allow_nan=False) + '\n'
    part = path + '.part'
    if os.path.isfile(path):
        try: load(path)
        except ValueError: raise OSError(f'the look file could not be written to {path}: a file that is not a look file is there. Move it away, or choose another name')
    try:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(part, 'w', encoding='utf-8') as f: f.write(text)
        os.replace(part, path)
    except OSError as e:
        if os.path.isfile(part): os.remove(part)
        raise OSError(f'the look file could not be written to {path}: {e.strerror or e}') from e
    r = report(path, glb); r['path'] = path
    if not quiet: print(f'{path}: {len(r["materials"])} materials, {r["outlines"]} outlines'); finding.show(r['notes'], '  ')
    return r
