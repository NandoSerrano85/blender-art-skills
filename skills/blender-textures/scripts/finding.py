"""One form for everything a check reports: what was seen, how bad it is, what puts it right, on which object, and which check said so.

    import finding
    rows, _ = mesh_check.check(objs); notes = material_check.check(objs)
    for f in finding.first(rows, notes): print(f.severity, f.object, f)      # the order to work in: must fix, should fix, note
    finding.write('/tmp/shot.json', rows, notes)                              # with a stamp: which Blender, engine, device and view made it
    if finding.must_fix(rows, notes): ...                                     # something that breaks the picture or a later step

A finding is text: it prints, joins and compares as the sentence itself, so whatever read the notes before still does. Beside the text it has
.severity, .object, .seen, .fix and .check. The three severities, and the question that decides:

    must fix     the result is wrong, or a later step fails (a hole in a solid, a missing picture, a joint without weights)
    should fix   it works and looks worse than it should, or is likely to give trouble later
    note         worth knowing; right in some cases and wrong in others, so a person decides

A check run as a command (blender -b scene.blend -P mesh_check.py -- --json out.json) ends with exit code 1 while a must fix stands.
Each skill is installed by itself, so every skill with a check has a copy of this file; the source is in blender-art-director.
"""
import datetime, json, os, struct, sys, zlib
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


def about(findings, object='', check=''):
    """Say on which object and by which check these were found (what is already said stays). Refuses plain text: a note without a severity
    cannot be put in order, and would be lost in the file."""
    for f in findings:
        if not isinstance(f, Finding): raise TypeError(f'a note without a severity: "{str(f)[:80]}". Make it with finding.must, should or note')
        f.object, f.check = f.object or object, f.check or check
    return findings


def every(*results):
    """The findings in whatever the checks returned: lists, rows of (name, count, notes), dictionaries. In the order they come."""
    out = []
    for r in results:
        if isinstance(r, Finding): out.append(r)
        elif isinstance(r, dict): out += every(*r.values())
        elif isinstance(r, (list, tuple, set)): out += every(*r)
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


def stamp(scene=None):
    """What made this picture or this list: two of them can only be compared by someone who knows. The driver can be read only where Blender
    has opened a graphics context, so without a window it says so."""
    sc = scene or bpy.context.scene; r, v = sc.render, sc.view_settings; device = 'graphics card'; driver = 'not readable without a window'
    if r.engine == 'CYCLES' and hasattr(sc, 'cycles'):
        try: kind = bpy.context.preferences.addons['cycles'].preferences.compute_device_type
        except (KeyError, AttributeError): kind = 'NONE'
        device = f'graphics card ({kind})' if sc.cycles.device == 'GPU' and kind != 'NONE' else 'processor'     # GPU with no card chosen renders on the processor
        if device == 'processor': driver = 'none needed'
    if driver.startswith('not'):
        try:
            import gpu
            driver = f'{gpu.platform.renderer_get()}, {gpu.platform.version_get()}'
        except (ImportError, SystemError, AttributeError): pass
    return {'blender': bpy.app.version_string, 'engine': r.engine, 'device': device, 'driver': driver, 'view transform': v.view_transform, 'look': v.look,
            'exposure': round(v.exposure, 3), 'date': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}


