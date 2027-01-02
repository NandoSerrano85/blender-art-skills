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
    lift:       colour = mix(colour, lift.colour, S(n.v, edge, soft) * (1 - tone))
    deep:       colour = mix(deep.colour, colour, S(lit, deep.at, deep.soft))
    fade:       u = clamp((height - from) / (to - from), 0, 1); colour = mix(colour, fade.colour, u*u*(3 - 2u))
    highlight:  colour = mix(colour, highlight.colour, strength * S(n.h, edge, soft))
    rim:        colour = mix(colour, rim.colour, strength * S(1 - n.v, edge, soft) * S(lit, 0, 0.2))

The writer reads the node trees, the modifiers and the meshes, never the arguments of toon.toon: a value changed by hand is the value in the
file. Every constant that reaches a material's output is a field or must be what the kit sets; otherwise the entry is 'unread' and says why.

The same file sits in blender-cel-shading (the source) and blender-character-animation, whose motion.export_gltf writes it; edit the source
and run `python tools/package.py sync`. Only write() needs Blender.
"""
import collections, json, math, os, re, struct
import finding, leaving
from finding import must, should, note

FORMAT, VERSION, LATEST = 'blender-art-skills/look', '1.0', '1.1'     # a file says LATEST only when it holds a word of LATER
NOT_CARRIED = ('band', 'paint', 'brush', 'hatch', 'dots', 'tapered_lines', 'uneven_scale', 'creases', 'cast_by_others', 'world_light', 'other_lamps',
               'sky', 'light_follows', 'strength', 'animation', 'normal_map', 'aimed_rim')
LATER = ('normal_map', 'aimed_rim')                          # words that version 1.1 added: a file that holds none of them still says 1.0
WORKING = 'Linear Rec.709'
VIEW = {'transform': 'Standard', 'look': 'None', 'exposure': 0, 'gamma': 1, 'display': 'sRGB', 'working_space': WORKING, 'curves': False, 'white_balance': False}      # what the colours are true under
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
def _flag(v): return isinstance(v, bool)
_flag.said = 'true or false'
def _words(v): return isinstance(v, list) and all(isinstance(x, str) for x in v)
_words.said = 'a list of words'
def _file(v): return v is None or (isinstance(v, str) and bool(v))
_file.said = 'a file name or null'
def _follows(v): return v is None or _path(v)
_follows.said = 'null or a list of node names'
def _px(v): return v is None or (_num(v) and v > 0)
_px.said = 'null or a number over 0'

TEXT, LIST, MAP = _is(str, 'text'), _is(list, 'a list'), _is(dict, 'an object')
AT, SOFT, SHARE = _rule(-1, 1), _rule(0, 2, above=True), _rule(0, 1)
def _two(v): return isinstance(v, list) and len(v) == 2 and all(_num(x) for x in v) and 0 <= v[0] < v[1] <= 1
_two.said = 'two rising numbers from 0 to 1'


FACE = {'picture': TEXT, 'texcoord': _rule(0, whole=True), 'size': _rule(0, above=True, whole=True), 'noon': _two, 'node': _follows, 'left': _three, 'forward': _three}
TOP = {'format': TEXT, 'version': TEXT, 'for': _file, 'view': MAP, 'picture': MAP, 'lights': MAP, 'materials': LIST, 'outlines': LIST, 'not_carried': _words, 'findings': _words}
PARTS = {'toon': {'at': AT, 'soft': SOFT, 'light': TEXT, 'base_picture': _flag, 'not_carried': _words}, 'ink': {'colour': _colour}, 'file': {}, 'unread': {'why': TEXT}}
LAYERS = {'cast': {'at': AT, 'soft': SOFT}, 'lift': {'colour': _colour, 'edge': AT, 'soft': SOFT}, 'deep': {'colour': _colour, 'at': AT, 'soft': SOFT}, 'fade': {'colour': _colour, 'from': _rule(), 'to': _rule()},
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
    minor = str(d.get('version', '')).split('.')[1:2]; later = bool(minor) and minor[0].isdigit() and int(minor[0]) > int(LATEST.split('.')[1])
    def unknown(words, where):                               # a later 1.x may add words to the closed lists: that is no fault of the file
        new = [w for w in words if w not in NOT_CARRIED] if _words(words) else []
        if new: N.append((note if later else must)(f'unknown in the look file: {where} not_carried holds {", ".join(new[:4])}', f'The words are {", ".join(NOT_CARRIED)}'))
    unknown(d.get('not_carried'), 'the file')
    view = d.get('view') if isinstance(d.get('view'), dict) else {}
    if _fields(view, {'transform': TEXT, 'look': TEXT, 'display': TEXT, 'working_space': TEXT, 'exposure': _rule(), 'gamma': _rule(), 'curves': _flag, 'white_balance': _flag}, 'view', N):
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
        if 'face_map' in m and _fields(m['face_map'], FACE, f'{where} face_map', N):
            for k in ('left', 'forward'):
                if abs(math.hypot(*m['face_map'][k]) - 1) > 1e-3: N.append(must(f'wrong in the look file: {where} face_map "{k}" is not of length 1', 'Normalise the direction'))
            if m['face_map']['texcoord'] > 1: N.append(must(f'wrong in the look file: {where} face_map "texcoord" is {m["face_map"]["texcoord"]}, and the shader reads the first or the second set of UVs', 'Build the face map again with at most one other UV map on the head'))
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
        by = o.get('by_material', {})
        if not isinstance(by, dict) or not all(_colour(c) for c in by.values()):
            N.append(must(f'wrong in the look file: {where} "by_material" is {json.dumps(by)[:60]}, not material names with colours', 'Write the file again, or correct the value'))
        else:
            odd = sorted(set(by) - {m.get('name') for m in mats if isinstance(m.get('name'), str)})
            if odd: N.append(must(f'wrong in the look file: {where} "by_material" names {", ".join(odd[:4])}, which is not among the materials', 'Write the file again (toon.look)'))
        if 'width_blender_m' in o: _fields(o, {'width_blender_m': _rule(0, above=True)}, where, N)
    twice = sorted('/'.join(n) for n, k in collections.Counter(map(tuple, drawn_)).items() if k > 1)
    if twice: N.append(must(f'wrong in the look file: two outlines for the node {", ".join(twice[:4])}', 'Write the file again'))
    for x in (d['findings'] if _words(d.get('findings')) else [])[:20]:
        N.append(should(f'not understood by the look file: {x[:400]}', 'Set it back, or check the picture in the engine against the render'))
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
    times = collections.Counter(map(tuple, paths))
    for o in outlines:
        name = '/'.join(o['node'])
        if times[tuple(o['node'])] != 1: N.append(must(f'the outline node {name} is {"not in the .glb" if o["node"] not in paths else "in the .glb twice"}', 'Write the look file again beside this .glb, and give objects names of their own'))
        elif o.get('in_mesh'):
            colours = [c for p, c in ink if list(p) == o['node']]
            if not colours: N.append(must(f'no ink part in the .glb for the outline of {name}, said to be in the mesh', 'Export again, then write the look file'))
            elif o['colour'].lower() not in colours: N.append(should(f'the outline of {name} is {o["colour"]} and its ink material {colours[0]}', 'The outline colour is the one to draw'))
    for l in d['lights'].values():
        if l.get('follows') is not None and times[tuple(l['follows'])] != 1: N.append(must(f'the node {"/".join(l["follows"])} that a light follows is not in the .glb once', 'Write the look file again beside this .glb'))
    for e in mats:
        f = e.get('face_map') if isinstance(e.get('face_map'), dict) else {}
        if f.get('bone') and times[tuple(f['node'])] > 1: N.append(should(f'{e["name"]}: the bone {f["bone"]} and a mesh have one path in the .glb, {"/".join(f["node"])}',
                                                                       'In the engine look the bone up through the skeleton ("skeleton", "bone"), under the name the engine gave it, or name the mesh differently'))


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


def _from_socket(node, i):
    """The socket that feeds input i, through reroutes."""
    l = node.inputs[i].links[0]
    while l.from_node.bl_idname == 'NodeReroute': l = l.from_node.inputs[0].links[0]
    return l.from_socket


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


def _bent(at, i):
    """The normal that the tones read at input i: None for the surface's own, or {'picture', 'mask'} for the kit's normal map."""
    n, o = _from(at, i)
    if n is not None and n.bl_idname == 'ShaderNodeNewGeometry' and o == 'Normal': return None
    mask = None
    if n is not None and n.bl_idname == 'ShaderNodeVectorMath':
        add = _node(_normalised(at, i), 0, 'VectorMath', operation='ADD'); back = _node(add, 1, 'VectorMath', operation='SCALE')
        off = _node(back, 0, 'VectorMath', operation='SUBTRACT'); _geometry(off, 0, 'Normal')
        if not _same(_from(off, 1), _from(add, 0)): _no(off, 'the mask holds back another normal than the map gives')
        held = _node(back, 3, 'TexImage'); mask = held.image.name if held.image else None; at, i = add, 0
    bump = _node(at, i, 'NormalMap', space='TANGENT'); _fixed(bump, 0, 1.0)
    if not bump.inputs[1].is_linked: _geometry(at, i, 'Normal')            # a node put in by hand, with no picture: not the kit's
    picture = _node(bump, 1, 'TexImage')
    if bump.uv_map or picture.image is None or picture.inputs[0].is_linked: _no(bump, 'its picture is not placed the way the kit places it')
    return {'picture': picture.image.name, **({'mask': mask} if mask else {})}


def _lit(step, out, face=None):
    """Walk back from the value that a step reads to n.L, noting paint and brush, which the file leaves out, and a normal map. Returns the
    light object. face: a dict that a face map (face_map.toon) is put into, when the material has one."""
    at, i = step, 0
    for _ in range(4):
        n, o = _from(at, i)
        if n is not None and n.bl_idname == 'ShaderNodeVectorMath': break
        add = _math(at, i, 'ADD'); extra = _math(add, 1, 'MULTIPLY')
        if getattr(_from(extra, 0)[0], 'bl_idname', '') == 'ShaderNodeMapRange':      # contact and fringe shade, by the distance in '<paint> edge'
            under, _, _ = _step(extra, 0); named = _node(under, 0, 'Attribute'); sub = _math(extra, 1, 'SUBTRACT'); low = _math(sub, 0, 'MINIMUM')
            if not named.attribute_name.endswith(' edge') or not (_same(_from(sub, 1), _from(add, 0)) and _same(_from(low, 0), _from(add, 0))):
                _no(add, 'adds something to the light that the kit does not')
            out.add('paint'); at, i = add, 0; continue
        sub = _math(extra, 0, 'SUBTRACT'); src, _ = _from(sub, 0)
        kind = {'ShaderNodeAttribute': 'paint', 'ShaderNodeTexNoise': 'brush'}.get(getattr(src, 'bl_idname', ''))
        if not kind and face is not None and not face and step.id_data and getattr(src, 'bl_idname', '') in ('ShaderNodeMix', 'ShaderNodeMath'):
            try: face_map = _face_map()                         # the shade a face map draws, over n.L
            except ImportError: _no(add, 'draws a face map, and face_map.py of blender-cel-shading, which reads it, is not on the path')
            mat = next(m for m in __import__('bpy').data.materials if m.node_tree == step.id_data)
            got = face_map.read(mat, _from_socket(at, i))
            if got is None: _no(add, 'draws a face map that is not wired as face_map.toon wires it')
            face.update(got); at, i = add, 0; continue
        if not kind: _no(add, 'adds something to the light that the kit does not')
        _fixed(extra, 1, 2.0 if kind == 'paint' else 0.5); _fixed(sub, 1, 0.5); out.add(kind); at, i = add, 0
    dot = _node(at, i, 'VectorMath', 'Value', operation='DOT_PRODUCT')
    if _bent(dot, 0): out.add('normal_map')
    L = _normalised(dot, 1); combine = _node(L, 0, 'CombineXYZ')
    return _light(step.id_data, combine)


def _is_cast(at, i, bent):
    """The second step of cast=True: a white diffuse surface, as Eevee lights it, turned to grey. Returns (edge, width) of that step."""
    n, edge, soft = _step(at, i); bw = _node(n, 0, 'RGBToBW'); s2r = _node(bw, 0, 'ShaderToRGB', 'Color'); bsdf = _node(s2r, 0, 'BsdfDiffuse')
    _fixed(bsdf, 0, (1.0, 1.0, 1.0)); _fixed(bsdf, 1, 0.0)
    if bsdf.inputs['Normal'].is_linked and (bent is None or not _same(_from(bsdf, bsdf.inputs.find('Normal')), bent)): _no(bsdf, 'has a normal wired in')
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


def _uvs(mat, objects):
    """The UV triangles that show this material, as an array (n, 3, 2): from the faces with it on these objects."""
    import numpy as np
    out = []
    for o in objects:
        if o.type != 'MESH' or not o.data.uv_layers: continue
        slots = [i for i, s in enumerate(o.material_slots) if s.material == mat]
        if not slots: continue
        mesh = o.data; mesh.calc_loop_triangles(); uv = next((u for u in mesh.uv_layers if u.active_render), mesh.uv_layers[0]).uv
        out += [[tuple(uv[i].vector) for i in t.loops] for t in mesh.loop_triangles if mesh.polygons[t.polygon_index].material_index in slots]
    return np.array(out, np.float64).reshape(-1, 3, 2)


def _texels(tri, wide, high):
    """The texels whose centres a triangle of UVs covers, and those under its corners and middle, as columns and rows that may run outside the picture."""
    import numpy as np
    p = tri * (wide, high) - .5
    x, y = np.meshgrid(np.arange(math.ceil(p[:, 0].min()), math.floor(p[:, 0].max()) + 1), np.arange(math.ceil(p[:, 1].min()), math.floor(p[:, 1].max()) + 1))
    edges = [(p[(i + 1) % 3] - p[i], p[i]) for i in range(3)]
    side = np.stack([e[0] * (y - a[1]) - e[1] * (x - a[0]) for e, a in edges])
    inside = (side >= -1e-9).all(0) | (side <= 1e-9).all(0)
    own = np.rint(np.vstack([p * .98 + p.mean(0) * .02, p.mean(0)])).astype(int)
    return np.concatenate([x[inside], own[:, 0]]), np.concatenate([y[inside], own[:, 1]])


def _see_through(image, extension, mat, objects):
    """Does Blender darken any point of a face because the picture is not opaque there? Only what the UVs of those faces reach is looked at."""
    if image.channels != 4 or image.alpha_mode in ('NONE', 'CHANNEL_PACKED'): return False
    import numpy as np
    a = np.empty(len(image.pixels), np.float32); image.pixels.foreach_get(a)
    wide, high = image.size
    thin = a[3::4].reshape(high, wide) < 1 - 1 / 255
    if not thin.any(): return False
    tris = _uvs(mat, objects)
    if not len(tris): return True
    def wrap(i, n):
        if extension == 'REPEAT': return i % n
        if extension == 'MIRROR': i = i % (2 * n); return np.where(i < n, i, 2 * n - 1 - i)
        return np.clip(i, 0, n - 1)
    for tri in tris:
        x, y = _texels(tri, wide, high)
        if thin[wrap(y, high), wrap(x, wide)].any(): return True
    return False


def _picture(node, mat, objects):
    """Refuse what a picture node does that the .glb and the file cannot hold."""
    image = node.image
    if image.source not in ('FILE', 'GENERATED'): _no(node, 'its picture is tiled (UDIM), which the .glb splits into several materials' if image.source == 'TILED' else f'its picture is a {image.source.lower()}')
    if image.colorspace_settings.name != 'sRGB': _no(node, f'its picture is read as {image.colorspace_settings.name}, not sRGB')
    if node.extension == 'CLIP':
        uv = _uvs(mat, objects)
        if not len(uv) or uv.min() < -1e-4 or uv.max() > 1 + 1e-4: _no(node, 'its picture is cut off outside the UV square (Clip), which a .glb cannot say')
    if _see_through(image, node.extension, mat, objects): _no(node, 'its picture is partly see-through where it is used, and Blender darkens the colour there: the file has no field for that')


def read_toon(mat, objects=()):
    """What a toon material of the kit is set to, read from its nodes: (entry without name and parts, light object). Raises _Unread."""
    nt = mat.node_tree; out = _output(mat)
    for s in ('Volume', 'Displacement'):
        if out.inputs[s].is_linked: _no(out, f'has something wired to {s}')
    em = _node(out, 0, 'Emission'); _fixed(em, 1, 1.0)
    e, left, layers = {}, set(), {}
    order = ('aimed_rim', 'rim', 'highlight', 'band', 'texture', 'fade', 'deep', 'lift'); done = -1; at, i = em, 0
    named, _ = _from(em, 0); keep = None                    # with a normal map the kit ends in a mix at factor 1 that names a picture for a .glb writer
    if named is not None and named.bl_idname == 'ShaderNodeMix' and not named.inputs[0].is_linked and abs(named.inputs[0].default_value - 1) < 1e-6:
        keep = _mix(em, 0); at, i = keep, 7
    while True:
        mix = _mix(at, i); factor, fo = _from(mix, 0)
        if factor is None: _no(mix, 'its factor is a plain value')
        layer = None
        if factor.bl_idname == 'ShaderNodeMath' and factor.operation == 'MULTIPLY':
            first, _ = _from(factor, 0)
            if first is not None and first.bl_idname == 'ShaderNodeMath' and first.operation == 'MULTIPLY':
                layer = 'aimed_rim' if _aimed(_from(first, 1)[0]) else 'rim'
            elif first is not None and first.bl_idname == 'ShaderNodeMapRange':
                src, _ = _from(first, 0); kind = getattr(src, 'bl_idname', '')
                if kind == 'ShaderNodeVectorMath': layer = 'lift' if factor.inputs[1].is_linked else 'highlight'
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
    f, _ = _from(base, 0); casting = None
    if f.bl_idname == 'ShaderNodeMath' and f.operation == 'MINIMUM':
        if f.use_clamp: _no(f, 'clamps its result')
        tone, at_, soft = _step(f, 0); casting = f
    elif f.bl_idname == 'ShaderNodeMapRange': tone, at_, soft = _step(base, 0)
    else: _no(base, 'its factor is not a tone of the kit')
    face = {}
    lamp = _lit(tone, left, face); lit = _from(tone, 0)
    if face: e['face_map'] = face
    dot = lit[0]
    while dot.bl_idname == 'ShaderNodeMath': dot = _from(dot, 0)[0]          # paint and brush are added to n.L
    bumps = _bent(dot, 0); bent = _from(dot, 0) if bumps else None
    if keep is not None and not bumps: _no(keep, 'a mix at factor 1 that the kit puts only where there is a normal map')
    if casting: e['cast'] = _is_cast(casting, 1, bent)
    e.update(at=_within(tone, '"at"', at_, -1, 1), soft=soft)
    img, socket = _from(base, 7)
    if img is None: e.update(base=_colour_in(base, 7), shadow=_colour_in(base, 6), base_picture=False)
    else:
        if img.bl_idname != 'ShaderNodeTexImage' or socket != 'Color' or img.image is None or img.inputs[0].is_linked or img.projection != 'FLAT': _no(base, 'the lit colour is not a plain picture placed by UVs')
        _picture(img, mat, objects)
        k = _mix(base, 6, 'MULTIPLY'); _fixed(k, 0, 1.0)
        if not _same(_from(k, 6), _from(base, 7)): _no(k, 'the shaded colour is not made from the same picture')
        mul = _value(k, 7)[:3]
        e.update(base_picture=True, shade_multiply=[round(_within(k, 'a shade factor', x, 0, 1), 6) for x in mul])
    if 'lift' in layers:                                    # lighter shade where it faces the viewer: toon(lift=)
        mix, factor = layers['lift']; n, a, s = _step(factor, 0); dot = _node(n, 0, 'VectorMath', 'Value', operation='DOT_PRODUCT'); _geometry(dot, 1, 'Incoming')
        if _bent(dot, 0) != bumps: _no(dot, 'asks another normal than the shadow edge')
        rest = _math(factor, 1, 'SUBTRACT'); _fixed(rest, 0, 1.0)
        if not _same(_from(rest, 1), _from(base, 0)): _no(rest, 'is held back by another tone than the shadow edge')
        e['lift'] = {'colour': _colour_in(mix, 7), 'edge': _within(n, 'its edge', a, -1, 1), 'soft': s}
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
        if bumps:                                           # the old rim asks the surface's own normal, with the paint that the tones take
            n_, _ = _from(gate, 0)
            if n_ is not None and n_.bl_idname == 'ShaderNodeMath': n_, _ = _from(n_, 0)
            if n_ is None or n_.bl_idname != 'ShaderNodeVectorMath' or _bent(n_, 0) or _light(nt, _node(_normalised(n_, 1), 0, 'CombineXYZ')) != lamp: _no(gate, 'reads another light value than the shadow edge')
        elif not _same(_from(gate, 0), lit): _no(gate, 'reads another light value than the shadow edge')
        e['rim'] = {'colour': _colour_in(mix, 7), 'strength': round(_within(factor, 'its strength', _value(factor, 1), 0, 1), 6), 'edge': _within(n, 'its edge', a, 0, 1), 'soft': s}
    if bumps: e['normal_map'] = bumps
    if 'aimed_rim' in layers:                               # no field an engine is asked to draw: it is named, with the colour and the way it came from
        mix, factor = layers['aimed_rim']; both = _math(factor, 0, 'MULTIPLY'); _step(both, 0); gate, _, _ = _step(both, 1)
        dot = _node(gate, 0, 'VectorMath', 'Value', operation='DOT_PRODUCT'); _geometry(dot, 0, 'Normal'); way, typed = _from(dot, 1)
        from mathutils import Vector
        e['aimed_rim'] = {'colour': _colour_in(mix, 7), 'towards': _round3(_yup(Vector(typed).normalized())) if way is None else None}
        left.add('aimed_rim')
    e['not_carried'] = sorted(left)
    return e, lamp


def _aimed(gate):
    """Is the step that gates a rim the aimed rim's (the surface's normal against a direction), not the old rim's (against the light)?"""
    dot = _from(gate, 0)[0] if gate is not None and gate.bl_idname == 'ShaderNodeMapRange' else None
    if dot is None or getattr(dot, 'operation', '') != 'DOT_PRODUCT': return False
    L = _from(dot, 1)[0]; combine = _from(L, 0)[0] if L is not None and getattr(L, 'operation', '') == 'NORMALIZE' else None
    if combine is None or combine.bl_idname != 'ShaderNodeCombineXYZ': return True
    return len(dot.outputs['Value'].links) == 1 and len(L.outputs[0].links) == 1      # the old rim shares n.L, or L, with the tones


