"""blender-art-director/drawing.py: a drawing measured, the model rendered at its scale, one laid over the other. The drawings are made here,
with widths that are known, and so is the model."""
SECONDS = 310
import contextlib, io, os, re, subprocess, sys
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
    t = drawing.trace(kept('sword', a), 1.70, leave_out=[(420, 290, 470, 710), (390, 295, 420, 315)])
    at = lambda z: min(t['rows'], key=lambda r: abs(r['z'] - z))
    expect(at(.80)['width'] is None and at(.80)['right'] is None and at(.80)['left'], f'a width beside a left-out box is not known: {at(.80)}')
    expect(not t['silhouette']['mask'][320:690, 455].any() and not any('left out' in n for n in t['notes']), 'what is left out is still in the figure')
    near(at(.80)['trunk'], 270, 2 * MM, 'the trunk beside it is'); near(at(.30)['width'], 240, 2 * MM, 'and the rows away from it are')
    a = figure(); a[2:16, 250:350, :3] = .1
    t = drawing.trace(kept('label', a), 1.70); right(t, 'a label above the head'); expect(any('left out' in n for n in t['notes']), f'{t["notes"]}')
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
    refused(figure(paper=.08, colour=(.6, .6, .7)), 'nearly black')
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
    finding.mark(scaled, {**finding.stamp(), 'mm_per_px': MM, 'tall': 1.70, 'soles': SOLES})                                    # as studio() writes it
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


def laid(name, a, paper=.85, **said):
    """A picture as studio() writes one: cut out, with its scale and soles in it."""
    cut = a.copy(); cut[np.abs(a[..., 0] - paper) < 1e-3] = 0; path = kept(name, cut)
    finding.mark(path, {**finding.stamp(), 'mm_per_px': MM, 'view': 'front', 'soles': SOLES, 'tall': 1.70, **said}); return path


def built(parts=DRAWN, **said): return laid('built', figure(parts), **said)


def filled(a, x0, y0, x1, y1): a = a.copy(); a[y0:y1, x0:x1, :3] = SKIN; return a


@case('drawing: the overlay says what is wrong with its sign and side: the height first, a part missing or too many, and nothing where a box hides it')
def _():
    t = drawing.trace(kept('asdrawn', figure()), 1.70)
    def over(render, of=t): r = drawing.overlay(of, render, out('said_over.png')); return r, [str(n) for n in r['notes']], [str(n) for n in finding.must_fix(r['notes'])]
    for top, mm, word in ((1.74, 40, 'taller'), (1.60, 100, 'shorter')):
        r, said, musts = over(built([(1.45, top, .23), *DRAWN[1:]]))
        expect(f'{mm} mm {word}' in musts[0], f'the height comes first: {musts}')
    r, said, musts = over(built(DRAWN[:4]))
    expect(any('the model is not there' in n for n in musts), f'a missing part is said: {said}')
    r, said, musts = over(built([*DRAWN[:2], (.95, 1.36, .391), *DRAWN[3:]]))
    expect(len(musts) == 1 and '15%' in musts[0], f'15 % too wide at the shoulders is a must fix: {said}')
    r, said, musts = over(laid('one_side', filled(figure(), 360, SOLES - 250, 400, SOLES - 50)))
    expect(any('right +80' in n and 'left of the picture +0' in n for n in musts), f'80 mm on the right of the picture: {said}')
    r, said, musts = over(built([*DRAWN[:4], (0, .60, .36)]))
    expect(.84 < r['agree'] < .89 and any(n.severity == 'should fix' and 'silhouettes agree' in n for n in r['notes']), f'{r["agree"]} {said}')
    hidden = drawing.trace(kept('asdrawn', figure()), 1.70, leave_out=[(361, SOLES - 260, 420, SOLES - 40)])
    r, said, musts = over(laid('one_side', filled(figure(), 360, SOLES - 250, 400, SOLES - 50)), hidden)
    expect(not any('too wide' in n for n in said) and any('something is left out there' in n for n in said), f'beside a left-out box nothing is judged: {said}')
    arms = drawing.trace(kept('person', person()), 1.70)
    r, said, musts = over(laid('fat', person(waist=.38), paper=PALE), arms)
    expect(any('the trunk is' in n and 'too wide' in n for n in musts), f'a waist 46 % too wide between arms that are right: {said}')
    got = hero._unlaid(('front',), [{'view': 'front', 'agree': None}], [])
    expect([f.severity for f in got] == ['must fix'], f'an overlay with no score is no overlay: {got}')


def halo(a, r, paper=.85):
    """The figure fading into its paper over 2 r pixels: no edge to be found."""
    out = a[..., :3]
    for axis in (0, 1):
        pad = [(r + 1, r) if k == axis else (0, 0) for k in range(3)]; c = np.cumsum(np.pad(out, pad, mode='edge'), axis=axis, dtype=np.float64)
        out = ((np.take(c, range(2 * r + 1, c.shape[axis]), axis) - np.take(c, range(0, c.shape[axis] - 2 * r - 1), axis)) / (2 * r + 1)).astype(np.float32)
    return np.dstack([out, a[..., 3]])


@case('drawing: the middle line is the head\'s, and uneven soles, a coarse drawing and heavy noise are said')
def _():
    t = drawing.trace(kept('oneside', with_(person(), (300, 300, 560, 860), c=SKIN)), 1.70); near(t['middle'], W / 2, 2, 'the middle line, with much to one side')
    expect(any('far from the middle of the body' in n for n in t['notes']), f'{t["notes"]}')
    a = person(); a[840:, 300:, :3] = PALE
    said = lambda a, words: expect(any(words in n for n in drawing.trace(kept('said', a), 1.70)['notes']), f'nothing says "{words}": {drawing.trace(kept("said", a), 1.70)["notes"]}')
    def refused(a, word):
        t = drawing.trace(kept('said', a), 1.70); expect(t['mm_per_px'] is None and any(word in n and n.severity == 'must fix' for n in t['notes']), f'{word}: {t["mm_per_px"]} {t["notes"]}')
    p = person(); refused(np.hstack([p[:, :510], p[:, 90:]]), 'two tall things'); refused(person(raised=True), 'narrower than a neck'); refused(halo(figure(), 30), 'fades into the paper')
    said(with_(p, (480, 60, 520, 100), c=(.8, .2, .2)), 'left out, at (480, 60, 520, 100)')
    t = drawing.trace(kept('said', with_(p, (470, 25, 472, 876))), 1.70); top = [r for r in t['rows'] if r['z'] > 1.6]
    expect(top and all(r['width'] is None for r in top), f'rows that a height line bounds have no width: {top}')
    said(a, 'lowest points of the two sides'); said(person(k=.2), 'one pixel of this drawing'); said(noisy(person(fill=(.2, .15, .2)), .12), 'so noisy')


def uneven():
    """A model that shows which side it is seen from: a nose to the front (-Y) and a bag on its own left (+X)."""
    objs = model(DRAWN)
    for name, place, size in (('nose', (0, -.17, 1.55), (.04, .14, .04)), ('bag', (.22, 0, .80), (.10, .08, .20))):
        bpy.ops.mesh.primitive_cube_add(size=1, location=place); o = bpy.context.object; o.name = name; o.scale = size; o.data.materials.append(objs[0].data.materials[0]); objs.append(o)
    bpy.context.view_layer.update(); return objs


def reach(path):
    """(how far the picture's ink goes left and right of the middle of the legs, mm)"""
    ink = review.load(path)[..., 3] > .5; mm = finding.marked(path)['mm_per_px']; xs = np.nonzero(ink.any(0))[0]
    low = np.nonzero(ink[np.nonzero(ink.any(1))[0][-1] - 5])[0]; middle = (low[0] + low[-1] + 1) / 2          # the legs are the same on both sides
    return (middle - xs[0]) * mm, (xs[-1] + 1 - middle) * mm


