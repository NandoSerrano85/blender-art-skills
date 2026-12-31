"""The test kit shared by every tests/test_*.py file.

A test file registers cases and ends with main():

    from harness import case, expect, near, metric, flagged, reset, use, main
    use('blender-modeling')                      # put that skill's scripts on the path
    import build as b, mesh_check

    @case('a lathe closes its ends')
    def _():
        o = b.lathe('cup', [(0, 0), (.04, 0), (.04, .09), (0, .09)])
        rows, _ = mesh_check.check([o], quiet=True)
        expect(not flagged(rows[0][2], 'open'), 'a closed profile left open edges')

    main()

Run one file with `python tests/test_modeling.py` (Python with bpy) or `blender -b -P tests/test_modeling.py`, or all of them with
`python tests/run.py`. Options after the file name (after `--` under Blender): `-k words` runs only the cases whose name contains them,
`--fast` skips the cases marked slow.

Every case starts from an empty scene. A case passes when it returns, fails on any exception, and is skipped when it raises Skip or needs
something this machine lacks (needs='eevee' without a graphics context).
"""
import json, math, os, sys, time, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKILLS = os.path.join(ROOT, 'skills')
OUT = os.path.join(HERE, 'out')

_cases, _current = [], None


class Skip(Exception):
    """Raise inside a case when it cannot run here; say why."""


def use(*skills):
    for s in skills:
        p = os.path.join(SKILLS, s, 'scripts')
        if p not in sys.path: sys.path.insert(0, p)


def case(name, needs=(), slow=False):
    """needs: 'eevee' (a graphics context), 'pillow', 'three.js' (with Playwright), 'godot'. slow: left out by --fast."""
    def register(fn):
        _cases.append({'name': name, 'fn': fn, 'needs': {needs} if isinstance(needs, str) else set(needs), 'slow': slow})
        return fn
    return register


def expect(condition, message):
    if not condition: raise AssertionError(message)


def near(value, target, tolerance, what):
    expect(abs(value - target) <= tolerance, f'{what} is {value:.4g}, expected {target:.4g} within {tolerance:.4g}')


def between(value, low, high, what):
    expect(low <= value <= high, f'{what} is {value:.4g}, expected {low:.4g} to {high:.4g}')


def metric(name, value, better=None, unit=''):
    """Record a number on the scorecard. better: 'lower' or 'higher' tells run.py which way is an improvement; None means it should not move."""
    _current['metrics'][name] = {'value': round(float(value), 5), 'better': better, 'unit': unit}


def flagged(notes, *words):
    """True when one note contains every word. notes: a list of strings, or of (ok, text) pairs as review.measure returns."""
    for n in notes:
        ok, text = n if isinstance(n, tuple) else (False, n)
        if not ok and all(w.lower() in text.lower() for w in words): return True
    return False


_astray = []                                                # what a script gave back that no list of findings can hold


def watch():
    """Look at everything the skills' scripts return while the cases run: a note as plain text, or a finding that does not say which check it
    comes from, fails the case. A rule on the source (test_static.py) cannot see every way a list is filled. Needs Python 3.12, so it runs
    on Blender 5.1 and later."""
    mon = getattr(sys, 'monitoring', None)
    if mon is None: return False
    def look(v, where, public, depth=0):
        if isinstance(v, dict):
            for k, x in v.items(): look(x, where, public, depth + 1) if k != 'notes' or not isinstance(x, list) else notes(x, where, public)
        elif isinstance(v, (list, tuple)) and depth < 5:
            if isinstance(v, list) and any(hasattr(x, 'severity') for x in v): notes(v, where, public)
            else: [look(x, where, public, depth + 1) for x in v[:400] if isinstance(x, (list, tuple, dict)) or hasattr(x, 'severity')]
        elif hasattr(v, 'severity'): notes([v], where, public)
    def notes(fs, where, public):
        for f in fs:
            if not hasattr(f, 'severity'): _astray.append(f'{where} returns a note as plain text: {str(f)[:80]}')
            elif public and not f.check: _astray.append(f'{where} returns a finding that does not say which check found it: {f[:80]}')
    def left(code, _, value):
        if os.path.join('scripts', '') not in code.co_filename or not code.co_filename.startswith(SKILLS) or code.co_filename.endswith('finding.py'): return mon.DISABLE
        if isinstance(value, (list, tuple, dict)): look(value, f'{os.path.basename(code.co_filename)[:-3]}.{code.co_name}', code.co_name[0] not in '_<')
    mon.use_tool_id(4, 'findings'); mon.register_callback(4, mon.events.PY_RETURN, left); mon.set_events(4, mon.events.PY_RETURN); return True


def reset():
    """An empty scene with factory settings, so no case sees what another left behind."""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not bpy.context.scene.world: bpy.context.scene.world = bpy.data.worlds.new('World')
    return bpy.context.scene


def out(name):
    """A path under tests/out/<this file>/ for pictures and files a case writes."""
    d = os.path.join(OUT, _file()); os.makedirs(d, exist_ok=True)
    return os.path.join(d, name)


def pixels(path):
    """A saved picture as a float array (height, width, 4), top row first."""
    import bpy, numpy as np
    img = bpy.data.images.load(path); w, h = img.size
    img.colorspace_settings.name = 'Non-Color'            # the numbers as stored: a 16-bit file would otherwise be read as colour and made linear
    a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img)
    return a.reshape(h, w, 4)[::-1].copy()


def gltf_json(path):
    """The JSON of a .gltf or .glb file."""
    import json, struct
    with open(path, 'rb') as fh: d = fh.read()
    return json.loads(d[20:20 + struct.unpack('<I', d[12:16])[0]] if d[:4] == b'glTF' else d)