def _step_any(at, i):
    """A smooth step whose width may run either way (a fade can run downward)."""
    n = _node(at, i, 'MapRange', data_type='FLOAT', interpolation_type='SMOOTHSTEP'); _fixed(n, 3, 0.0); _fixed(n, 4, 1.0)
    return n, _value(n, 1), _value(n, 2)


def read_ink(mat):
    """The colour of an ink line material: an emission seen from the front, nothing from behind."""
    out = _output(mat)
    mix = _node(out, 0, 'MixShader'); _geometry(mix, 0, 'Backfacing'); em = _node(mix, 1, 'Emission'); _fixed(em, 1, 1.0); _node(mix, 2, 'BsdfTransparent')
    return _colour_in(em, 0)


def _kind(mat):
    """leaving.drawn, with a word for wiring that runs in a loop, on which it would recurse without end."""
    try: return leaving.drawn(mat)
    except RecursionError: return 'loop'


def _unheld(mat):
    """Why the .glb does not hold the look of a material that the file calls 'file', or None."""
    nodes = leaving._graph(mat)
    if any(n.type.startswith('TEX_') and n.type not in ('TEX_IMAGE', 'TEX_COORD') for n in nodes): return 'its colour or surface is made by procedural nodes, which a .glb does not hold'
    return None


