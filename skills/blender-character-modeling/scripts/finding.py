"""One form for everything a check reports: what was seen, how bad it is, what puts it right, on which object, and which check said so.

    import finding
    rows, _ = mesh_check.check(objs); notes = material_check.check(objs)
    for f in finding.first(rows, notes): print(f.severity, f.object, f)      # the order to work in: must fix, should fix, note
    finding.write('/tmp/shot.json', rows, notes)                              # with a stamp: which Blender, engine, device and view made it
    if finding.must_fix(rows, notes): ...                                     # something that breaks the picture or a later step

A finding is text: it prints, joins and compares as the sentence itself, so whatever read the notes before still does. Beside the text it has
.severity, .object, .seen, .fix and .check. The three severities, and the question that decides:

    must fix     the result is wrong whatever was meant, or a later step fails (a missing picture, faces turned both ways, a skin without weights)
    should fix   it works and looks worse than it should, or is likely to give trouble later
    note         right in some work and wrong in other, so a person decides (open edges: a sleeve has them, a box should not)

A check run as a command (blender -b scene.blend -P mesh_check.py -- --json out.json) ends with exit code 1 while a must fix stands, and 2
when the check itself, or writing the file, failed. A fault that is only sometimes one is never a must fix: it would stop sound work.

Two findings are equal when their sentences are, whatever their severity: a set, or dict.fromkeys, keeps the first of the two.
Each skill is installed by itself, so every skill with a check has a copy of this file; the source is in blender-art-director.
"""
import datetime, json, os, re, struct, sys, tempfile, traceback, zlib
try: import bpy
except ImportError: bpy = None                          # the findings are plain Python; only the stamp asks Blender
if bpy and bpy.app.version < (5, 0): raise RuntimeError(f'finding.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')

ORDER = ('must fix', 'should fix', 'note')


class Finding(str):
    """The sentence, with its parts. Made by must(), should() and note()."""
    def __new__(cls, severity, seen, fix='', object='', check=''):
        if severity not in ORDER: raise ValueError(f'"{severity}" is not a severity. There are three: {", ".join(ORDER)}')
        f = super().__new__(cls, seen + (('. ' if fix[0].isupper() else ': ') + fix if fix else ''))
        f.severity, f.seen, f.fix, f.object, f.check = severity, str(seen), fix, object, check
        return f

    def __reduce__(self): return (Finding, (self.severity, self.seen, self.fix, self.object, self.check))

    def of(self, name):
        """The same finding, said of a thing: 'name: ...', with the name as its object."""
        return Finding(self.severity, f'{name}: {self.seen}', self.fix, name, self.check)

    def record(self): return {'severity': self.severity, 'check': self.check, 'object': self.object, 'seen': self.seen, 'fix': self.fix, 'text': str(self)}


def must(seen, fix='', **k):
    """The result is wrong or a later step fails. `fix` follows a colon, or starts a sentence of its own when it begins with a capital."""
    return Finding('must fix', seen, fix, **k)


def should(seen, fix='', **k): return Finding('should fix', seen, fix, **k)


def note(seen, fix='', **k): return Finding('note', seen, fix, **k)


def named(name, *words):
    """Is one of these words a word of this name? 'eye' is in eye.L and LeftEye, not in eyebrow; 'face' is not in 'work surface'. The plural counts too."""
    own = re.findall('[a-z]+', re.sub('([a-z])([A-Z])', r'\1 \2', name).lower()); own += [x for w in own for x in re.findall('^(?:left|right)(.+)', w)]      # lefteye
    return any(w in own or w + 's' in own for w in words)


def heroes(objects):
    """{asset: its objects} of the objects marked as parts of a hero asset. obj['hero'] holds the look, obj['hero asset'] which asset it belongs to:
    two of them in one scene are two, each with a budget of its own."""
    out = {}
    for o in objects:
        if o.get('hero'): out.setdefault(str(o.get('hero asset', '')), []).append(o)
    return out


TARGETS = ('game', 'drawn', 'film')       # what a character is built for (blender-art-director, references/targets.md); the first is the usual one