@case('drawing: studio shows each side from that side, without the scene\'s lamps and other things, in the asked pose, and leaves all as it was', slow=True)
def _():
    objs = uneven(); sc = bpy.context.scene; t = drawing.trace(kept('asdrawn', figure()), 1.70)
    first = drawing.studio(objs, t, out('sides'), views=['front', 'back', 'left', 'right', 'bust'], samples=1)
    (l, r), (bl, br) = reach(first['front']), reach(first['back'])
    expect(r > l + 40 and bl > br + 40, f'the bag is on the right from the front and on the left from behind: {l:.0f} {r:.0f}, {bl:.0f} {br:.0f}')
    (l, r), (rl, rr) = reach(first['left']), reach(first['right'])
    expect(l > r + 40 and rr > rl + 40, f'the nose looks left from its left side and right from the other: {l:.0f} {r:.0f}, {rl:.0f} {rr:.0f}')
    near(review.load(first['bust-0']).shape[0], (.32 + .08) * 1700 / MM, 6, 'a bust is the upper third')
    alone = review.load(first['front'])
    lamp = bpy.data.objects.new('red', bpy.data.lights.new('red', 'SUN')); lamp.data.color = (1, 0, 0); lamp.data.energy = 30; sc.collection.objects.link(lamp); lamp.rotation_euler = (1.2, 0, 0)
    bpy.ops.mesh.primitive_cube_add(size=.2, location=(.22, -.5, .4)); other = bpy.context.object
    again = drawing.studio(objs, t, out('sides'), views='front', samples=1)
    expect(np.abs(review.load(again['front']) - alone).max() < .05, 'a lamp or another thing of the scene is in the picture')
    bag = objs[-1]; o = objs[0]; o.shape_key_add(name='Basis'); keys = [o.shape_key_add(name=n) for n in ('wind', 'Gust_1', 'Fcl_EYE_Close')]
    for k in keys: k.value = 1
    bag.keyframe_insert('location', frame=1); bag.location.z = 1.2; bag.keyframe_insert('location', frame=10); sc.frame_set(1)
    seen, real = [], review.shoot
    def spy(*a, **k): seen.append((sc.cycles.seed, sc.cycles.use_animated_seed, [x.mute for x in keys], round(bag.location.z, 2))); return real(*a, **k)
    sc.cycles.seed, sc.cycles.use_animated_seed = 7, True
    try:
        review.shoot = spy; drawing.studio(objs, t, out('posed'), views=[{'name': 'run', 'frame': 10}, 'front'], samples=1)
    finally: review.shoot = real
    expect(seen == [(0, False, [True] * 3, 1.2), (0, False, [True] * 3, .8)], f'seed, blinking and wind, and the pose of each view: {seen}')
    expect(sc.frame_current == 1 and round(bag.location.z, 2) == .8 and sc.cycles.seed == 7 and not any(k.mute for k in keys), f'left as it was: frame {sc.frame_current}')
    count = lambda: (len(bpy.data.objects), len(bpy.data.cameras), len(bpy.data.lights), len(bpy.data.worlds), sc.camera, sc.world, other.hide_render, sc.frame_current)
    before = count()
    def boom(*a, **k): raise RuntimeError('the render failed')
    try:
        review.shoot = boom; drawing.studio(objs, t, out('broken'), views=[{'name': 'run', 'frame': 10}], samples=1)
    except RuntimeError: pass
    finally: review.shoot = real
    expect(count() == before, f'after a failed render the scene is not as it was: {before} {count()}')


@case('drawing: sweep takes one axis of a vector, shows each value through the scene\'s camera and puts it back also after an error', slow=True)
def _():
    o = model([(0, 1, .4)])[0]
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); bpy.context.scene.collection.objects.link(cam); bpy.context.scene.camera = cam; cam.location = (0, -5, .5); cam.rotation_euler = (1.5708, 0, 0)
    bpy.context.scene.render.resolution_x = bpy.context.scene.render.resolution_y = 512
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); bpy.context.scene.collection.objects.link(sun); sun.rotation_euler = (1.0, 0, 0); sun.data.energy = 4
    a = review.load(drawing.sweep((o.scale, 'x'), [.4, 1.6], out('axis.png'), cell=96, samples=1))
    expect((np.abs(a[-96:, :96, 0] - a[-96:, 96:, 0]) > .1).sum() > 150 and abs(o.scale.x - 1) < 1e-6, f'both pictures are the same, or the scale was left at {o.scale.x}')
    def change(v):
        if v == 3: raise RuntimeError('no')
        o.scale.x = v
    try: drawing.sweep(change, [2, 3], out('broken.png'), now=1.0, cell=64, samples=1)
    except RuntimeError: pass
    expect(abs(o.scale.x - 1) < 1e-6, f'left at {o.scale.x} after an error')


@case('drawing: a hat given by marks, a tail the model lacks, a mirrored side view, gaps by points and marks on nothing are each dealt with')
def _():
    hat = [(1.58, 1.70, .10), *[(z0, min(z1, 1.58), w) for z0, z1, w in DRAWN]]
    t = drawing.trace(kept('hat', figure(hat)), 1.58, marks=(round(SOLES - 790), SOLES))
    r = drawing.overlay(t, built(hat), out('hat_over.png'))
    expect(r['agree'] > .99 and not finding.must_fix(r['notes']), f'a hat and marks under it, the model as drawn: {r["agree"]} {r["notes"]}')
    t = drawing.trace(kept('tail', filled(figure(), 358, SOLES - 800, 440, SOLES - 450)), 1.70)
    r = drawing.overlay(t, built(), out('tail_over.png'))
    expect(not any('left of the picture -' in n and 'too narrow' in n for n in r['notes']) and all(x['left'] is None or abs(x['left']) <= 2 * MM for x in r['rows']),
           f'a tail on the right that the model lacks makes nothing wrong on the left: {r["notes"]}')
    one = filled(figure(), 360, SOLES - 780, 420, SOLES - 300)
    r = drawing.overlay(drawing.trace(kept('side', one), 1.70), laid('flipped', one[:, ::-1]), out('mirror_over.png'))
    expect(any('looks the other way' in n for n in r['notes']), f'a mirrored view is said: {r["notes"]}')
    a = figure(); a[450:520, 270:330, :3] = .85; path = kept('gaps', a)
    m = drawing.trace(path, 1.70, holes=[(300, 480)])['silhouette']['mask']; expect(not m[480, 300] and m[600, 300], 'a gap named by a point is counted as figure')
    t = drawing.trace(path, 1.70, marks=(2, 40)); expect(t['mm_per_px'] is None and finding.must_fix(t['notes']), f'marks over nothing: {t["notes"]}')
    t = drawing.trace(kept('bust', figure([(1.45, 1.70, .23), (1.36, 1.45, .12), (1.20, 1.36, .34)])), .25, marks=(SOLES - 850, SOLES - 725))
    expect(min(r['z'] for r in t['rows']) < -.08, f'a bust is measured below its chin mark too: {min(r["z"] for r in t["rows"])}')


