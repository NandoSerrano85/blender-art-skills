"""blender-art-director/finding.py, the one form of every check's report: the text reads as it did, the severity and the fix travel with it, a
file or a sheet without a stamp is refused, and every script that runs as a command ends with an error while a must fix stands. The commands
are started here the way Blender's -P starts them: the script's own folder is not on the path."""
import copy, json, os, pickle, subprocess, sys
import bpy
import numpy as np
from harness import case, expect, main, out, use

SKILLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'skills')
use('blender-art-director', 'blender-modeling', 'blender-textures', 'blender-lighting-render', 'blender-cel-shading', 'blender-character-animation')
import build as b, finding, material_check, mesh_check, motion, review
from finding import must, note, should


def raises(kind, fn, words):
    try: fn()
    except kind as e: expect(words in str(e), f'{kind.__name__} says "{e}", not "{words}"'); return
    raise AssertionError(f'no {kind.__name__}: {words}')


def _box(name, flip=False, at=(0, 0, 0), size=1.0):
    me = bpy.data.meshes.new(name); x = size / 2; V = [(i, j, k) for i in (-x, x) for j in (-x, x) for k in (-x, x)]
    F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    if flip: F[0] = F[0][::-1]
    me.from_pydata(V, [], F); o = bpy.data.objects.new(name, me); o.location = at; bpy.context.scene.collection.objects.link(o); me.materials.append(bpy.data.materials.new(name)); return o


@case('a finding is the sentence itself: it prints, joins, compares and copies as text, and carries its parts')
def _():
    f = must('3 open edges', 'fill the hole', object='crate', check='mesh_check.check')
    expect(f == '3 open edges: fill the hole' and isinstance(f, str) and f'{f}!' == '3 open edges: fill the hole!' and 'open' in f, repr(f))
    expect((f.severity, f.seen, f.fix, f.object, f.check) == ('must fix', '3 open edges', 'fill the hole', 'crate', 'mesh_check.check'), str(f.record()))
    expect(should('The light is behind a wall', 'Move it') == 'The light is behind a wall. Move it' and note('no material') == 'no material', 'a fix that starts with a capital is a sentence of its own')
    for g in (copy.deepcopy(f), pickle.loads(pickle.dumps(f)), f.of('crate')): expect(g.severity == 'must fix' and g.fix == 'fill the hole', 'the parts are lost in a copy')
    expect(f.of('crate') == 'crate: 3 open edges: fill the hole' and list(dict.fromkeys([f, must('3 open edges', 'fill the hole')])) == [f], 'named, or listed once')


@case('fault: a note without a severity, and a severity that is not one of the three, are refused')
def _():
    raises(TypeError, lambda: finding.about([must('a'), 'plain text'], 'crate'), 'without a severity'); raises(ValueError, lambda: finding.Finding('urgent', 'a'), 'not a severity')


@case('what to fix first: must before should before note, whatever shape the checks answered in, and their order kept inside each')
def _():
    rows = ([('a', 12, [note('n1'), should('s1')]), ('b', 12, [must('m1')])], 24); loose = {'worst': 0.5, 'notes': [should('s2'), must('m2')]}
    expect(finding.first(rows, loose, [(True, 'in order'), (False, should('s3'))]) == ['m1', 'm2', 's1', 's2', 's3', 'n1'], str(finding.first(rows, loose))); expect(finding.must_fix(rows, loose) == ['m1', 'm2'] and finding.must_fix([]) == [], 'the ones that stop')


@case('check(json=...) writes the findings, worst first, with the stamp; read gives them back; a file without a stamp is refused')
def _():
    o = _box('crate', flip=True); path = out('findings.json'); rows, _ = mesh_check.check([o], quiet=True, json=path)
    d = json.load(open(path)); st = d['stamp']; expect(st['blender'] == bpy.app.version_string and st['engine'] == bpy.context.scene.render.engine and st['view transform'] and st['device'] and st['driver'] and st['date'].endswith('UTC'), str(st))
    first = d['findings'][0]; expect(first['severity'] == 'must fix' and first['object'] == 'crate' and first['check'] == 'mesh_check.check' and 'opposite ways' in first['seen'] and first['fix'] == 'recalculate normals', str(first))
    stamp, back = finding.read(path); expect(stamp == st and sorted(back) == sorted(rows[0][2]) and d['counts']['must fix'] == len(finding.must_fix(rows)) == 1, f'{back} / {rows}')
    del d['stamp']; json.dump(d, open(path, 'w')); raises(ValueError, lambda: finding.read(path), 'no stamp')


@case('fault: a sheet without a stamp says nothing of itself; a stamp changes no pixel, and only a PNG can hold it')
def _():
    a = np.random.default_rng(1).random((20, 30, 3)).astype(np.float32); path = out('plain.png'); review.save(a, path); expect(finding.marked(path) is None, 'a picture nobody stamped has a stamp')
    before = review.load(path); said = finding.mark(path); expect(finding.marked(path) == said and np.array_equal(before, review.load(path)), 'the stamp is not read back, or it changed the picture')
    txt = out('not.png'); open(txt, 'w').write('x' * 100); raises(ValueError, lambda: finding.mark(txt), 'not a PNG'); expect(finding.marked(txt) is None, 'not a PNG')


