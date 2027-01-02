"""blender-art-director/finding.py, the one form of every check's report: the text reads as it did, the severity and the fix travel with it, a
file or a sheet without a stamp is refused, and every script that runs as a command ends with an error while a must fix stands. The commands
are started here the way Blender's -P starts them: the script's own folder is not on the path."""
SECONDS = 30
import contextlib, copy, glob, io, json, math, os, pickle, subprocess, sys, tempfile
import bpy
import numpy as np
from mathutils import Vector
from harness import case, expect, main, out, use

SKILLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'skills')
use('blender-art-director', 'blender-modeling', 'blender-textures', 'blender-lighting-render', 'blender-cel-shading', 'blender-character-animation')
import build as b, finding, intake, material_check, mesh_check, motion, review, rig_check, shot_check, uv_bake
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
COMMANDS = {'blender-modeling/mesh_check': 'opposite ways', 'blender-character-modeling/mesh_check': 'opposite ways', 'blender-modeling/intake': 'opposite ways', 'blender-textures/mesh_check': 'opposite ways', 'blender-textures/material_check': 'no picture',
            'blender-character-animation/rig_check': 'no armature', 'blender-cel-shading/cel_check': 'view transform', 'blender-lighting-render/shot_check': 'no camera', 'blender-art-director/hero': 'no picture for', 'blender-nature/nature_check': 'stand in the air', 'blender-environments/environment_check': 'under the ground',
            'blender-export/rig_check': 'no armature', 'blender-export/export': 'plain white',
            'blender-presentation/show_check': 'should have 3 frames', 'blender-particles/particle_check': 'the bake of', 'blender-architecture/house_check': 'sheet with no thickness', 'blender-architecture/kit_check': 'off the grid'}
LOOSE = '\nsys.path.insert(0, %r); import tree; t = tree.grow("birch", height=4, detail=.05); t.leaves.location.x += 1' % os.path.join(SKILLS, 'blender-nature', 'scripts')       # a tree whose leaves hang beside it
BURIED = '\nsys.path.insert(0, %r); import scene; g = scene.ground(40); c = bpy.data.objects.new("eye", bpy.data.cameras.new("eye")); bpy.context.scene.collection.objects.link(c); c.location = (0, -14, -3); bpy.context.scene.camera = c' % os.path.join(SKILLS, 'blender-environments', 'scripts')

SHORT_BAKE = '''
me = bpy.data.meshes.new("sky"); me.from_pydata([(0,0,3),(1,0,3),(1,1,3),(0,1,3)], [], [(0,1,2,3)]); o = bpy.data.objects.new("sky", me); bpy.context.scene.collection.objects.link(o)
o.modifiers.new("p", "PARTICLE_SYSTEM"); st = o.particle_systems[0].settings; st.count, st.frame_end, st.lifetime = 20, 40, 60; bpy.context.scene.frame_end = 10; bpy.ops.ptcache.bake_all(bake=True); bpy.context.scene.frame_end = 40'''

SHIFTED = '\nsys.path.insert(0, %r); import kit; o = kit.make("wall"); o.location = kit.position(0, 0, 0); o.location.x += .001' % os.path.join(SKILLS, 'blender-architecture', 'scripts')       # a piece a millimetre off its grid point


def _short_turn():
    d = out('short_turn'); os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, 'turntable.json'), 'w', encoding='utf-8') as f: f.write('{"frames": 3, "files": [], "angles": [], "lamps": [], "box": [], "blown": []}')
    return d


@case('every check run as a command ends with exit code 1 while a must fix stands, writes the file asked for, and finds the scripts beside it', slow=True)
def _():
    have = {f'{s}/{f[:-3]}' for s in os.listdir(SKILLS) if os.path.isdir(os.path.join(SKILLS, s, 'scripts')) for f in os.listdir(os.path.join(SKILLS, s, 'scripts')) if f.endswith('.py') and 'finding.command(' in open(os.path.join(SKILLS, s, 'scripts', f), encoding='utf-8').read() and f != 'finding.py'}
    expect(have == set(COMMANDS), f'commands that this case does not try, or that are gone: {have ^ set(COMMANDS)}')
    for name, said in COMMANDS.items():
        s, f = name.split('/'); path = out(f'{s}_{f}.json'); os.path.exists(path) and os.remove(path)
        more = [_short_turn()] if f == 'show_check' else []          # it reads files: the folder of a turntable that lost its frames
        code, text = _run(os.path.join(SKILLS, s, 'scripts', f + '.py'), FLIPPED + {'hero': '\no["hero"] = "pbr_ultra"', 'particle_check': SHORT_BAKE, 'nature_check': LOOSE, 'environment_check': BURIED, 'house_check': '\no["house"] = "walls"', 'kit_check': SHIFTED}.get(f, ''), *more, '--json', path)
        expect(code == 1 and 'must be fixed' in text and said in text and 'Traceback' not in text, f'{name}: exit code {code}: {text[-600:]}'); expect(any(x.severity == 'must fix' and said in x for x in finding.read(path)[1]), f'{name}: the file does not hold it')