def target(value):
    """value when it is a target, or None for none; anything else is refused."""
    if value is not None and value not in TARGETS: raise ValueError(f'target is one of {", ".join(TARGETS)}, not {value!r}')
    return value


# A character is what somebody said is one: a target stated (obj['hero target']), or the mark the kit leaves on what figure.Head and
# figure.body build (obj['kit figure']: 'head' or 'body'). Nothing is guessed from names: a cliff face with a cave mouth is a landscape.
def is_character(objects): return any(o.get('kit figure') or o.get('hero target') for o in objects)


def stated(objects, given=None):
    """(the target, findings): what is given, which must be one (ValueError), or else the one written on the objects. A word on an object that
    is no target, and two that differ, are findings, not errors: then there is no target."""
    if target(given): return given, []
    said = {}
    for o in objects:
        if o.get('hero target') is not None: said.setdefault(str(o['hero target']), o.name)
    notes = [should(f'{name} states a target that is none of {", ".join(TARGETS)}: {word!r}', 'Write one of them with hero.mark(parts, mode, target=...)', object=name) for word, name in said.items() if word not in TARGETS]
    good = sorted(w for w in said if w in TARGETS)
    if len(good) > 1: notes.append(should(f'the parts state different targets: {", ".join(good)}', 'Mark them all with one (hero.mark(parts, mode, target=...))'))
    return (good[0] if len(good) == 1 else None), notes


def aimed(objects):
    """The targets of the characters among these objects, as words for a stamp; 'not stated' for one the kit built that has none, [] where
    there is no character. One word when all agree, else 'name: target' for each asset or object."""
    said = {}
    for o in objects:
        if is_character([o]): said.setdefault(str(o.get('hero asset') or o.name), set()).update([str(o['hero target'])] if o.get('hero target') else [])
    words = {name: ', '.join(sorted(v)) or 'not stated' for name, v in said.items()}
    return sorted(set(words.values())) if len(set(words.values())) < 2 else [f'{name}: {word}' for name, word in sorted(words.items())]


def _rendered(sc):
    """The objects a render of this scene shows: not hidden from it, and in a collection that is neither excluded nor hidden from it."""
    view = bpy.context.view_layer if sc == bpy.context.scene else sc.view_layers[0]; out = {}

    def walk(c):
        if c.exclude or c.collection.hide_render: return
        out.update(dict.fromkeys(o for o in c.collection.objects if not o.hide_render)); [walk(x) for x in c.children]
    if view.layer_collection is None: return [o for o in sc.objects if not o.hide_render]      # a scene nothing has looked at yet
    walk(view.layer_collection)
    return _instanced(out)


def _instanced(objects):
    """The objects, and those an empty among them puts on the picture as an instance of their collection."""
    out = dict.fromkeys(objects); todo = list(out)
    while todo:
        o = todo.pop()
        if o.instance_type != 'COLLECTION' or not o.instance_collection: continue
        new = [x for x in o.instance_collection.all_objects if x not in out and not x.hide_render]; out.update(dict.fromkeys(new)); todo += new
    return list(out)


def about(findings, object='', check=''):
    """Say on which object and by which check these were found (what is already said stays). Refuses plain text: a note without a severity
    cannot be put in order, and would be lost in the file."""
    for f in findings:
        if not isinstance(f, Finding): raise TypeError(f'a note without a severity: "{str(f)[:80]}". Make it with finding.must, should or note')
        f.object, f.check = f.object or object, f.check or check
    return findings