def _entry(mat, objects=()):
    """One material's entry, without its parts. A toon entry holds its light object under 'light'; build() turns that into a key."""
    if _other_output(mat): return {'name': mat.name, 'kind': 'unread', 'why': 'Eevee draws another Material Output than the active one with a surface'}
    kind = _kind(mat)
    if kind == 'loop': return {'name': mat.name, 'kind': 'unread', 'why': 'its nodes are wired in a loop'}
    try:
        if kind == 'toon':
            e, lamp = read_toon(mat, objects)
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
    return any(_kind(s.material) in ('toon', 'ink', 'loop') for o in objects for s in getattr(o, 'material_slots', ()) if s.material) or any(_modifier(o) for o in objects)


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
        if slot.material and _kind(slot.material) == 'ink': found.append((_outward(m), len(found), m, slot.material))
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


def _node_world(doc, paths, index, i):
    """(the three sizes of its scale, its place) of node i of a .glb in world axes, from the translations, rotations and scales above it."""
    nodes = doc['nodes']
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
    slots = {i for i, m in enumerate(mesh.materials) if m and _kind(m) == 'ink'}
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


def _evaluated(o, depsgraph, read):
    ev = o.evaluated_get(depsgraph); me = ev.to_mesh()
    try: return read(me)
    finally: ev.to_mesh_clear()