@case('a command with nothing that must be fixed ends without an error, and review.py makes its sheet as one', slow=True)
def _():
    for name in ('blender-modeling/mesh_check', 'blender-textures/material_check', 'blender-particles/particle_check'):
        s, f = name.split('/'); path = out(f'{s}_{f}_sound.json'); os.path.exists(path) and os.remove(path); code, text = _run(os.path.join(SKILLS, s, 'scripts', f + '.py'), SOUND, '--json', path); expect(os.path.exists(path), f'{name}: no file written'); expect(code == 0 and 'Traceback' not in text and 'must be fixed' not in text, f'{name}: exit code {code}: {text[-600:]}')
    shot = SOUND + '\nc = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); bpy.context.scene.collection.objects.link(c); c.location = (1, .5, 6); s = bpy.context.scene; s.camera = c; s.render.engine = "CYCLES"; s.cycles.samples = 1; s.render.resolution_x, s.render.resolution_y = 64, 48; l = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); s.collection.objects.link(l); l.data.energy = 3'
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
    path = review.views(out('views.png'), objs, cell=n, samples=4); a = review.load(path); said = finding.marked(path); head = len(finding.caption('front', n)) * 2          # two lines: three-quarter does not fit in one here
    expect(before == (len(bpy.data.objects), len(bpy.data.cameras), sc.camera, sc.render.resolution_x, sc.render.resolution_y) and sc.camera == own, 'the scene was changed'); expect(said['views'] == list(review.VIEWS) and a.shape[1] == 5 * n, f'{said}')
    def where(view, c):                                     # the middle of what is this colour in this view, 0 to 1 across and down
        k = list(review.VIEWS).index(view); p = a[head:head + n, k * n:(k + 1) * n, :3]; hit = (p[..., c] > .6) & (np.delete(p, c, 2).max(-1) < .3); ys, xs = np.where(hit); return (float(xs.mean()) / n, float(ys.mean()) / n) if len(xs) > 5 else None
    R, G, B = 0, 1, 2; got = {v: [where(v, c) for c in (R, G, B)] for v in review.VIEWS}
    expect(got['front'][R][0] > .6 and .4 < got['front'][G][0] < .6 and got['front'][B][1] < .4, f'front: its left is on the right of the picture, the front in the middle, the top up: {got["front"]}')
    expect(.4 < got['side'][R][0] < .6 and got['side'][G][0] < .4, f'side: from +X, the front points to the left: {got["side"]}'); expect(got['top'][R][0] > .6 and got['top'][G][1] > .6 and .4 < got['top'][B][0] < .6, f'top: the front points down: {got["top"]}')
    expect(all(got['three-quarter']), f'three-quarter shows all three: {got["three-quarter"]}'); expect(got['low'][R] and got['low'][G], f'low: {got["low"]}')
    small = objs[0].scale.copy(); [setattr(o, 'scale', (.5, .5, .5)) for o in objs]; bpy.context.view_layer.update()
    again = review.load(review.views(out('views2.png'), objs, cell=n, names=('front',), like=path, samples=4))[head // 2:head // 2 + n, :n, :3]; fresh = review.load(review.views(out('views3.png'), objs, cell=n, names=('front',), samples=4))[head // 2:head // 2 + n, :n, :3]
    def share(p): return float((np.abs(p - p[2, 2]).max(-1) > .05).mean())
    expect(share(again) < .45 * share(a[head:head + n, :n, :3]) and share(fresh) > 1.2 * share(again), f'the same cameras show that it shrank, new ones hide it: {share(again):.2f}, {share(fresh):.2f}, {share(a[head:head + n, :n, :3]):.2f}')
    raises(ValueError, lambda: review.views(out('v.png'), objs, names=('back',)), 'no view is named back'); plain = out('plain2.png'); review.save(np.zeros((8, 8, 3), np.float32), plain); raises(ValueError, lambda: review.views(out('v.png'), objs, like=plain), 'does not say what it framed')


@case('the contact sheet of an animation carries the stamp, inside the PNG and in words at its foot')
def _():
    from PIL import Image
    paths = []
    for i in range(3): paths.append(out(f'f{i}.png')); Image.new('RGBA', (40, 30), (200, 30 * i, 0, 255)).save(paths[-1])
    dst = motion.strip(paths, out('strip.png'), columns=3, width=120); im = Image.open(dst); expect(im.width == 360 and im.height > 90 + 15 and finding.marked(dst)['scene']['blender'] == bpy.app.version_string, f'{im.size} {finding.marked(dst)}')


# ------------------------------------------------------------------ after the review of pull request 54

def _said(fn):
    """What fn prints."""
    f = io.StringIO()
    with contextlib.redirect_stdout(f): fn()
    return f.getvalue()


def _musts(*results): return [str(f) for f in finding.must_fix(*results)]


def _look(at=(0, -6, 1), to=(0, 0, .5), lens=50):
    sc = bpy.context.scene; c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(c); c.location = at; c.data.lens = lens
    c.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); sc.camera = c; bpy.context.view_layer.update(); return c


@case('fault: plain text where a finding belongs is refused, not left out in silence; names and values beside the findings are not')
def _():
    for wrong in ('some text', ['some text'], ('some text',), {'notes': ['some text']}, [('crate', 12, ['some text'])], [(False, 'some text')], (['applied the scale'], [('crate', [must('x')])])): raises(TypeError, lambda: finding.every(wrong), 'plain text where a finding belongs')
    right = [('crate', 12, [must('x')]), (True, 'in order'), {'notes': [note('y')], 'worst bone': 'arm.L', 'clips': ['walk'], 'pairs': [('a', 'b')], 'inner': {'notes': [should('z')], 'path': '/tmp/a'}}]
    expect(finding.every(right, None, 3, ()) == ['x', 'y', 'z'], str(finding.every(right)))


@case('fault: intake.clean says that it left an animated thing alone, on the screen and as a finding')
def _():
    o = _box('door'); o.scale = (2, 2, 2); o.keyframe_insert('location', frame=1); bpy.context.view_layer.update(); got = []
    text = _said(lambda: got.append(intake.clean([o]))); rows = got[0][1]; f = [x for x in finding.every(rows) if 'animated or read from a cache' in x]
    expect('door is animated or read from a cache' in text, f'nobody is told why the scale was not applied: {text}'); expect(len(f) == 1 and f[0].severity == 'should fix' and f[0].object == 'door' and 'export again' in f[0].fix, str(rows))