def every(*results):
    """The findings in whatever the checks returned, in the order they come: lists of findings, rows of (name, count, notes), pairs of
    (in order or not, text) from review.measure, and dictionaries with 'notes'. Refuses plain text where a finding belongs: it has no
    severity, and leaving it out in silence would hide a warning."""
    out = []
    def refuse(t): raise TypeError(f'plain text where a finding belongs: "{str(t)[:80]}". Give it a severity (finding.must, should or note); of intake.clean pass the rows, not the list of what was done')
    def walk(r, named=False):                               # named: a plain word may stand here (the name in a row, a value in a dictionary)
        if isinstance(r, Finding): out.append(r)
        elif isinstance(r, str): named or refuse(r)
        elif isinstance(r, dict):
            for k, v in r.items():
                if k == 'notes' or not isinstance(v, (list, tuple, set)): walk(v, named=k != 'notes')
                else: [walk(x, named=True) for x in v]      # lists of bones, clips and the like
        elif isinstance(r, tuple):
            if len(r) == 2 and r[0] is False and not isinstance(r[1], Finding): refuse(r[1])
            if r and not named and all(isinstance(x, str) and not isinstance(x, Finding) for x in r): refuse(r[0])
            for x in r: walk(x, named=True)
        elif isinstance(r, (list, set)): [walk(x) for x in r]
    for r in results: walk(r)
    return out


def first(*results):
    """The findings in the order to work on them: must fix, should fix, note."""
    return sorted(every(*results), key=lambda f: ORDER.index(f.severity))


def must_fix(*results): return [f for f in every(*results) if f.severity == 'must fix']


def show(findings, indent='     '):
    """Print them, the worst first, each with its severity unless it is only a note."""
    for f in first(findings): print(f'{indent}- ' + (f'{f.severity.upper()}  ' if f.severity != 'note' else '') + f)


def done(findings, object, check, quiet=False, good='', indent='  '):
    """The last line of a check: name them (about), print them or the good news, and give them back."""
    about(findings, object, check)
    if not quiet: show(findings, indent) if findings else good and print(good)
    return findings


def _driver():
    """(what draws, its version), or None: Blender can say so only once something was drawn, by a window or an Eevee render."""
    try:
        import gpu
        return gpu.platform.renderer_get(), gpu.platform.version_get()
    except (ImportError, SystemError, AttributeError): return None


def _device(sc):
    """What does the work: the processor, a graphics card, or 'unknown' when nothing was drawn yet that would tell."""
    if sc.render.engine == 'CYCLES' and hasattr(sc, 'cycles'):
        if sc.cycles.device != 'GPU': return 'processor'
        try: p = bpy.context.preferences.addons['cycles'].preferences; return f'graphics card ({p.compute_device_type})' if p.has_active_device() else 'processor'
        except (KeyError, AttributeError): return 'processor'     # GPU with no card chosen, or none of that kind in the machine, renders on the processor
    d = _driver()
    if d is None: return 'unknown'
    return 'processor (software graphics)' if any(w in d[0].lower() for w in ('llvmpipe', 'lavapipe', 'softpipe', 'swiftshader', 'software')) else 'graphics card'


def stamp(scene=None, shown=None):
    """What a picture made now, or this list, is made by: two of them can only be compared by someone who knows. shown: the objects that are
    on the picture, when not all that the scene renders are; their targets are printed."""
    sc = scene or bpy.context.scene; r, v = sc.render, sc.view_settings; device, d = _device(sc), _driver()
    driver = 'none needed' if r.engine == 'CYCLES' and device == 'processor' else ', '.join(d) if d else 'not readable before something is drawn'
    out = {'blender': bpy.app.version_string, 'engine': r.engine, 'device': device, 'driver': driver, 'view transform': v.view_transform, 'look': v.look,
           'exposure': round(v.exposure, 3), 'date': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}
    there = _rendered(sc); aim = aimed(there if shown is None else [o for o in _instanced(shown) if o in there])
    if aim: out['target'] = ', '.join(aim)
    return out


MADE = ('blender', 'engine', 'device', 'view transform', 'look', 'exposure')         # what changes a picture


def apart(a, b):
    """In what two stamps differ, of the things that change a picture: ['engine: CYCLES, BLENDER_EEVEE']. [] when they can be compared."""
    return [f'{k}: {a.get(k)}, {b.get(k)}' for k in MADE if a.get(k) != b.get(k)]