def gltf_allowed(message, doc, allow=('NODE_SKINNED_MESH_NON_ROOT',)):
    """Is this validator message one the tests let pass? Only a code in `allow`, and for NODE_SKINNED_MESH_NON_ROOT only at a node of
    this file that really is a skinned mesh (it has a mesh and a skin): the same code anywhere else is reported."""
    import re
    code = message.split(' ')[0]
    if code not in allow: return False
    if code != 'NODE_SKINNED_MESH_NON_ROOT': return True
    m = re.match(r'\S+ at /nodes/(\d+):', message); nodes = doc.get('nodes', [])
    return bool(m) and int(m[1]) < len(nodes) and 'mesh' in nodes[int(m[1])] and 'skin' in nodes[int(m[1])]


def gltf_problems(*paths, allow=('NODE_SKINNED_MESH_NON_ROOT',)):
    """Run the Khronos glTF validator on the files and return what it objects to: every error, and every warning that gltf_allowed does
    not let pass. [] means the files are sound glTF 2.0. It says nothing about how a file looks.
    Allowed by default: NODE_SKINNED_MESH_NON_ROOT, a warning on every rig Blender exports, because the mesh is a child of its armature;
    a reader ignores the mesh node's own transform, which rig_check.gltf_report covers by reporting scaled nodes. It is allowed by its
    code and only at the skinned mesh nodes of that file, so a new warning from a later exporter is not hidden behind it."""
    import json, shutil, subprocess
    here = os.path.dirname(os.path.abspath(__file__)); node = shutil.which('node')
    if not have('gltf-validator'): raise Skip('needs node and the Khronos glTF validator: npm install --no-save --prefix tests gltf-validator@2.0.0-dev.3.10')
    r = subprocess.run([node, os.path.join(here, 'validate_gltf.js'), *paths], capture_output=True, text=True, timeout=300)
    rows = [json.loads(l) for l in r.stdout.splitlines() if l.startswith('{')]
    if len(rows) != len(paths): raise RuntimeError(f'the validator answered for {len(rows)} of {len(paths)} files: {r.stderr[-400:]}')
    out = []
    for row in rows:
        try: doc = gltf_json(row['file'])
        except Exception: doc = {}
        out += [f'{os.path.basename(row["file"])}: {m}' for m in row['messages'] if not gltf_allowed(m, doc, allow)]
    return out


def have(what):
    if what == 'eevee': return os.environ.get('SKILLS_TEST_EEVEE', '1') != '0'
    if what == 'pillow':
        try: import PIL; return True
        except ImportError: return False
    if what == 'gltf-validator':
        import shutil
        return bool(shutil.which('node')) and os.path.isdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'node_modules', 'gltf-validator'))
    if what == 'three.js':                                  # three and Playwright with its Chromium: tests/view_gltf.js says how to install them
        import shutil, subprocess
        here = os.path.dirname(os.path.abspath(__file__)); node = shutil.which('node')
        return bool(node) and os.path.isdir(os.path.join(here, 'node_modules', 'three')) and subprocess.run([node, '-e', "require('playwright')"], cwd=here, capture_output=True).returncode == 0
    if what == 'godot': return bool(godot())
    return True


def godot():
    """The Godot 4 program: the one named by the GODOT environment variable, or `godot` or `godot4` on the path. None when there is none."""
    import shutil
    named = os.environ.get('GODOT')
    return named if named and os.path.isfile(named) else shutil.which('godot') or shutil.which('godot4')


def _file():
    return os.path.splitext(os.path.basename(sys.modules['__main__'].__file__))[0]


def _args():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    words = a[a.index('-k') + 1].lower() if '-k' in a and a.index('-k') + 1 < len(a) else ''
    return words, '--fast' in a


def main():
    global _current
    words, fast = _args(); results = []; uses_bpy = 'bpy' in sys.modules; uses_bpy and watch()
    for c in _cases:
        if words and words not in c['name'].lower(): continue
        _current = r = {'name': c['name'], 'status': 'pass', 'seconds': 0.0, 'message': '', 'metrics': {}}
        lacking = [n for n in c['needs'] if not have(n)]
        if lacking or (fast and c['slow']):
            r.update(status='skip', message='slow, left out by --fast' if not lacking else 'needs ' + ', '.join(lacking))
        else:
            t = time.time()
            try:
                if uses_bpy: reset()
                _astray.clear(); c['fn']()
                expect(not _astray, '; '.join(dict.fromkeys(_astray)))
            except Skip as e: r.update(status='skip', message=str(e))
            except Exception as e:
                r.update(status='fail', message=f'{type(e).__name__}: {e}')
                print(f'[test] FAIL {c["name"]}\n' + ''.join('[test]   ' + l + '\n' for l in traceback.format_exc(limit=-4).rstrip().splitlines()), end='', flush=True)
            r['seconds'] = round(time.time() - t, 2)
        if r['status'] != 'fail': print(f'[test] {r["status"]:4} {c["name"]}' + (f'  ({r["message"]})' if r['message'] else ''), flush=True)
        results.append(r)
    n = {s: sum(r['status'] == s for r in results) for s in ('pass', 'fail', 'skip')}
    version = ''
    if uses_bpy:
        import bpy; version = bpy.app.version_string
    os.makedirs(os.path.join(OUT, 'results'), exist_ok=True)
    with open(os.path.join(OUT, 'results', _file() + '.json'), 'w') as f:
        json.dump({'file': _file(), 'blender': version, 'python': sys.version.split()[0], 'cases': results}, f, indent=1)
    print(f'[test] {_file()}: {n["pass"]} passed, {n["fail"]} failed, {n["skip"]} skipped' + (f' on Blender {version}' if version else ''), flush=True)
    sys.exit(1 if n['fail'] else 0)