def _tube(gap=0.0, merge=True, n=24, name='shirt', flare=1.0):
    """Half a tube, open at both ends, that a Mirror modifier completes: a sleeve or a shirt."""
    V = [(gap + r * math.sin(math.pi * i / n), -r * math.cos(math.pi * i / n), z) for z, r in ((0, .3), (.7, .3 * flare)) for i in range(n + 1)]; F = [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)]
    o = b.add(name, V, F); m = o.modifiers.new('Mirror', 'MIRROR'); m.use_mirror_merge = merge; o.data.materials.append(bpy.data.materials.new(name)); bpy.context.view_layer.update(); return o


@case('open edges after a mirror: a neck and a hem are a note; halves that do not join on the plane stop the build; a small gap should be looked at')
def _():
    notes = lambda o: mesh_check.check([o], quiet=True)[0][0][2]
    fine = notes(_tube(n=120, flare=1.6)); expect(not any('do not meet' in n for n in fine), f'the short edges of a fine hem lie close to the plane and cross it: {fine}')
    sound = notes(_tube()); expect(not _musts(sound) and any('none where the mirror halves meet' in n for n in sound), f'a shirt open at the neck and hem: {sound}')
    apart = notes(_tube(merge=False)); expect(any('mirror halves do not meet' in n for n in _musts(apart)) and any(n.startswith('2 open') or n.startswith('4 open') for n in apart), f'merge is off, so the seam is open: {apart}')
    gap = finding.first(notes(_tube(gap=.008))); expect(not _musts(gap) and any(n.severity == 'should fix' and 'opening down the middle' in n for n in gap), f'a jacket front, or a gap: {gap}')
    sleeves = notes(_tube(gap=.5)); expect(not _musts(sleeves) and not any('do not meet' in n for n in sleeves), f'a pair of sleeves is not meant to meet: {sleeves}')
    ribbon = b.add('ribbon', [(0, 0, 0), (.002, 0, 0), (.002, 0, 1), (0, 0, 1)], [(0, 1, 2, 3)]); ribbon.modifiers.new('Mirror', 'MIRROR'); expect(not _musts(notes(ribbon)), f'the rim of a narrow strip is no seam: {notes(ribbon)}')
    other = _tube(merge=False, name='held'); e = bpy.data.objects.new('plane', None); bpy.context.scene.collection.objects.link(e); e.location = (-1, 0, 0); other.modifiers[0].mirror_object = e; bpy.context.view_layer.update()
    expect(not any('do not meet' in n for n in notes(other)), f'the plane is that of the mirror object, a metre away: {notes(other)}')