def stamp_of(paths):
    """The stamp for a sheet made of finished pictures: the one inside them when they carry it (motion.frames and review put it there) and
    agree. Otherwise nobody can tell what made them: 'speaks of' says so, and the scene as it is now stands apart, under 'scene'. There is then
    no 'blender', 'engine' or other entry that a script could take for the pictures' own."""
    said = [marked(p) for p in paths]
    known = said and all(s and 'blender' in s for s in said)
    aims = list(dict.fromkeys(s['target'] for s in said if s and s.get('target')))                 # every picture's own, not the first one's
    if aims and any(s and not s.get('target') for s in said): aims += ['not stated'] * ('not stated' not in aims)
    aim = ', '.join(aims)
    if known and not any(apart(said[0], s) for s in said): return {**said[0], 'target': aim} if aim else said[0]
    why = 'the pictures were made in different ways' if known else 'the pictures do not say what made them'
    return {'speaks of': f'the scene when this sheet was made; {why}', 'scene': {**stamp(), **({'target': aim} if aim else {})}}


def _in_words(s):
    """The parts of a stamp as they are printed."""
    parts = [s['speaks of']] if s.get('speaks of') else []; s = s.get('scene', s)
    parts += [f'Blender {s["blender"]}', s['engine'] + ('' if s['device'] == 'unknown' else f' on the {s["device"]}')]
    if s['driver'] != 'none needed': parts.append(f'driver: {s["driver"]}')
    look = f', {s["look"]}' if s['look'] not in ('', 'None') else ''
    exposure = f', exposure {s["exposure"]:+g}' if s['exposure'] else ''
    aim = [f'target: {s["target"]}'] if s.get('target') else []
    return parts + [f'view {s["view transform"]}{look}{exposure}', *aim, s['date']]


def _lines(parts, wide, room):
    """The parts in lines no wider than room: broken between parts first, then between words, then inside a word."""
    lines = []
    for part in parts:
        if lines and wide(f'{lines[-1]}  |  {part}') <= room: lines[-1] += f'  |  {part}'; continue
        line = ''
        for word in part.split(' '):
            if line and wide(f'{line} {word}') > room: lines.append(line); line = ''
            line = f'{line} {word}' if line else word
            while wide(line) > room and len(line) > 1:
                k = len(line) - 1
                while k > 1 and wide(line[:k]) > room: k -= 1
                lines.append(line[:k]); line = line[k:]
        lines.append(line)
    return lines


def caption(text, width, size=13):
    """The words, light on dark, as a picture `width` pixels wide (rows x width x 3, 0 to 1): for the foot of a sheet or the head of a panel.
    text: a sentence, a list of parts, or a stamp. What is too long goes on to the next line. Needs no window and no Pillow."""
    import blf, imbuf
    import numpy as np
    blf.size(0, size); parts = _in_words(text) if isinstance(text, dict) else [text] if isinstance(text, str) else list(text)
    lines = _lines(parts, lambda t: blf.dimensions(0, t)[0], width - 12); row = round(size * 1.5); high = row * len(lines)
    ib = imbuf.new((width, high))
    with blf.bind_imbuf(0, ib):
        blf.color(0, 1, 1, 1, 1)
        for i, line in enumerate(lines):
            blf.position(0, 6, high - row * (i + 1) + round(size * .4), 0); blf.draw_buffer(0, line)
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'caption.png'); imbuf.write(ib, filepath=path); img = bpy.data.images.load(path)
        img.colorspace_settings.name = 'Non-Color'; a = np.empty(width * high * 4, np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img)
    return .12 + .8 * np.clip(a.reshape(high, width, 4)[::-1, :, :3], 0, 1)


def write(path, *results, scene=None, said=None):
    """The findings, worst first, and the stamp, as JSON beside the render or the sheet. said: the stamp of the picture they speak of, when it
    is not the scene (stamp_of). Returns the path."""
    path = os.path.abspath(path); os.makedirs(os.path.dirname(path), exist_ok=True); fs = first(*results)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump({'stamp': said or stamp(scene), 'counts': {s: sum(x.severity == s for x in fs) for s in ORDER}, 'findings': [x.record() for x in fs]}, f, indent=1, ensure_ascii=False)
    return path


