"""toon(kind=) and ink(tint=True) of blender-cel-shading: the shade of each material is the stated multiple of its paint, a call without
them is what it was, cel_check reports grey shade and white that is too bright, and the look file holds it all.
"""
SECONDS = 60
import colorsys, contextlib, io, json, math, os
from harness import case, expect, near, flagged, main, use, out, pixels
use('blender-modeling', 'blender-cel-shading')
import bpy
import numpy as np
from mathutils import Vector
import build as b, toon as t, cel_check as cc, look

# written here again, so that a changed table in toon.py is noticed: (light paint, dark paint, brightness of each end) or one factor
FACTORS = {'gear': (.52, .52, .64), 'hair': (.60, .60, .74)}
ENDS = {'skin': ((.927, .765, .78), (.80, .74, .78), .40, .88), 'cloth': ((.79, .78, .92), (.62, .62, .76), .20, 1.0)}
LINES = {'skin': (.58, .33, .29), 'cloth': (.38, .36, .48), 'gear': (.30, .29, .38), 'hair': (.40, .37, .50), None: (.38, .34, .44)}


def rgb(h): return np.array([int(h.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def ball(name='ball', material=None, at=(0, 0, 0), radius=.5):
    o = b.lathe(name, [(0, -radius)] + [(radius * math.cos(a), radius * math.sin(a)) for a in [-1.5708 + 3.1416 * k / 24 for k in range(1, 24)]] + [(0, radius)], at=at, segments=48, material=material)
    o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons)); return o


def stage(light=(-1, -1, 0)):
    bpy.ops.wm.read_factory_settings(use_empty=True); t.setup((160, 120), transparent=True); sc = bpy.context.scene; sc.eevee.taa_render_samples = 16
    t.light(light)
    cam = bpy.data.cameras.new('cam'); cam.type = 'ORTHO'; cam.ortho_scale = 1.6; c = bpy.data.objects.new('cam', cam); sc.collection.objects.link(c)
    c.location = (0, -6, 0); c.rotation_euler = (math.pi / 2, 0, 0); sc.camera = c


def render(name):
    sc = bpy.context.scene; sc.render.filepath = out(name + '.png'); bpy.ops.render.render(write_still=True); return pixels(sc.render.filepath)


def share(a, colour, tol=1.6 / 255):
    solid = a[..., 3] > .99
    return float((np.abs(a[..., :3] - rgb(colour)).max(-1) < tol)[solid].mean())


def stated(paint, kind):
    p = rgb(paint)
    if kind in ENDS:
        up, down, low, high = ENDS[kind]; light = min(1.0, max(0.0, (float(p @ (.2126, .7152, .0722)) - low) / (high - low))); f = [k + (w - k) * light for w, k in zip(up, down)]
    else: f = FACTORS[kind]
    return '#%02x%02x%02x' % tuple(int(round(float(x) * 255)) for x in p * f)


def warmth(h): r, g, bl = rgb(h); return (r - bl) / max(r, 1e-6)


def refused(call, word):
    try: call()
    except ValueError as e: expect(word in str(e), f'refused for another reason: {e}')
    else: expect(False, f'accepted: {word}')


@case('light skin goes rosy and white cloth lavender, and no skin goes greyer in shade')
def _():
    stage()
    got = rgb(t.kind_shade('#ffdec8', 'skin')) * 255; expect(np.abs(got - (236, 170, 156)).max() <= 2, f'light skin in shade is {got}')
    white = t.toon('shirt', '#fffcf6', kind='cloth')['cel']; got = rgb(white['shadow']) * 255
    expect((got >= (176, 172, 206)).all() and np.abs(got - (195, 190, 219)).max() <= 4 and 246 <= rgb(white['base']).max() * 255 <= 249, f'white cloth {white["base"]}, in shade {got}')
    sat = lambda c: float((rgb(c).max() - rgb(c).min()) / rgb(c).max())
    for skin in ('#ffdec8', '#c6865a', '#8d5536', '#4a2c20'):
        sh = t.kind_shade(skin, 'skin'); expect(sat(sh) >= sat(skin) - .01 and rgb(sh).max() < rgb(skin).max(), f'{skin} in shade is {sh}')


@case('fault: a yellow paint goes warm in shade, not olive')
def _():
    stage()
    for kind, paint, want in (('hair', '#e8c476', (185, 130, 75)), ('gear', '#e0ac45', (165, 100, 40))):
        got = rgb(t.kind_shade(paint, kind)) * 255; expect(np.abs(got - want).max() <= 14, f'{kind} {paint} in shade is {got}, wanted about {want}')
    sat = lambda c: float((rgb(c).max() - rgb(c).min()) / rgb(c).max())
    for kind in ('hair', 'gear', 'cloth'):
        for paint in ('#e8c476', '#e0ac45', '#ffd700', '#f0e040', '#b09030', '#d8a860'):
            sh = t.kind_shade(paint, kind); r, g, bl = rgb(sh)
            expect(g <= .755 * r and sat(sh) >= sat(paint) - .01, f'{kind} {paint}: shade {sh}, green {g / r:.2f} of red, saturation {sat(sh):.2f} for {sat(paint):.2f}')
            for of in (kind, None):
                line = t.line_of(paint, of); r, g, bl = rgb(line); expect(g <= .76 * r and rgb(line).max() < .7 * rgb(paint).max(), f'{of} {paint}: line {line}, green {g / r:.2f} of red')


@case('each kind makes its shade from its paint, and takes the step of its kind')
def _():
    stage()
    for kind, paint in (('skin', '#ffdcc6'), ('cloth', '#c8ccd8'), ('cloth', '#2b2a36'), ('gear', '#506a8a'), ('hair', '#b4532f')):
        got = t.toon(f'{kind} {paint}', paint, kind=kind, lift=0)['cel']
        expect(got['base'] == paint and got['shadow'] == stated(paint, kind), f'{kind} {paint}: lit {got["base"]}, shade {got["shadow"]}, stated {stated(paint, kind)}')
        want = {'skin': (.04, .014), 'hair': (.04, .012), 'cloth': (.02, .012), 'gear': (.02, .012)}[kind]
        expect(abs(got['at'] - want[0]) < 1e-6 and abs(got['soft'] - want[1]) < 1e-6, f'{kind}: step at {got["at"]:.3f}, soft {got["soft"]:.3f}')
    own = t.toon('own', '#ffdcc6', '#aa4455', at=.1, soft=.02, kind='skin')['cel']
    expect(own['shadow'] == '#aa4455' and abs(own['at'] - .1) < 1e-6 and abs(own['soft'] - .02) < 1e-6, f'what is given by hand must win: {dict(own)}')
    refused(lambda: t.toon('x', '#ffffff', kind='leather'), 'kind=')
    refused(lambda: t.toon('x', '#ffffff', ceiling=0), 'ceiling=')
    refused(lambda: t.toon('x', '#ffffff', lift=2), 'lift=')


@case('without kind= and tint= a material and a line are what they were')
def _():
    stage()
    for paint in ('#ffffff', '#5a6fa8'):
        m = t.toon('plain ' + paint, paint); got = dict(m['cel'])
        expect(got == {'base': paint, 'shadow': t.shadow_of(paint), 'at': got['at'], 'soft': got['soft']} and abs(got['at'] - .02) < 1e-6 and abs(got['soft'] - .012) < 1e-6, f'{paint}: {got}')
        expect(sum(n.bl_idname == 'ShaderNodeMix' for n in m.node_tree.nodes) == 1, f'{paint}: a mix that was not there before')
    o = ball(material=m); mod = t.ink(o, .02)
    expect([s.material.name for s in o.material_slots] == ['plain #5a6fa8', 'ink #3a2a35'] and mod.material_offset == 1, f'{[s.material.name for s in o.material_slots]}, offset {mod.material_offset}')


@case('the rendered shade is the stated multiple of the lit paint, within a step of 8-bit colour', needs='eevee', slow=True)
def _():
    for kind, paint in (('skin', '#ffdcc6'), ('cloth', '#c8ccd8'), ('gear', '#506a8a'), ('hair', '#b4532f')):
        stage(light=(-1, -.1, 0)); ball(material=t.toon(kind, paint, kind=kind, lift=0)); a = render('kind ' + kind)
        lit, dark = share(a, paint), share(a, stated(paint, kind))
        expect(lit > .25 and dark > .25, f'{kind}: {lit:.0%} of the ball is the paint and {dark:.0%} the stated shade {stated(paint, kind)}')


@case('white cloth stops under the ceiling, and ceiling=1 leaves it white')
def _():
    stage()
    got = t.toon('shirt', '#ffffff', kind='cloth')['cel']['base']
    near(float(rgb(got)[0]), .97, .003, 'the capped white on the screen')
    expect(t.toon('paper', '#ffffff', kind='cloth', ceiling=1)['cel']['base'] == '#ffffff' and t.toon('skin', '#ffffff', kind='skin')['cel']['base'] == '#ffffff', 'only cloth has a ceiling unless one is asked')


@case('shade on cloth that faces the viewer is lighter by the lift, and the rim of it is not', needs='eevee', slow=True)
def _():
    stage(light=(0, 1, .05))                                 # from behind: all the camera sees is shade
    m = t.toon('coat', '#8090b0', kind='cloth', lift=.1); ball(material=m); a = render('lift')
    dark, lifted = m['cel']['shadow'], m['cel']['lift']
    near(float(rgb(lifted)[2] / rgb(dark)[2]), 1.1, .02, 'the lifted shade over the shade')
    expect(share(a, lifted) > .2 and share(a, dark) > .15, f'{share(a, lifted):.0%} of the ball is the lifted shade {lifted} and {share(a, dark):.0%} the shade {dark}')
    h, w = a.shape[:2]; expect(np.abs(a[h // 2, w // 2, :3] - rgb(lifted)).max() < 2 / 255, f'the middle of the ball is {a[h // 2, w // 2, :3]}, not {lifted}')


@case('a tinted line takes its colour from the paint under it, warmer on skin than on black cloth')
def _():
    stage()
    skin, cloth = t.toon('skin', '#ffdcc6', kind='skin'), t.toon('black', '#2b2a36', kind='cloth')
    one, two = ball('face', skin, (-.5, 0, 0), .3), ball('coat', cloth, (.5, 0, 0), .3)
    t.ink([one, two], .02, tint=True)
    lines = [look.read_ink(o.material_slots[o.modifiers['ink'].material_offset].material) for o in (one, two)]
    expect(warmth(lines[0]) > warmth(lines[1]) + .3, f'skin line {lines[0]}, black cloth line {lines[1]}')
    for line, paint in zip(lines, ('#ffdcc6', '#2b2a36')): expect(rgb(line).max() < rgb(paint).max() * .7, f'{line} is not a dark tint of {paint}')
    t.ink([one, two], .02, tint=True); expect(len(one.material_slots) == 2, f'a second call adds slots: {[s.material.name for s in one.material_slots]}')


def _two_paints():
    o = ball('both', t.toon('skin', '#ffdcc6', kind='skin'), radius=.5); o.data.materials.append(t.toon('black', '#2b2a36', kind='cloth'))
    for p in o.data.polygons: p.material_index = int(p.center.x > 0)
    return o


@case('an object of two paints has two line colours, in the render and in the mesh', needs='eevee', slow=True)
def _():
    stage(light=(0, -1, 0)); o = _two_paints(); t.ink(o, .05, tint=True); a = render('two lines')
    left, right = t.line_of('#ffdcc6', 'skin'), t.line_of('#2b2a36', 'cloth'); w = a.shape[1]
    expect(share(a[:, :w // 2], left) > .03 and share(a[:, w // 2:], right) > .03 and share(a[:, :w // 2], right) < .005, f'{share(a[:, :w // 2], left):.1%} {left} on the left, {share(a[:, w // 2:], right):.1%} {right} on the right')
    t.ink_mesh(o, .05, tint=True)
    got = {(o.data.materials[p.material_index].name, int(p.center.x > 0)) for p in o.data.polygons if o.data.attributes['ink_shell'].data[p.index].value}
    expect(got == {('ink ' + left, 0), ('ink ' + right, 1)}, f'the shell of each half: {sorted(got)}')
    t.ink(o, .05, tint=True); expect('ink_shell' not in o.data.attributes and len(o.material_slots) == 4, f'back to a modifier: {[s.material.name for s in o.material_slots]}')


@case('fault: a grey shadow on white cloth is reported, and so is one that lost its colour')
def _():
    stage(); o = ball(material=t.toon('shirt', '#f4f4f4', '#9c9c9c', kind='cloth'))
    said = cc.check([o], quiet=True); expect(flagged(said, 'shirt', 'is grey'), f'{said}')
    o = ball('b', t.toon('tie', '#e02020', '#6a5450'), (1, 0, 0)); said = cc.check([o], quiet=True); expect(flagged(said, 'tie', 'is grey'), f'{said}')


@case('fault: white above the ceiling is reported')
def _():
    stage(); o = ball(material=t.toon('shirt', '#ffffff', kind='cloth', ceiling=1))
    said = cc.check([o], quiet=True); expect(flagged(said, 'shirt', 'above the cap'), f'{said}')


@case('the shades and whites the kit makes are not reported')
def _():
    stage(); objs = []
    for kind in (None, 'skin', 'cloth', 'gear', 'hair'):
        for paint in ('#ffffff', '#f3e6c8', '#808080', '#101014', '#e2574c', '#ffdcc6', '#2b2a36'):
            if paint == '#ffffff' and kind not in ('cloth', 'skin'): continue      # only cloth is capped: other whites are above the ceiling
            if kind == 'skin' and paint not in ('#ffdcc6', '#f3e6c8', '#e2574c'): continue      # the skin multiple on a neutral paint is warm by itself
            objs.append(ball(f'{kind} {paint}', t.toon(f'{kind} {paint}', paint, kind=kind)))
    objs.append(ball('eye', t.toon('eyewhite', '#fffdf8', '#d9d3ea', at=-1)))
    said = [str(n) for n in cc.check(objs, quiet=True) if 'is grey' in n or 'ceiling' in n]
    expect(not said, f'{len(said)}: {said[:4]}')


@case('look file: kinds and a tinted line are read back, and rebuilt from the file they look as they did', needs='eevee', slow=True)
def _():
    import look_rebuild
    stage(light=(-1, -.2, .4)); o = _two_paints()
    t.toon('black', '#2b2a36', kind='cloth', lift=.1)
    t.ink(o, .04, tint=True)
    path = out('kinds.look.json'); t.look([o], path); d = look.load(path); mats = {m['name']: m for m in d['materials']}
    expect(mats['black']['kind'] == 'toon' and mats['skin']['kind'] == 'toon', f'{[(m["name"], m["kind"], m.get("why")) for m in d["materials"]]}')
    cloth = bpy.data.materials['black']['cel']
    expect(mats['black']['shadow'] == cloth['shadow'] and mats['black']['lift']['colour'] == cloth['lift'] and 'lift' not in mats['skin'], f'{mats["black"]}')
    expect(d['outlines'][0].get('by_material') == {'skin': t.line_of('#ffdcc6', 'skin'), 'black': t.line_of('#2b2a36', 'cloth')}, f'{d["outlines"][0]}')
    stage(light=(0, 1, .05)); o = ball(material=t.toon('coat', '#8090b0', kind='cloth', lift=.1)); path = out('coat.look.json'); t.look([o], path)
    a = render('coat'); look_rebuild.apply(look.load(path)); c = render('coat rebuilt')
    off = float((np.abs(a - c).max(-1)[a[..., 3] > .5] > 8.5 / 255).mean())
    expect(off < .01, f'{off:.2%} of the cloth ball differs when rebuilt from the file')


def grey(paint, shade):
    (_, s0, _), (_, s1, v1) = (colorsys.rgb_to_hsv(*rgb(c)) for c in (paint, shade))
    return shade != paint and v1 > .08 and (s1 < .06 or (s0 > .25 and s1 < .5 * s0))


def hexed(c): return '#%02x%02x%02x' % tuple(int(round(float(x) * 255)) for x in c)


@case('fault: a cream, an ivory and a beige stay warm in shade, no warm paint of a grid goes grey, and near paints have near shades')
def _():
    stage()
    for paint in ('#f3e6c8', '#fff3d0', '#fffdd0', '#f5f5dc'):
        for kind in ('cloth', 'gear', 'hair'):
            sh = t.kind_shade(paint, kind); r, g, bl = rgb(sh)
            expect(r > g > bl and (r - bl) / r > .15, f'{kind} {paint} in shade is {sh}')
    for kind in ('cloth', 'gear', 'hair'):                     # olive shades a darker olive, not brown
        r, g, bl = rgb(t.kind_shade('#808000', kind)); expect(g > .93 * r and g < .4 and bl < .1, f'{kind} olive in shade is {t.kind_shade("#808000", kind)}')
    for paint in ('#fcfff0', '#f0f0e4'):                     # half way between the two tints, where a straight blend would be grey
        for kind in ('gear', 'hair'): expect(not grey(paint, t.kind_shade(paint, kind)), f'{kind} {paint} in shade is {t.kind_shade(paint, kind)}')
    steps = [*range(0, 256, 15)]; grid = [hexed(np.array((a, b_, c)) / 255) for a in steps for b_ in steps for c in steps]
    warm = [p for p in grid if (lambda h: h <= .2 or h >= .94)(colorsys.rgb_to_hsv(*rgb(p))[0])]
    for kind in ('cloth', 'gear', 'hair'):
        bad = [p for p in warm if grey(p, t.kind_shade(p, kind))]
        expect(not bad, f'{kind}: {len(bad)} warm paints shade grey: {bad[:5]}')
        worst = 0
        for p in warm:
            for i in range(3):
                q = rgb(p).copy(); q[i] = min(1, q[i] + 4 / 255); worst = max(worst, float(np.abs(rgb(t.kind_shade(p, kind)) - rgb(t.kind_shade(hexed(q), kind))).max()) * 255)
        expect(worst <= 30, f'{kind}: a step of 4 in the paint moves the shade by {worst:.0f}')


@case('cloth that is nearly white and nearly grey shades cool, with a soft passage to the warm shade of a cream')
def _():
    stage()
    for paint in ('#f4f1ea', '#e9e4d8', '#ded9d0', '#fffff0'):
        r, g, bl = rgb(t.kind_shade(paint, 'cloth')); expect(bl > r >= g, f'off-white {paint} in shade is {t.kind_shade(paint, "cloth")}, not a cool grey violet')
    for paint in ('#f3e6c8', '#f5f5dc', '#c9c4b8'):           # a cream, a beige, and a grey too dark to be a white
        r, g, bl = rgb(t.kind_shade(paint, 'cloth')); expect(r > bl, f'{paint} in shade is {t.kind_shade(paint, "cloth")}, no longer warm')
    for paint, was in (('#f2e0e2', '#cca8a9'), ('#f5e6e8', '#c9aebc'), ('#e6f2ea', '#b1bbcd'), ('#f3ead7', '#d4b096')):      # pale pink, mint and cream: as before
        expect(t.kind_shade(paint, 'cloth') == was, f'{paint} in shade is {t.kind_shade(paint, "cloth")}, it was {was}')
    alike = np.abs(rgb(t.kind_shade('#e9e4d8', 'cloth')) - rgb(t.kind_shade('#e9e2d3', 'cloth'))).max() * 255
    expect(alike <= 30, f'two off-whites that look alike differ by {alike:.0f} in shade')
    r, g, bl = rgb(t.kind_shade('#e9e4d8', 'gear')); expect(r > bl, 'the rule is for cloth alone')
    ramp = [rgb(t.kind_shade(hexed(np.array((240, 236, b)) / 255), 'cloth')) * 255 for b in range(236, 204, -1)]      # ever creamier, a step of 1 at a time
    worst = max(float(np.abs(a - b).max()) for a, b in zip(ramp, ramp[1:]))
    expect(worst <= 11, f'two neighbouring creams differ by {worst:.0f} in shade')


@case('the line of each kind is its own multiple of the paint, and the warm turn is not for skin')
def _():
    stage()
    for kind, f in LINES.items():
        want = hexed(rgb('#5a6fa8') * f); expect(t.line_of('#5a6fa8', kind) == want, f'{kind}: line {t.line_of("#5a6fa8", kind)}, stated {want}')
    for paint in ('#e8c476', '#c6865a'):
        expect(t.kind_shade(paint, 'skin') == stated(paint, 'skin'), f'skin {paint}: shade {t.kind_shade(paint, "skin")}, stated {stated(paint, "skin")}')
        expect(t.line_of(paint, 'skin') == hexed(rgb(paint) * LINES['skin']), f'skin {paint}: line {t.line_of(paint, "skin")}')


def severity(said, *words): return [n.severity for n in said if all(w in n for w in words)]


@case('fault: a colour given as linear numbers keeps its kind, its line and its check')
def _():
    stage()
    m = t.toon('s', t.lin('#ffdcc6'), kind='skin'); expect(m['cel']['base'] == '#ffdcc6' and m['cel']['shadow'] == stated('#ffdcc6', 'skin'), f'{dict(m["cel"])}')
    o = ball(material=m); t.ink(o, .02, tint=True); line = o.material_slots[o.modifiers['ink'].material_offset].material
    expect(line.name == 'ink ' + t.line_of('#ffdcc6', 'skin'), f'{line.name}')
    g = ball('g', t.toon('g', '#e02020', t.lin('#6a5450'), deep=t.lin('#201010')), (1, 0, 0))
    said = cc.check([o, g], quiet=True); expect(flagged(said, 'g:', 'is grey'), f'{said}')


def _red_from_elsewhere():
    m = bpy.data.materials.new('red'); m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.8, .02, .02, 1)
    return m


@case('fault: a material from elsewhere lends its line its Base Color')
def _():
    stage(); o = ball(material=_red_from_elsewhere()); t.ink(o, .02, tint=True)
    r, g, bl = rgb(o.material_slots[1].material['cel_ink']); expect(r > 2 * g and r > 2 * bl, f'{o.material_slots[1].material.name}')


def _slots(o): return [s.material.name if s.material else None for s in o.material_slots]


def _worn(o): return {(int(p.center.x > 0), o.material_slots[p.material_index].material.name) for p in o.data.polygons}


@case('fault: a paint called ink blue stays a paint, and a paint added after the line simply works')
def _():
    stage(); o = ball('o', t.toon('skin', '#ffdcc6', kind='skin')); o.data.materials.append(t.toon('ink blue', '#203080'))
    for p in o.data.polygons: p.material_index = int(p.center.x > 0)
    t.ink(o, .02, tint=True); expect(_slots(o)[:2] == ['skin', 'ink blue'] and len(o.material_slots) == 4 and _worn(o) == {(0, 'skin'), (1, 'ink blue')}, f'{_slots(o)}, {_worn(o)}')
    o.data.materials.append(t.toon('third', '#408040'))
    for p in o.data.polygons:
        if p.center.z > .2: p.material_index = 4
    said = cc.check([o], quiet=True); expect(flagged(said, 'no longer fits'), f'{said}')
    t.ink(o, .02, tint=True)
    expect(_slots(o)[:3] == ['skin', 'ink blue', 'third'] and len(o.material_slots) == 6 and o.modifiers['ink'].material_offset == 3, f'{_slots(o)}')
    expect(sum(o.material_slots[p.material_index].material.name == 'third' for p in o.data.polygons) > 50, 'the faces of the added paint lost it')
    expect(not flagged(cc.check([o], quiet=True), 'no longer fits'), 'a fresh line is called stale')
    del o.material_slots[3].material['cel_ink']              # as a file saved before the mark
    t.ink(o, .02); expect(_slots(o) == ['skin', 'ink blue', 'third', 'ink #3a2a35'], f'{_slots(o)}')
    t.toon('skin', '#4a2c20', kind='skin'); expect(not flagged(cc.check([o], quiet=True), 'no longer fits'), 'a plain line has no paint to fit')
    t.ink(o, .02, tint=True); t.toon('skin', '#ffdcc6', kind='skin'); said = cc.check([o], quiet=True); expect(flagged(said, 'no longer fits', 'skin'), f'{said}')


@case('fault: one mesh with other paints on the object slots takes no tinted line, and keeps the line it had')
def _():
    stage(); a = ball('a', t.toon('red', '#c02020')); b_ = bpy.data.objects.new('b', a.data); bpy.context.scene.collection.objects.link(b_)
    b_.material_slots[0].link = 'OBJECT'; b_.material_slots[0].material = t.toon('blue', '#2030c0')
    t.ink(a, .02)
    for call in (lambda: t.ink(a, .02, tint=True), lambda: t.ink([a, b_], .02, tint=True), lambda: t.ink_mesh(a, .02, tint=True)):
        refused(call, 'other paints'); expect('ink' in a.modifiers and len(a.material_slots) == 2, f'after the refusal: {[m.name for m in a.modifiers]}, {_slots(a)}')


@case('a tinted shell sized for its modifiers keeps its tint')
def _():
    stage(); bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.object; o.data.materials.append(t.toon('skin', '#ffdcc6', kind='skin')); o.modifiers.new('sub', 'SUBSURF').levels = 2
    t.ink_mesh(o, .05, modifiers=True, tint=True); expect(o['ink_mesh_scale'] > 1.005 or o['ink_mesh_scale'] < .995, f'the shell was not sized again: {o["ink_mesh_scale"]}')
    got = {o.data.materials[p.material_index].name for p in o.data.polygons if o.data.attributes['ink_shell'].data[p.index].value}
    expect(got == {'ink ' + t.line_of('#ffdcc6', 'skin')}, f'{got}')


def _colours(m): return [tuple(s.default_value)[:3] for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeMix' for s in n.inputs if s.type == 'RGBA' and not s.is_linked]


@case('fault: a layer takes the shade of its kind and the ceiling')
def _():
    stage(); m = t.toon('ground', '#808890', layers=[('mask', '#ffffff')], kind='cloth'); got = _colours(m)
    for want in (hexed((.97,) * 3), t.kind_shade(hexed((.97,) * 3), 'cloth')):
        expect(any(np.abs(np.subtract(c, t.lin(want)[:3])).max() < 1e-4 for c in got), f'{want} is not in {got}')


def _feeds(node, i): return node.inputs[i].links[0].from_node


@case('fault: a lift stays under the paint and under deep, reads the bent normal, and is refused with a picture')
def _():
    stage(); m = t.toon('w', '#ffffff', kind='cloth', lift=1)['cel']; expect((rgb(m['lift']) < rgb(m['base']) - .015).all() and (rgb(m['lift']) > rgb(m['shadow'])).all(), f'{dict(m)}')
    img = bpy.data.images.new('n', 8, 8, is_data=True); img.generated_color = (.5, .5, 1, 1); img.pack()
    m = t.toon('coat', '#8090b0', kind='cloth', lift=.1, deep=True, normal_map=img)
    col = _feeds(m.node_tree.nodes['Emission'], 0); col = _feeds(col, 7)       # past the mix that only names the picture for a .glb
    lifting = _feeds(col, 7)
    said = [n.bl_idname for n in m.node_tree.nodes]
    expect(lifting.bl_idname == 'ShaderNodeMix' and np.abs(np.subtract(tuple(lifting.inputs[7].default_value)[:3], t.lin(m['cel']['lift'])[:3])).max() < 1e-4, f'deep is not mixed over the lift: {said}')
    dots = [n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeVectorMath' and n.operation == 'DOT_PRODUCT' and n.inputs[1].is_linked and n.inputs[1].links[0].from_socket.name == 'Incoming']
    expect(any(n.inputs[0].links[0].from_node.bl_idname == 'ShaderNodeNormalMap' for n in dots), 'the lift does not read the normal map')
    refused(lambda: t.toon('p', '#808080', picture=img, lift=.1), 'lift=')


@case('fault: grey by hand on a neutral paint is a note, a shade is judged at any step below the light, and an unreadable one is said')
def _():
    stage(); o = ball(material=t.toon('manga', '#f0f0f0', '#808080'))
    said = cc.check([o], quiet=True); expect(severity(said, 'manga', 'is grey') == ['note'], f'{said}')
    o = ball('b', t.toon('tie', '#e02020', '#6a5450', at=-.5), (1, 0, 0)); said = cc.check([o], quiet=True); expect(severity(said, 'tie', 'is grey') == ['should fix'], f'{said}')
    m = t.toon('old', '#e02020'); m['cel'] = {'base': '#e02020', 'shadow': 'red', 'at': .02}
    said = cc.check([ball('c', m)], quiet=True); expect(flagged(said, 'old', 'not recorded'), f'{said}')


@case('fault: the look file refuses a wrong lift, a wrong by_material and a lift that reads another normal')
def _():
    stage(); o = _two_paints(); t.toon('black', '#2b2a36', kind='cloth', lift=.1); t.ink(o, .04, tint=True)
    path = out('bad.look.json'); t.look([o], path); good = look.load(path)
    expect(not [n for n in look.validate(good) if n.severity == 'must fix'], f'{look.validate(good)}')
    def broken(change, word):
        d = json.loads(json.dumps(good)); change(d); said = look.validate(d); expect(flagged(said, word), f'{word}: {said}')
    broken(lambda d: [m['lift'].update(colour='pink') for m in d['materials'] if 'lift' in m], 'lift')
    for wrong in ({'zz': 17}, 'nonsense', {'skin': 'red'}, {'nobody': '#000000'}):
        broken(lambda d: d['outlines'][0].update(by_material=wrong), 'by_material')
    img = bpy.data.images.new('n', 8, 8, is_data=True); img.generated_color = (.5, .5, 1, 1); img.pack()
    m = t.toon('coat', '#8090b0', kind='cloth', lift=.1, normal_map=img)
    dot = next(n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeVectorMath' and n.operation == 'DOT_PRODUCT' and n.inputs[1].is_linked and n.inputs[1].links[0].from_socket.name == 'Incoming')
    m.node_tree.links.new(next(n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeNewGeometry').outputs['Normal'], dot.inputs[0])
    b_ = ball('coat', m, (2, 0, 0)); path = out('normal.look.json'); t.look([b_], path); got = look.load(path)['materials'][0]
    expect(got['kind'] == 'unread', f'{got}')


@case('fault: a green stays a green in shade')
def _():
    stage()
    def hue(h): return colorsys.rgb_to_hsv(*rgb(h))[0] * 360
    steps = [*range(0, 256, 20), 255]; grid = [hexed(np.array((a, b_, c)) / 255) for a in steps for b_ in steps for c in steps]
    greens = [p for p in grid if 75 <= hue(p) <= 150 and colorsys.rgb_to_hsv(*rgb(p))[1] >= .1]
    for kind in ('cloth', 'gear', 'hair'):
        turned = [p for p in [*greens, '#b5c99a', '#c8d890', '#e0f0d0', '#98d8a0', '#78866b'] if hue(p) - hue(t.kind_shade(p, kind)) > 15 and max(rgb(t.kind_shade(p, kind))) > .08]
        expect(not turned, f'{kind}: {len(turned)} greens shade toward yellow: {[(p, t.kind_shade(p, kind)) for p in turned[:4]]}')
        worst = 0
        for p in ('#c6f61e', '#90b840', '#b4c060'):
            q = rgb(p).copy(); q[0] = q[0] + 6 / 255; worst = max(worst, float(np.abs(rgb(t.kind_shade(p, kind)) - rgb(t.kind_shade(hexed(q), kind))).max()) * 255)
        expect(worst <= 30, f'{kind}: a step of 6 in a lime moves the shade by {worst:.0f}')


def _cape():
    m = bpy.data.materials.new('cape'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new
    geo, a, b_, mix, out_ = N('ShaderNodeNewGeometry'), N('ShaderNodeEmission'), N('ShaderNodeEmission'), N('ShaderNodeMixShader'), N('ShaderNodeOutputMaterial')
    for x, y in ((geo.outputs['Backfacing'], mix.inputs[0]), (a.outputs[0], mix.inputs[1]), (b_.outputs[0], mix.inputs[2]), (mix.outputs[0], out_.inputs['Surface'])): nt.links.new(x, y)
    return m


@case('fault: a paint with two sides stays a paint, and so does a renamed copy of an ink material')
def _():
    stage(); o = ball(material=_cape()); t.ink(o, .02); t.ink(o, .02); expect(_slots(o) == ['cape', 'ink #3a2a35'], f'{_slots(o)}')
    t.ink_mesh(o, .02); t.ink_mesh(o, .02); expect(_slots(o) == ['cape', 'ink #3a2a35'], f'in the mesh: {_slots(o)}')
    seam = bpy.data.materials['ink #3a2a35'].copy(); seam.name = 'seam'
    o = ball('p', seam, (1, 0, 0)); o.data.materials.append(t.toon('skin', '#ffdcc6')); t.ink(o, .02); expect(_slots(o)[:2] == ['seam', 'skin'], f'{_slots(o)}')


@case('fault: a wrong colour or taper leaves the line that was there')
def _():
    stage(); o = ball(material=t.toon('a', '#c02020')); t.ink(o, .02)
    for call, word in ((lambda: t.ink(o, .02, 'red'), 'invalid literal'), (lambda: t.ink(o, .02, (1, 0, 0)), 'color='), (lambda: t.ink(o, .02, taper=3), 'taper='), (lambda: t.ink([o], .02, 'red'), 'invalid literal')):
        refused(call, word); expect('ink' in o.modifiers, f'{word}: the line is gone')
    refused(lambda: t.ink_mesh(o, .02, 'red'), 'invalid literal'); expect('ink' in o.modifiers, 'the line is gone')


def _by_hand():
    m = bpy.data.materials.new('hand'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new
    d, s, r, e, out_ = N('ShaderNodeBsdfDiffuse'), N('ShaderNodeShaderToRGB'), N('ShaderNodeValToRGB'), N('ShaderNodeEmission'), N('ShaderNodeOutputMaterial')
    r.color_ramp.elements[0].color = (.2, .01, .01, 1); r.color_ramp.elements[1].color = (.8, .05, .05, 1)
    for x, y in ((d.outputs[0], s.inputs[0]), (s.outputs[0], r.inputs[0]), (r.outputs[0], e.inputs[0]), (e.outputs[0], out_.inputs['Surface'])): nt.links.new(x, y)
    return m


def said_by(call):
    text = io.StringIO()
    with contextlib.redirect_stdout(text): call()
    return text.getvalue()


@case('fault: a line of a paint made by hand reads its ramp or its emission, and says when it guessed')
def _():
    stage()
    def line(m, at):
        o = ball(f'{m.name} ball', m, (at, 0, 0), .3); words = said_by(lambda: t.ink(o, .02, tint=True)); return rgb(o.material_slots[1].material['cel_ink']), words
    c, words = line(_by_hand(), 0); expect(c[0] > 2 * c[1] and 'guessed' not in words, f'ramp: {c}, {words}')
    m = _by_hand(); m.name = 'two'; m.node_tree.nodes.new('ShaderNodeValToRGB'); ramp = [n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeValToRGB']
    mul = m.node_tree.nodes.new('ShaderNodeMix'); mul.data_type = 'RGBA'; em = next(n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeEmission')
    m.node_tree.links.new(ramp[0].outputs[0], mul.inputs[6]); m.node_tree.links.new(ramp[1].outputs[0], mul.inputs[7]); m.node_tree.links.new(mul.outputs[2], em.inputs[0])
    c, words = line(m, 1); expect('guessed' in words, f'nothing said: {words}')
    g = bpy.data.materials.new('glow'); g.use_nodes = True; nt = g.node_tree; nt.nodes.clear(); e, out_ = nt.nodes.new('ShaderNodeEmission'), nt.nodes.new('ShaderNodeOutputMaterial')
    e.inputs[0].default_value = (.02, .6, .02, 1); nt.links.new(e.outputs[0], out_.inputs['Surface'])
    c, _ = line(g, 2); expect(c[1] > 2 * c[0], f'emission: {c}')
    o = ball('empty', t.toon('x', '#c02020'), (3, 0, 0)); o.data.materials.append(None); t.ink(o, .02, tint=True); expect(_slots(o)[:2] == ['x', None], f'{_slots(o)}')


@case('fault: slots held by the object, letters of a text and other objects on the mesh keep their paint and line')
def _():
    stage(); a = ball('a', t.toon('red', '#c02020')); a.data.materials.append(t.toon('green', '#20a040'))
    a.material_slots[1].link = 'OBJECT'; a.material_slots[1].material = t.toon('blue', '#2030c0')
    t.ink(a, .02); a.data.materials.append(t.toon('third', '#808080')); t.ink(a, .02, tint=True)
    expect(_slots(a)[:3] == ['red', 'blue', 'third'] and a.material_slots[1].link == 'OBJECT', f'{_slots(a)}')
    cu = bpy.data.curves.new('word', 'FONT'); cu.body = 'ab'; word = bpy.data.objects.new('word', cu); bpy.context.scene.collection.objects.link(word)
    cu.materials.append(t.toon('one', '#c02020')); t.ink(word, .02); cu.materials.append(t.toon('two', '#2030c0')); cu.body_format[1].material_index = 2; t.ink(word, .02)
    expect(cu.materials[cu.body_format[1].material_index].name == 'two', f'the second letter wears {cu.materials[cu.body_format[1].material_index].name}')
    path = bpy.data.curves.new('cord', 'CURVE'); path.dimensions = '3D'; path.bevel_depth = .05
    for k in range(2): sp = path.splines.new('POLY'); sp.points.add(1); sp.points[0].co = (k, 0, 0, 1); sp.points[1].co = (k, 0, 1, 1)
    cord = bpy.data.objects.new('cord', path); bpy.context.scene.collection.objects.link(cord)
    path.materials.append(t.toon('c1', '#c02020')); t.ink(cord, .02); path.materials.append(t.toon('c2', '#2030c0')); path.splines[1].material_index = 2; t.ink(cord, .02, tint=True)
    expect(path.materials[path.splines[1].material_index].name == 'c2', f'the second spline wears {path.materials[path.splines[1].material_index].name}')
    cc.check([cord, word], quiet=True)                       # a curve or a text is not a mesh, and the check says what it can
    m = ball('m', t.toon('m1', '#c02020'), (2, 0, 0)); n = bpy.data.objects.new('n', m.data); bpy.context.scene.collection.objects.link(n)
    t.ink(m, .02); t.ink(n, .02); t.ink(m, .02, tint=True)
    expect(n.modifiers['ink'].material_offset == m.modifiers['ink'].material_offset and n.get('ink_tint'), f'{n.modifiers["ink"].material_offset}')
    t.ink(m, .02); expect(not n.get('ink_tint'), 'the other object is still called tinted')
    m.data.materials.append(t.toon('m2', '#2030c0')); t.ink(m, .02); expect(n.modifiers['ink'].material_offset == 2, f'the other object still draws its line with slot {n.modifiers["ink"].material_offset}')


@case('fault: a line of joined objects that takes its neighbour\'s paint is reported, and so is a stale line in the mesh')
def _():
    stage(); a = ball('a', t.toon('skin', '#ffdcc6', kind='skin'), (0, 0, 0), .3); a.data.materials.append(t.toon('coat', '#2030c0'))
    for p in a.data.polygons: p.material_index = int(p.center.x > 0)
    g = ball('g', t.toon('gear', '#20a040'), (1, 0, 0), .3); h = ball('h', t.toon('hair', '#c02020'), (2, 0, 0), .3)
    t.ink([a, g, h], .02, tint=True)
    with bpy.context.temp_override(active_object=a, selected_editable_objects=[a, g, h]): bpy.ops.object.join()
    said = cc.check([a], quiet=True); expect(flagged(said, 'no longer fits'), f'{said}')
    t.ink(a, .02, tint=True); expect(not flagged(cc.check([a], quiet=True), 'no longer fits'), 'a fresh line is called stale')
    o = ball('o', t.toon('s', '#ffdcc6', kind='skin'), (3, 0, 0), .3); t.ink_mesh(o, .02, tint=True)
    expect(not flagged(cc.check([o], quiet=True), 'no longer fits'), 'a fresh shell is called stale')
    t.toon('s', '#203040', kind='skin'); said = cc.check([o], quiet=True); expect(flagged(said, 'no longer fits'), f'{said}')


@case('fault: the white of a cloud and of a picture is left alone, and the tints of a field are a note')
def _():
    stage(); c = t.cloud('c', (0, 0, 0), 1)
    img = bpy.data.images.new('pic', 8, 8); img.pack(); o = ball('p', t.toon('pictured', '#ffffff', picture=img), (3, 0, 0))
    said = cc.check([c, o], quiet=True); expect(not flagged(said, 'above the cap'), f'{said}')
    o = ball('w', t.toon('offwhite', '#fffaf0'), (4, 0, 0)); said = cc.check([o], quiet=True); expect(flagged(said, 'offwhite', 'above the cap'), f'{said}')
    bpy.context.scene.view_settings.view_transform = 'AgX'; said = cc.check([o], quiet=True); expect(not flagged(said, 'above the cap'), f'under AgX: {said}')
    bpy.context.scene.view_settings.view_transform = 'Standard'
    use('blender-nature'); import land
    o = ball('f', t.toon('post', *land.tones('#c8b090')), (5, 0, 0)); said = cc.check([o], quiet=True); expect(severity(said, 'post', 'is grey') == ['note'], f'{said}')
    o = ball('t', t.toon('tan', '#c8a878', '#807870'), (7, 0, 0)); said = cc.check([o], quiet=True); expect(severity(said, 'tan', 'is grey') == ['should fix'], f'{said}')


@case('fault: a glow keeps its strength, and a shade given for a layer or a ceiling out of range is held to')
def _():
    stage(); m = t.toon('glow', (2, 1, .5, 1), shadow=(1.5, .1, .1, 1))
    got = _colours(m); expect(any(abs(c[0] - 2) < 1e-5 for c in got) and any(abs(c[0] - 1.5) < 1e-5 for c in got), f'{got}')
    expect(m['cel']['base'].startswith('#ff'), f'{dict(m["cel"])}')
    m = t.toon('ground', '#808890', layers=[('mask', '#ffffff', '#123456')], kind='cloth')
    expect(any(np.abs(np.subtract(c, t.lin('#123456')[:3])).max() < 1e-4 for c in _colours(m)), f'the shade of the layer is lost: {_colours(m)}')
    refused(lambda: t.toon('x', '#ffffff', ceiling=1.2), 'ceiling=')
    refused(lambda: t.toon('x', '#808080', lift=.1, layers=[('mask', '#ffffff')]), 'lift=')
    o = ball(material=t.toon('warm', '#c8b090', kind='cloth')); expect(rgb(t.line_of('#c8b090', 'cloth')).max() <= (rgb('#c8b090') * LINES['cloth']).max() + 2 / 255, t.line_of('#c8b090', 'cloth'))


@case('fault: the look file holds lift with deep, one line colour once, and no lift held back by another tone')
def _():
    stage(); m = t.toon('coat', '#8090b0', kind='cloth', lift=.1, deep=True); o = ball(material=m); t.ink(o, .02, tint=True)
    path = out('deep.look.json'); t.look([o], path); d = look.load(path); got = d['materials']
    coat = next(e for e in got if e['name'] == 'coat'); expect(coat['kind'] == 'toon' and 'lift' in coat and 'deep' in coat and abs(coat['lift']['edge'] - .8) < 1e-3, f'{coat}')
    expect('by_material' not in d['outlines'][0], f'{d["outlines"][0]}')
    rest = next(n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeMath' and n.operation == 'SUBTRACT' and not n.inputs[0].is_linked and abs(n.inputs[0].default_value - 1) < 1e-6)
    other = m.node_tree.nodes.new('ShaderNodeValue'); m.node_tree.links.new(other.outputs[0], rest.inputs[1])
    path = out('held.look.json'); t.look([o], path); coat = next(e for e in look.load(path)['materials'] if e['name'] == 'coat'); expect(coat['kind'] == 'unread', f'{coat}')


main()