@case('open edges after a boolean: a cut that did not go through stops the build, also on a mirrored half; an opening of the mesh itself does not')
def _():
    def cut(o):                                             # a cup without a bottom, its faces turned in: every solver that takes it leaves the hole open
        x = .25; V = [(i, j, .1 + k) for i in (-x, x) for j in (-x, x) for k in (0, 1)]; F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6)]; k = b.add('cutter', V, [f[::-1] for f in F]); k.hide_render = True
        m = o.modifiers.new('cut', 'BOOLEAN'); m.object = k; m.operation = 'DIFFERENCE'; m.solver = 'FLOAT'; bpy.context.view_layer.update(); return mesh_check.check([o], quiet=True)[0][0][2]
    solid = cut(_box('block')); expect(any('did not go through' in n for n in _musts(solid)), f'{solid}')
    half = b.add('half', [(x, y, z) for x in (0, .5) for y in (-.5, .5) for z in (-.5, .5)], [(4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]); half.modifiers.new('Mirror', 'MIRROR'); bpy.context.view_layer.update()
    whole = mesh_check.check([half], quiet=True)[0][0][2]; expect(not any('open edges' in n for n in whole), f'the halves join: {whole}'); half = cut(half); expect(any('did not go through' in n for n in _musts(half)), f'a half block, whose only opening is at the mirror: {half}')
    sheet = cut(_tube(name='pipe')); expect(any('open edges' in n for n in sheet) and not any('did not go through' in n for n in sheet), f'the pipe was open before the cut: {sheet}')


@case('a room whose faces point inward is a note when the camera or the furniture is inside it, and a must fix when nothing is')
def _():
    room = _box('room', size=6, at=(0, 0, 3)); room.data.flip_normals(); bpy.context.view_layer.update(); notes = lambda: mesh_check.check([room], quiet=True)[0][0][2]
    expect(any('inside out' in n for n in _musts(notes())), f'an empty box turned inside out: {notes()}')
    chair = _box('chair', at=(0, 0, .5)); bpy.context.view_layer.update(); expect(not _musts(notes()) and any('room seen from inside' in n for n in notes()), f'with a chair in it: {notes()}')
    chair.location.x = 20; _look(at=(1, 1, 1)); expect(not _musts(notes()), f'with the camera in it: {notes()}'); bpy.context.scene.camera.location.x = 30; bpy.context.view_layer.update(); expect(_musts(notes()), 'nothing is in it any more')


@case('shot_check: with the camera in a room nothing stops the build unless the subject was named; a scene whose only lamp has strength 0 does')
def _():
    room, chair = _box('room', size=6, at=(0, 0, 3)), _box('chair', at=(0, 1.5, .5)); _look(at=(0, -2, 1.2), to=(0, 1.5, .5), lens=35); lamp = b.link(bpy.data.objects.new('lamp', bpy.data.lights.new('lamp', 'POINT'))) if hasattr(b, 'link') else bpy.data.objects.new('lamp', bpy.data.lights.new('lamp', 'POINT'))
    if lamp.name not in bpy.context.scene.objects: bpy.context.scene.collection.objects.link(lamp)
    lamp.location = (1, -1, 4); lamp.data.energy = 300; lamp.data.shadow_soft_size = .2; bpy.context.view_layer.update()
    guess = shot_check.check(quiet=True); expect(not _musts(guess) and any('right for a camera in a room' in n for n in guess), f'nobody named the subject: {guess}')
    expect(any('behind the camera' in n for n in _musts(shot_check.check([room], quiet=True))), 'the room was named as the subject, and part of it is behind the camera'); expect(not _musts(shot_check.check([chair], quiet=True)), f'{shot_check.check([chair], quiet=True)}')
    lamp.data.energy = 0; got = shot_check.check([chair], quiet=True); expect(any('no light to speak of' in n for n in _musts(got)), f'the only lamp gives nothing: {got}'); expect([n.object for n in got if 'strength 0' in n] == ['lamp'], 'the finding does not say which lamp')


@case('what only sometimes is a fault does not stop a build: UVs outside the square without a bake, a mirrored scale, a landscape, a scale that arrived with the file')
def _():
    o = _box('wall'); o.data.uv_layers.new(); [setattr(d, 'uv', (3 * d.uv[0] + i % 2, 2 * d.uv[1] + i % 3)) for i, d in enumerate(o.data.uv_layers[0].data)]
    free, baked = uv_bake.report(o, quiet=True)['notes'], uv_bake.report(o, quiet=True, bake=True)['notes']; says = lambda N: any('0 to 1' in n for n in N); expect(says(free) and not any('0 to 1' in n for n in _musts(free)) and says(_musts(baked)), f'{free} / {baked}')
    m = _box('mirrored'); m.scale = (-1, 1, 1); bpy.context.view_layer.update(); N = [n for n in mesh_check.check([m], quiet=True)[0][0][2] if 'mirror image' in n]; old = bpy.app.version < (5, 1)
    bpy.context.view_layer.objects.active = m; m.select_set(True); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); turned = any('inside out' in n for n in _musts(mesh_check.check([m], quiet=True)))
    expect(turned == old and len(N) == 1 and N[0].severity == ('must fix' if old else 'should fix'), f'applying it turns the faces inside out here: {turned}; it says: {[(n.severity, n) for n in N]}')
    land = _box('land', size=1500, at=(0, 0, 750)); expect(not _musts(intake.report([land], quiet=True)), str(intake.report([land], quiet=True)))
    box = _box('crate'); box.scale = (2, 2, 2); bpy.context.view_layer.update(); grades = {f.severity for f in finding.every(intake.report([box], quiet=True), mesh_check.check([box], quiet=True)) if 'not applied' in f}; expect(grades == {'should fix'}, f'one cube, one grade for its scale: {grades}')


TWO_RIGS = """import mathutils
def rig(name, x, weight):
    a = bpy.data.armatures.new(name); r = bpy.data.objects.new(name, a); bpy.context.scene.collection.objects.link(r); bpy.context.view_layer.objects.active = r
    bpy.ops.object.mode_set(mode="EDIT"); e = a.edit_bones.new("root"); e.head = (x, 0, 0); e.tail = (x, 0, 1); bpy.ops.object.mode_set(mode="OBJECT")
    me = bpy.data.meshes.new(name + " skin"); me.from_pydata([(x+i, j, k) for i in (-.2, .2) for j in (-.2, .2) for k in (.1, .9)], [], [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)])
    o = bpy.data.objects.new(name + " skin", me); bpy.context.scene.collection.objects.link(o); g = o.vertex_groups.new(name="root"); weight and g.add(range(8), 1, "REPLACE"); o.modifiers.new("Armature", "ARMATURE").object = r; return r
"""


@case('rig_check as a command looks at every armature, and at the motion of each', slow=True)
def _():
    path = os.path.join(SKILLS, 'blender-character-animation', 'scripts', 'rig_check.py')
    code, text = _run(path, TWO_RIGS + 'rig("first", 0, True); rig("second", 3, True)'); expect(code == 0 and 'Traceback' not in text, f'two sound rigs: exit code {code}: {text[-500:]}')
    code, text = _run(path, TWO_RIGS + 'rig("first", 0, True); rig("second", 3, False)'); expect(code == 1 and 'no weight on any deforming bone' in text, f'the second rig has no weights: exit code {code}: {text[-500:]}')
    still = 'r = rig("first", 0, True); [r.pose.bones["root"].keyframe_insert("location", frame=f) for f in (1, 10)]'; code, text = _run(path, TWO_RIGS + still); expect(code == 1 and 'nothing moves' in text, f'keys that all hold one value: exit code {code}: {text[-500:]}')
    helper = 'rig("first", 0, True); h = rig("helper", 3, True); bpy.data.objects.remove(bpy.data.objects["helper skin"])'; code, text = _run(path, TWO_RIGS + helper); expect(code == 0 and 'helper moves no mesh' in text, f'a rig that drives another: exit code {code}: {text[-500:]}')