@case('the stamp names the processor when Cycles is set to a graphics card nobody chose, and the words of a caption stay inside its width')
def _():
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'GPU'
    try: kind = bpy.context.preferences.addons['cycles'].preferences.compute_device_type
    except KeyError: kind = 'NONE'
    expect(('processor' == finding.stamp()['device']) == (kind == 'NONE'), str(finding.stamp()))
    wide, narrow = finding.caption(finding.stamp(), 900), finding.caption(finding.stamp(), 260); expect(wide.shape[1] == 900 and narrow.shape[1] == 260 and narrow.shape[0] >= 2 * wide.shape[0], f'{wide.shape} {narrow.shape}')
    expect(narrow.max() > .7 and narrow[:, -4:].max() < .3, 'the words run off the edge')


def _run(script, make, *args):
    """The script as `blender -b file.blend -P script.py -- args` runs it: (exit code, output)."""
    body = f'import sys, bpy\nbpy.ops.wm.read_factory_settings(use_empty=True)\n{make}\nsys.argv = ["blender", "--"] + {list(args)!r}\np = {script!r}\nexec(compile(open(p, encoding="utf-8").read(), p, "exec"), {{"__name__": "__main__", "__file__": p}})'
    p = subprocess.run([sys.executable, '-c', body], capture_output=True, text=True, errors='replace', cwd=os.path.dirname(out('x'))); return p.returncode, p.stdout + p.stderr


FLIPPED = '''me = bpy.data.meshes.new("crate"); me.from_pydata([(0,0,0),(1,0,0),(1,1,0),(0,1,0),(2,0,0),(2,1,0)], [], [(0,1,2,3),(1,2,5,4)]); o = bpy.data.objects.new("crate", me); bpy.context.scene.collection.objects.link(o)
m = bpy.data.materials.new("lost"); me.materials.append(m); t = m.node_tree.nodes.new("ShaderNodeTexImage"); m.node_tree.links.new(t.outputs[0], m.node_tree.nodes["Principled BSDF"].inputs[0]); me.uv_layers.new()'''
SOUND = FLIPPED.replace('(1,2,5,4)', '(1,4,5,2)').split('; t = ')[0]
COMMANDS = {'blender-modeling/mesh_check': 'opposite ways', 'blender-character-modeling/mesh_check': 'opposite ways', 'blender-modeling/intake': 'opposite ways', 'blender-textures/material_check': 'no picture',
            'blender-character-animation/rig_check': 'no armature', 'blender-cel-shading/cel_check': 'view transform', 'blender-lighting-render/shot_check': 'no camera'}


@case('every check run as a command ends with exit code 1 while a must fix stands, writes the file asked for, and finds the scripts beside it', slow=True)
def _():
    have = {f'{s}/{f[:-3]}' for s in os.listdir(SKILLS) if os.path.isdir(os.path.join(SKILLS, s, 'scripts')) for f in os.listdir(os.path.join(SKILLS, s, 'scripts')) if f.endswith('.py') and 'finding.command(' in open(os.path.join(SKILLS, s, 'scripts', f), encoding='utf-8').read() and f != 'finding.py'}
    expect(have == set(COMMANDS), f'commands that this case does not try, or that are gone: {have ^ set(COMMANDS)}')
    for name, said in COMMANDS.items():
        s, f = name.split('/'); path = out(f'{s}_{f}.json'); os.path.exists(path) and os.remove(path)
        code, text = _run(os.path.join(SKILLS, s, 'scripts', f + '.py'), FLIPPED, '--json', path)
        expect(code == 1 and 'must be fixed' in text and said in text and 'Traceback' not in text, f'{name}: exit code {code}: {text[-600:]}'); expect(any(x.severity == 'must fix' and said in x for x in finding.read(path)[1]), f'{name}: the file does not hold it')


@case('a command with nothing that must be fixed ends without an error, and review.py makes its sheet as one', slow=True)
def _():
    for name in ('blender-modeling/mesh_check', 'blender-textures/material_check'):
        s, f = name.split('/'); code, text = _run(os.path.join(SKILLS, s, 'scripts', f + '.py'), SOUND); expect(code == 0 and 'Traceback' not in text and 'must be fixed' not in text, f'{name}: exit code {code}: {text[-600:]}')
    shot = SOUND + '\nc = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); bpy.context.scene.collection.objects.link(c); c.location = (1, .5, 6); s = bpy.context.scene; s.camera = c; s.render.engine = "CYCLES"; s.cycles.samples = 1; s.render.resolution_x, s.render.resolution_y = 64, 48'
    sheet, js = out('command.png'), out('command.json'); code, text = _run(os.path.join(SKILLS, 'blender-art-director', 'scripts', 'review.py'), shot, sheet, '--json', js)
    expect(code == 0 and finding.marked(sheet) and finding.read(js)[0]['engine'] == 'CYCLES' and 'Fix first:' in text, f'exit code {code}: {text[-600:]}')