def caption(text, width, size=13):
    """The words, light on dark, as a picture `width` pixels wide (rows x width x 3, 0 to 1): for the foot of a sheet or the head of a panel.
    text: a sentence, a list of parts (a line is broken only between parts), or a stamp. Needs no window and no Pillow."""
    import blf, imbuf, tempfile
    import numpy as np
    if isinstance(text, dict): text = [f'Blender {text["blender"]}', f'{text["engine"]} on the {text["device"]}', *([] if text['driver'] == 'none needed' else [f'driver: {text["driver"]}']), f'view {text["view transform"]}' + (f', {text["look"]}' if text['look'] not in ('', 'None') else '') + (f', exposure {text["exposure"]:+g}' if text['exposure'] else ''), text['date']]
    blf.size(0, size); lines = ['']
    for part in ([text] if isinstance(text, str) else text):
        longer = f'{lines[-1]}  |  {part}' if lines[-1] else part
        if lines[-1] and blf.dimensions(0, longer)[0] > width - 12: lines.append(part)
        else: lines[-1] = longer
    row = round(size * 1.5); ib = imbuf.new((width, row * len(lines))); path = os.path.join(tempfile.mkdtemp(), 'caption.png')
    with blf.bind_imbuf(0, ib):
        blf.color(0, 1, 1, 1, 1)
        for i, l in enumerate(lines): blf.position(0, 6, row * (len(lines) - 1 - i) + round(size * .4), 0); blf.draw_buffer(0, l)
    imbuf.write(ib, filepath=path); img = bpy.data.images.load(path); img.colorspace_settings.name = 'Non-Color'
    a = np.empty(width * row * len(lines) * 4, np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img); a = a.reshape(-1, width, 4)[::-1]
    return .12 + .8 * np.clip(a[..., :3], 0, 1)


def write(path, *results, scene=None):
    """The findings, worst first, and the stamp, as JSON beside the render or the sheet. Returns the path."""
    path = os.path.abspath(path); os.makedirs(os.path.dirname(path), exist_ok=True); fs = first(*results)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump({'stamp': stamp(scene), 'counts': {s: sum(x.severity == s for x in fs) for s in ORDER}, 'findings': [x.record() for x in fs]}, f, indent=1, ensure_ascii=False)
    return path


def read(path):
    """(stamp, findings) of a file made by write()."""
    with open(path, encoding='utf-8') as f: d = json.load(f)
    if not d.get('stamp'): raise ValueError(f'{path} has no stamp: nobody can say which Blender or engine it speaks of')
    return d['stamp'], [Finding(x['severity'], x['seen'], x['fix'], x['object'], x['check']) for x in d['findings']]


def mark(path, said=None):
    """Put the stamp inside a PNG as text (no pixel changes). Returns the stamp."""
    said = said or stamp()
    with open(path, 'rb') as f: b = f.read()
    if b[:8] != b'\x89PNG\r\n\x1a\n': raise ValueError(f'{path} is not a PNG: only a PNG can carry the stamp')
    body = b'iTXt' + b'blender-art-skills\0\0\0\0\0' + json.dumps(said).encode('utf-8'); end = 8 + 25                     # after the signature and the header block
    with open(path, 'wb') as f: f.write(b[:end] + struct.pack('>I', len(body) - 4) + body + struct.pack('>I', zlib.crc32(body)) + b[end:])
    return said


def marked(path):
    """The stamp inside a PNG, or None when it has none."""
    with open(path, 'rb') as f: b = f.read()
    at = 8
    while b[:8] == b'\x89PNG\r\n\x1a\n' and at + 12 <= len(b):
        n = struct.unpack('>I', b[at:at + 4])[0]; kind, body = b[at + 4:at + 8], b[at + 8:at + 8 + n]; at += 12 + n
        if kind == b'iTXt' and body.startswith(b'blender-art-skills\0'): return json.loads(body.split(b'\0', 5)[5].decode('utf-8'))
    return None


def command(*checks):
    """Run these checks as a program: print, write the file asked for with  -- --json out.json, and leave with exit code 1 while a must fix
    stands. With nothing to fix it returns, so that a script named after this one on the command line still runs."""
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []; results = [c() for c in checks]; bad = must_fix(*results)
    if '--json' in args:
        k = args.index('--json') + 1
        if k == len(args): raise SystemExit('--json needs the path of the file to write')
        print('written:', write(args[k], *results))
    if bad: print(f'{len(bad)} must be fixed'); sys.stdout.flush(); sys.exit(1)
    return results