def read(path):
    """(stamp, findings) of a file made by write()."""
    with open(path, encoding='utf-8') as f: d = json.load(f)
    if not d.get('stamp'): raise ValueError(f'{path} has no stamp: nobody can say which Blender or engine it speaks of')
    return d['stamp'], [Finding(x['severity'], x['seen'], x['fix'], x['object'], x['check']) for x in d['findings']]


def _chunks(f):
    """(kind, body, start, end) of every block of an open PNG. Only text blocks are read: a print-size picture has thousands of others."""
    f.seek(0); at = 8
    if f.read(8) != b'\x89PNG\r\n\x1a\n': return
    while len(head := f.read(8)) == 8:
        n, kind = struct.unpack('>I4s', head); body = f.read(n) if kind == b'iTXt' else b''
        yield kind, body, at, at + 12 + n
        at += 12 + n; f.seek(at)


def _ours(kind, body): return kind == b'iTXt' and body.startswith(b'blender-art-skills\0')


def mark(path, said=None):
    """Put the stamp inside a PNG as text (no pixel changes). A stamp that is there already is replaced; what it said beyond the new one (the
    frame of review.views) is kept. Returns the stamp."""
    with open(path, 'rb') as f: b, places = f.read(), [(kind, _ours(kind, body), start, end) for kind, body, start, end in _chunks(f)]
    if not places: raise ValueError(f'{path} is not a PNG: only a PNG can carry the stamp')
    said = said or stamp(); whole = 'blender' in said or 'scene' in said                    # a stamp of its own, or a word to add to the one that is there
    more = {k: v for k, v in (marked(path) or {}).items() if not (whole and k in (*MADE, 'driver', 'date', 'speaks of', 'scene', 'target'))}
    said = {**more, **said}
    text = b'iTXt' + b'blender-art-skills\0\0\0\0\0' + json.dumps(said).encode('utf-8'); new = struct.pack('>I', len(text) - 4) + text + struct.pack('>I', zlib.crc32(text))
    view = memoryview(b); out = [view[:8]]
    for kind, ours, start, end in places:
        if not ours: out.append(view[start:end])
        if kind == b'IHDR': out.append(new)
    with open(path, 'wb') as f: f.writelines(out)
    return said


def marked(path):
    """The stamp inside a PNG, or None when it has none."""
    with open(path, 'rb') as f: return next((json.loads(body.split(b'\0', 5)[5].decode('utf-8')) for kind, body, _, _ in _chunks(f) if _ours(kind, body)), None)


def arguments():
    """(what was given after --, the path after --json or None) for a script that runs as a command. --json without a path ends it with exit code 2."""
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if '--json' not in args: return args, None
    k = args.index('--json')
    if k + 1 == len(args): print('--json needs the path of the file to write'); sys.stdout.flush(); sys.exit(2)
    return args[:k] + args[k + 2:], args[k + 1]


def saved(path, *results):
    """write(), for a command: a file that cannot be written is said, not raised, so that it does not hide the result. True when it is there."""
    try: print('written:', write(path, *results)); return True
    except OSError as e: print(f'the findings could not be written to {path}: {e}'); return False


def run(work):
    """Do the work of a command. Blender ends with exit code 0 after a Python error in a script, so an error is printed and ends it with 2."""
    try: return work()
    except Exception: traceback.print_exc(); print('The check itself failed: nothing is known about the scene'); sys.stdout.flush(); sys.exit(2)


def asked(word):
    """True when this word was given after  --  on the command line (--closed)."""
    return word in arguments()[0]


def command(*checks):
    """Run these checks as a program: print, write the file asked for with  -- --json out.json, and leave with exit code 1 while a must fix
    stands, or 2 when a check failed or the file could not be written. With nothing to fix it returns, so that a script named after this one
    on the command line still runs."""
    path = arguments()[1]; results = run(lambda: [c() for c in checks]); bad = must_fix(*results); there = saved(path, *results) if path else True
    if bad: print(f'{len(bad)} must be fixed')
    sys.stdout.flush()
    if bad or not there: sys.exit(1 if bad else 2)
    return results