@case('drawing: studio and overlay leave files and hand-made poses alone, and sweep says when a value did not hold', slow=True)
def _():
    o = model(DRAWN)[0]; t = drawing.trace(kept('asdrawn', figure()), 1.70)
    def raises(work, words):
        try: work()
        except ValueError as e: expect(words in str(e), str(e))
        else: expect(False, f'nothing was raised: {words}')
    os.makedirs(out('mine'), exist_ok=True); theirs = out('mine/front.png'); review.save(figure(), theirs); before = open(theirs, 'rb').read()
    raises(lambda: drawing.studio([o], t, out('mine'), views='front', samples=1), 'was not written by this kit')
    raises(lambda: drawing.overlay(t, built(), out('j_over.png'), json=theirs), 'was not written by this kit')
    expect(open(theirs, 'rb').read() == before, 'a drawing was written over')
    o.keyframe_insert('location', frame=1); o.location.x = .1
    raises(lambda: drawing.studio([o], t, out('lost'), views='front', samples=1), 'changed by hand')
    expect(abs(o.location.x - .1) < 1e-6, f'the pose set by hand was lost: {o.location.x}')
    o.location.x = 0; said = io.StringIO()
    with captions() as written, contextlib.redirect_stdout(said): drawing.sweep((o.location, 'x'), [.5, 1.0], out('keyed.png'), subject=[o], cell=64, samples=1)
    expect(any('(did not hold)' in w for w in written), f'the picture of a value that did not hold says so: {written}')
    expect('did not stay as set' in said.getvalue() or 'every picture is the same' in said.getvalue(), f'an animated value: {said.getvalue()[-400:]}')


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
    def run(parts, folder, *more):
        body = (f'import sys, bpy\nbpy.ops.wm.read_factory_settings(use_empty=True)\nsys.path.insert(0, {os.path.dirname(os.path.abspath(__file__))!r})\n'
                f'import test_drawing as t\nt.model({parts!r})\nsys.argv = ["blender", "--", {path!r}, "1.70", {folder!r}, "--json", {folder + ".json"!r}, *{list(more)!r}]\n'
                f'p = {script!r}\nexec(compile(open(p, encoding="utf-8").read(), p, "exec"), {{"__name__": "__main__", "__file__": p}})')
        p = subprocess.run([sys.executable, '-c', body], capture_output=True, text=True, errors='replace'); return p.returncode, p.stdout + p.stderr
    code, text = run(WRONG, out('cli_wrong')); expect(code == 1 and 'mm too wide' in text, f'exit code {code}: {text[-800:]}')
    expect(os.path.exists(out('cli_wrong/overlay.png')) and finding.read(out('cli_wrong.json'))[1], 'no overlay or no file')
    code, text = run(DRAWN, out('cli_right')); expect(code == 0, f'exit code {code}: {text[-800:]}')
    path = kept('cli_sheet', np.hstack([figure(), figure()]))
    code, text = run(DRAWN, out('cli_box'), '--box', f'0,0,{W},{H}'); expect(code == 0, f'one figure of a sheet, by --box: {code} {text[-800:]}')
    objs = model(DRAWN); hero.mark(objs, 'stylized_toon')
    got = hero.check(objs, quiet=True, drawn=('front', 'side'), overlays=[{'view': 'front', 'agree': .93}])
    said = [f for f in got if 'drawn' in f or 'drawing' in f]
    expect(any(f.severity == 'must fix' and 'drawn side view' in f for f in said) and any('front view agrees 93.0%' in f for f in said) and not any('drawn front view' in f for f in said), f'{said}')


# ------------------------------------------------------------------ a figure that is not a block, and the kinds of drawing people have

INK, PALE = (.12, .10, .13), .92