def _reshaped(o, m):
    """Does anything make the line of this modifier another width than its thickness says: a modifier after it, or settings the kit does not set?"""
    after = list(o.modifiers)[list(o.modifiers).index(m) + 1:]
    return any(x.show_render for x in after) or m.use_even_offset or m.solidify_mode != 'EXTRUDE' or m.thickness_clamp > 0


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
        if 'ink_mesh_taper' in o: tapered = tapered or o['ink_mesh_taper'][0] < .95 * o['ink_mesh_taper'][1]     # the note sees a slight one, the mesh sees one made by hand
        if any(m.type != 'ARMATURE' and m.show_render for m in o.modifiers):
            after = _evaluated(o, depsgraph, _shell); seen = after[0] if after else width
        in_mesh = True
    else:
        m, mat = mod; low, high = _weights(o, m); tapered = low < .95 * high
        width = seen = _outward(m) * high; in_mesh = False
        if _reshaped(o, m):                                  # measured on what Blender draws
            after = _evaluated(o, depsgraph, _shell)
            if after: width = seen = after[0]
    try:
        colour = read_ink(mat); by = {}
        if mod and not shell:                                 # ink(tint=True): each paint has a line colour of its own, material_offset slots further on
            slots = o.material_slots; k = mod[0].material_offset
            by = {p.material.name: read_ink(slots[i + k].material) for i, p in enumerate(slots[:k]) if p.material and i + k < len(slots) and slots[i + k].material and _kind(slots[i + k].material) == 'ink'}
    except _Unread as why: return {'why': f'the ink material {mat.name}: {why}'}
    width, seen = width * mean, seen * mean
    if width <= 0: return None
    out = {'ink': mat.name, 'colour': colour, 'in_mesh': in_mesh, 'width_m': round(width, 6)}
    if len(set(by.values())) > 1: out['by_material'] = by
    if abs(seen - width) > .02 * width and seen > 0: out['width_blender_m'] = round(seen, 6)
    out['width_px'] = _pixels(scene, at, seen)
    out['not_carried'] = sorted(left + (['tapered_lines'] if tapered else []))
    return out


def _yup(v): return [v[0], v[2], -v[1]]


def _round3(v): return [round(x, 6) + 0.0 for x in v]


def _lamp(lamp, doc, paths):
    """(the light's entry, what is left out of it). A parented light turns with its parent when the .glb has that node: its direction is
    then given in the parent's own axes, which does not depend on the frame the scene stands at."""
    d = lamp.matrix_world.to_3x3().col[2].normalized()
    out = {'towards': _round3(_yup(d)), 'follows': None}
    p = lamp.parent; held = ['light_follows'] if len(lamp.constraints) else []
    if p is None: return out, held
    if doc is None or lamp.parent_type not in ('OBJECT', 'BONE'): return out, ['light_follows']
    bone = p.pose.bones.get(lamp.parent_bone) if lamp.parent_type == 'BONE' and p.type == 'ARMATURE' else None
    name = bone.name if bone else p.name
    at = [q for q in paths if q[-1] == name and (not bone or p.name in q[:-1])]
    if len(at) != 1: return out, ['light_follows']
    world = p.matrix_world @ bone.matrix if bone else p.matrix_world
    sizes = world.to_scale()
    if min(sizes) <= 0 or _scale(sizes)[1]: return out, ['light_follows']     # an engine would bend or flip the direction with such a node
    local = world.to_3x3().normalized().inverted() @ d
    return {'towards': _round3(local if bone else _yup(local)), 'follows': at[0]}, held      # a bone's node keeps the bone's axes, an object's is +Y up


