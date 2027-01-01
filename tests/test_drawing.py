"""blender-art-director/drawing.py: a drawing measured, the model rendered at its scale, one laid over the other. The drawings are made here,
with widths that are known, and so is the model."""
import contextlib, io, os, subprocess, sys
from harness import SKILLS, case, expect, main, metric, near, out, use
use('blender-art-director', 'blender-modeling')
import bpy
import numpy as np
import drawing, finding, hero, review

MM, W, H, SOLES = 2.0, 600, 900, 875                          # millimetres a pixel, the picture, the row under the soles
# (from, to, wide): metres above the soles. Head, neck, shoulders, waist and hips, legs of a figure 1.70 m tall
DRAWN = [(1.45, 1.70, .23), (1.36, 1.45, .12), (.95, 1.36, .34), (.60, .95, .27), (0, .60, .24)]
WRONG = [(1.45, 1.70, .23), (1.36, 1.45, .12), (.95, 1.36, .496), (.60, .95, .39), (0, .60, .24)]          # shoulders 46 % too wide, hem 27 built 39 cm
SKIN = (.75, .6, .5)


def figure(parts=DRAWN, paper=.85, line=0, colour=SKIN):
    """A drawing: the parts one on another, on grey paper, with an outline `line` pixels wide inside their edge."""
    a = np.full((H, W, 4), paper, np.float32); a[..., 3] = 1; m = np.zeros((H, W), bool)
    for z0, z1, wide in parts: m[round(SOLES - z1 * 1000 / MM):round(SOLES - z0 * 1000 / MM), round(W / 2 - wide * 500 / MM):round(W / 2 + wide * 500 / MM)] = True
    a[m, :3] = colour
    if line:
        e = m.copy()
        for _ in range(line): e[1:] &= e[:-1].copy(); e[:-1] &= e[1:].copy(); e[:, 1:] &= e[:, :-1].copy(); e[:, :-1] &= e[:, 1:].copy()
        a[m & ~e, :3] = .05
    return a


def kept(name, a, jpeg=False):
    path = out(name + ('.jpg' if jpeg else '.png'))
    if not jpeg: review.save(a, path); return path
    img = bpy.data.images.new('j', a.shape[1], a.shape[0], alpha=True); img.pixels.foreach_set(a[::-1].astype(np.float32).ravel())
    img.filepath_raw, img.file_format = path, 'JPEG'; img.save(quality=60); bpy.data.images.remove(img); return path


def widths(t, heights=(1.55, 1.40, 1.15, .80, .30)):
    return [min(t['rows'], key=lambda r: abs(r['z'] - z))['width'] for z in heights]


TRUE = [230, 120, 340, 270, 240]


def right(t, what, px=1):
    expect(t['mm_per_px'], f'{what}: not read: {t["notes"]}'); near(t['mm_per_px'], MM, MM * .006, f'{what}: millimetres a pixel')
    got = widths(t); expect(all(abs(g - w) <= px * MM + .01 for g, w in zip(got, TRUE)), f'{what}: widths {[round(g) for g in got]} mm, drawn {TRUE}')
    near(t['middle'], W / 2, 1, f'{what}: the middle line')


@case('drawing: trace gives the widths of a drawn figure within a pixel, through a soft gradient, a thick outline, noise with JPEG blocks, pale paper and a transparent background')
def _():
    right(drawing.trace(kept('plain', figure()), 1.70), 'plain grey')
    y, x = np.mgrid[0:H, 0:W]; a = figure(line=4); paper = np.abs(a[..., 0] - .85) < 1e-3; a[..., :3] -= ((y / H * .15 + x / W * .12) * paper)[..., None]
    right(drawing.trace(kept('gradient', a), 1.70), 'a gradient down and across')
    a = figure(colour=(.6, .6, .6)); paper = np.abs(a[..., 0] - .85) < 1e-3; a[..., :3] -= ((x / W * .22) * paper)[..., None]
    right(drawing.trace(kept('sideways', a), 1.70), 'a grey figure on a ground that darkens to one side')
    right(drawing.trace(kept('outline', figure(line=7)), 1.70), 'an outline of 7 pixels: the outer edge counts')
    rng = np.random.default_rng(1); a = figure(paper=.93, line=3); a[..., :3] = np.clip(a[..., :3] + rng.normal(0, .025, (H, W, 1)), 0, 1)
    right(drawing.trace(kept('noisy', a, jpeg=True), 1.70), 'noise and JPEG blocks')
    a = figure(paper=.97, line=3); a[..., :3] = np.clip(a[..., :3] + rng.normal(0, .05, (H, W, 1)), 0, 1)
    right(drawing.trace(kept('very noisy', a), 1.70), 'heavy noise')
    a = figure(); a[np.abs(a[..., 0] - .85) < 1e-3] = 0
    right(drawing.trace(kept('transparent', a), 1.70), 'a transparent background')