@case('a command never hides its result: no path after --json, a path that cannot be written, a check that crashes', slow=True)
def _():
    path = os.path.join(SKILLS, 'blender-modeling', 'scripts', 'mesh_check.py'); shut = os.path.join(out('x.png'), 'inside a file', 'a.json'); open(out('x.png'), 'w').write('x')
    code, text = _run(path, FLIPPED, '--json', shut); expect(code == 1 and 'could not be written' in text and 'must be fixed' in text and 'Traceback' not in text, f'a must fix and no file: exit code {code}: {text[-400:]}')
    code, text = _run(path, SOUND, '--json', shut); expect(code == 2 and 'could not be written' in text, f'sound, and no file: exit code {code}: {text[-400:]}')
    for script in (path, os.path.join(SKILLS, 'blender-art-director', 'scripts', 'review.py')): code, text = _run(script, FLIPPED, '--json'); expect(code == 2 and 'needs the path' in text and 'Traceback' not in text, f'--json alone: exit code {code}: {text[-400:]}')
    code, text = _run(os.path.join(SKILLS, 'blender-art-director', 'scripts', 'review.py'), SOUND, out('none.png')); expect(code == 2 and 'the scene has no camera' in text, f'review without a camera: exit code {code}: {text[-400:]}')


def _small(cell=48):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 1; sc.render.resolution_x, sc.render.resolution_y = 96, 72; sc.view_settings.view_transform = 'Standard'; return sc


@case('review.sheet puts what the other checks found before what it measured, on the screen and in the file', slow=True)
def _():
    _small(); o = _box('crate', at=(0, 0, .5)); _look(); js = out('order.json'); text = _said(lambda: review.sheet(out('order.png'), [o], cell=96, turns=False, samples=1, findings=[[('crate', 12, [note('a remark'), must('a hole')])], {'notes': [should('too dark')]}], json=js))
    after = text[text.index('Fix first:'):]; expect(after.index('MUST FIX  a hole') < after.index('SHOULD FIX  too dark') < after.index('- a remark'), after); fs = finding.read(js)[1]; expect(fs[0] == 'a hole' and {'too dark', 'a remark'} < set(fs) and any(f.check == 'review.measure' for f in fs), str(fs))
    raises(TypeError, lambda: review.sheet(out('order.png'), [o], findings=['some text']), 'plain text where a finding belongs')


@case('the named views see the subject whatever the scene is set to: a camera on a marker, a closed room, a border, a pixel shape, a collection instance', slow=True)
def _():
    sc = _small(); sc.cycles.samples = 4; o = _box('body'); o.data.materials[0] = _glow('red', (1, 0, 0)); n = 60; head = len(finding.caption('front', n))
    def red(path): p = review.load(path)[head:head + n, :n, :3]; ys, xs = np.where((p[..., 0] > .6) & (p[..., 1:].max(-1) < .3)); return (len(xs), (int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max()))) if len(xs) else (0, None)
    shot = lambda name, **k: red(review.views(out(name + '.png'), k.pop('subject', [o]), cell=n, names=('front',), samples=4, **k)); size, box = shot('plain'); expect(size > 500 and abs((box[1] - box[0]) - (box[3] - box[2])) <= 2, f'a cube from the front is square: {size}, {box}')
    far = _look(at=(0, -50, 0), to=(0, 0, 0)); sc.camera = None; k = sc.timeline_markers.new('shot 1', frame=1); k.camera = far; expect(shot('marker')[1] == box, f'the camera on the marker took over: {shot("marker")}'); expect(k.camera == far, 'the marker has lost its camera')
    room = _box('room', size=6); room.data.materials[0] = _glow('grey', (.3, .3, .3)); bpy.context.view_layer.update(); expect(shot('room')[1] == box and not room.hide_render, 'the wall of the room stands before the camera'); expect(shot('room kept', alone=False)[0] == 0, 'alone=False keeps the room, whose wall hides the cube'); bpy.data.objects.remove(room)
    r = sc.render; r.use_border = r.use_crop_to_border = True; r.border_min_x, r.border_max_x = 0, .5; r.pixel_aspect_x = 2; expect(shot('border')[1] == box and r.use_border and r.pixel_aspect_x == 2, f'border and pixel shape: {shot("border")}, {box}'); r.use_border = False; r.pixel_aspect_x = 1
    c = bpy.data.collections.new('kit'); part = bpy.data.objects.new('part', o.data); c.objects.link(part); e = bpy.data.objects.new('placed', None); sc.collection.objects.link(e); e.instance_type, e.instance_collection = 'COLLECTION', c; e.location.x = 9; bpy.context.view_layer.update()
    got = shot('instance', subject=[e]); expect(got[1] is not None and max(abs(a - b_) for a, b_ in zip(got[1], box)) <= 1, f'a collection instance fills the frame like the cube it holds: {got}, {box}')