def _glow(name, colour):
    m = bpy.data.materials.new(name); nt = m.node_tree; nt.nodes.clear(); e, o = nt.nodes.new('ShaderNodeEmission'), nt.nodes.new('ShaderNodeOutputMaterial'); e.inputs[0].default_value = (*colour, 1); nt.links.new(e.outputs[0], o.inputs[0]); return m


@case('the named views look from where they say, leave the scene as it was, and a second sheet can use the first one\'s cameras', slow=True)
def _():
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 4; sc.view_settings.view_transform = 'Standard'; sc.render.resolution_x, sc.render.resolution_y = 320, 200
    objs = [_box('body', size=1)]                           # red on its own left (+X), green in front (-Y), blue on top
    for name, at, col in (('left', (.6, 0, 0), (1, 0, 0)), ('front', (0, -.6, 0), (0, 1, 0)), ('top', (0, 0, .6), (0, 0, 1))): o = _box(name, at=at, size=.3); o.data.materials[0] = _glow(name, col); objs.append(o)
    own = bpy.data.objects.new('own', bpy.data.cameras.new('own')); sc.collection.objects.link(own); sc.camera = own
    objs[0].data.materials[0] = _glow('grey', (.2, .2, .2)); n = 80; before = (len(bpy.data.objects), len(bpy.data.cameras), sc.camera, sc.render.resolution_x, sc.render.resolution_y)
    path = review.views(out('views.png'), objs, cell=n, samples=4); a = review.load(path); said = finding.marked(path); head = 20
    expect(before == (len(bpy.data.objects), len(bpy.data.cameras), sc.camera, sc.render.resolution_x, sc.render.resolution_y) and sc.camera == own, 'the scene was changed'); expect(said['views'] == list(review.VIEWS) and a.shape[1] == 5 * n, f'{said}')
    def where(view, c):                                     # the middle of what is this colour in this view, 0 to 1 across and down
        k = list(review.VIEWS).index(view); p = a[head:head + n, k * n:(k + 1) * n, :3]; hit = (p[..., c] > .6) & (np.delete(p, c, 2).max(-1) < .3); ys, xs = np.where(hit); return (float(xs.mean()) / n, float(ys.mean()) / n) if len(xs) > 5 else None
    R, G, B = 0, 1, 2; got = {v: [where(v, c) for c in (R, G, B)] for v in review.VIEWS}
    expect(got['front'][R][0] > .6 and .4 < got['front'][G][0] < .6 and got['front'][B][1] < .4, f'front: its left is on the right of the picture, the front in the middle, the top up: {got["front"]}')
    expect(.4 < got['side'][R][0] < .6 and got['side'][G][0] < .4, f'side: from +X, the front points to the left: {got["side"]}'); expect(got['top'][R][0] > .6 and got['top'][G][1] > .6 and .4 < got['top'][B][0] < .6, f'top: the front points down: {got["top"]}')
    expect(all(got['three-quarter']), f'three-quarter shows all three: {got["three-quarter"]}'); expect(got['low'][R] and got['low'][G], f'low: {got["low"]}')
    small = objs[0].scale.copy(); [setattr(o, 'scale', (.5, .5, .5)) for o in objs]; bpy.context.view_layer.update()
    again = review.load(review.views(out('views2.png'), objs, cell=n, names=('front',), like=path, samples=4))[head:head + n, :n, :3]; fresh = review.load(review.views(out('views3.png'), objs, cell=n, names=('front',), samples=4))[head:head + n, :n, :3]
    def share(p): return float((np.abs(p - p[2, 2]).max(-1) > .05).mean())
    expect(share(again) < .45 * share(a[head:head + n, :n, :3]) and share(fresh) > 1.2 * share(again), f'the same cameras show that it shrank, new ones hide it: {share(again):.2f}, {share(fresh):.2f}, {share(a[head:head + n, :n, :3]):.2f}')
    raises(ValueError, lambda: review.views(out('v.png'), objs, names=('back',)), 'no view is named back'); plain = out('plain2.png'); review.save(np.zeros((8, 8, 3), np.float32), plain); raises(ValueError, lambda: review.views(out('v.png'), objs, like=plain), 'does not say what it framed')


@case('the contact sheet of an animation carries the stamp, inside the PNG and in words at its foot')
def _():
    from PIL import Image
    paths = []
    for i in range(3): paths.append(out(f'f{i}.png')); Image.new('RGBA', (40, 30), (200, 30 * i, 0, 255)).save(paths[-1])
    dst = motion.strip(paths, out('strip.png'), columns=3, width=120); im = Image.open(dst); expect(im.width == 360 and im.height > 90 + 15 and finding.marked(dst)['blender'] == bpy.app.version_string, f'{im.size} {finding.marked(dst)}')


if __name__ == '__main__':
    main()