@case('drawing: a sheet of several figures, a sword at the hip and a label need a word, and box= or leave_out= give it')
def _():
    sheet = kept('sheet', np.hstack([figure(), figure(), figure()]))
    t = drawing.trace(sheet, 1.70); expect(t['mm_per_px'] is None and not t['rows'] and 'figures stand in the picture' in t['notes'][-1] and t['notes'][-1].severity == 'must fix', f'{t["notes"]}')
    t = drawing.trace(sheet, 1.70, box=(W, 0, 2 * W, H)); near(t['middle'], 1.5 * W, 1, 'the middle of the second figure'); expect(all(abs(g - w) <= MM for g, w in zip(widths(t), TRUE)), f'{widths(t)}')
    a = figure(); a[300:700, 450:462, :3] = .2; a[300:310, 380:462, :3] = .2          # a sword held out, joined to the body
    right(drawing.trace(kept('sword', a), 1.70, leave_out=[(420, 290, 470, 710), (380, 295, 420, 315)]), 'the sword left out')
    a = figure(); a[2:16, 250:350, :3] = .1
    t = drawing.trace(kept('label', a), 1.70); right(t, 'a label above the head'); expect(any('not counted' in n for n in t['notes']), f'{t["notes"]}')
    a = figure(); a[868:884, 150:450, :3] = .6
    t = drawing.trace(kept('floor', a), 1.70); expect(any('under the feet' in n for n in t['notes']), f'a floor under the feet went unnoticed: {t["notes"]}')


@case('drawing: where the picture does not say, there is a must fix and no number: cut off, no figure, a frame')
def _():
    def refused(a, word, **k):
        t = drawing.trace(kept('refused', a), 1.70, **k)
        expect(t['mm_per_px'] is None and t['rows'] == [] and any(word in n and n.severity == 'must fix' for n in t['notes']), f'{word}: {t["mm_per_px"]} {t["notes"]}')
    refused(figure()[:600], 'cut off at the bottom')
    refused(figure()[:, 240:], 'not the same paper')
    a = figure(); a[400:404, 300:] = a[400, 300]
    refused(a, 'side of the picture')
    refused(np.full((200, 150, 4), .8, np.float32), 'no figure')
    a = figure()
    a[:4, :, :3] = a[-4:, :, :3] = 0; a[:, :4, :3] = a[:, -4:, :3] = 0
    refused(a, 'not plain')
    b = figure(); b[:3, :, :3] = b[-3:, :, :3] = 0; b[:, :3, :3] = b[:, -3:, :3] = 0          # half of the strip the paper is read from
    refused(b, 'not paper')
    expect(drawing.trace(kept('framed', a), 1.70, box=(8, 8, W - 8, H - 8))['mm_per_px'], 'inside the frame the drawing is sound')