@case('clay is grey, the low view stands on the ground, and a sheet made in another way is told', slow=True)
def _():
    sc = _small(); o = _box('body', at=(0, 0, .5)); o.data.materials[0] = _glow('red', (1, 0, 0)); L = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(L); L.rotation_euler = (.9, 0, .3); n = 48
    def colour(path): p = review.load(path)[20 + n // 2 - 5:20 + n // 2 + 5, n // 2 - 5:n // 2 + 5, :3]; return p.reshape(-1, 3).mean(0)
    a, k = colour(review.views(out('look.png'), [o], cell=n, names=('front',), samples=4)), colour(review.views(out('clay.png'), [o], cell=n, names=('front',), samples=4, clay=True)); expect(a[0] > .9 and a[1] < .1 and float(np.ptp(k)) < .05 < float(k.mean()), f'{a}, {k}')
    expect(bpy.context.view_layer.material_override is None and 'review override' not in bpy.data.materials, 'the clay is still in the file')
    at, turn = review._stand('low', Vector((0, 0, .5)), .02, 6); expect(abs(at.z - .02) < 1e-5 and turn[0] > math.pi / 2, f'the low camera stands at {at.z:.2f} m and is turned {math.degrees(turn[0]):.0f} degrees: it should look up from the ground')
    expect('made in another way' not in _said(lambda: review.views(out('look2.png'), [o], cell=n, names=('front',), like=out('look.png'), samples=1)), 'nothing changed'); sc.view_settings.view_transform = 'AgX'
    expect('view transform: Standard, AgX' in _said(lambda: review.views(out('look3.png'), [o], cell=n, names=('front',), like=out('look.png'), samples=1)), 'the view transform changed between the two sheets')


@case('after a render that fails, the scene and its render settings are as they were, for views and for the sheet')
def _():
    sc = _small(); r = sc.render; o = _box('body', at=(0, 0, .5)); wall = _box('wall', at=(0, 3, 0)); cam = _look(); mark = sc.timeline_markers.new('a', frame=1); mark.camera = cam; r.resolution_percentage = 50; r.filepath = '//final'; r.image_settings.file_format = 'JPEG'; sc.cycles.samples = 200; bpy.context.view_layer.update()
    def state(): return (r.resolution_percentage, r.filepath, r.image_settings.file_format, sc.cycles.samples, r.resolution_x, r.film_transparent, sc.camera, mark.camera, [x for v in cam.matrix_world for x in v], wall.hide_render, bpy.context.view_layer.material_override, len(bpy.data.objects), len(bpy.data.cameras), len(bpy.data.materials))
    before = state(); real, calls = review.load, []
    def fail_at(k):
        def load(path):
            calls.append(path)
            if len(calls) >= k: raise RuntimeError('the render failed')
            return real(path)
        return load
    try:
        for work, stops in ((lambda: review.views(out('v.png'), [o], cell=24, samples=1, clay=True), (1, 2)), (lambda: review.sheet(out('s.png'), [o], cell=48, samples=1), (1, 2, 3, 5))):
            for k in stops: calls.clear(); review.load = fail_at(k); raises(RuntimeError, work, 'the render failed'); now = state(); expect(now == before, f'after a failure at render {k}: {[(x, y) for x, y in zip(now, before) if x != y]}')
    finally: review.load = real


@case('the stamp of a contact sheet is that of the frames; of frames that do not say, it is the scene, and the sheet says so', slow=True)
def _():
    sc = _small(); _box('body', at=(0, 0, .5)); _look(); paths = motion.frames(os.path.join(os.path.dirname(out('x')), 'stamped'), 1, 2); expect(all(finding.marked(p)['engine'] == 'CYCLES' for p in paths), 'the frames do not carry a stamp')
    sc.render.engine = 'BLENDER_WORKBENCH'; sc.view_settings.view_transform = 'AgX'; said = finding.marked(motion.strip(paths, out('strip.png'), columns=2, width=120, stale=True)); expect(said['engine'] == 'CYCLES' and said['view transform'] == 'Standard' and 'speaks of' not in said, f'the scene was changed after the frames were made: {said}')
    finding.mark(paths[1], finding.stamp()); said = finding.marked(motion.strip(paths, out('strip.png'), columns=2, width=120, stale=True)); expect('made in different ways' in said['speaks of'], str(said))
    plain = out('bare.png'); review.save(np.zeros((30, 40, 3), np.float32), plain); said = finding.stamp_of([plain]); expect('do not say what made them' in said['speaks of'] and finding._in_words(said)[0] == said['speaks of'], str(said))


@case('the stamp: a card that is not there is not named, software that draws is the processor, and a stamp that is replaced keeps the frame of the views')
def _():
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'GPU'; p = bpy.context.preferences.addons['cycles'].preferences; was = p.compute_device_type; real = finding._driver
    try:
        p.compute_device_type = 'CUDA' if 'CUDA' in [t[0] for t in p.get_device_types(bpy.context)] else was; expect(finding.stamp()['device'].startswith('graphics') == p.has_active_device(), f'{finding.stamp()["device"]}, a card in use: {p.has_active_device()}')
        sc.render.engine = 'BLENDER_WORKBENCH'
        for d, device, driver in ((('llvmpipe (LLVM 20)', '4.5'), 'processor (software graphics)', 'llvmpipe (LLVM 20), 4.5'), (('Some Card', '4.6'), 'graphics card', 'Some Card, 4.6'), (None, 'unknown', 'not readable before something is drawn')): finding._driver = lambda: d; s = finding.stamp(); expect((s['device'], s['driver']) == (device, driver), str(s))
        expect(not any('unknown' in w for w in finding._in_words(s)), str(finding._in_words(s)))
    finally: p.compute_device_type = was; finding._driver = real
    path = out('twice.png'); review.save(np.zeros((8, 8, 3), np.float32), path); finding.mark(path, {**finding.stamp(), 'frame': [1, 2]}); finding.mark(path); expect(finding.marked(path)['frame'] == [1, 2] and open(path, 'rb').read().count(b'blender-art-skills') == 1, 'the old stamp is still there, or the frame is lost')
    expect(finding._lines(['alpha beta gamma', 'delta'], len, 10) == ['alpha beta', 'gamma', 'delta'] and finding._lines(['ab', 'cd'], len, 10) == ['ab  |  cd'], f'{finding._lines(["alpha beta gamma", "delta"], len, 10)}')
    narrow = finding.caption(['one-word-that-is-far-wider-than-this-panel'], 90); expect(len(narrow) >= 3 * 20 and all(narrow[k:k + 20, 6:].max() > .5 for k in (0, 20, 40)), f'a word wider than the panel is cut off: {narrow.shape}')
    before = set(glob.glob(os.path.join(tempfile.gettempdir(), 'tmp*'))); finding.caption('a', 60); _small(); o = _box('b'); review.views(out('t.png'), [o], cell=16, names=('front',), samples=1); left = set(glob.glob(os.path.join(tempfile.gettempdir(), 'tmp*'))) - before; expect(not [d for d in left if os.path.exists(os.path.join(d, 'shot.png')) or os.path.exists(os.path.join(d, 'caption.png'))], f'folders left behind: {left}')


@case('closed=: what is meant to be solid may have no hole; without it the same hole is a note that says how to ask')
def _():
    sound, holed, sleeve = _box('sound'), _box('holed'), _tube(); bm = __import__('bmesh').new(); bm.from_mesh(holed.data); bm.faces.ensure_lookup_table(); bm.faces.remove(bm.faces[0]); bm.to_mesh(holed.data); bm.free()
    free = mesh_check.check([sound, holed, sleeve], quiet=True); expect(not _musts(free) and any('closed=True' in n for n in finding.every(free)), str(free))
    expect([f.object for f in finding.must_fix(mesh_check.check([sound, holed], quiet=True, closed=True))] == ['holed'], 'one of the two has a hole')
    some = finding.must_fix(mesh_check.check([sound, holed, sleeve], quiet=True, closed=[sound, holed])); expect([f.object for f in some] == ['holed'], f'the sleeve was not on the list: {some}')
    thick = _box('thick'); thick.data = holed.data.copy(); thick.modifiers.new('s', 'SOLIDIFY').thickness = .05; expect(not _musts(mesh_check.check([thick], quiet=True, closed=True)), 'a shell with thickness is closed')


@case('mesh_check as a command: --closed makes a hole stop the build', slow=True)
def _():
    make = "import bpy, bmesh; bpy.ops.mesh.primitive_cube_add(); bm = bmesh.new(); bm.from_mesh(bpy.context.object.data); bm.faces.ensure_lookup_table(); bm.faces.remove(bm.faces[0]); bm.to_mesh(bpy.context.object.data)"
    code, said = _run(os.path.join(SKILLS, 'blender-modeling/scripts/mesh_check.py'), make); expect(code == 0, said[-400:]); code, said = _run(os.path.join(SKILLS, 'blender-modeling/scripts/mesh_check.py'), make, '--closed'); expect(code == 1 and 'meant to be closed' in said, f'{code}: {said[-400:]}')


@case('a loop that jumps is a finding like any other; check_loop still answers yes or no')
def _():
    o = _box('swing'); motion.key(o, 'rotation_euler', {1: (0, 0, 0), 13: (0, 1, 0), 25: (0, .3, 0)}); N = motion.loop_notes(o, 24)
    expect([(f.severity, f.object, f.check, bool(f.fix)) for f in N] == [('should fix', 'swing', 'motion.loop_notes', True)] and 'jumps' in N[0] and finding.first(N, [must('m')]) == ['m', N[0]], f'{[f.record() for f in N]}')
    answer = []; said = _said(lambda: answer.append(motion.check_loop(o, 24))); expect(answer == [False] and 'SHOULD FIX' in said and 'jumps' in said, said)
    motion.key(o, 'rotation_euler', {25: (0, 0, 0)}); expect(motion.loop_notes(o, 24) == [] and motion.check_loop(o, 24) is True, f'{motion.loop_notes(o, 24)}')


def _hidden_lamp():
    """A cube, a camera, and one lamp inside a closed box: the picture is black."""
    sc = _small(); o = _box('thing'); _look(); lamp = bpy.data.objects.new('lamp', bpy.data.lights.new('lamp', 'POINT')); sc.collection.objects.link(lamp); lamp.location = (0, 0, 6); lamp.data.energy = 900; _box('lid', at=(0, 0, 6), size=.8)
    if sc.world: sc.world = None
    bpy.context.view_layer.update(); return sc, o, lamp


@case('a lamp nothing lets out: shot_check says that it does not measure brightness, and the review sheet, which does, stops at a black picture', slow=True)
def _():
    sc, o, lamp = _hidden_lamp(); N = shot_check.check([o], quiet=True); expect(any('not from brightness' in n and n.object == 'lamp' for n in N) and any('may come out black' in n for n in N) and not _musts(N), str(N))
    black = _musts(review.sheet(out('black.png'), [o], cell=48, turns=False, samples=2)); expect(any('the picture is black' in n for n in black), f'{black}')
    bpy.data.objects.remove(bpy.data.objects['lid']); bpy.context.view_layer.update(); N = shot_check.check([o], quiet=True); expect(not any('may come out black' in n for n in N), str(N))
    expect(not _musts(review.sheet(out('lit.png'), [o], cell=48, turns=False, samples=2)), 'the lamp is free now')
    dark = "bpy.ops.mesh.primitive_cube_add(); c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); s = bpy.context.scene; s.collection.objects.link(c); c.location = (0, 0, 9); s.camera = c; s.render.engine = 'CYCLES'; s.cycles.samples = 1; s.render.resolution_x = s.render.resolution_y = 64"
    code, said = _run(os.path.join(SKILLS, 'blender-art-director/scripts/review.py'), dark, out('dark.png'), '--json', out('dark.json')); expect(code == 1 and 'the picture is black' in said and finding.read(out('dark.json'))[1][0].severity == 'must fix', f'{code}: {said[-300:]}')


def _same(a, b, rows): x, y = review.load(a)[:rows], review.load(b)[:rows]; return x.shape == y.shape and float(np.abs(x - y).max()) < .02


@case('stereo, a compositor and video strips do not reach the clay, the shape and the views, stop no render, and stay as they were set', slow=True)
def _():
    def scene():
        bpy.ops.wm.read_factory_settings(use_empty=True); sc = _small(); o = _box('thing', at=(0, 0, .5)); _look(); sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun); sun.rotation_euler = (.6, .3, 0); sun.data.energy = 3; sc.cycles.use_denoising = False
        sc.render.resolution_x = sc.render.resolution_y = 48; return sc, o
    def made(name, o): review.sheet(out(f'{name}_s.png'), [o], cell=48, turns=False, samples=2); review.views(out(f'{name}_v.png'), [o], cell=48, names=('front',), samples=2)
    sc, o = scene(); made('plain', o); first = review.load(out('plain_s.png'))
    for how in ('INDIVIDUAL', 'STEREO_3D'):
        sc, o = scene(); sc.render.use_multiview = True; sc.render.image_settings.views_format = how; made('eyes', o); expect(sc.render.use_multiview and sc.render.image_settings.views_format == how, 'the stereo setting was not put back')
        expect(_same(out('plain_v.png'), out('eyes_v.png'), 48) and _same(out('plain_s.png'), out('eyes_s.png'), 48), f'{how}: the sheet of one eye is another picture')
    sc.render.image_settings.views_format = 'INDIVIDUAL'; frames = motion.frames(out('eyes'), 1, 2); expect(all(os.path.exists(p) and finding.marked(p) for p in frames) and sc.render.use_multiview, f'frames of a stereo scene: {frames}')
    def paint(sc, how):
        if how == 'compositor':
            t = bpy.data.node_groups.new('c', 'CompositorNodeTree'); t.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor'); red = t.nodes.new('CompositorNodeRGB'); red.outputs[0].default_value = (1, 0, 0, 1)
            t.links.new(red.outputs[0], t.nodes.new('NodeGroupOutput').inputs[0]); sc.compositing_node_group = t; sc.render.use_compositing = True
        else: sc.sequence_editor_create().strips.new_effect('c', 'COLOR', 1, 1, length=50).color = (1, 0, 0); sc.render.use_sequencer = True
    for how in ('compositor', 'strips'):
        sc, o = scene(); paint(sc, how); made(how, o); got = review.load(out(f'{how}_s.png'))
        expect(np.ptp(got[4:44, 4:44, :3], (0, 1)).max() < .02 and got[20, 20, 0] > got[20, 20, 1] + .3, f'{how}: the first picture is not what the final render gives'); expect(np.abs(got[:48, 96:192] - first[:48, 96:192]).max() < .02, f'{how}: it painted over the shape or the clay')
        expect(_same(out('plain_v.png'), out(f'{how}_v.png'), 48) and sc.render.use_compositing and sc.render.use_sequencer, f'{how}: it reached the views, or was not put back')