def person(tail=False, waist=.26, arms=True, spikes=False, hat=False, raised=False, cape=False, head=True, fill=SKIN, paper=PALE, line=3, k=1.0, skin=None, heads=None, ink=INK, truth=False):
    """A scripted figure of 1.70 m at 2 mm a pixel (k times finer): round head, arms held off the body, legs apart, soft edges. Lengths in m."""
    s = 3; h, w = int(H * k) * s, int(W * k) * s; y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    X = (x / s / k - W / 2) * MM / 1000; Z = (SOLES - y / s / k) * MM / 1000
    hh = 1.70 / heads if heads else .23                                   # the head's height; the body below is squeezed to leave it room
    Zh = Z; Z = Z * (1.47 / (1.70 - hh)) if heads else Z
    def oval(cx, cz, rx, rz, Z=None): return ((X - cx) / rx) ** 2 + (((Zh if Z is None else Z) - cz) / rz) ** 2 <= 1
    def slab(cx, z0, z1, wide): return (np.abs(X - cx) <= wide / 2) & (Z >= z0) & (Z <= z1)
    def limb(ax, az, bx, bz, r):
        t = np.clip(((X - ax) * (bx - ax) + (Z - az) * (bz - az)) / ((bx - ax) ** 2 + (bz - az) ** 2), 0, 1)
        return (X - ax - t * (bx - ax)) ** 2 + (Z - az - t * (bz - az)) ** 2 <= r * r
    m = slab(0, 1.40, 1.50, .09) | slab(0, 1.22, 1.43, .34) | slab(0, 1.05, 1.23, waist) | slab(0, .84, 1.06, .30)
    m |= slab(-.085, 0, .86, .11) | slab(.085, 0, .86, .11)
    top = oval(0, 1.70 - hh / 2, hh * .37, hh / 2) if head else np.zeros_like(m)
    held = limb(-.17, 1.39, -.40, .86, .035) | limb(.17, 1.39, .40, .86, .035) if arms else np.zeros_like(m)
    body = m; m = m | top | held; bare = top | held
    if tail: m |= oval(.12, 1.47, .045, .13, Z) | limb(.05, 1.64, .12, 1.56, .03)
    if spikes:
        for c in (-.05, 0, .05): m |= (np.abs(X - c) <= .025 * np.clip((1.745 - Z) / .085, 0, 1)) & (Z >= 1.66) & (Z <= 1.745)
    if hat: m |= slab(0, 1.66, 1.745, .17) | slab(0, 1.66, 1.68, .30)
    if raised: m |= limb(.17, 1.39, .24, 1.712, .032)
    if cape: m |= (np.abs(X) <= .18 + .22 * np.clip((1.4 - Z) / .9, 0, 1)) & (Z >= .45) & (Z <= 1.40)
    def cover(mm): return mm.reshape(h // s, s, w // s, s).mean((1, 3), dtype=np.float32)
    whole = cover(m)
    if line:
        e = m.copy()
        for _ in range(line * s): e[1:] &= e[:-1].copy(); e[:-1] &= e[1:].copy(); e[:, 1:] &= e[:, :-1].copy(); e[:, :-1] &= e[:, 1:].copy()
        inner = cover(e)
    else: inner = whole
    if skin is not None:                                                  # pale head and arms, the clothes in fill
        share = cover(bare) / np.maximum(whole, 1e-6); fill = np.array(fill, np.float32) + (np.array(skin, np.float32) - np.array(fill, np.float32)) * share[..., None]
    a = np.empty((h // s, w // s, 4), np.float32); a[...] = (paper, paper, paper, 1)
    a[..., :3] += (np.array(ink, np.float32) - paper) * whole[..., None] + (np.array(fill, np.float32) - np.array(ink, np.float32)) * inner[..., None]
    return (a, whole > .5, cover(body) > .5) if truth else a


def cut_out(a, paper=PALE):
    """The same as a render on a transparent ground: cover in the alpha."""
    out = a.copy(); alpha = np.clip(np.abs(a[..., :3] - paper).max(-1) / np.abs(np.array(INK) - paper).max(), 0, 1); out[..., 3] = (alpha > .35).astype(np.float32); return out


def blur(a, n):
    out = a.copy()
    for _ in range(n * 2):
        out[1:-1, :, :3] = (out[:-2, :, :3] + 2 * out[1:-1, :, :3] + out[2:, :, :3]) / 4
        out[:, 1:-1, :3] = (out[:, :-2, :3] + 2 * out[:, 1:-1, :3] + out[:, 2:, :3]) / 4
    return out


def turned(a, degrees):
    t = np.radians(degrees); h, w = a.shape[:2]; y, x = np.mgrid[0:h, 0:w]; cx, cy = w / 2, h / 2
    xs = np.clip(np.round(cx + (x - cx) * np.cos(t) - (y - cy) * np.sin(t)).astype(int), 0, w - 1); ys = np.clip(np.round(cy + (x - cx) * np.sin(t) + (y - cy) * np.cos(t)).astype(int), 0, h - 1)
    return a[ys, xs]


def with_(a, *boxes, c=INK):
    a = a.copy()
    for x0, y0, x1, y1 in boxes: a[y0:y1, x0:x1, :3] = c
    return a


def noisy(a, amount, seed=1): b = a.copy(); b[..., :3] = np.clip(b[..., :3] + np.random.default_rng(seed).normal(0, amount, (*a.shape[:2], 1)), 0, 1); return b


def shaded(a, field, paper=PALE):
    b = a.copy(); ground = np.abs(a[..., 0] - paper) < 2e-3; b[..., :3] = np.clip(b[..., :3] + (field * ground)[..., None], 0, 1); return b


def kinds():
    """(name, picture, JPEG quality or None): ordinary, awkward and impossible drawings of the one figure."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); u, v = x / W, y / H; p = person(); rng = np.random.default_rng(3)
    blot = np.kron(rng.normal(0, .06, (H // 20, W // 20)), np.ones((20, 20)))
    glow = .08 * np.exp(-((x - 300) / 170) ** 2 - ((y - 450) / 300) ** 2)
    small = person(k=.5); swatch = [(480 + 0, 60, 520, 100), (530, 60, 570, 100)]
    out = [('plain', p), ('no outline', person(line=0)), ('outline 1', person(line=1)), ('outline 7', person(line=7)), ('outline 12', person(line=12)),
           ('white paper', person(paper=1.0)), ('grey paper', person(paper=.7)), ('dark paper', person(paper=.45, fill=(.9, .8, .7))),
           ('dark figure', person(fill=(.2, .15, .2))), ('flat colour, no line', person(line=0, fill=(.3, .4, .7))),
           ('line art 3', person(fill=(PALE,) * 3)), ('line art 1', person(fill=(PALE,) * 3, line=1)), ('line art 8', person(fill=(PALE,) * 3, line=8)),
           ('gradient down', shaded(p, -.18 * v)), ('gradient across', shaded(p, -.18 * u)), ('gradient both', shaded(p, -.12 * u - .1 * v)),
           ('vignette', shaded(p, -.3 * ((u - .5) ** 2 + (v - .5) ** 2))), ('noise 2 %', noisy(p, .02)), ('noise 6 %', noisy(p, .06)), ('noise 12 %', noisy(p, .12)),
           ('blotches', shaded(p, blot)), ('glow', shaded(person(paper=.8), glow, .8)), ('ruled paper', with_(p, *[(0, k, W, k + 1) for k in range(40, H, 60)], c=(.6, .7, .9))),
           ('ink specks', with_(p, *[(int(a), int(b), int(a) + 2, int(b) + 2) for a, b in rng.integers(20, 580, (60, 2))])),
           ('blur 1', blur(p, 1)), ('blur 2', blur(p, 2)), ('blur 5', blur(p, 5)), ('turned 1 degree', turned(p, 1)), ('turned 3 degrees', turned(p, 3)),
           ('frame', with_(p, (0, 0, W, 4), (0, H - 4, W, H), (0, 0, 4, H), (W - 4, 0, W, H))), ('thin frame inside', with_(p, (12, 12, W - 12, 13), (12, H - 13, W - 12, H - 12), (12, 12, 13, H - 12), (W - 13, 12, W - 12, H - 12))),
           ('height line', with_(p, (520, 25, 522, 876))), ('height line close', with_(p, (420, 25, 422, 876))), ('centre line', with_(p, (300, 4, 301, 896))),
           ('dimension arrow', with_(p, (60, 25, 63, 875), (45, 25, 80, 28), (45, 872, 80, 875))), ('guide lines', with_(p, (0, 25, W, 26), (0, 875, W, 876))),
           ('word above', with_(p, *[(240 + 22 * i, 4, 256 + 22 * i, 18) for i in range(5)])), ('word below', with_(p, *[(240 + 22 * i, 884, 256 + 22 * i, 897) for i in range(5)])),
           ('word beside', with_(p, *[(530 + 14 * i, 420, 540 + 14 * i, 440) for i in range(5)])), ('colour swatches', with_(p, *swatch, c=(.8, .2, .2))),
           ('head study', with_(p, (460, 80, 550, 180), c=SKIN)), ('half-size figure beside', np.hstack([p, np.vstack([np.full((H - small.shape[0], small.shape[1], 4), (PALE, PALE, PALE, 1), np.float32), small])])),
           ('two figures', np.hstack([p, p])), ('two figures, hands touching', np.hstack([p[:, :510], p[:, 90:]])),
           ('floor line', with_(p, (150, 875, 450, 878))), ('floor shadow', with_(p, (175, 868, 425, 884), c=(.6, .6, .6))), ('floor wide', with_(p, (60, 870, 540, 890), c=(.5, .5, .5))),
           ('pale head', np.where((np.arange(H) < 165)[:, None, None], person(fill=(.96, .93, .90), paper=1.0, line=0), person(paper=1.0))),
           ('pale shoes', np.where((np.arange(H) > 830)[:, None, None], person(fill=(.96, .93, .90), paper=1.0, line=0), person(paper=1.0))),
           ('spikes', person(spikes=True)), ('tall hat', person(hat=True)), ('arm raised', person(raised=True)), ('cut at the knees', p[:620]), ('cut at one arm', p[:, 190:]),
           ('sword held out', with_(p, (500, 150, 510, 700), (400, 440, 500, 448))), ('banner touching', with_(p, (470, 40, 478, 460), (470, 40, 560, 140), (395, 440, 478, 447))),
           ('pencil with breaks', with_(person(fill=(PALE,) * 3, line=1), *[(0, k, W, k + 5) for k in range(30, 870, 45)], c=(PALE,) * 3)),
           ('landscape', np.hstack([np.full((H, 500, 4), (PALE, PALE, PALE, 1), np.float32), p, np.full((H, 500, 4), (PALE, PALE, PALE, 1), np.float32)])),
           ('twice as fine', person(k=2)), ('four times as fine', person(k=4)), ('half as fine', person(k=.5)), ('a fifth', person(k=.2)), ('tiny', person(k=.06))]
    rows = [(n, a, None) for n, a in out]
    rows += [('JPEG 30', noisy(p, .01), 30), ('JPEG 60', noisy(p, .02), 60), ('JPEG 95', p, 95)]
    ground = p.copy(); ground[cut_out(p)[..., 3] < .5] = 0; rows.append(('transparent', ground, None))
    return rows


def judge(name, a, jpeg, truth):
    """'right', 'said' or 'refused', or the word 'WRONG ...': a width off by more than two pixels with nothing said."""
    path = kept('kind', a) if jpeg is None else kept('kind', a, jpeg=True)
    t = drawing.trace(path, 1.70)
    if not t['mm_per_px']: return 'refused' if any(n.severity == 'must fix' for n in t['notes']) else 'WRONG: no number and no word'
    off = []; px = (3 if name == 'blur 5' else 2) * max(MM, t['mm_per_px'])          # very soft edges: three
    for z, w, trunk in truth:
        r = min(t['rows'], key=lambda r: abs(r['z'] - z))
        got, want = (r['trunk'], trunk) if name == 'sword held out' else (r['width'], w)       # a held thing is part of the width: the trunk says the body
        if None not in (got, want) and abs(got - want) > px + .01: off.append((z, round(got), round(want)))
    if not off: return 'right'
    return 'said' if any(n.severity in ('must fix', 'should fix') and 'one pixel' not in n for n in t['notes']) else f'WRONG: {off[:3]} {[str(n)[:60] for n in t["notes"]]}'


@case('drawing: some seventy kinds of drawing of one figure: each comes out right within two pixels, or is refused, or says what is doubtful')
def _():
    plain = drawing.trace(kept('person', person()), 1.70)
    truth = [(r['z'], r['width'], r['trunk']) for r in plain['rows'][1::2]]
    for z, w in ((1.20, None), (.40, 280)):
        if w: near(min(plain['rows'], key=lambda r: abs(r['z'] - z))['width'], w, 2 * MM, f'the plain figure at {z} m')
    near(plain['mm_per_px'], MM, .02, 'the plain figure')
    got = {name: judge(name, a, jpeg, truth) for name, a, jpeg in kinds()}
    wrong = {n: v for n, v in got.items() if v.startswith('WRONG')}
    for n, v in got.items(): print(f'  {n}: {v}')
    metric('drawing: kinds of drawing read right', sum(v == 'right' for v in got.values()), better='higher')
    expect(not wrong, '; '.join(f'{n}: {v}' for n, v in wrong.items()))


NAVY, FAIR = (.2, .2, .35), (.95, .78, .66)                               # dark clothes, pale skin: the case the owner has


def measured(a, mask, body, rows_unread=0.0):
    """What is wrong with the reading of a coloured figure against the numbers it was drawn from, as words; '' when nothing is."""
    t = drawing.trace(kept('coloured', a), 1.70)
    if not t['mm_per_px']: return f'refused: {[str(n)[:70] for n in t["notes"]]}'
    got = t['silhouette']['mask']; share = (got & mask).sum() / (got | mask).sum(); wrong = []
    if share < .97: wrong.append(f'the figure read shares {share:.1%} with the figure drawn')
    if abs(t['mm_per_px'] / (1700 / np.ptp(np.nonzero(mask.any(1))[0])) - 1) > .01: wrong.append(f'the scale is {t["mm_per_px"]:.3f}')
    ys = np.nonzero(mask.any(1))[0]
    for r in t['rows']:
        y = int(round(t['bottom'] - r['z'] * 1000 / t['mm_per_px'] - .5))
        if not ys[0] + 6 < y < ys[-1] - 6: continue
        xs = np.nonzero(mask[y])[0]; true = (xs[-1] + 1 - xs[0]) * MM
        level = np.ptp([np.ptp(np.nonzero(mask[k])[0]) for k in (y - 3, y, y + 3)]) * MM > 3 * MM          # an outline that runs level there
        if r['width'] is not None and not level and abs(r['width'] - true) > 3 * MM: wrong.append(f'at {r["z"]:.2f} m the width is {r["width"]:.0f}, drawn {true:.0f}')
        if body is not None and r['apart'] and r['trunk'] is not None and not level:
            runs = drawing._stretches(body[y]); true = (runs[-1][1] - runs[0][0]) * MM if runs else 0
            if abs(r['trunk'] - true) > 4 * MM: wrong.append(f'at {r["z"]:.2f} m the trunk is {r["trunk"]:.0f}, drawn {true:.0f}')
    unread = np.mean([r['width'] is None for r in t['rows']])
    if unread > rows_unread: wrong.append(f'{unread:.0%} of the rows have no width')
    return '; '.join(wrong[:3])


@case('drawing: coloured figures of two to eight heads, pale head and arms beside dark clothes, are read as drawn: without a line, with a thin one, scaled down, as a cut-off bust')
def _():
    wrong = {}
    for heads in (2, 3, 5, 7, 8):
        for name, k in (('no line', dict(line=0)), ('line 1', dict(line=1, ink=(.25, .2, .2))), ('line 3', dict(line=3)), ('line 2 at half', dict(line=1, k=.5)), ('cape', dict(line=0, cape=True))):
            a, mask, body = person(fill=NAVY, skin=FAIR, paper=.93, heads=heads, truth=True, **k)
            if 'k' in k:
                big = person(fill=NAVY, skin=FAIR, paper=.93, heads=heads, line=2)          # a drawing with a line of 2, scaled to half
                h, w = big.shape[:2]; a = (big[0:h:2, 0:w:2] + big[1:h:2, 0:w:2] + big[0:h:2, 1:w:2] + big[1:h:2, 1:w:2]) / 4
                a = a.astype(np.float32)
                t = drawing.trace(kept('coloured', a), 1.70)
                said = '' if t['mm_per_px'] and abs(t['mm_per_px'] / (2 * MM) - 1) < .015 and (t['silhouette']['mask'] & mask).sum() / (t['silhouette']['mask'] | mask).sum() > .95 else f'{t["mm_per_px"]}'
            else: said = measured(a, mask, None if k.get('cape') else body)          # under a cape the trunk is the cape
            if said: wrong[f'{heads} heads, {name}'] = said
    trimmed = with_(figure(colour=NAVY, paper=.93), (385, SOLES - 680, 388, SOLES - 480), c=FAIR)          # a pale trim on the outer side of dark cloth
    got = widths(drawing.trace(kept('coloured', trimmed), 1.70))[2]
    if abs(got - 346) > MM: wrong['a pale trim'] = f'the shoulders are {got:.0f} mm wide, drawn 346'
    for paper in (.93, 1.0):                                    # closed lines drawn by hand, wobbling and hatched inside, on clean paper
        pale = (paper - .005,) * 3; art, mask, _ = person(line=2, fill=pale, skin=pale, paper=paper, truth=True)
        yy, xx = np.mgrid[0:H, 0:W]; art[mask & ((xx + yy) % 9 == 0), :3] = .3
        by = np.clip(yy + np.round(2 * np.sin(xx / 13)).astype(int), 0, H - 1), np.clip(xx + np.round(3 * np.sin(yy / 11)).astype(int), 0, W - 1)
        t = drawing.trace(kept('hand', art[by]), 1.70); want = mask[by]
        got = t['silhouette']['mask'] if t['mm_per_px'] else np.zeros_like(want)
        if (got & want).sum() < .97 * (got | want).sum(): wrong[f'hand-drawn on {paper}'] = [str(n)[:80] for n in t['notes']]
    for n, v in wrong.items(): print(f'  {n}: {v}')
    expect(not wrong, f'{len(wrong)} read wrongly: ' + '; '.join(f'{n}: {v}' for n, v in list(wrong.items())[:4]))


# a mannequin of six heads with widths that can be changed, followed as the sentences say
DRAWN_MAN = dict(head=.22, neck=.09, chest=.36, waist=.26, hips=.32, leg=.12, arm=.07, tall=1.70)
PARTS = {'neck': (1.38, 1.47), 'chest': (1.18, 1.38), 'waist': (1.00, 1.18), 'hips': (.80, 1.00), 'leg': (0, .80), 'head': (1.47, 1.70)}


def mannequin(p):
    """The figure drawn from its widths: pale head and arms, dark clothes, six heads tall."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); X = (x + .5 - W / 2) * MM / 1000; Z = (SOLES - y - .5) * MM / 1000 * 1.70 / p['tall']
    a = np.full((H, W, 4), .93, np.float32); a[..., 3] = 1
    def paint(m, c): a[m, :3] = c
    for name in ('neck', 'chest', 'waist', 'hips'):
        z0, z1 = PARTS[name]; paint((np.abs(X) <= p[name] / 2) & (Z >= z0) & (Z <= z1), FAIR if name == 'neck' else NAVY)
    for s in (-1, 1): paint((np.abs(X - s * .085) <= p['leg'] / 2) & (Z >= 0) & (Z <= .82), NAVY)
    paint((X / (p['head'] / 2)) ** 2 + ((Z - 1.585) / .115) ** 2 <= 1, FAIR)
    for s in (-1, 1):
        t = np.clip(((X - s * .19) * (s * .23) + (Z - 1.35) * -.53) / (.23 ** 2 + .53 ** 2), 0, 1); paint((X - s * .19 - t * s * .23) ** 2 + (Z - 1.35 + t * .53) ** 2 <= (p['arm'] / 2) ** 2, FAIR)
    return a


def follow(model, rounds=8):
    """Lay over, read the first sentence that tells what to change, change the part at that height by that much. Returns (agreements, last notes)."""
    t = drawing.trace(kept('loop_drawn', mannequin(DRAWN_MAN)), 1.70); scores = []
    for _ in range(rounds):
        r = drawing.overlay(t, laid('loop_model', mannequin(model), paper=.93), out('loop_over.png')); scores.append(r['agree'])
        for n in r['notes']:
            tall = re.match(r'the model is (\d+) mm (taller|shorter)', n)
            if tall: model['tall'] += (-1 if tall[2] == 'taller' else 1) * int(tall[1]) / 1000; break
            m = re.match(r'at (\d\.\d\d) m(?: \(from (\d\.\d\d) to (\d\.\d\d) m\))?: (?:the (.+?) is )?(\d+) mm too (wide|narrow)', n)
            if not m or m[4] and 'apart' in m[4]: continue
            z = float(m[1]) if not m[2] else (float(m[2]) + float(m[3])) / 2; by = (-1 if m[6] == 'wide' else 1) * int(m[5]) / 1000
            name = 'leg' if m[4] and 'leg' in m[4] else next(k for k, (z0, z1) in PARTS.items() if z0 <= z <= z1)
            model[name] += by; break
        else: return scores, r['notes']
    return scores, r['notes']


@case('drawing: following the sentences word for word brings a wrongly built mannequin of six heads to 95 % or to heights that are named as not judged, rising every round')
def _():
    wrong = dict(DRAWN_MAN, chest=.46, waist=.36, hips=.24, leg=.16, head=.28, tall=1.60)
    scores, notes = follow(wrong); print(f'  {[round(s, 3) for s in scores]}'); [print(f'  {str(n)[:200]}') for n in notes]
    expect(all(b > a for a, b in zip(scores, scores[1:])), f'a round made it worse: {[round(s, 3) for s in scores]}')
    expect(scores[-1] > .95 or any('not judged' in n for n in notes), f'{scores[-1]:.1%} after {len(scores)} rounds: {[str(n)[:80] for n in notes]}')


def notes_of(a, **k): return [str(n) for n in drawing.trace(kept('said', a), 1.70, **k)['notes']]


def has(said, words): expect(any(words in n for n in said), f'nothing says "{words}": {said}')


@contextlib.contextmanager
def captions():
    """What is written on a sheet."""
    seen, real = [], finding.caption
    finding.caption = lambda text, *a, **k: (seen.append(text), real(text, *a, **k))[1]
    try: yield seen
    finally: finding.caption = real


@case('drawing: the trunk and what stands apart are given by side, and what cannot be trusted in a drawing is said by name')
def _():
    t = drawing.trace(kept('person', person()), 1.70); at = lambda z: min(t['rows'], key=lambda r: abs(r['z'] - z))
    expect(at(1.36)['trunk'] is None and at(1.00)['trunk'] and len(at(1.00)['apart']) == 2, f'arms joined give no trunk: {at(1.36)} {at(1.00)}')
    one = drawing.trace(kept('one', with_(person(arms=False), (420, SOLES - 500, 450, SOLES - 400), (330, SOLES - 452, 420, SOLES - 446), c=SKIN)), 1.70, rows=80)
    apart = [x for r in one['rows'] if .80 < r['z'] < .88 for x in r['apart']]; expect(apart and all(a > 200 and b > a for a, b in apart), f'what stands apart on the right: {apart}')
    has(notes_of(np.where((np.arange(H) < 165)[:, None, None], person(fill=(.97, .95, .93), paper=1.0, line=0), person(paper=1.0))), 'something pale')
    has(notes_of(with_(person(), (200, 25, 400, 60), c=SKIN)), 'as wide as shoulders')
    has(notes_of(with_(person(), (384, 4, 444, 180), (330, 150, 444, 180), c=SKIN)), 'far to the side')
    faint = drawing.trace(kept('faint', with_(person(), (345, 60, 380, 100), c=(.80, .80, .80))), 1.70)
    expect(not faint['silhouette']['mask'][80, 362], 'a faint patch near the head is not figure')
    loose = with_(person(head=False), (250, 45, 350, 115), c=SKIN); t = drawing.trace(kept('loose', loose), 1.70)
    expect(t['silhouette']['mask'][100, 300], f'a head that does not touch the neck is still the figure\'s: {t["notes"]}'); has([str(n) for n in t['notes']], 'stands free')
    has(notes_of(with_(person(), (60, 820, 540, 876), c=(.5, .7, .5))), 'several times as wide')
    sticker = person(paper=.8, line=0, fill=(.2, .2, .35)); m = np.abs(sticker[..., 0] - .8) > .05; wide = m
    for _ in range(9): wide = drawing._grow(wide)
    sticker[wide & ~m, :3] = .98; has(notes_of(sticker), 'sticker')
    has(notes_of(with_(person(), (269, 870, 271, 890))), 'the lowest thing drawn is only')
    for heads in (2, 3):
        said = notes_of(person(heads=heads, fill=(.2, .2, .35), skin=(.95, .78, .66))); expect(not any('top of the figure' in n for n in said), f'a sound head of a small figure: {said}')
    try: drawing.trace(kept('said', figure()), 1.70, holes='gaps')
    except ValueError as e: expect('gaps' in str(e), str(e))
    else: expect(False, 'a word holes= does not know was taken')


@case('drawing: parts are compared with the part they pair with, and where they do not pair nothing is said of the width, only that and why')
def _():
    t = drawing.trace(kept('person', person()), 1.70)
    def over(a, of=t, paper=PALE, **said):
        r = drawing.overlay(of, laid('m', a, paper=paper, **said), out('pair_over.png')); return r, [str(n) for n in r['notes']]
    r, said = over(with_(person(), (360, 300, 378, 345), c=SKIN)); has(said, 'left of the picture +0, right +')
    r, said = over(person(arms=False)); has(said, 'are not judged'); expect(r['judged'] < .9 and not any('trunk is' in n for n in said), f'where the parts do not pair: {said}'); has(said, 'of the heights could be judged')
    legs = drawing.trace(kept('legs', person()), 1.70)
    moved = person(); moved[SOLES - 420:SOLES + 2] = np.roll(moved[SOLES - 420:SOLES + 2], 2, axis=1)
    r, said = over(moved, legs); expect(not any('too narrow' in n or 'too wide' in n for n in said), f'legs 4 mm to the side are no fault: {said}')
    r, said = over(turned(person(waist=.36), 3)); has(said, 'leans'); has(said, 'laid at that best fit'); has(said, 'too wide'); expect(not any('(left of' in n for n in said), f'of a leaning model no side is named: {said}')
    r, said = over(person(paper=PALE), view='front'); expect(not any(n.severity != 'note' for n in r['notes']), f'the same figure: {said}')
    r, said = over(person(), soles=SOLES + 3); expect(not any('too narrow' in n or 'too wide' in n for n in said), f'where an outline runs level, a few pixels are no fault: {said}')
    neck = drawing.trace(kept('asdrawn', figure()), 1.70)
    r = drawing.overlay(neck, built([DRAWN[0], (1.36, 1.45, .134), *DRAWN[2:]]), out('pair_over.png'))
    expect(not finding.must_fix(r['notes']) and any(n.severity == 'should fix' and 'too wide' in n for n in r['notes']), f'14 mm on a neck is a should fix: {r["notes"]}')
    r = drawing.overlay(neck, built(), out('pair_over.png'), view='side'); expect(any('front view' in n for n in finding.must_fix(r['notes'])), f'{r["notes"]}')
    gap = figure(); gap[450:520, 270:330, :3] = .85; holed = figure(); holed[450:520, 270:330] = .85
    r, said = over(holed, drawing.trace(kept('gap', gap), 1.70), paper=.85); has(said, 'gap where the drawing is closed in')
    expect(any(n.severity == 'should fix' and 'holes=' in n for n in r['notes']), f'a hidden width asks for holes=: {said}')
    r, said = over(figure([*DRAWN[:4], (.08, .60, .24)]), neck, paper=.85, soles=SOLES - 40); has(said, 'at the legs or feet')
    hat = drawing.trace(kept('hat', person(hat=True)), 1.70); r, said = over(person(), hat)
    has(said, 'in doubt'); expect(not any('than the drawn figure' in n for n in finding.must_fix(r['notes'])), f'with the height in doubt the model is not to be changed first: {said}')
    loose = person(head=False); loose = with_(loose, (250, 25, 350, 115), c=SKIN)
    r, said = over(loose); expect(not any('mm shorter' in n for n in said), f'a part of the model that stands free is the model: {said}')
    r, said = over(with_(person(), (560, 300, 570, 500), c=SKIN)); expect(not any('left out' in n for n in said), f'a part of the model that stands apart counts: {said}')
    open_ = figure(); open_[450:520, 270:330, :3] = .85
    r = drawing.overlay(drawing.trace(kept('open', open_), 1.70, holes='gap'), kept('plain_render', open_), out('pair_over.png')); expect(r['only_render'] < .001, f'a gap of the render stays a gap: {r["only_render"]}')
    with captions() as seen: r = drawing.overlay(neck, built(WRONG), out('pair_over.png'))
    expect(any('+156 mm' in s for s in seen), f'the picture is labelled with the sign of the sentence: {seen}')
    blank, m = np.full((400, 100, 3), .5, np.float32), np.zeros((400, 100), bool); m[50:350, 30:70] = True
    with captions() as seen: drawing._sheet(out('labels.png'), blank, blank, m, m, ~m, [(.50, 50), (.505, -40), (.20, 30)], 390, MM, {'agree': 1, 'only_render': 0, 'only_drawing': 0})
    expect(any('+1 more in the notes' in s for s in seen) and any('0.50 m  +50' in s for s in seen) and any('0.20 m  +30' in s for s in seen), f'a label that found no room is counted: {seen}')
    try: drawing.overlay(neck, built(), out('pair_over.jpg'))
    except ValueError as e: expect('PNG' in str(e), str(e))
    else: expect(False, 'a PNG was written under another ending')
    theirs = out('theirs.png'); review.save(figure(), theirs)
    for work in (lambda: drawing.overlay(neck, built(), theirs), lambda: drawing.sweep((bpy.context.scene, 'frame_current'), [1, 2], theirs)):
        try: work()
        except ValueError as e: expect('not written by this kit' in str(e), str(e))
        else: expect(False, 'a picture of the person was replaced')


@case('drawing: on a bust the crown given says where the model is laid, and without it that is said')
def _():
    bust = figure([(1.45, 1.70, .23), (1.36, 1.45, .12), (1.20, 1.36, .34)]); t = drawing.trace(kept('bust', bust), .25, marks=(SOLES - 850, SOLES - 725))
    tall = built([(1.70, 1.75, .06), *DRAWN])
    r = drawing.overlay(t, tall, out('crown_over.png'), crown=1.70); expect(r['agree'] > .97 and not any('best fit' in n for n in r['notes']), f'laid with the drawn crown at 1.70 m: {r["agree"]} {r["notes"]}')
    r = drawing.overlay(t, tall, out('crown_over.png')); has([str(n) for n in r['notes']], 'Give crown=')


@case('drawing: hero.check judges every overlay, and one of another model, drawing or state is not accepted')
def _():
    objs = model(DRAWN); o = objs[0]; o.shape_key_add(name='Basis'); k = o.shape_key_add(name='wind'); k.data[0].co.x -= .05; k.value = 1; bpy.context.view_layer.update()
    os.makedirs(out('a'), exist_ok=True); os.makedirs(out('b'), exist_ok=True); review.save(figure(), out('a/front.png')); review.save(figure(WRONG), out('b/front.png'))
    now = drawing.prints(objs, bpy.context.scene.frame_current)
    good = {'view': 'front', 'agree': .99, 'judged': 1, 'parts': now, 'frame': bpy.context.scene.frame_current, 'drawing': 'front.png', 'digest': drawing.digest(out('a/front.png')), 'notes': []}
    ask = lambda overlays, drawn={'front': out('a/front.png')}: [(f.severity, str(f)) for f in hero._unlaid(drawn, overlays, objs)]
    expect([s for s, _ in ask([good])] == ['note'] and k.value == 1 and not k.mute, f'a sound overlay, with a wind key on: {ask([good])}')
    got = ask([good], {'front': out('b/front.png')}); expect(any(s == 'must fix' and 'another drawing' in f for s, f in got), f'another drawing of the same name: {got}')
    bad = {**good, 'agree': .4, 'judged': .5, 'notes': [finding.must('at 1.00 m: 300 mm too wide', 'Narrow it')]}
    got = ask([bad, good]); expect(any(s == 'must fix' and '300 mm' in f for s, f in got) and any(s == 'should fix' and 'agrees 40.0%' in f for s, f in got) and any(s == 'should fix' and 'could not be judged' in f for s, f in got), f'the worst of two counts: {got}')
    got = ask([{**good, 'view': 'left'}], ('side',)); expect([s for s, _ in got] == ['note'], f'side is left: {got}')
    o.data.shape_keys.key_blocks[0].data[4].co.x *= .5; o.data.update(); bpy.context.view_layer.update()
    got = ask([good]); expect(any(s == 'must fix' and 'not of the model as it is now' in f for s, f in got), f'a point moved inside the box: {got}')


@case('drawing: studio refuses a colour set by hand over its key, and the command passes on what it is told')
def _():
    objs = model(DRAWN); sc = bpy.context.scene; inp = objs[0].data.materials[0].node_tree.nodes['Principled BSDF'].inputs[0]
    inp.keyframe_insert('default_value', frame=1); inp.default_value = (0, 1, 0, 1); t = drawing.trace(kept('asdrawn', figure()), 1.70)
    try: drawing.studio(objs, t, out('hand'), views='front', samples=1)
    except ValueError as e: expect('default_value' in str(e) and tuple(inp.default_value)[:2] == (0, 1), f'{e} {tuple(inp.default_value)}')
    else: expect(False, f'rendered over a value set by hand: {tuple(inp.default_value)}')
    curve = bpy.data.curves.new('lock', 'CURVE'); curve.bevel_depth = .02; line = curve.splines.new('POLY'); line.points.add(1); line.points[0].co, line.points[1].co = (.2, 0, 1.5, 1), (.2, 0, 1.7, 1)
    lock = bpy.data.objects.new('lock', curve); sc.collection.objects.link(lock)
    sheet = kept('cmd', np.hstack([figure(), figure()])); seen = {}
    real = drawing.studio, drawing.overlay, sys.argv
    def studio(subject, t, folder, views): seen.update(subject=[o.name for o in subject], t=t, view=views); return {views: 'x'}
    def overlay(t, shot, sheet, crown=None): seen.update(crown=crown); return {'notes': []}
    try:
        drawing.studio, drawing.overlay = studio, overlay
        sys.argv = ['blender', '--', sheet, '.25', out('cmd'), '--box', f'0,0,{W},{H}', '--marks', f'{SOLES - 850},{SOLES - 725}', '--leave-out', '0,0,10,10', '--belongs', '20,20', '--view', 'left', '--crown', '1.7']
        drawing._command()
        expect(seen['view'] == 'left' and seen['crown'] == 1.7 and 'lock' in seen['subject'] and seen['t']['marks'] == (SOLES - 850, SOLES - 725) and seen['t']['leave_out'] == [(0, 0, 10, 10)] and any('belongs names (20, 20)' in n for n in seen['t']['notes']), f'{ {k: v for k, v in seen.items() if k != "t"} }')
        seen.clear(); sys.argv[-3] = 'full'; said = io.StringIO()
        with contextlib.redirect_stdout(said):
            try: drawing._command()
            except SystemExit: pass
        expect(not seen and 'check itself failed' in said.getvalue(), f'an unknown view: {said.getvalue()[-300:]}')
    finally: drawing.studio, drawing.overlay, sys.argv = real


def curved(arm, label=False):
    """A figure of curves on a pale blue-grey ground, its right arm (left of the picture) in `arm`; hand and cuff are red on any ground."""
    ground = (205 / 255, 212 / 255, 220 / 255); a = np.full((H, W, 4), 1, np.float32); a[..., :3] = ground; yy, xx = np.mgrid[0:H, 0:W]
    red, skin = (.55, .3, .3), (.9, .7, .6)
    def oval(cx, cy, rx, ry, c): a[((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1, :3] = c
    def bone(p, q, r, c):
        d = np.subtract(q, p).astype(float); u = np.clip(((xx - p[0]) * d[0] + (yy - p[1]) * d[1]) / (d @ d), 0, 1); a[np.hypot(xx - p[0] - u * d[0], yy - p[1] - u * d[1]) <= r, :3] = c
    oval(300, 190, 55, 68, skin); bone((300, 240), (300, 300), 22, skin)
    bone((265, 310), (190, 400), 22, arm); bone((190, 400), (180, 520), 19, arm); oval(179, 545, 22, 30, red); bone((184, 440), (180, 520), 19, red)
    bone((335, 310), (410, 400), 22, red); bone((410, 400), (420, 520), 19, red); oval(421, 545, 22, 30, skin)
    oval(300, 415, 68, 145, (.2, .2, .4)); bone((272, 520), (266, 850), 27, (.2, .2, .3)); bone((328, 520), (334, 850), 27, (.2, .2, .3))
    if label: a[40:70, 60:200, :3] = .1
    return a, np.abs(a[..., :3] - np.array(ground, np.float32)).max(-1) > .01


@case('drawing: a part lost to the ground is not held against the model: its heights are not judged until the caller says what stands beside the figure')
def _():
    _, true = curved((.55, .3, .3)); lost = kept('lost', curved((200 / 255, 194 / 255, 209 / 255))[0])
    ink = np.zeros((H, W, 4), np.float32); ink[true] = (.5, .3, .2, 1); right_ = kept('right_model', ink); rows = np.nonzero(true.any(1))[0]
    finding.mark(right_, {**finding.stamp(), 'mm_per_px': 1700 / (rows[-1] - rows[0] + 1), 'view': 'front', 'soles': float(rows[-1] + 1), 'tall': 1.70})
    def over(**k):
        t = drawing.trace(lost, 1.70, **k); return t, drawing.overlay(t, right_, out('lost_over.png'))
    t, r = over(); said = [str(n) for n in r['notes']]
    expect(r['agree'] > .99, f'what stands beside counts for neither: {r["agree"]}')
    expect(any('beside the figure is left out' in n and 'belongs=' in n for n in said), f'what to say is named: {said}')
    expect(not finding.must_fix(r['notes']) and any('beside the figure was left out here' in n for n in said) and r['judged'] < .75, f'no instruction from a figure with a part lost: {said}')
    expect(any(x['width'] is None for x in t['rows'] if .9 < x['z'] < 1.2), f'nor a width: {[x["width"] for x in t["rows"]]}')
    _, r = over(belongs=[(180, 500)]); expect(r['agree'] > .97 and r['judged'] > .9 and not finding.must_fix(r['notes']), f'said to belong: {r["agree"]} {r["judged"]} {r["notes"]}')
    _, r = over(leave_out=[(150, 415, 210, 580)]); expect(not any('beside the figure was left out here' in n for n in r['notes']), f'said not to belong: {r["notes"]}')
    t = drawing.trace(lost, 1.70, belongs=[(20, 20)]); expect(any('nothing left out lies there' in n for n in t['notes']), f'{t["notes"]}')
    t = drawing.trace(kept('labelled', curved((.55, .3, .3), label=True)[0]), 1.70)
    expect(all(x['width'] for x in t['rows']) and not any('beside the figure' in n for n in t['notes']), f'a label above the head changes nothing: {t["notes"]}')


def lay_true(t, true, height):
    """The right model of a curved figure: its true silhouette as studio() would write it."""
    ink = np.zeros((H, W, 4), np.float32); ink[true] = (.5, .3, .2, 1); path = kept('right_curved', ink); rows = np.nonzero(true.any(1))[0]
    finding.mark(path, {**finding.stamp(), 'mm_per_px': height * 1000 / (rows[-1] - rows[0] + 1), 'view': 'front', 'soles': float(rows[-1] + 1), 'tall': height})
    return drawing.overlay(t, path, out('curved_over.png'))


@case('drawing: eyes and a mouth inside a face of the ground\'s tone are the figure\'s own: no piece beside it, no gap, every height judged')
def _():
    ground = np.array((246, 238, 222)) / 255; a = np.full((H, W, 4), 1, np.float32); a[..., :3] = ground; yy, xx = np.mgrid[0:H, 0:W]; true = np.zeros((H, W), bool)
    def oval(cx, cy, rx, ry): return ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1
    for part, colour in (((np.abs(xx - 300) < 130) & (yy > 465) & (yy < 870), (.2, .2, .45)), (oval(300, 340, 120, 140), np.array((255, 232, 212)) / 255)):
        rim = part
        for _ in range(3): rim = drawing._grow(rim)
        a[rim, :3] = .1; a[part, :3] = colour; true |= rim
    for x in (250, 350): a[oval(x, 330, 18, 28), :3] = (.15, .3, .5)
    a[oval(300, 440, 30, 8), :3] = (.6, .2, .2)
    t = drawing.trace(kept('face', a), 1.30); r = lay_true(t, true, 1.30)
    expect(not any(n.severity != 'note' or 'closed in' in n for n in r['notes']) and r['judged'] == 1 and r['agree'] > .99, f'{r["judged"]} {r["agree"]} {r["notes"]}')
    expect(all(x['width'] for x in t['rows']), f'{[x["width"] for x in t["rows"]]}')


@case('drawing: a shade in the ground\'s tone at the edge of the figure leaves those heights unjudged, and is no instruction')
def _():
    _, true = curved((.55, .3, .3)); a = curved((.55, .3, .3))[0]; yy, xx = np.mgrid[0:H, 0:W]
    def bone(p, q, r, c):
        d = np.subtract(q, p).astype(float); u = np.clip(((xx - p[0]) * d[0] + (yy - p[1]) * d[1]) / (d @ d), 0, 1); a[np.hypot(xx - p[0] - u * d[0], yy - p[1] - u * d[1]) <= r, :3] = c
    bone((408, 410), (418, 515), 19, (200 / 255, 195 / 255, 209 / 255)); bone((418, 410), (428, 515), 9, (.55, .3, .3))          # the inner side of the other forearm is a pale shade
    t = drawing.trace(kept('shaded', a), 1.70); r = lay_true(t, true, 1.70)
    expect(not finding.must_fix(r['notes']) and any("nearly the ground's tone" in n for n in r['notes']) and r['judged'] > .6, f'{r["judged"]} {r["notes"]}')
    expect(any(x['width'] is None for x in t['rows'] if .85 < x['z'] < 1.0), f'nor a width: {[x["width"] for x in t["rows"]]}')


if __name__ == '__main__': main()