@case('drawing: an outline round paper is filled and said so; a small pale area is counted for neither, until holes= says what it is')
def _():
    a = figure(line=5, colour=(.85, .85, .85))
    t = drawing.trace(kept('lineart', a), 1.70); right(t, 'line art')
    expect(t['silhouette']['mask'][600, W // 2] and not t['silhouette']['doubt'].any() and any('outline round paper' in n for n in t['notes']), f'{t["notes"]}')
    a = figure(); a[450:520, 270:330, :3] = .85; path = kept('patch', a)
    t = drawing.trace(path, 1.70); expect(t['silhouette']['doubt'].sum() == 70 * 60 and any('counts for neither' in n for n in t['notes']), f'{t["notes"]}')
    gap = drawing.trace(path, 1.70, holes='gap'); fill = drawing.trace(path, 1.70, holes='fill')
    expect(not gap['silhouette']['mask'][480, 300] and fill['silhouette']['mask'][480, 300] and not fill['silhouette']['doubt'].any(), 'holes= is not obeyed')
    b = figure(); b[np.abs(b[..., 0] - .85) < 1e-3] = 0; b[450:520, 270:330] = 0          # a render with a real gap where the drawing is pale
    r = drawing.overlay(t, kept('holed', b), out('holed_over.png'))
    expect(r['agree'] == 1.0, f'what the drawing does not say counts for neither: {r["agree"]} {r["notes"]}')


@case('drawing: a picture laid over itself agrees 100 %, and one made 10 % wider at one height is reported there, with its sign and size')
def _():
    a = kept('same', figure(line=3)); r = drawing.overlay(a, a, out('same_over.png'), height=1.70)
    expect(r['agree'] == 1.0 and r['only_render'] == 0 == r['only_drawing'] and not finding.must_fix(r['notes']), f'{r["agree"]} {r["notes"]}')
    wider = [(1.45, 1.70, .23), (1.36, 1.45, .12), (1.15, 1.36, .34), (1.05, 1.15, .374), (.95, 1.05, .34), (.60, .95, .27), (0, .60, .24)]
    for sign, b, c in ((1, wider, DRAWN), (-1, DRAWN, wider)):
        r = drawing.overlay(kept('d', figure(c)), kept('r', figure(b)), out('wide_over.png'), height=1.70)
        rows = [x for x in r['rows'] if x['difference'] and abs(x['difference']) > 5]
        expect(rows and all(1.04 < x['z'] < 1.16 for x in rows), f'heights reported: {[x["z"] for x in rows]}')
        near(rows[0]['difference'], 34 * sign, 2 * MM, 'the difference, mm')
        said = [n for n in r['notes'] if n.startswith('at ')]; word = 'wide' if sign > 0 else 'narrow'
        expect(len(said) == 1 and f'mm too {word}' in said[0] and 'from 1.0' in said[0], f'{r["notes"]}')
        expect((r['only_render'] if sign > 0 else r['only_drawing']) > .005 and (r['only_drawing'] if sign > 0 else r['only_render']) == 0, f'{r}')
    near(r['agree'] + r['only_render'] + r['only_drawing'], 1, 1e-6, 'the three shares together')
    p = review.load(out('wide_over.png'))[..., :3]
    expect(((p[..., 0] < .1) & (p[..., 1] > .6) & (p[..., 2] > .8)).sum() > 200, 'what only the drawing has is not cyan in the picture')


@case('drawing: the width of a row runs to the outermost point, so arms held out answer for it')
def _():
    a = figure(); a[280:310, 150:215, :3] = SKIN; a[280:310, 385:450, :3] = SKIN          # arms straight out at the shoulders
    t = drawing.trace(kept('arms', a), 1.70); near(widths(t)[2], 600, 2 * MM, 'at the shoulders the width is from hand to hand')


@case('drawing: a bust is measured between the marks; without them the scale comes out wrong')
def _():
    bust = figure([(1.45, 1.70, .23), (1.36, 1.45, .12), (1.20, 1.36, .34)]); crown, chin = round(SOLES - 850), round(SOLES - 725)
    path = kept('bust', bust)
    plain = drawing.trace(path, 1.70); expect(plain['mm_per_px'] > 3 * MM, f'a bust read as a whole figure should be far off: {plain["mm_per_px"]}')
    t = drawing.trace(path, .25, marks=(crown, chin)); near(t['mm_per_px'], MM, .001, 'millimetres a pixel from crown and chin')
    cut = bust[:int(SOLES - 1.25 * 500)]
    expect(drawing.trace(kept('cutbust', cut), .25, marks=(crown, chin))['mm_per_px'], 'a bust cut off below is read between its marks')
    r = drawing.overlay(kept('cutbust', cut), kept('whole', figure()), out('bust_over.png'), height=.25, marks=(crown, chin), render_marks=(crown, chin))
    expect(r['agree'] > .995, f'the part the bust shows agrees with the whole figure: {r["agree"]} {r["notes"]}')
    whole = figure(); whole[np.abs(whole[..., 0] - .85) < 1e-3] = 0; scaled = kept('scaled', whole)
    finding.mark(scaled, {**finding.stamp(), 'mm_per_px': MM})                                    # as studio() writes it
    r = drawing.overlay(t, scaled, out('bust_over.png'))
    expect(r['agree'] > .995, f'a render that carries its scale is laid on the bust\'s upper mark: {r["agree"]} {r["notes"]}')
    r = drawing.overlay(kept('cutbust', cut), kept('whole', figure()), out('bust_over.png'), height=.25, marks=(crown, chin))
    expect(r['agree'] is None and any('render_marks' in n for n in finding.must_fix(r['notes'])), f'nothing says how the render is to be scaled: {r}')


def model(parts):
    objs = []; red = bpy.data.materials.new('cloth'); red.node_tree.nodes['Principled BSDF'].inputs[0].default_value = (.4, .05, .03, 1)
    for i, (z0, z1, wide) in enumerate(parts):
        x, y = wide / 2, .10; me = bpy.data.meshes.new(f'part{i}')
        me.from_pydata([(sx * x, sy * y, z) for z in (z0, z1) for sy in (-1, 1) for sx in (-1, 1)], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        me.materials.append(red); o = bpy.data.objects.new(f'part{i}', me); bpy.context.scene.collection.objects.link(o); objs.append(o)
    bpy.context.scene.render.engine = 'CYCLES'
    return objs


@case('drawing: shoulders 46 % too wide and a hem 27 cm drawn, 39 cm built are named at their height in millimetres, from a studio render of the model', slow=True)
def _():
    objs = model(WRONG); t = drawing.trace(kept('hero', figure(line=3)), 1.70)
    sc = bpy.context.scene; lamp = bpy.data.objects.new('lamp', bpy.data.lights.new('lamp', 'POINT')); sc.collection.objects.link(lamp)
    before = (len(bpy.data.objects), len(bpy.data.lights), len(bpy.data.cameras), len(bpy.data.worlds), sc.camera, sc.world, sc.render.resolution_x, sc.frame_current, lamp.hide_render)
    shot = drawing.studio(objs, t, out('studio'), views='front', samples=4)
    expect(before == (len(bpy.data.objects), len(bpy.data.lights), len(bpy.data.cameras), len(bpy.data.worlds), sc.camera, sc.world, sc.render.resolution_x, sc.frame_current, lamp.hide_render), 'the scene was changed')
    near(finding.marked(shot['front'])['mm_per_px'], MM, 1e-6, 'the scale written in the render')
    on = review.load(shot['front'].replace('.cut.png', '.png')); near(float(on[5, 5, 0]), .85, .01, 'the grey behind the model, the drawing\'s own')
    r = drawing.overlay(t, shot['front'], out('hero_over.png'))
    musts = finding.must_fix(r['notes']); metric('drawing: agreement of the built-wrong figure', r['agree'])
    expect(len(musts) == 2, f'{r["notes"]}')
    expect('156 mm too wide (46%' in musts[0] and 'from 0.96 to 1.34' in musts[0], musts[0])
    expect('120 mm too wide' in musts[1] and 'drawn 272, built 392 mm' in musts[1], musts[1])
    near(r['agree'], .807, .01, 'share that agrees'); near(r['only_render'], .192, .01, 'share only in the render')
    r = drawing.overlay(t, drawing.studio(model_again(DRAWN), t, out('studio2'), views='front', samples=4)['front'], out('right_over.png'))
    expect(r['agree'] > .99 and not finding.must_fix(r['notes']), f'the model built as drawn: {r["agree"]} {r["notes"]}')


def model_again(parts):
    for o in list(bpy.context.scene.objects):
        if o.type == 'MESH': bpy.data.objects.remove(o)
    return model(parts)


@case('drawing: studio sets blinking and wind aside, takes a finer scale and named views, and neither it nor overlay writes over an input', slow=True)
def _():
    objs = model(DRAWN); o = objs[0]; o.shape_key_add(name='Basis'); k = o.shape_key_add(name='blink')
    for p in k.data: p.co.x *= 2
    k.value = 1; path = kept('as_drawn', figure()); t = drawing.trace(path, 1.70)
    shot = drawing.studio(objs, t, out('fine'), views=['front', 'side'], times=2, samples=1)
    expect(sorted(shot) == ['front', 'side'] and not k.mute, f'{shot}')
    front = drawing.trace(shot['front'], 1.70); near(finding.marked(shot['front'])['mm_per_px'], MM / 2, 1e-6, 'twice as fine')
    near(widths(front)[0], 230, 2 * MM, 'the head with the blink set aside'); near(widths(drawing.trace(shot['side'], 1.70))[0], 200, 2 * MM, 'the depth from the side')
    def raises(work, words):
        try: work()
        except ValueError as e: expect(words in str(e), str(e))
        else: expect(False, f'nothing was raised: {words}')
    again = shot['front']; t2 = drawing.trace(again, 1.70); before = open(again, 'rb').read()
    raises(lambda: drawing.studio(objs, t2, os.path.dirname(again), views='front', samples=1), 'is an input')
    raises(lambda: drawing.overlay(t, again, path), 'is an input'); raises(lambda: drawing.overlay(t, again, again), 'is an input')
    expect(open(again, 'rb').read() == before, 'an input was written over')


@case('drawing: sweep puts five values of one number side by side and puts the number back', slow=True)
def _():
    o = model([(0, 1, .4)])[0]; path = drawing.sweep((o, 'scale'), [(.5, 1, 1), (1, 1, 1), (1.5, 1, 1)], out('vec.png'), subject=[o], cell=96, samples=1)
    expect(tuple(round(v, 3) for v in o.scale) == (1, 1, 1), f'the scale was left at {tuple(o.scale)}')
    o['girth'] = 1.0; seen = []
    path = drawing.sweep(lambda v: (seen.append(v), setattr(o.scale, 'x', v)), [.4, .7, 1.0, 1.3, 1.6], out('sweep.png'), now=1.0, subject=[o], cell=96, samples=1)
    expect(seen == [.4, .7, 1.0, 1.3, 1.6, 1.0] and abs(o.scale.x - 1) < 1e-6, f'{seen}, left at {o.scale.x}')
    a = review.load(path); expect(a.shape[1] == 5 * 96, f'{a.shape}')
    red = [int(((a[-96:, i * 96:(i + 1) * 96, 0] - a[-96:, i * 96:(i + 1) * 96, 2]) > .1).sum()) for i in range(5)]
    expect(all(x < y for x, y in zip(red, red[1:])), f'the five panels do not widen one after another: {red}')
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); bpy.context.scene.collection.objects.link(cam); bpy.context.scene.camera = cam; cam.location = (0, -5, .5); cam.rotation_euler = (1.5708, 0, 0)
    drawing.sweep((o, 'girth'), [1.0, 2.0], out('prop.png'), cell=64, samples=1); expect(o['girth'] == 1.0, f'{o["girth"]}')


@case('drawing: as a command it ends with exit code 1 while a width is far out, and hero.check asks for an overlay of every drawn view', slow=True)
def _():
    script = os.path.join(SKILLS, 'blender-art-director', 'scripts', 'drawing.py'); path = kept('cli', figure())
    def run(parts, folder):
        body = (f'import sys, bpy\nbpy.ops.wm.read_factory_settings(use_empty=True)\nsys.path.insert(0, {os.path.dirname(os.path.abspath(__file__))!r})\n'
                f'import test_drawing as t\nt.model({parts!r})\nsys.argv = ["blender", "--", {path!r}, "1.70", {folder!r}, "--json", {folder + ".json"!r}]\n'
                f'p = {script!r}\nexec(compile(open(p, encoding="utf-8").read(), p, "exec"), {{"__name__": "__main__", "__file__": p}})')
        p = subprocess.run([sys.executable, '-c', body], capture_output=True, text=True, errors='replace'); return p.returncode, p.stdout + p.stderr
    code, text = run(WRONG, out('cli_wrong')); expect(code == 1 and 'mm too wide' in text, f'exit code {code}: {text[-800:]}')
    expect(os.path.exists(out('cli_wrong/overlay.png')) and finding.read(out('cli_wrong.json'))[1], 'no overlay or no file')
    code, text = run(DRAWN, out('cli_right')); expect(code == 0, f'exit code {code}: {text[-800:]}')
    objs = model(DRAWN); hero.mark(objs, 'stylized_toon')
    got = hero.check(objs, quiet=True, drawn=('front', 'side'), overlays=[{'view': 'front', 'agree': .93}])
    said = [f for f in got if 'drawn' in f or 'drawing' in f]
    expect(any(f.severity == 'must fix' and 'drawn side view' in f for f in said) and any('front view agrees 93.0%' in f for f in said) and not any('drawn front view' in f for f in said), f'{said}')


if __name__ == '__main__': main()