def _rendered(scene):
    """The objects that a render of the current view layer sees: not hidden for renders, and not only in collections that are."""
    import bpy
    def walk(lc):
        if lc.exclude or lc.collection.hide_render: return
        yield from lc.collection.objects
        for c in lc.children: yield from walk(c)
    return [o for o in dict.fromkeys(walk(bpy.context.view_layer.layer_collection)) if not o.hide_render]


def _lights(scene, depsgraph):
    """[(light object, its world matrix)] of every light that a render sees, those inside instanced collections too."""
    seen = _rendered(scene)
    out = [(o, o.matrix_world.copy()) for o in seen if o.type == 'LIGHT']
    names = set(seen)
    for i in depsgraph.object_instances:
        if not i.is_instance or i.object.type != 'LIGHT': continue
        o = i.object.original
        if i.parent.original in names and not o.hide_render: out.append((o, i.matrix_world.copy()))
    return out


def _suns(scene, depsgraph):
    """The suns that light a surface."""
    return [(o, M) for o, M in _lights(scene, depsgraph) if o.data.type == 'SUN' and getattr(o, 'visible_diffuse', True) and o.data.energy * o.data.diffuse_factor > 0]


def _cast(entry, lamp, scene, depsgraph):
    """Turn the step on the sun's light into a value of n.L. One sun facing along the light, or the edge is not one number."""
    edge, width = entry['cast']; suns = _suns(scene, depsgraph)
    if len(suns) != 1: return f'it waits for a cast shadow and the scene has {len(suns)} suns, not one: {"it renders all in shadow" if not suns else "the edge is not one number"}'
    sun, M = suns[0]
    if getattr(scene.eevee, 'clamp_surface_direct', 0) > 0: return 'Eevee clamps direct light (Clamp Surface Direct), which moves the cast edge: the kit sets 0'
    if M.to_3x3().col[2].normalized().dot(lamp.matrix_world.to_3x3().col[2].normalized()) < 0.9999: return 'the sun that casts its shadows does not face along its light'
    if sun.data.angle > 1e-3: return f'its sun has an angle of {math.degrees(sun.data.angle):.3g} degrees, which softens the cast edge: the kit sets 0'
    linking = getattr(sun, 'light_linking', None)
    if linking and linking.receiver_collection: return 'its sun is linked to some objects only (light linking)'
    c = sun.data.color
    energy = sun.data.energy * sun.data.diffuse_factor * 2 ** getattr(sun.data, 'exposure', 0) * (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) * getattr(scene.eevee, 'direct_light_intensity', 1.0)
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
    import bpy
    axes = {m.get('face_map_axes') for m in bpy.data.materials if m.node_tree == idblock} if isinstance(idblock, bpy.types.NodeTree) else set()
    def kit(d):                                             # toon.light's, and the head's axes of face_map.toon
        if len(d.driver.variables) != 1: return False
        t = d.driver.variables[0].targets[0]
        if d.driver.expression in ('v', '1.0 * v') and t.data_path.startswith('matrix_world[2]'): return True
        return d.driver.expression in ('1.0 * v', '-1.0 * v') and t.id in axes and re.match(r'matrix_world\[[012]\]', t.data_path)
    return paths + [d.data_path for d in ad.drivers if not d.mute and not kit(d)]


def _tiled(mat):
    return bool(mat and mat.node_tree and any(n.type == 'TEX_IMAGE' and n.image and n.image.source == 'TILED' for n in mat.node_tree.nodes))


def _read_lights(entries, doc, paths, scene, depsgraph):
    """Finish the entries that wait on the scene's lights, at the frame it stands at: (lights, not_carried words, {'lamps', 'cast'})."""
    left, used_ = set(), {}
    for e in entries:
        if e['kind'] != 'toon' or 'cast' not in e: continue
        why = _cast(e, e['light'], scene, depsgraph)
        if why:
            for k in [k for k in e if k not in ('name', 'parts')]: del e[k]
            e.update(kind='unread', why=why); continue
        used_['cast'] = True; left.add('cast_by_others')
        if _world_lights(scene): left.add('world_light')
        if any(o.data.type != 'SUN' and o.data.energy > 0 for o, _ in _lights(scene, depsgraph)): left.add('other_lamps')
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
    used_['lamps'] = lamps
    return lights, left, used_