@case('a picture that does not say what made it gives nothing a script could take for its own; the findings file says the same')
def _():
    plain = out('bare.png'); review.save(np.zeros((30, 40, 3), np.float32), plain); said = finding.stamp_of([plain]); expect(not set(said) & {*finding.MADE, 'driver', 'date'} and said['scene']['blender'] == bpy.app.version_string, str(said))
    sheet = out('unknown.png'); review.save(np.zeros((30, 40, 3), np.float32), sheet); finding.mark(sheet, said); expect('blender' not in finding.marked(sheet) and finding.stamp_of([sheet])['speaks of'] == said['speaks of'], 'a sheet of unknown pictures became known when it was read again')
    expect(finding.read(finding.write(out('unknown.json'), [note('n')], said=said))[0] == said, 'the file names an engine for a picture nobody knows'); finding.mark(sheet); again = finding.marked(sheet); expect('speaks of' not in again and 'scene' not in again and again['blender'], f'the old words were kept beside the new stamp: {again}')
    finding.mark(sheet, {'frame': 7}); more = finding.marked(sheet); expect(more == {**again, 'frame': 7}, f'a word was added and the stamp lost: {more}')


@case('a PNG with very many blocks is stamped and read in a moment')
def _():
    import struct, time, zlib
    def block(kind, body): return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    path = out('many.png'); empty = block(b'IDAT', b'x' * 1000)
    with open(path, 'wb') as f: f.write(b'\x89PNG\r\n\x1a\n' + block(b'IHDR', struct.pack('>IIBBBBB', 9000, 9000, 8, 2, 0, 0, 0)) + empty * 20000 + block(b'IEND', b''))
    size, t = os.path.getsize(path), time.time(); said = finding.mark(path); read = finding.marked(path); took = time.time() - t; grew = os.path.getsize(path) - size; os.remove(path)
    expect(read == said and 100 < grew < 1500, f'{grew} bytes more'); expect(took < 4, f'{took:.0f} s for {size / 1e6:.0f} MB: the time grows with the square of the size')


@case('the test kit itself sees a note that comes back as plain text, or without the name of its check, from any script of the skills')
def _():
    import harness
    if not hasattr(sys, 'monitoring'): return                 # Python 3.11, which Blender 5.0 brings, cannot watch
    space = {'must': must}; exec(compile("def bare(): return {'notes': ['a hole']}\ndef beside(): return [('a', 1, [must('x', check='c'), 'a hole'])]\ndef nameless(): return [must('a hole')]\ndef sound(): return [('a', 1, [must('x', check='c')])]",
                                         os.path.join(SKILLS, 'blender-modeling', 'scripts', 'made_up.py'), 'exec'), space)
    for name, words in (('bare', 'plain text'), ('beside', 'plain text'), ('nameless', 'does not say which check'), ('sound', '')):
        harness._astray.clear(); space[name](); got = list(harness._astray); harness._astray.clear(); expect(bool(got) == bool(words) and all(words in g and f'made_up.{name}' in g for g in got), f'{name}: {got}')


if __name__ == '__main__':
    main()
