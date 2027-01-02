"""toon(kind=) and ink(tint=True) of blender-cel-shading: the shade of each material is the stated multiple of its paint, a call without
them is what it was, cel_check reports grey shade and white that is too bright, and the look file holds it all.
"""
SECONDS = 60
import json, math, os
from harness import case, expect, near, flagged, main, use, out, pixels
use('blender-modeling', 'blender-cel-shading')
import bpy
import numpy as np
from mathutils import Vector
import build as b, toon as t, cel_check as cc, look

# written here again, so that a changed table in toon.py is noticed: (light paint, dark paint, brightness of each end) or one factor
FACTORS = {'gear': (.52, .52, .64), 'hair': (.60, .60, .74)}
ENDS = {'skin': ((.927, .765, .78), (.80, .74, .78), .40, .88), 'cloth': ((.83, .82, .94), (.50, .50, .62), .20, 1.0)}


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
    expect((got >= (176, 172, 206)).all() and np.abs(got - (200, 196, 221)).max() <= 4 and 246 <= rgb(white['base']).max() * 255 <= 249, f'white cloth {white["base"]}, in shade {got}')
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
    for kind, paint in (('skin', '#ffdcc6'), ('cloth', '#d8d0c8'), ('cloth', '#2b2a36'), ('gear', '#506a8a'), ('hair', '#b4532f')):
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
    for kind, paint in (('skin', '#ffdcc6'), ('cloth', '#d8d0c8'), ('gear', '#506a8a'), ('hair', '#b4532f')):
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
    said = cc.check([o], quiet=True); expect(flagged(said, 'shirt', 'above the ceiling'), f'{said}')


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


main()