# ------------------------------------------------------------------ what the writer does not understand
# What was changed one at a time and left the picture as it was, and what the writer reads itself. Anything else that is not at its default is reported.
FINE = {k: set(v.split()) for k, v in {
    'eevee': 'bokeh_max_size bokeh_neighbor_max bokeh_overblur bokeh_threshold clamp_surface_direct clamp_surface_indirect clamp_volume_direct clamp_volume_indirect '
        'direct_light_intensity fast_gi_bias fast_gi_distance fast_gi_method fast_gi_quality fast_gi_ray_count fast_gi_resolution fast_gi_step_count '
        'fast_gi_thickness_far fast_gi_thickness_near gi_cubemap_resolution gi_diffuse_bounces gi_glossy_clamp gi_irradiance_pool_size gi_visibility_resolution '
        'indirect_light_intensity light_threshold motion_blur_depth_scale motion_blur_max motion_blur_steps overscan_size ray_tracing_method shadow_pool_size '
        'shadow_ray_count shadow_resolution_scale shadow_step_count taa_render_samples taa_samples time_limit use_bokeh_jittered use_fast_gi use_overscan '
        'use_raytracing use_shadow_jitter_viewport use_shadows use_taa_reprojection use_volume_custom_range use_volumetric_shadows volumetric_end '
        'volumetric_light_clamp volumetric_ray_depth volumetric_sample_distribution volumetric_samples volumetric_shadow_samples volumetric_start '
        'volumetric_tile_size',
    'rays': 'backface_radiance_scale denoise_bilateral denoise_spatial denoise_temporal resolution_scale screen_trace_quality screen_trace_thickness '
        'trace_max_roughness use_backface_hit use_denoise',
    'render': 'anisotropic_filter border_max_x border_max_y border_min_x border_min_y compositor_denoise_device compositor_denoise_final_quality '
        'compositor_denoise_preview_quality compositor_device compositor_precision dither_intensity filepath film_transparent filter_size fps fps_base '
        'frame_map_new frame_map_old hair_subdiv hair_type line_thickness line_thickness_mode metadata_input motion_blur_position motion_blur_shutter ppm_base '
        'ppm_factor preview_pixel_size resolution_percentage resolution_x resolution_y save_output sequencer_gl_preview simplify_child_particles '
        'simplify_child_particles_render simplify_gpencil simplify_gpencil_antialiasing simplify_gpencil_modifier simplify_gpencil_onplay '
        'simplify_gpencil_shader_fx simplify_gpencil_tint simplify_gpencil_view_fill simplify_subdivision simplify_subdivision_render simplify_volumes '
        'stamp_background stamp_font_size stamp_foreground threads threads_mode use_auto_generate_texture_cache use_border use_compositing '
        'use_compositor_frames_cache use_crop_to_border use_file_extension use_high_quality_normals use_lock_interface use_overwrite use_persistent_data '
        'use_placeholder use_render_cache use_sequencer_override_scene_strip use_simplify_normals use_single_layer use_stamp_camera use_stamp_date '
        'use_stamp_filename use_stamp_frame use_stamp_frame_range use_stamp_hostname use_stamp_labels use_stamp_lens use_stamp_marker use_stamp_memory '
        'use_stamp_note use_stamp_render_time use_stamp_scene use_stamp_sequencer_strip use_stamp_time use_texture_cache views_format',
    'view': 'exposure gamma look use_curve_mapping use_white_balance view_transform white_balance_temperature white_balance_tint white_balance_whitepoint',
    'view_layer': 'active_aov_index active_lightgroup_index pass_alpha_threshold pass_cryptomatte_depth samples use_ao use_freestyle use_grease_pencil '
        'use_pass_ambient_occlusion use_pass_combined use_pass_cryptomatte_accurate use_pass_cryptomatte_asset use_pass_cryptomatte_material '
        'use_pass_cryptomatte_object use_pass_diffuse_color use_pass_diffuse_direct use_pass_diffuse_indirect use_pass_emit use_pass_environment '
        'use_pass_glossy_color use_pass_glossy_direct use_pass_glossy_indirect use_pass_grease_pencil use_pass_material_index use_pass_mist use_pass_normal '
        'use_pass_object_index use_pass_position use_pass_shadow use_pass_subsurface_color use_pass_subsurface_direct use_pass_subsurface_indirect '
        'use_pass_transmission_color use_pass_transmission_direct use_pass_transmission_indirect use_pass_uv use_pass_vector use_pass_z use_sky use_strand '
        'use_volumes',
    'view_layer_eevee': 'ambient_occlusion_distance denoising_pass_use_albedo_roughness_weighting denoising_store_passes use_pass_bloom use_pass_transparent '
        'use_pass_volume_direct',
    'material': 'alpha_threshold blend_method diffuse_color displacement_method line_color line_priority max_vertex_displacement metallic paint_active_slot '
        'paint_clone_slot pass_index preview_render_type refraction_depth roughness show_transparent_back specular_color specular_intensity '
        'surface_render_method thickness_mode use_backface_culling use_backface_culling_lightprobe_volume use_backface_culling_shadow use_nodes '
        'use_preview_world use_raytrace_refraction use_screen_refraction use_sss_translucency use_thickness_from_shadow use_transparency_overlap '
        'use_transparent_shadow volume_intersection_method',
    'image': 'alpha_mode display_aspect file_format generated_color generated_height generated_type generated_width resolution seam_margin source use_deinterlace '
        'use_generated_float use_half_precision use_view_as_render views_format',
    'sun': 'angle color cutoff_distance diffuse_factor energy exposure normalize shadow_buffer_clip_start shadow_cascade_count shadow_cascade_exponent '
        'shadow_cascade_fade shadow_cascade_max_distance shadow_jitter_overblur shadow_maximum_resolution shadow_soft_size specular_factor temperature '
        'transmission_factor type use_custom_distance use_nodes use_shadow use_shadow_jitter use_temperature volume_factor',
    'sun_object': 'parent active_material_index active_selection_set active_shape_key_index add_rest_position_attribute color delta_location delta_rotation_quaternion '
        'dimensions display_bounds_type display_type empty_display_size empty_display_type empty_image_depth empty_image_offset empty_image_side '
        'hide_probe_plane hide_probe_sphere hide_probe_volume hide_render hide_select hide_surface_pick hide_viewport instance_faces_scale instance_type '
        'is_holdout is_shadow_catcher location lock_location lock_rotation lock_rotation_w lock_rotations_4d lock_scale parent_bone_head_tail_factor '
        'parent_type parent_vertices pass_index rotation_axis_angle rotation_euler rotation_mode rotation_quaternion shadow_terminator_geometry_offset '
        'shadow_terminator_normal_offset shadow_terminator_shading_offset show_all_edges show_axis show_bounds show_empty_image_only_axis_aligned '
        'show_empty_image_orthographic show_empty_image_perspective show_in_front show_instancer_for_render show_instancer_for_viewport show_name '
        'show_only_shape_key show_texture_space show_transparent show_wire track_axis up_axis use_camera_lock_parent use_empty_image_alpha '
        'use_grease_pencil_lights use_instance_faces_scale use_instance_vertices_rotation use_mesh_mirror_x use_mesh_mirror_y use_mesh_mirror_z '
        'use_parent_final_indices use_shape_key_edit_mode use_simulation_cache visible_camera visible_diffuse visible_glossy visible_raycast visible_shadow '
        'visible_transmission visible_volume_scatter',
}.items()}


def _value_of(x): return [_value_of(v) for v in x] if hasattr(x, '__len__') and not isinstance(x, (str, set)) else round(x, 5) if isinstance(x, float) else x


def _not_default(thing, fresh, fine, who):
    """One line for every setting of `thing` that is neither at its default, as `fresh` has it, nor in `fine`."""
    out = []
    for p in thing.bl_rna.properties:
        k = p.identifier
        if p.is_readonly or k == 'rna_type' or k in fine or p.type in ('STRING', 'COLLECTION') or k in ('pixels', 'matrix_world', 'matrix_local', 'matrix_basis', 'matrix_parent_inverse'): continue
        now, was = getattr(thing, k), getattr(fresh, k, None)
        if p.type == 'POINTER':
            if now is not None and was is None: out.append(f'{who}: {p.name} is set to {getattr(now, "name", "something")}')
        elif _value_of(now) != _value_of(was): out.append(f'{who}: {p.name} is {_value_of(now)}, and the default is {_value_of(was)}')
    return out


def _settings(mats, scene, view_layer, lamps, suns):
    """The settings of the view, the view layer, the renderer, the materials, their pictures and the sun that are not at their default and
    that nothing is known to make harmless. FINE was measured: every setting was changed and the picture rendered (see the research note)."""
    import bpy
    new, out = [], []
    def fresh(data, *args):
        x = data.new(*args); new.append((data, x)); return x
    try:
        sc = fresh(bpy.data.scenes, 'look probe'); vl = sc.view_layers[0]
        for who, thing, other, key in (('Eevee', scene.eevee, sc.eevee, 'eevee'), ('ray tracing', scene.eevee.ray_tracing_options, sc.eevee.ray_tracing_options, 'rays'),
                                       ('render', scene.render, sc.render, 'render'), ('view', scene.view_settings, sc.view_settings, 'view'),
                                       ('view layer', view_layer, vl, 'view_layer'), ('view layer Eevee', view_layer.eevee, vl.eevee, 'view_layer_eevee')):
            out += _not_default(thing, other, FINE[key], who)
        if mats:
            plain = fresh(bpy.data.materials, 'look probe')
            for m in mats: out += _not_default(m, plain, FINE['material'], f'material {m.name}')
            pictures = {n.image for m in mats if m.node_tree for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image}
            for m in mats:
                for n in (m.node_tree.nodes if m.node_tree else ()):
                    if n.type == 'TEX_IMAGE' and n.image and n.interpolation in ('Cubic', 'Smart'): out.append(f'material {m.name}: its picture is sampled {n.interpolation}, which a .glb cannot say')
            if pictures:
                blank = fresh(bpy.data.images, 'look probe', 4, 4)
                for i in sorted(pictures, key=lambda i: i.name): out += _not_default(i, blank, FINE['image'], f'picture {i.name}')
        if suns:
            sun = fresh(bpy.data.lights, 'look probe', 'SUN'); holder = fresh(bpy.data.objects, 'look probe', sun)
            for o in suns:
                out += _not_default(o.data, sun, FINE['sun'], f'sun {o.name}') + _not_default(o, holder, FINE['sun_object'], f'sun {o.name}')
    finally:
        for data, x in reversed(new): data.remove(x)
    return out


def _shape(o, depsgraph, off):
    """Points and corner normals of an object as Blender draws it with the modifiers in `off` switched off."""
    def read(me): return [tuple(round(x, 4) for x in v.co) for v in me.vertices], [tuple(round(x, 3) for x in n.vector) for n in me.corner_normals], sum(q.loop_total - 2 for q in me.polygons)
    was = [(m, m.show_viewport) for m in off]
    try:
        for m in off: m.show_viewport = False
        depsgraph.update(); return _evaluated(o, depsgraph, read)
    finally:
        for m, v in was: m.show_viewport = v
        depsgraph.update()


def _modifiers(o, doc, nodes, depsgraph):
    """Modifiers other than the armature and the outline that change what is drawn, and that the .glb does not show to hold."""
    line = _modifier(o); line = line and line[0]
    rest = [m for m in getattr(o, 'modifiers', ()) if m.type != 'ARMATURE' and m != line and m.show_render and m.show_viewport]
    if not rest: return []
    hidden = [m for m in o.modifiers if m.type == 'ARMATURE' or m == line]
    plain, shaped = _shape(o, depsgraph, hidden + rest), _shape(o, depsgraph, hidden)
    if plain == shaped: return []
    if doc and nodes and plain[2] != shaped[2]:              # an export that applied them holds as many triangles, the outline's aside
        ink = _modifier(o); ink = ink[1].name if ink else None
        held = {sum(doc['accessors'][p['indices']]['count'] // 3 for p in doc['meshes'][doc['nodes'][i]['mesh']]['primitives']
                    if 'indices' in p and ('material' not in p or material_name(doc, p['material']) != ink)) for i in nodes}
        if held == {shaped[2]}: return []
    return [f'{o.name}: what the {", ".join(m.name for m in rest)} modifier does (its form or its normals) is in the .glb only if the export applied modifiers']


def _findings(objects, entries, mats, doc, paths, scene, depsgraph, casting):
    """In plain words, what is in the scene that the writer does not understand: an unknown case is a warning, never a wrong value with no word."""
    import bpy
    toon_ = [mats[e['name']] for e in entries if e['kind'] in ('toon', 'ink') and e['name'] in mats]
    if not toon_ and not any(_modifier(o) for o in objects): return []
    suns = [o for o, _ in _suns(scene, depsgraph)] if casting.get('cast') else []
    out = _settings(toon_, scene, bpy.context.view_layer, casting.get('lamps', ()), suns)
    by_name = {}
    for i, q in enumerate(paths):
        if 'mesh' in doc['nodes'][i]: by_name.setdefault(q[-1], []).append(i)
    for o in objects:
        if o.type == 'MESH' and any(s.material in toon_ for s in o.material_slots): out += _modifiers(o, doc, by_name.get(o.name, []), depsgraph)
    given = {o.name for o in objects}
    for name in sorted(set(by_name) - given):
        other = bpy.data.objects.get(name)
        if other is not None and (_modifier(other) or 'ink_shell' in getattr(other.data, 'attributes', {})): out.append(f'the .glb also draws {name}, which was not among the objects given: its outline is not in this file')
    return out


def _face_map():
    """face_map.py, which only blender-cel-shading holds: a material that has one was made by it."""
    import importlib
    return importlib.import_module('face_map')


def _face(got, doc, paths, worn):
    """The face_map field of an entry: the picture (write() puts it beside the look file and gives its file name), its numbers, and the two
    axes the sun is taken in, given in the axes of the node they turn with."""
    ax = got['axes']; turn = ax.matrix_world.to_3x3().normalized(); left, forward = turn.col[0], -turn.col[1]
    parent = ax.parent; name = None
    if parent is not None: name = ax.parent_bone if ax.parent_type == 'BONE' else parent.name
    on_bone = parent is not None and ax.parent_type == 'BONE'
    import bpy
    rigs = {o.name for o in bpy.data.objects if o.type == 'ARMATURE'}
    own = lambda q: next((x for x in reversed(q[:-1]) if x in rigs), None) == parent.name      # the nearest rig above: two have a head bone, and one may hang on the other
    node = next((q for q in paths if name and q[-1] == name and (not on_bone or own(q))), None) if doc else None
    if node is None:
        way = [_round3(_yup(v)) for v in (left, forward)]
    elif ax.parent_type == 'BONE':                          # a joint keeps the bone's own axes
        bone = parent.matrix_world @ parent.pose.bones[ax.parent_bone].matrix
        inv = bone.to_3x3().normalized().inverted(); way = [_round3(inv @ v) for v in (left, forward)]
    else:
        inv = parent.matrix_world.to_3x3().normalized().inverted(); way = [_round3(_yup(inv @ v)) for v in (left, forward)]
    uv = 0
    if doc:
        import bpy
        o = next((bpy.data.objects[n] for n in sorted(worn) if n in bpy.data.objects and got['uv'] in bpy.data.objects[n].data.uv_layers), None)
        if o: uv = o.data.uv_layers.find(got['uv'])
    bone = {'bone': name, 'skeleton': node[:node.index(parent.name) + 1]} if node and on_bone else {}      # node is then the bone's joint: an engine asks the skeleton for it
    return {'picture': got['image'].name, 'texcoord': uv, 'size': got['size'], 'noon': list(_face_map().NOON), 'node': node, **bone, 'left': way[0], 'forward': way[1]}


def build(objects, glb=None, baked=(), unit=1.0):
    """The look of these objects as the dictionary that write() saves. glb: the .glb they were exported to; with it the entries are those of
    the file's materials, with the parts that use them, and node paths are the file's.
    baked: names of objects whose scale the export put in the points, so that their line is as wide as Blender's and not as the node says.
    unit: metres in one Blender unit (the scene's unit scale), when the export converted the file to metres."""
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
            mat = mats.get(name)
            if mat is None and (tile := re.fullmatch(r'(.*)\.\d{4}', name)) and _tiled(mats.get(tile[1])): mat = mats[tile[1]]      # the exporter's name for one tile
            if mat is None: continue                        # not among the objects given: the validator says so
            e = _entry(mat, objects); e['name'] = name
            e['parts'] = [{'node': p, 'primitive': k} for i, p, k in where if i is not None and material_name(doc, i) == name]
            if e['kind'] == 'file' and 'why' not in e and len(leaving._graph(mat)) > 1:
                if any(leaving.arrives(doc['materials'][i]) == 'blank' for i, _, _ in where if i is not None and material_name(doc, i) == name): e['why'] = 'its nodes arrive in the .glb as plain white'
            entries.append(e)
    else:
        for name in sorted(mats):
            if _kind(mats[name]) == 'ink' and not any('ink_shell' in getattr(o.data, 'attributes', {}) and name in o.data.materials for o in objects): continue
            entries.append({**_entry(mats[name], objects), 'parts': []})
    frame, subframe = scene.frame_current, scene.frame_subframe      # the lights are read at the frame the clips start
    moved = frame != scene.frame_start
    if moved: scene.frame_set(scene.frame_start)
    try: lights, left, casting = _read_lights(entries, doc, paths, scene, depsgraph)
    finally:
        if moved: scene.frame_set(frame, subframe=subframe)
    outlines = []; index = {tuple(p): i for i, p in enumerate(paths)}; by_name = {}
    for i, q in enumerate(paths):
        if 'mesh' in doc['nodes'][i]: by_name.setdefault(q[-1], []).append(i)
    for o in objects:
        if doc:
            for i in by_name.get(o.name, ()):
                q = paths[i]
                line = _outline(o, scene, depsgraph, None if 'skin' in doc['nodes'][i] or o.name in baked else _blender_place(_node_world(doc, paths, index, i)))
                if not line: continue
                ink = line.pop('ink', None)
                if line.get('in_mesh') is False and any(material_name(doc, p['material']) == ink for p in doc['meshes'][doc['nodes'][i]['mesh']]['primitives'] if 'material' in p):
                    line['in_mesh'] = True                   # Apply Modifiers wrote the shell into the file: drawing it again would double it
                outlines.append({'node': q, **line})
        else:
            line = _outline(o, scene, depsgraph)
            if line: line.pop('ink', None); outlines.append({'node': _chain(o), **line})
    for e in entries:
        if 'face_map' in e: e['face_map'] = _face(e['face_map'], doc, paths, {p['node'][-1] for p in e['parts']} or {o.name for o in objects if any(s.material == mats.get(e['name']) for s in o.material_slots)})
    for e in entries: left.update(e.get('not_carried', ())); 'strength' in e and left.add('strength')
    for line in outlines:
        if 'width_m' in line: line['width_m'] = round(line['width_m'] * unit, 6)
    for line in outlines: left.update(line.get('not_carried', ()))
    names = {q[-1] for q in paths}
    given = set(objects)
    if any(c.type == 'CURVE' and c.parent in given and c.data.materials and c.data.materials[0] and c.data.materials[0].name.startswith('line ') and c.name not in names for c in bpy.data.objects): left.add('creases')
    w = scene.world
    if w and w.node_tree and any(n.type == 'VALTORGB' for n in w.node_tree.nodes): left.add('sky')
    suns = [o for o, _ in _suns(scene, depsgraph)] if casting else []
    lamps = [e for e in casting.get('lamps', ())]
    if any(_animated(m.node_tree) for m in mats.values()) or any(_animated(l) for l in lamps) or any(_animated(x) for s in suns for x in (s, s.data)) or any(_thickness_moves(o) for o in objects): left.add('animation')
    v, r = scene.view_settings, scene.render
    return {'format': FORMAT, 'version': LATEST if any(w in LATER for w in left) else VERSION, 'for': os.path.basename(glb) if glb else None,
            'view': {'transform': v.view_transform, 'look': v.look, 'exposure': round(v.exposure, 6), 'gamma': round(v.gamma, 6), 'display': scene.display_settings.display_device, 'working_space': space,
                     'curves': v.use_curve_mapping, 'white_balance': bool(getattr(v, 'use_white_balance', False))},
            'picture': {'width': r.resolution_x * r.resolution_percentage // 100, 'height': r.resolution_y * r.resolution_percentage // 100},
            'lights': lights, 'materials': entries, 'outlines': outlines, 'not_carried': sorted(left),
            'findings': _findings(objects, entries, mats, doc, paths, scene, depsgraph, casting)}


def _stem(path): return os.path.basename(path)[:-len('.look.json')] if path.endswith('.look.json') else os.path.splitext(os.path.basename(path))[0]


def picture_files(objects, path):
    """The pictures that write(objects, path) puts beside the look file, as paths."""
    images = {s.material['face_map_picture'] for o in objects if o.type == 'MESH' for s in o.material_slots if s.material and s.material.get('face_map_picture')}
    return [os.path.join(os.path.dirname(os.path.abspath(path)), f'{_stem(path)}.' + re.sub(r'\W+', '_', i.name) + '.png') for i in sorted(images, key=lambda i: i.name)]


def write(objects, path, glb=None, quiet=False, baked=(), unit=1.0):
    """Write the look of these objects to `path` and check it: returns report(path, glb) with 'path'. glb: the .glb beside it; left out, the
    file of the same name (fish.look.json: fish.glb) is read when it is there. A file at `path` is written over, whole or not at all."""
    if glb is None:
        stem = path[:-len('.look.json')] if path.endswith('.look.json') else os.path.splitext(path)[0]
        glb = next((stem + x for x in ('.glb', '.gltf') if os.path.isfile(stem + x)), None)
    d = build(objects, glb, baked, unit)
    pictures = {}
    for e in d['materials']:
        if 'face_map' not in e: continue
        import bpy
        img = bpy.data.images[e['face_map']['picture']]
        stem = _stem(path)
        safe = re.sub(r'\W+', '_', img.name); data = _face_map().engine_png(img); file, n = f'{stem}.{safe}.png', 1
        while pictures.get(file, data) != data: n += 1; file = f'{stem}.{safe}_{n}.png'                  # two names that differ only in signs
        e['face_map']['picture'] = file; pictures[file] = data
    text = json.dumps(d, indent=1, ensure_ascii=False, allow_nan=False) + '\n'
    part = path + '.part'
    if os.path.isfile(path):
        try: load(path)
        except ValueError: raise OSError(f'the look file could not be written to {path}: a file that is not a look file is there. Move it away, or choose another name')
    try:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(part, 'w', encoding='utf-8') as f: f.write(text)
        os.replace(part, path)
        for file, data in pictures.items():
            with open(os.path.join(os.path.dirname(os.path.abspath(path)), file), 'wb') as f: f.write(data)
    except OSError as e:
        if os.path.isfile(part): os.remove(part)
        raise OSError(f'the look file could not be written to {path}: {e.strerror or e}') from e
    r = report(path, glb); r['path'] = path; r['pictures'] = list(pictures)
    for file in pictures:
        if re.search(r'_\d+\.png$', file) and file[:file.rindex('_')] + '.png' in pictures:
            r['notes'].append(should(f'two face map pictures have one file name in all but signs, and one is written as {file}: picture_ends in the .glb does not fit it', 'Build that face map with a name of its own (face_map.build(head, name=...))'))
    finding.about(r['notes'], check='look.write')
    if not quiet: print(f'{path}: {len(r["materials"])} materials, {r["outlines"]} outlines'); finding.show(r['notes'], '  ')
    return r
