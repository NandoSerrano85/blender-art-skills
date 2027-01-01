"""blender-lighting-render: every light setup exposes a subject sensibly at any size, the camera frames what it is given, the settings do what
they say, and shot_check catches each fault it claims to catch.
"""
SECONDS = 520
import math, os
from harness import case, expect, near, between, metric, flagged, main, use, out, pixels, have
use('blender-modeling', 'blender-lighting-render', 'blender-art-director')
import bpy, bmesh
import numpy as np
from mathutils import Color, Euler, Vector
import build as b, studio as s, shot_check as sc, finish, air, rooms
from portrait_head import head


def ball(radius=.5, at=(0, 0, 0), name='ball', grey=.5):
    o = b.lathe(name, [(0, -radius)] + [(radius * math.cos(a), radius * math.sin(a)) for a in [-1.5708 + 3.1416 * k / 24 for k in range(1, 24)]] + [(0, radius)], at=at, segments=48)
    m = bpy.data.materials.new(name); m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); bsdf.inputs['Base Color'].default_value = (grey, grey, grey, 1); bsdf.inputs['Roughness'].default_value = .6
    o.data.materials.append(m); return o


def shot(name, size=(128, 96), **kw):
    """Render small and give the picture back as an array, top row first."""
    p = s.render(out(name + '.png'), 'draft', size=size, percent=100, **kw); return pixels(p)


def lum(a): return a[..., :3] @ np.array([.2126, .7152, .0722], np.float32)


SETUPS = ('three_point', 'softbox', 'window', 'golden_hour', 'overcast', 'moonlight', 'panes')


# ------------------------------------------------------------------ the kit
@case('every setup lights a mid-grey ball without burning or burying it, at 5 cm and at 5 m', slow=True)
def _():
    for radius in (.05, 5.0):
        for name in SETUPS:
            for o in list(bpy.data.objects): bpy.data.objects.remove(o)
            o = ball(radius); getattr(s, name)([o]); s.camera([o], azimuth=0, elevation=8, size=(128, 96))
            if name in ('three_point', 'softbox', 'window'): s.sweep([o])                 # a backdrop belongs to studio light; outdoors it would hide the sun
            notes = sc.check([o], quiet=True); expect(not notes, f'{name} at {radius} m: {notes}')
            a = shot(f'{name}_{radius}'); g = lum(a); mid = g[30:66, 44:84]              # the ball fills the middle of the frame
            burnt, peak = float((a[..., :3].max(-1) > .996).mean()), float(np.percentile(g if name == 'moonlight' else mid, 99))       # moonlight comes from behind: its light is on the rim
            expect(burnt < .05, f'{name} at {radius} m: {burnt:.0%} of the picture is burnt out')
            floor = .12 if name == 'moonlight' else .25
            expect(peak > floor, f'{name} at {radius} m: the brightest part of the ball is only {peak:.2f}')
            if radius == .05: metric(f'{name}: brightest tone on a grey ball', peak)


@case('the same setup gives the same exposure on a small and a large subject', slow=True)
def _():
    tones = []
    for radius in (.05, 5.0):
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
        o = ball(radius); s.three_point([o]); s.camera([o], azimuth=0, elevation=8, size=(128, 96)); tones.append(float(lum(shot(f'scale_{radius}'))[30:66, 44:84].mean()))
    near(tones[0], tones[1], .06, 'mean tone of the ball at 5 cm against 5 m')


@case('the key light comes from the side it is given', slow=True)
def _():
    sides = []
    for key in (-50, 50):
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
        o = ball(); s.three_point([o], key=key, contrast=.9); s.camera([o], azimuth=0, elevation=0, size=(128, 96)); g = lum(shot(f'key_{key}'))
        sides.append((float(g[30:66, 40:60].mean()), float(g[30:66, 68:88].mean())))
    expect(sides[0][0] > sides[0][1] * 1.15, f'key=-50 should light the left of the picture: left {sides[0][0]:.2f}, right {sides[0][1]:.2f}')
    expect(sides[1][1] > sides[1][0] * 1.15, f'key=50 should light the right of the picture: left {sides[1][0]:.2f}, right {sides[1][1]:.2f}')


@case('the camera frames what it is given: every aspect, lens, angle and margin')
def _():
    objs = [ball(.3, (0, 0, .3)), b.box('tall', (.2, .2, 1.4), (.6, .2, .7)), b.box('far', (.3, .3, .3), (-.8, .9, .15))]; worst = 0
    for size in ((1600, 1200), (1200, 1600), (1920, 800)):
        for lens in (28, 70, 135):
            for az, el in ((0, 0), (25, 12), (140, 40), (-90, 75)):
                cam = s.camera(objs, azimuth=az, elevation=el, lens=lens, size=size, margin=1.2); f = sc.frame(objs, cam)
                expect(f['left'] >= -.002 and f['right'] <= 1.002 and f['bottom'] >= -.002 and f['top'] <= 1.002, f'size {size} lens {lens} angle {az},{el}: subject leaves the frame {f}')
                between(f['fill'], .74, .90, f'size {size} lens {lens} angle {az},{el}: share of the frame the subject takes at margin 1.2')
                near((f['left'] + f['right']) / 2, .5, .08, 'horizontal centre'); near((f['bottom'] + f['top']) / 2, .5, .08, 'vertical centre')      # framed by the boxes round the objects, so a ball sits a little off
                worst = max(worst, abs((f['left'] + f['right']) / 2 - .5), abs((f['bottom'] + f['top']) / 2 - .5))
                expect(not sc.check(objs, quiet=True) or all('light' in n for n in sc.check(objs, quiet=True)), f'{sc.check(objs, quiet=True)}')
                bpy.data.objects.remove(cam)
    metric('camera: farthest the subject sits from the centre of the frame', worst, better='lower')


@case('thirds moves the subject without changing its size; ortho frames too; focus lands on the subject')
def _():
    o = ball(.4); cam = s.camera([o], size=(1200, 800), thirds=(.15, 0)); f = sc.frame([o], cam)
    near((f['left'] + f['right']) / 2, .65, .03, 'centre of the subject with thirds=(0.15, 0)')
    cam2 = s.camera([o], size=(1200, 800)); near(sc.frame([o], cam2)['fill'], f['fill'], .02, 'size of the subject with and without thirds')
    cam3 = s.camera([o], size=(1200, 800), ortho=True); g = sc.frame([o], cam3)
    expect(cam3.data.type == 'ORTHO' and .55 < g['fill'] < .9, f'ortho camera frames the subject at {g["fill"]:.2f}')
    cam4 = s.camera([o], fstop=2.8); d = cam4.data.dof; h = sc.frame([o], cam4)
    expect(d.use_dof and h['near'] <= d.focus_distance <= h['far'], f'focus at {d.focus_distance:.2f} m, subject from {h["near"]:.2f} to {h["far"]:.2f} m')
    expect(not flagged(sc.check([o], quiet=True), 'focus'), 'the kit\'s own focus was reported')


@case('quality presets set what they name, and a transparent render is transparent', slow=True)
def _():
    o = ball(); s.softbox([o]); s.camera([o], size=(96, 96))
    scn = s.settings('draft'); a = scn.cycles.samples; scn = s.settings('final'); c = scn.cycles.samples
    expect(a < c and scn.cycles.use_denoising and scn.render.resolution_percentage == 100 and scn.render.image_settings.color_depth == '16', f'draft {a} samples, final {c}')
    expect(scn.view_settings.view_transform in ('AgX', 'Standard'), scn.view_settings.view_transform)
    s.settings('draft', look='Standard'); expect(bpy.context.scene.view_settings.view_transform == 'Standard' and bpy.context.scene.view_settings.look == 'None', 'look=Standard was not set cleanly')
    pic = shot('alpha', size=(96, 96), transparent=True)
    expect(pic[2, 2, 3] < .02 and pic[48, 48, 3] > .98, f'alpha at the corner {pic[2, 2, 3]:.2f} and on the ball {pic[48, 48, 3]:.2f}')
    expect(not sc.check([o], quiet=True), f'{sc.check([o], quiet=True)}')
    expect(s.eevee() in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items], f'{s.eevee()} is not an engine of this Blender')


@case('Eevee renders the same scene to a comparable exposure', needs='eevee', slow=True)
def _():
    o = ball(); s.three_point([o]); s.sweep([o]); s.camera([o], azimuth=0, elevation=8, size=(128, 96))
    cy = float(lum(shot('engine_cycles'))[30:66, 44:84].mean()); ev = float(lum(shot('engine_eevee', engine='EEVEE'))[30:66, 44:84].mean())
    near(ev, cy, .15, 'mean tone of the ball in Eevee against Cycles'); metric('Eevee against Cycles: difference in tone', abs(ev - cy), better='lower')


@case('finish: a 16-bit picture, as the final quality saves it, comes back as bright as it went in')
def _():
    src = out('deep.png'); img = bpy.data.images.new('deep', 32, 32, alpha=True, float_buffer=True); img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(np.tile(np.array([.47, .47, .47, 1], np.float32), 32 * 32)); img.filepath_raw, img.file_format = src, 'PNG'
    img.save()                                              # a float picture saved as PNG is written with 16 bits a channel
    before = float(pixels(src)[..., 0].mean()); after = float(pixels(finish.apply(src, out('deep_out.png')))[..., 0].mean())
    near(after, before, .02, 'grey of a 16-bit picture after finish.apply with no options')


@case('finish: each control does what it names and nothing else', needs='pillow')
def _():
    from PIL import Image
    src = out('flat.png'); a = np.full((120, 160, 4), 255, np.uint8); a[..., :3] = (128, 96, 64); a[50:70, 70:90, :3] = 255; a[:20, :20, 3] = 0; Image.fromarray(a).save(src)
    read = lambda p: np.asarray(Image.open(p).convert('RGBA'), np.float32) / 255
    same = read(finish.apply(src, out('same.png'))); expect(np.abs(same - read(src)).max() < .01, 'apply with no options changed the picture')
    glow = read(finish.apply(src, out('glow.png'), glow=.8)); expect(glow[60, 92, 0] > same[60, 92, 0] + .02 and abs(glow[10, 150, 0] - same[10, 150, 0]) < .02, 'glow should spread from the bright patch and leave far pixels alone')
    vig = read(finish.apply(src, out('vig.png'), vignette=.5)); expect(vig[4, 150, 0] < same[4, 150, 0] - .05 and abs(vig[30, 80, 0] - same[30, 80, 0]) < .03, 'vignette should darken corners, not the middle')
    grey = read(finish.apply(src, out('grey.png'), saturation=0)); expect(np.abs(grey[30, 30, 0] - grey[30, 30, 2]) < .01, 'saturation=0 left colour in the picture')
    g1, g2, g3 = (read(finish.apply(src, out(f'grain{i}.png'), grain=.05, seed=sd)) for i, sd in enumerate((3, 3, 4)))
    expect(np.array_equal(g1, g2) and not np.array_equal(g1, g3), 'grain should repeat for a seed and differ between seeds')
    expect(all(float(x[5, 5, 3]) < .01 and float(x[100, 100, 3]) > .99 for x in (glow, vig, grey, g1)), 'transparency was lost')
    wash = read(finish.apply(src, out('wash.png'), wash=('#ffd9a0', .6, 'top left'))); expect(wash[25, 25, 0] > same[25, 25, 0] + .05 and abs(wash[110, 150, 0] - same[110, 150, 0]) < .03, 'wash should lighten its own corner only')


# ------------------------------------------------------------------ fault injection: shot_check must name each of these
def stage():
    o = ball(); s.three_point([o]); s.camera([o], size=(320, 240)); s.settings('preview'); return o, bpy.context.scene.camera


@case('a shot set up with the kit passes')
def _():
    o, cam = stage(); expect(not sc.check([o], quiet=True, final=False), f'{sc.check([o], quiet=True)}')


@case('fault: no camera, no light, nothing to render')
def _():
    expect(flagged(sc.check(quiet=True), 'nothing to render'), 'an empty scene went unnoticed')
    o = ball(); notes = sc.check([o], quiet=True)
    expect(flagged(notes, 'no camera') and flagged(notes, 'no light'), f'{notes}')


@case('fault: subject outside the frame, cut off, tiny, or behind the camera')
def _():
    o, cam = stage(); cam.rotation_mode = 'XYZ'; keep = cam.matrix_world.copy()
    cam.rotation_euler.z += math.radians(60); expect(flagged(sc.check([o], quiet=True), 'outside the frame'), 'a camera turned away went unnoticed')
    cam.matrix_world = keep; cam.data.lens *= 2.2; expect(flagged(sc.check([o], quiet=True), 'cut off'), 'a subject cut by the frame went unnoticed')
    cam.data.lens /= 2.2 * 6; expect(flagged(sc.check([o], quiet=True), 'of the frame: move in'), 'a tiny subject went unnoticed')
    cam.data.lens *= 6; cam.location = (0, 0, 0); expect(flagged(sc.check([o], quiet=True), 'behind the camera'), 'a camera inside the subject went unnoticed')


@case('fault: clipping, wrong focus, scaled camera, extreme lens and aperture')
def _():
    o, cam = stage(); cam.data.clip_end = 1.0; expect(flagged(sc.check([o], quiet=True), 'sliced away'), 'a clip range that cuts the subject went unnoticed')
    o, cam = stage(); cam.data.dof.use_dof = True; cam.data.dof.focus_distance = 40; expect(flagged(sc.check([o], quiet=True), 'blurred'), 'focus far behind the subject went unnoticed')
    cam.data.dof.focus_distance = sc.frame([o], cam)['near'] * 1.02; cam.data.dof.aperture_fstop = .2; expect(flagged(sc.check([o], quiet=True), 'miniature'), 'f/0.2 went unnoticed')
    cam.scale = (2, 2, 2); expect(flagged(sc.check([o], quiet=True), 'camera is scaled'), 'a scaled camera went unnoticed')
    o, cam = stage(); cam.data.lens = 12; expect(flagged(sc.check([o], quiet=True), 'mm lens stretches'), 'a 12 mm lens went unnoticed')


@case('fault: a sun set in lamp watts, a lamp set in sun units, a dead light, a razor-sharp lamp')
def _():
    o = ball(); s.camera([o]); s.settings('preview')
    L = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); bpy.context.scene.collection.objects.link(L); L.data.energy = 1000
    expect(flagged(sc.check([o], quiet=True), 'watts per square metre'), 'a sun of strength 1000 went unnoticed')
    L.data.energy = 0; expect(flagged(sc.check([o], quiet=True), 'strength 0'), 'a light of strength 0 went unnoticed')
    bpy.data.objects.remove(L); P = bpy.data.objects.new('lamp', bpy.data.lights.new('lamp', 'POINT')); bpy.context.scene.collection.objects.link(P); P.location = (3, -3, 3); P.data.energy = 3; P.data.shadow_soft_size = 0
    notes = sc.check([o], quiet=True); expect(flagged(notes, 'too weak') and flagged(notes, 'razor sharp'), f'{notes}')


@case('fault: a backdrop between the light and the subject is reported')
def _():
    o = ball(); s.moonlight([o]); s.sweep([o]); s.camera([o]); s.settings('preview')
    expect(flagged(sc.check([o], quiet=True), 'cannot reach the subject', 'sweep'), f'a sun behind the backdrop went unnoticed: {sc.check([o], quiet=True)}')
    for x in [x for x in bpy.data.objects if x.name == 'sweep']: bpy.data.objects.remove(x)
    expect(not flagged(sc.check([o], quiet=True), 'cannot reach'), 'an open sun was called blocked')


@case('fault: a world that drowns the lights, and too many shadow-casting lights')
def _():
    o, cam = stage(); s.world(strength=6); expect(flagged(sc.check([o], quiet=True), 'washes out'), 'a world of strength 6 went unnoticed')
    s.world(strength=.3)
    for i in range(7): s.area(f'extra{i}', Vector((0, 0, 0)), .5, 40 * i, 30, .3)
    expect(flagged(sc.check([o], quiet=True), 'cast shadows'), 'ten shadow-casting lights went unnoticed')


@case('fault: settings that waste the render')
def _():
    o, cam = stage(); scn = bpy.context.scene
    scn.cycles.use_denoising = False; scn.cycles.samples = 32; expect(flagged(sc.check([o], quiet=True), 'grainy'), '32 samples with no denoiser went unnoticed')
    scn.cycles.use_denoising = True; scn.cycles.samples = 4; expect(flagged(sc.check([o], quiet=True), 'too few even'), '4 samples went unnoticed')
    s.settings('preview'); notes = sc.check([o], quiet=True, final=True); expect(flagged(notes, 'preview setting') and flagged(notes, 'render size is at'), f'final=True on preview settings: {notes}')
    s.settings('final'); expect(not sc.check([o], quiet=True, final=True), f'{sc.check([o], quiet=True, final=True)}')
    scn.render.film_transparent = True; expect(flagged(sc.check([o], quiet=True), 'keeps no alpha'), 'a transparent film saved as RGB went unnoticed')
    scn.render.image_settings.file_format = 'JPEG'; expect(flagged(sc.check([o], quiet=True), 'JPEG cannot'), 'transparent JPEG went unnoticed')
    s.settings('preview'); scn.view_settings.exposure = 5; scn.view_settings.gamma = 1.4
    notes = sc.check([o], quiet=True); expect(flagged(notes, 'stops') and flagged(notes, 'gamma'), f'{notes}')


# ------------------------------------------------------------------ portraits, daylight, blockers, level cameras (issue 29)
def empty():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)


def house():
    h = [b.box('house', (8, 6, 5), (0, 0, 2.5)), b.box('chimney', (.8, .8, 2), (2.5, 1, 6))]; ground = b.box('ground', (400, 400, .1), (0, 0, -.05)); return h, ground


def paint(o, grey):
    m = bpy.data.materials.new('paint'); x = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); x.inputs['Base Color'].default_value = (grey, grey, grey, 1); x.inputs['Roughness'].default_value = 1; x.inputs['Specular IOR Level'].default_value = 0; o.data.materials.append(m); return o


def light_on(name, **kw):
    """The scene as linear light, not as a view shows it, and not denoised, which bends flat areas of so small a picture: (height, width, 3)."""
    scn = s.settings('draft', look='Standard', **kw); r = scn.render; scn.cycles.use_denoising = False; r.resolution_percentage = 100; r.image_settings.file_format, r.image_settings.color_depth = 'OPEN_EXR', '32'; r.filepath = out(name + '.exr'); bpy.ops.render.render(write_still=True); scn.cycles.use_denoising = True
    return pixels(r.filepath)[..., :3]


@case('portrait: each of the six patterns is there and is named, from both sides, on a turned, tilted, tiny or huge head')
def _():
    for size, turn, tilt in ((.23, 0, 0), (.23, 40, 12), (.02, -70, 0), (5.0, 170, -10)):
        empty(); o = head(size, at=(size, 2 * size, 3 * size), turn=turn); o.rotation_euler.x = math.radians(tilt); bpy.context.view_layer.update()
        for name in s.PATTERNS:
            for side in (-1, 1):
                s.portrait([o], name, side=side); r = sc.pattern([o]); expect(r['name'] == name, f'{name} from side {side} on a head of {size} m turned {turn}: the check reads {r}')
                if name not in ('butterfly', 'clamshell'): expect(r['side'] == side, f'{name}: the key is on side {r["side"]}, asked for {side}')
                notes = sc.portrait([o], name, quiet=True); expect(not notes, f'{name} at {size} m: {notes}')
                notes = [n for n in sc.check([o], quiet=True) if 'no camera' not in n]; expect(not notes, f'{name} at {size} m: {notes}')


@case('portrait: the triangle that the check reads from straight lines is in the render', slow=True)
def _():
    o = head(); s.portrait([o], 'rembrandt', side=-1); s.camera([o], azimuth=0, elevation=0, lens='face', size=(150, 200)); g = lum(shot('rembrandt', size=(150, 200))); f = sc.frame([o])
    w, h = f['right'] - f['left'], f['top'] - f['bottom']; at = lambda x, z: float(g[int(200 * (1 - (f['bottom'] + z * h))) - 2:][:5, int(150 * (f['left'] + x * w)) - 2:][:, :5].mean())      # x from the left edge of the face, z from the chin
    patch, nose, cheek, jaw = at(.74, .47), at(.57, .44), at(.92, .45), at(.72, .27)
    expect(patch > 1.4 * max(nose, cheek, jaw), f'light on the far cheek {patch:.2f}, shadow of the nose {nose:.2f}, of the cheek {cheek:.2f}, of the jaw {jaw:.2f}: no triangle in the picture')
    s.portrait([o], 'split', side=-1); g = lum(shot('split', size=(150, 200))); expect(at(.3, .47) > 2 * at(.74, .47), f'split: lit half {at(.3, .47):.2f}, dark half {at(.74, .47):.2f}')
    expect(at(.3, .47) > .25, f'the lit side of the face is only {at(.3, .47):.2f} bright')


@case('fault: a portrait light that is another pattern, washed out, from below, or on a face without a nose')
def _():
    o = head(); expect(flagged(sc.portrait([o], quiet=True), 'no lamp lights this face'), 'a face with no lamp went unnoticed')
    s.three_point([o], key=-20); s.portrait([o], 'loop'); expect(flagged(sc.portrait([o], 'rembrandt', quiet=True), 'is loop, not rembrandt'), f'loop light passed for rembrandt: {sc.portrait([o], "rembrandt", quiet=True)}')
    for fill in (.7, .8, .9): s.portrait([o], 'rembrandt', fill=fill); expect(flagged(sc.portrait([o], quiet=True), 'washes out') and sc.pattern([o])['key'] == 'key', f'a fill of {fill} of the key went unnoticed: {sc.pattern([o])}')
    s.portrait([o], 'rembrandt'); s.world(strength=2); expect(flagged(sc.portrait([o], quiet=True), 'washes out'), 'a bright world on a portrait went unnoticed')
    s.clear(); s.area('low', Vector((0, 0, 0)), .14, 0, -40, 1, distance=8); s.world(strength=.05); expect(flagged(sc.portrait([o], quiet=True), 'shines up from below'), 'a key from below went unnoticed')
    bpy.data.objects.remove(o); o = head(nose=.1); s.portrait([o], 'rembrandt'); notes = sc.portrait([o], 'rembrandt', quiet=True)
    expect(flagged(notes, 'not rembrandt') and flagged(notes, 'nose stands out'), f'a face too flat for the pattern was not told so: {notes}')
    s.three_point([o]); expect(sc.pattern([o])['name'] != 'back', 'three-point light was called a back light')


@case('face refuses what it cannot read: a whole figure, a head stored on its back, an unknown pattern')
def _():
    o = head(); legs = b.box('body', (.4, .3, 1.4), (0, 0, -.8))
    for words, call in (('more than a head', lambda: s.face([o, legs])), ('away from up', lambda: (setattr(o, 'rotation_euler', (math.radians(90), 0, 0)), bpy.context.view_layer.update(), s.face([o]))), ('no pattern', lambda: s.portrait([o], 'rembrant'))):
        try: call(); said = ''
        except ValueError as e: said = str(e)
        expect(words in said, f'expected a refusal with "{words}", got: {said or "none"}')
    o.rotation_euler.x = 0; bpy.context.view_layer.update(); f = s.face([o, legs], head=.23); near(f['height'], .23, .01, 'height of the head on a figure'); near(f['centre'].z, 0, .01, 'its middle')
    s.portrait([o, legs], 'loop', head=.23); expect(sc.pattern([o, legs], head=.23)['name'] == 'loop', 'the pattern on the head of a figure')
    s.portrait([o], 'loop', front=90); expect(sc.pattern([o], front=0)['name'] != 'loop' and s.face([o], front=90)['forward'].x > .99, 'front= did not turn the light')


@case("camera(lens='face') stands where a portrait photographer would; fault: a camera so near that the nose swells")
def _():
    o = head(); s.portrait([o], 'loop'); legs = b.box('body', (.4, .2, 1.4), (0, 0, -.8))
    for objs, lo, hi in (([o], 150, 200), ([o, legs], 50, 50)):
        cam = s.camera(objs, azimuth=20, elevation=0, lens='face', head=.23, size=(1200, 1600)); between(cam.data.lens, lo - .5, hi + .5, 'the lens'); f = sc.frame(objs, cam); between(f['fill'], .64, .9, 'the share of the frame')
        d = (cam.location - Vector()).length; expect(d > 1.4, f'the camera stands {d:.2f} m from the face'); expect(not flagged(sc.portrait(objs, head=.23, quiet=True), 'nose is drawn'), f'{sc.portrait(objs, head=.23, quiet=True)}')
    s.camera([o], azimuth=0, elevation=0, lens=35, size=(1200, 1600)); expect(flagged(sc.portrait([o], quiet=True), 'nose is drawn', '% larger'), 'a face taken from 30 cm went unnoticed')
    expect(len([c for c in bpy.data.objects if c.type == 'CAMERA']) == 3, 'the trial camera was left behind')


@case('a level camera keeps walls upright and still frames; fault: verticals that lean')
def _():
    h, g = house()
    for size in ((1600, 1200), (1200, 1600)):
        for az in (0, 28, -60):
            for lens in (24, 35):
                cam = s.camera(h, azimuth=az, lens=lens, eye_height=1.6, size=size); f = sc.frame(h, cam); near(cam.location.z, 1.6, .001, 'height of the eye'); near(f['bottom'] + f['top'], 1, .06, 'the subject is centred'); between(f['fill'], .7, .9, 'share of the frame')
                expect(abs((cam.matrix_world.to_3x3() @ Vector((0, 0, -1))).z) < 1e-5, 'the camera is not level'); expect(not flagged(sc.check(h, quiet=True), 'lean'), 'upright walls were reported')
    s.camera(h, azimuth=28, lens=24, eye_height=1.6, keep_verticals=False, margin=1.4); near(bpy.context.scene.camera.location.z, 1.6, .001, 'height of the eye'); expect(flagged(sc.check(h, quiet=True), 'upright edges of this subject lean'), 'a tilted camera on a house went unnoticed'); between(sc.frame(h)['fill'], .6, .8, 'share of the frame')
    boards = [b.box(f'board {i}', (8.1, 6.1, .1), (0, 0, .2 + i * .4)) for i in range(12)]; expect(flagged(sc.check(h + boards, quiet=True), 'upright edges of this subject lean'), 'a tilted camera on a house of boards went unnoticed'); [bpy.data.objects.remove(x) for x in boards]
    s.camera(h, azimuth=28, elevation=20, keep_verticals=True); expect(not flagged(sc.check(h, quiet=True), 'lean') and bpy.context.scene.camera.location.z > 5, 'level from a height')
    s.camera(h, azimuth=28, elevation=40); expect(not flagged(sc.check(h, quiet=True), 'lean'), 'a view from above is a choice, not a mistake')
    o = ball(3); s.camera([o], azimuth=0, elevation=15, lens=24); expect(not flagged(sc.check([o], quiet=True), 'lean'), 'a ball has no verticals')


@case('daylight: one brightness at every hour, the lamp gives what the sky model gives its sun, and the scene is left alone', slow=True)
def _():
    o = paint(ball(), .5); g = paint(b.box('ground', (60, 60, .1), (0, 0, -.55)), .5); s.daylight([o]); s.clear(); before = {k: len(getattr(bpy.data, k)) for k in ('scenes', 'worlds', 'materials', 'meshes')}; scene = bpy.context.scene
    for hour in (8, 12, 18):
        d = s.daylight([o], hour=hour); s.camera([o], azimuth=-50, elevation=10, size=(128, 96)); peak = float(np.percentile(lum(light_on('day'))[30:66, 44:84], 95)); between(peak, .5, .95, f'light on a grey ball at {hour} o\'clock'); expect(2 < d['sun'].data.energy < 8, f'the sun lamp has strength {d["sun"].data.energy:.1f}')
        expect(not sc.check([o], quiet=True), f'{sc.check([o], quiet=True)}')
    s.clear(); after = {k: len(getattr(bpy.data, k)) for k in before}; expect(after == before and bpy.context.scene == scene, f'measuring the sky left things behind: {before} {after}')
    d = s.daylight([o], elevation=20); lamp = light_on('lamp'); s.clear(); next(n for n in scene.world.node_tree.nodes if n.type == 'TEX_SKY').sun_disc = True; disc = light_on('disc'); near(float(lamp[30:66, 44:84].mean() / disc[30:66, 44:84].mean()), 1, .05, 'the ball under the lamp against the ball under the sky\'s own sun')
    shade = []; bpy.data.objects.remove(g)
    for kw in ({}, {'altitude': 2000}, {'ozone': 6}):           # the sky alone on something that faces up, which is what lights a shadow on the ground
        bpy.data.objects.remove(s.daylight([o], elevation=30, **kw)['sun']); s.camera([o], azimuth=0, elevation=89, size=(64, 48)); a = light_on('shade')[20:28, 28:36].mean((0, 1)); shade.append(float(a[2] / a[0]))
    expect(shade[1] > shade[0] * 1.1 and shade[2] > shade[0] * 1.1, f'blue against red in the shade: sea level {shade[0]:.2f}, 2000 m {shade[1]:.2f}, more ozone {shade[2]:.2f}')
    low = []                                                    # after sunset the light falls, and night is refused
    for el in (0, -3): expect(el == 0 or s.daylight([o], elevation=el)['sun'] is None, 'a sun below the horizon still shines'); s.daylight([o], elevation=el); s.camera([o], azimuth=-50, elevation=10, size=(64, 48)); low.append(float(lum(light_on('dusk'))[15:33, 22:42].mean()))
    expect(.03 < low[1] / low[0] < .4, f'three degrees below the horizon gives {low[1] / low[0]:.2f} of the light of sunset')
    try: s.daylight([o], hour=0); said = ''
    except ValueError as e: said = str(e)
    expect('that is night' in said, 'midnight was lit like a day')
    own = bpy.data.worlds.new('mine'); own.node_tree.nodes.new('ShaderNodeTexSky').name = 'my sky'; scene.world = own; s.daylight([o]); s.portrait([head()]) ; expect(scene.world != own and 'my sky' in own.node_tree.nodes and own.use_fake_user, 'the world that was set was wiped')
    near(s.sun_height(12, 45, 80), 45, 1, 'noon in spring at 45 degrees north'); near(s.sun_height(6, 0, 80), 0, 1, 'six in the morning on the equator'); near(s.sun_height(12, 45, 355), 21.6, 1, 'noon in midwinter')


@case('sky_override: the camera sees one sky and the light comes from another; a second call replaces it, None takes it away', slow=True)
def _():
    o = paint(ball(), .5); s.daylight([o], elevation=30); s.camera([o], azimuth=0, elevation=8, size=(64, 48)); a = light_on('own'); w = bpy.context.scene.world; n0 = len(w.node_tree.nodes)
    s.sky_override('#0000ff'); s.sky_override('#ff0000'); c = light_on('red'); near(float(c[2, 2, 0]), 1, .02, 'red behind the ball'); expect(c[2, 2, 2] < .02, 'the first colour is still there'); near(float(c[18:30, 26:38].mean()), float(a[18:30, 26:38].mean()), .02, 'light on the ball with another sky behind it')
    img = bpy.data.images.new('green', 40, 30); img.pixels.foreach_set(np.tile(np.array([0, 1, 0, 1], np.float32), 1200)); img.filepath_raw, img.file_format = out('green.png'), 'PNG'; img.save(); s.sky_override(out('green.png')); c = light_on('green'); expect(c[2, 2, 1] > .9 and c[2, 2, 0] < .05, f'a flat picture behind the ball: {c[2, 2]}')
    pan = bpy.data.images.new('pan', 40, 20); pan.pixels.foreach_set(np.tile(np.array([0, 0, 1, 1], np.float32), 800)); s.sky_override(pan); expect(any(n.type == 'TEX_ENVIRONMENT' for n in w.node_tree.nodes), 'a panorama is not wrapped round'); c = light_on('pan'); expect(c[2, 2, 2] > .9, 'the panorama is not seen')
    s.sky_override(None); expect(len(w.node_tree.nodes) == n0, 'nodes were left behind'); near(float(np.abs(light_on('back') - a).mean()), 0, .01, 'the picture after the sky was put back')


@case('blocker: shades the share it is asked for, spares the middle, stops one lamp only, and is not reported as in the way', slow=True)
def _():
    def shade(kind, cover, spare=0, engine='CYCLES'):
        empty(); o = b.box('o', (.1, .1, .1), (0, 0, .05)); r = s.bounds([o])[1]; g = paint(b.box('g', (8 * r, 8 * r, .001), (0, 0, 0)), .6); s.sun(0, 89, 3); s.world(strength=.02); s.blocker(kind, [o], cover=cover, spare=spare); o.hide_render = True
        s.camera([g], azimuth=0, elevation=89.9, size=(96, 96), margin=1, ortho=True); a = lum(light_on('blocker', engine=engine)); return a[3:-3, 3:-3] < .25
    got = [float(shade('leaves', c).mean()) for c in (.25, .5, .75)]; [near(v, c, .13, f'share in shade when {c} is asked for') for v, c in zip(got, (.25, .5, .75))]; metric('blocker: farthest the shade is from what was asked', max(abs(v - c) for v, c in zip(got, (.25, .5, .75))), better='lower')
    m = shade('leaves', .75, spare=1.5); expect(m[35:55, 35:55].mean() < .1 and m.mean() > .3, f'in shade: middle {m[35:55, 35:55].mean():.0%}, all {m.mean():.0%}')
    empty(); o = ball(); s.daylight([o], elevation=30); s.camera([o])
    for kind in ('leaves', 'cloud'): s.blocker(kind, [o], spare=0); expect(not flagged(sc.check([o], quiet=True), 'in the way'), f'{kind}: {sc.check([o], quiet=True)}')
    s.blocker('card', [o], offset=(0, 1.5)); expect(flagged(sc.check([o], quiet=True), 'cannot reach', 'blocker card'), 'a card over the whole subject went unnoticed')


def one_of_two(engine):
    """The light that is left under two equal lamps when a card stands before one of them, as a share. The card is wide enough to stand in the way of both, so only light linking lets the second one through."""
    g = paint(b.box('g', (2, 2, .01), (0, 0, 0)), .6)
    def lamp(n, x): L = bpy.data.lights.new(n, 'POINT'); L.energy, L.shadow_soft_size = 200, .02; o = bpy.data.objects.new(n, L); bpy.context.scene.collection.objects.link(o); o.location = (x, 0, 3); return o
    left, _ = lamp('left', -.6), lamp('right', .6); s.world(strength=0); s.camera([g], azimuth=0, elevation=89.9, size=(64, 64), margin=1, ortho=True); a = float(lum(light_on('two', engine=engine))[24:40, 24:40].mean())
    s.blocker('card', [g], light=left, offset=(0, 1.5)); return float(lum(light_on('one', engine=engine))[24:40, 24:40].mean()) / a


@case('blocker: a card before one lamp lets the other shine past', slow=True)
def _(): near(one_of_two('CYCLES'), .5, .08, 'light left when one of two equal lamps is blocked')


@case('blocker: the other lamp shines past the card in Eevee too', needs='eevee', slow=True)
def _(): near(one_of_two('EEVEE'), .5, .08, 'light left when one of two equal lamps is blocked')


@case('alpha cards: settings raises the transparent bounces and says so; fault: more layers than light may pass', slow=True)
def _():
    import contextlib, io
    o = paint(ball(), .6); s.world(strength=1); s.camera([o], azimuth=0, elevation=0, size=(48, 48)); scn = s.settings('draft'); expect(scn.cycles.transparent_max_bounces == 16 and s.see_through() == [], 'a scene without alpha keeps its 16')
    m = bpy.data.materials.new('leaf'); next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Alpha'].default_value = 0
    for i in range(20): b.add(f'card {i}', [(-1, -1 - i * .01, -1), (1, -1 - i * .01, -1), (1, -1 - i * .01, 1), (-1, -1 - i * .01, 1)], [(0, 1, 2, 3)], smooth=False, material=m)
    s.camera([o], azimuth=0, elevation=0, size=(48, 48)); said = io.StringIO()
    with contextlib.redirect_stdout(said): seen = light_on('cards')
    expect(scn.cycles.transparent_max_bounces == 64 and '20 objects with alpha' in said.getvalue(), f'{scn.cycles.transparent_max_bounces} bounces; said: {said.getvalue()[:120]}'); expect(seen[24, 24].mean() > .2, 'the ball behind twenty clear cards is dark'); expect(not flagged(sc.check([o], quiet=True), 'see-through surfaces'), 'enough bounces were reported')
    scn.cycles.transparent_max_bounces = 16; expect(flagged(sc.check([o], quiet=True), '20 see-through surfaces'), f'{sc.check([o], quiet=True)}'); scn.render.filepath = out('black.exr'); bpy.ops.render.render(write_still=True); expect(pixels(out('black.exr'))[24, 24, :3].mean() < .01, 'the picture is not black, so the finding is wrong')
    scn.cycles.transparent_max_bounces = 24; expect(flagged(sc.check([o], quiet=True), 'in through them and out again'), 'light that gets in and not out went unnoticed'); scn.render.filepath = out('dim.exr'); bpy.ops.render.render(write_still=True); expect(pixels(out('dim.exr'))[24, 24, :3].mean() < .5 * seen[24, 24].mean(), 'the picture is not darker, so the finding is wrong')
    scn.cycles.transparent_max_bounces = 40; expect(not flagged(sc.check([o], quiet=True), 'see-through surfaces'), 'twice the layers is enough and was reported')


@case('sunset: a glowing disc stands where the sun is and shades nothing; the front of the subject is dark, its edge lit', slow=True)
def _():
    o = paint(ball(1, (0, 0, 1)), .5); g = paint(b.box('ground', (400, 400, .1), (0, 0, -.05)), .3); d = s.sunset([o], azimuth=165); s.camera([o], azimuth=0, lens=35, margin=2.6, eye_height=1, size=(160, 120)); expect(not sc.check([o], quiet=True), f'{sc.check([o], quiet=True)}')
    from bpy_extras.object_utils import world_to_camera_view
    p = world_to_camera_view(bpy.context.scene, bpy.context.scene.camera, d['disc'].matrix_world.translation); a = lum(light_on('sunset')); y, x = int(120 * (1 - p.y)), int(160 * p.x); expect(a[y, x] > 3 * a[y - 14, x], f'the disc is {a[y, x]:.2f} and the sky above it {a[y - 14, x]:.2f}')
    expect(a[60, 80] < .5 * a[10, 80], f'the front of the ball {a[60, 80]:.2f} against the sky {a[10, 80]:.2f}'); expect(s.sunset([o], disc=0).get('disc') is None, 'disc=0 still made one')


@case('foreground: cards near the lens leave the middle open, melt by the same share at any size, and need focus blur')
def _():
    from bpy_extras.object_utils import world_to_camera_view
    for k in (.1, 40):
        empty(); o = ball(k); card = b.leaf('leaf', .1, .05); cam = s.camera([o], azimuth=0, elevation=0, fstop=2, margin=1.8); made = s.foreground([card], cam, count=12, blur=(.05, .18)); expect(len(made) == 12, f'{len(made)} copies'); far = cam.data.dof.focus_distance
        for m in made:
            q = [world_to_camera_view(bpy.context.scene, cam, m.matrix_world @ v.co) for v in m.data.vertices]; mid = sum((v for v in q), Vector()) / len(q); expect(max(abs(mid.x - .5), abs(mid.y - .5)) > .3, f'a card stands in the middle of the picture: {mid}'); expect(mid.z < far, 'a card stands behind the subject')
            z = sum(v.z for v in q) / len(q); melt = 70 ** 2 / 2 / (far * 1000 - 70) * (far - z) / z / 27; between(melt, .04, .22, f'blur of a card in shares of the frame, subject {k} m')
        expect(not [n for n in sc.check([o], quiet=True) if 'light' not in n], f'{sc.check([o], quiet=True)}')
    cam.data.dof.use_dof = False
    empty(); o = head(); card = b.leaf('leaf', .1, .05); b.solidify(card, .004); s.portrait([o], 'butterfly'); cam = s.camera([o], azimuth=0, elevation=0, lens=85, fstop=2, size=(64, 80)); a = lum(light_on('open'))[34:46, 27:37].mean()
    made = s.foreground([card], cam); f_ = lum(light_on('leaves'))[34:46, 27:37].mean(); near(float(f_ / a), 1, .06, 'light on the face with leaves near the lens'); expect(len(made[0].data.polygons) > len(card.data.polygons), 'the copies lost the modifiers of the leaf')
    s.portrait([o], 'loop'); expect(len([x for x in bpy.data.objects if x.name.startswith('foreground')]) == 22, 'a new light took the leaves away'); s.foreground([card], cam); expect(len([x for x in bpy.data.objects if x.name.startswith('foreground')]) == 22, 'a second call added to the first')
    cam.data.dof.use_dof = False
    try: s.foreground([card], cam); said = ''
    except ValueError as e: said = str(e)
    expect('no focus blur' in said, 'sharp cards in front of the lens were allowed')


@case('turntable: one even turn that closes, with the light turning along or standing still; animation takes a fixed number of samples')
def _():
    for along in (True, False):
        empty(); o = head(); s.portrait([o], 'rembrandt'); s.sweep([o]); s.camera([o], azimuth=0, elevation=0); scn = bpy.context.scene; s.turntable([o], 24, rig_lights=along); cam, key = scn.camera, bpy.data.objects['key']; at = []
        for f in range(1, 26): scn.frame_set(f); p = cam.matrix_world.translation.copy(); v = cam.matrix_world.to_3x3() @ Vector((0, 0, 1)); at.append((math.degrees(math.atan2(v.x, -v.y)), key.matrix_world.translation.copy(), (key.matrix_world.translation - p).length))
        steps = [(y[0] - x[0] + 180) % 360 - 180 for x, y in zip(at, at[1:])]; expect(max(steps) - min(steps) < .01 and abs(abs(steps[0]) - 15) < .01, f'degrees from frame to frame: {min(steps):.2f} to {max(steps):.2f}'); expect((scn.frame_start, scn.frame_end) == (1, 24), 'the last frame repeats the first')
        moved = max((p[1] - at[0][1]).length for p in at); held = max(abs(p[2] - at[0][2]) for p in at); expect(held < 1e-4 if along else moved < 1e-6, f'rig_lights={along}: the key moved {moved:.3f} m, and {held:.3f} m against the camera'); expect((o.matrix_world.translation).length < 1e-6, 'the subject moved')
    empty(); o = head(); s.portrait([o], 'loop'); rig = bpy.data.objects.new('rig', None); bpy.context.scene.collection.objects.link(rig); rig.location = (1, 2, 0); cam = s.camera([o], azimuth=0, elevation=0); key = bpy.data.objects['key']; bpy.context.view_layer.update()
    for x in (cam, key): at = x.matrix_world.copy(); x.parent = rig; x.matrix_world = at
    bpy.context.view_layer.update(); before = [x.matrix_world.translation.copy() for x in (cam, key)]; gap = (before[0] - before[1]).length
    s.turntable([o], 24); s.turntable([o], 48); scn.frame_set(1); expect(max((x.matrix_world.translation - p).length for x, p in zip((cam, key), before)) < 1e-4, 'a camera or a lamp on a rig jumped'); expect(len([x for x in bpy.data.objects if x.get('turntable')]) == 1, 'the first turntable is still there')
    for f in (13, 25, 37): scn.frame_set(f); near((cam.matrix_world.translation - key.matrix_world.translation).length, gap, 1e-3, f'from the camera to the key in frame {f}')
    scn = s.settings('final', animation=True); expect(not scn.cycles.use_adaptive_sampling and scn.cycles.use_animated_seed, 'animation=True keeps the noise limit'); scn = s.settings('final'); expect(scn.cycles.use_adaptive_sampling and not scn.cycles.use_animated_seed, 'the next still keeps the settings of the animation')


def one(name, *parts):
    """These objects as one mesh, which is how a sculpt or a finished figure comes."""
    v, f = [], []; bpy.context.view_layer.update()
    for o in parts: n = len(v); v += [o.matrix_world @ p.co for p in o.data.vertices]; f += [[n + i for i in p.vertices] for p in o.data.polygons]
    for o in parts: bpy.data.objects.remove(o)
    return b.add(name, v, f)


@case('portrait: hair is not skin, a figure and a bust are not heads, a bone turns the light, an eye does not lead')
def _():
    use('blender-character-modeling'); import figure
    H = figure.Head(size=.23); skin = H.mesh; hair = figure.hair(H, None); hair = list(hair) if isinstance(hair, (list, tuple)) else [hair]; s.portrait([*hair, skin], 'rembrandt'); r = sc.pattern([*hair, skin]); expect(s.face([*hair, skin])['skin'] == skin and r['name'] != 'rembrandt', f'light between locks of hair passed for a triangle: {r}')
    for x in hair: bpy.data.objects.remove(x)
    s.PATTERNS['x'] = (40, 55, .12); s.portrait([skin], 'x'); del s.PATTERNS['x']; expect(sc.pattern([skin])['name'] != 'rembrandt', 'a graze on the cheek of a flat face passed for a triangle')
    def body(): return b.box('body', (.4, .22, 1.3), (0, 0, -.78))
    def arms(): return b.box('arms', (1.7, .1, .1), (0, 0, -.25))
    for what, make in (('T pose in one mesh', lambda: [one('figure', head(), body(), arms())]), ('T pose in parts', lambda: [head(), body(), arms()]), ('bust in one mesh', lambda: [one('bust', head(), b.box('shoulders', (.42, .2, .2), (0, 0, -.22)))])):
        empty(); objs = make()
        try: s.face(objs); said = ''
        except ValueError as e: said = str(e)
        expect('more than a head' in said, f'a {what} was taken for a head'); s.portrait(objs, 'rembrandt', head=.23); r = sc.pattern(objs, head=.23); expect(r['name'] == 'rembrandt', f'{what} with head=: {r}')
    empty()
    try: s.face([b.box('torso', (.42, .2, .4))]); said = ''
    except ValueError as e: said = str(e)
    expect('more than a head' in said, 'a torso, wide and flat and without a neck, was taken for a head')
    empty(); o = head(); eye = ball(.02, (.03, -.1, .02)); eye.name = 'eye.L'; eye.rotation_euler.z = math.radians(30); s.portrait([eye, o], 'loop'); expect(s.face([eye, o])['forward'].y < -.999 and sc.pattern([o])['name'] == 'loop', 'the axes of an eye led the light')
    arm = bpy.data.objects.new('arm', bpy.data.armatures.new('arm')); bpy.context.scene.collection.objects.link(arm); bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='EDIT'); e = arm.data.edit_bones.new('head'); e.head, e.tail = (0, 0, -.1), (0, 0, .1); bpy.ops.object.mode_set(mode='OBJECT')
    o.vertex_groups.new(name='head').add(range(len(o.data.vertices)), 1, 'REPLACE'); o.modifiers.new('arm', 'ARMATURE').object = arm; p = arm.pose.bones['head']; p.rotation_mode = 'XYZ'; p.rotation_euler.y = math.radians(50); bpy.context.view_layer.update()
    way = s.face([o])['forward']; near(abs(math.degrees(math.atan2(way.x, -way.y))), 50, 1, 'degrees the bone has turned the face'); s.portrait([o], 'loop'); expect(sc.pattern([o])['name'] == 'loop', 'loop on a head turned by a bone')


@case('fault: a face whose lamp is blocked, aimed away or hidden; glass and lamps without shadow are read as they render')
def _():
    o = head(); s.portrait([o], 'rembrandt', fill=0); bpy.context.view_layer.update(); key = bpy.data.objects['key']; at = key.matrix_world.translation.copy(); wall = b.box('wall', (3, 3, .02)); wall.location = at * .5; wall.rotation_euler = at.to_track_quat('Z', 'Y').to_euler(); bpy.context.view_layer.update()
    notes = sc.portrait([o], quiet=True); expect(flagged(notes, 'no lamp lights this face', 'wall stands between key'), f'a key behind a wall went unnoticed: {notes}')
    m = bpy.data.materials.new('glass'); n = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); n.inputs['Transmission Weight'].default_value = 1; wall.data.materials.append(m); scn = bpy.context.scene; scn.render.engine = 'CYCLES'; expect(sc.pattern([o])['name'] == 'rembrandt', 'a pane of glass was taken for a wall')
    scn.render.engine = s.eevee(); notes = sc.portrait([o], quiet=True); expect(flagged(notes, 'no lamp lights this face', 'It is glass'), f'glass throws a full shadow in Eevee: {notes}'); expect(flagged(sc.check([o], quiet=True), 'cannot reach the subject', 'It is glass'), 'and check() says so too')
    wall.visible_shadow = False; expect(sc.pattern([o])['name'] == 'rembrandt', 'the advice for glass in Eevee'); wall.visible_shadow = True; n.inputs['Transmission Weight'].default_value, n.inputs['Alpha'].default_value = 0, .3; expect(sc.pattern([o])['name'] == 'rembrandt', 'alpha lets light pass in Eevee'); scn.render.engine = 'CYCLES'
    bpy.data.objects.remove(wall)
    s.portrait([o], 'rembrandt'); bpy.context.view_layer.update(); at = bpy.data.objects['key'].matrix_world.translation.copy(); wall = b.box('wall', (.6, .6, .02)); wall.location = at * .7; wall.rotation_euler = at.to_track_quat('Z', 'Y').to_euler(); bpy.context.view_layer.update(); notes = sc.portrait([o], quiet=True); expect(flagged(notes, 'key does not reach this face', 'wall is in the way'), f'with a fill left, a blocked key went unnoticed: {notes}'); bpy.data.objects.remove(wall)
    s.clear(); s.area('low side', Vector((0, 0, 0)), .14, 135, 10, 1, distance=8); expect(flagged(sc.portrait([o], quiet=True), 'hardly any of this face') or sc.pattern([o])['name'] == 'back', f'{sc.pattern([o])}')
    s.portrait([o], 'rembrandt', fill=0); key = bpy.data.objects['key']; key.rotation_euler.rotate_axis('X', math.pi); expect(flagged(sc.portrait([o], quiet=True), 'no lamp lights this face', 'key points away'), f'a key that points away went unnoticed: {sc.portrait([o], quiet=True)}')
    s.portrait([o], 'rembrandt'); key = bpy.data.objects['key']; key.data.use_shadow = False; expect(flagged(sc.portrait([o], quiet=True), 'throws no shadow'), 'a key without its shadow went unnoticed'); w2 = b.box('wall 2', (.6, .6, .02)); w2.location = at * .7; w2.rotation_euler = at.to_track_quat('Z', 'Y').to_euler(); bpy.context.view_layer.update(); expect(sc.pattern([o])['key'] == 'key', 'a lamp without shadow was called blocked'); bpy.data.objects.remove(w2); key.data.use_shadow = True
    c = bpy.data.collections.new('off'); bpy.context.scene.collection.children.link(c); c.objects.link(key); bpy.context.scene.collection.objects.unlink(key); expect(sc.pattern([o])['key'] == 'key', 'a lamp in a collection that shows'); c.hide_render = True; expect(sc.pattern([o])['key'] != 'key', 'a lamp in a collection that is off for renders was counted')


@case('portrait: light from the world or a glowing panel is not called no light, and a sky that only the camera sees is not light')
def _():
    o = head(); s.world(strength=1); notes = sc.portrait([o], quiet=True); expect(flagged(notes, 'comes from the world') and not flagged(notes, 'no lamp'), f'{notes}')
    s.world(strength=0); p = b.box('panel', (1, .02, 1), (-1, -1, .5)); m = bpy.data.materials.new('glow'); n = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); n.inputs['Emission Strength'].default_value = 5; p.data.materials.append(m); expect(flagged(sc.portrait([o], quiet=True), 'something that glows'), 'a glowing panel'); bpy.data.objects.remove(p)
    s.portrait([o], 'rembrandt'); was = sc.pattern([o])['contrast']; s.sky_override('#e9e4dc'); near(sc.pattern([o])['contrast'], was, .01, 'contrast with a backdrop that only the camera sees'); expect(not sc.portrait([o], 'rembrandt', quiet=True), 'a backdrop was counted as light')
    s.clear(); s.world(strength=0); s.sky_override('#ffffff'); expect(flagged(sc.check([o], quiet=True), 'no light to speak of'), 'a white backdrop passed for light')
    for word in ('red', 'nowhere.png'):
        try: s.sky_override(word); said = ''
        except ValueError as e: said = str(e)
        expect('neither a colour' in said, f'{word}: {said}')


@case('portrait: the camera behind the head and dark skin without a rim are told; a rim keeps the pattern')
def _():
    o = head(turn=180); s.portrait([o], 'loop'); s.camera([o], azimuth=0, elevation=0, lens='face'); expect(flagged(sc.portrait([o], 'loop', quiet=True), 'back of this head'), 'a camera behind the head went unnoticed'); s.camera([o], azimuth=180, elevation=0, lens='face'); expect(not flagged(sc.portrait([o], 'loop', quiet=True), 'back of this head'), 'a camera before the face was reported')
    empty(); o = head(tone=.04); s.portrait([o], 'rembrandt'); notes = sc.portrait([o], 'rembrandt', quiet=True); expect(flagged(notes, 'this skin is dark') and flagged(notes, 'the light is weak for this skin'), f'{notes}')
    s.portrait([o], 'rembrandt', rim=.5); notes = sc.portrait([o], 'rembrandt', quiet=True); expect(flagged(notes, 'the light is weak') and not flagged(notes, 'this skin is dark'), f'a rim lights the edge and not the pattern: {notes}')
    s.portrait([o], 'rembrandt'); bpy.context.scene.view_settings.exposure = 2; expect(not flagged(sc.portrait([o], 'rembrandt', quiet=True), 'the light is weak'), 'two stops more exposure did not count'); bpy.context.scene.view_settings.exposure = 0
    for name in s.PATTERNS: s.portrait([o], name, rim=.5, strength=4); notes = sc.portrait([o], name, quiet=True); expect(not notes, f'{name} with a rim: {notes}')


@case('every kind of lamp gives a card the light that the check works out', slow=True)
def _():
    g = paint(b.box('g', (1, 1, .01), (0, 0, -.005)), 1); s.world(strength=0); s.camera([g], azimuth=0, elevation=89.9, ortho=True, margin=1, size=(48, 36))
    for kind, power in (('POINT', 1000), ('SPOT', 1000), ('AREA', 300), ('SUN', 3)):
        o = bpy.data.objects.new('l', bpy.data.lights.new('l', kind)); o.data.energy = power; bpy.context.scene.collection.objects.link(o); o.location = (0, 0, 10); seen = float(lum(light_on('lamp'))[14:22, 20:28].mean()) * math.pi; bpy.context.view_layer.update()
        near(sc._arrives(o, Vector((0, 0, .001)), Vector((0, 0, 1)), bpy.context.evaluated_depsgraph_get(), 1e-3) / seen, 1, .02, f'{kind}: worked out against rendered'); bpy.data.objects.remove(o)
    for kind, power, kw in (('AREA', 300, dict(size=.5, spread=math.radians(60))), ('AREA', 30, dict(size=3, normalize=False)), ('AREA', 30, dict(shape='ELLIPSE', size=2, size_y=1, normalize=False)), ('POINT', 30000, dict(shadow_soft_size=.05, normalize=False)), ('SUN', 3000, dict(angle=.09, normalize=False))):
        o = bpy.data.objects.new('l', bpy.data.lights.new('l', kind)); o.data.energy = power; [setattr(o.data, k, x) for k, x in kw.items()]; bpy.context.scene.collection.objects.link(o); o.location = (0, 0, 10); seen = float(lum(light_on('lamp'))[14:22, 20:28].mean()) * math.pi; bpy.context.view_layer.update()
        near(sc._arrives(o, Vector((0, 0, .001)), Vector((0, 0, 1)), bpy.context.evaluated_depsgraph_get(), 1e-3) / seen, 1, .03, f'{kind} {kw}: worked out against rendered'); bpy.data.objects.remove(o)


@case('settings keep weak lamps in Eevee, and not by the 0 at which lamps shine through walls')
def _(): ev = s.settings('draft', engine='EEVEE').eevee; expect(0 < ev.light_threshold < 2e-4, f'light threshold {ev.light_threshold}')


@case('Eevee keeps the weak fill of a portrait', needs='eevee', slow=True)
def _():
    o = head()
    for name, share in (('split', .04), ('rembrandt', .12)):
        got = []
        for engine in ('CYCLES', 'EEVEE'): s.portrait([o], name); s.world(strength=0); bpy.data.objects.remove(bpy.data.objects['key']); s.camera([o], azimuth=0, elevation=0, size=(64, 64)); got.append(float(lum(light_on('fill', engine=engine))[28:44, 26:38].mean()))
        near(got[1] / got[0], 1, .15, f'{name}: the fill in Eevee against Cycles')


@case('sunset: a sun outside the picture or behind the subject is told')
def _():
    h, g = house(); s.sunset(h); s.camera(h); expect(flagged(sc.check(h, quiet=True), 'sun of this sunset is outside'), 'a sunset without its sun went unnoticed')
    s.camera(h, azimuth=-15, margin=1.6, eye_height=1.6); expect(flagged(sc.check(h, quiet=True), 'hides the sun'), f'a house before the sun went unnoticed: {sc.check(h, quiet=True)}')
    s.camera(h, azimuth=0, margin=2.4, thirds=(-.18, 0), eye_height=1.6); expect(not sc.check(h, quiet=True), f'the camera of the advice: {sc.check(h, quiet=True)}')


@case('alpha cards in collection instances and geometry nodes are found, a higher limit stays, and what may be clear is a note')
def _():
    o = ball(); s.world(strength=1); m = bpy.data.materials.new('leaf'); n = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); n.inputs['Alpha'].default_value = 0; card = b.add('card', [(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], [(0, 1, 2, 3)], smooth=False, material=m)
    c = bpy.data.collections.new('leaves'); c.objects.link(card); bpy.context.scene.collection.objects.unlink(card)
    for i in range(20): e = bpy.data.objects.new(f'copy {i}', None); e.instance_type, e.instance_collection = 'COLLECTION', c; bpy.context.scene.collection.objects.link(e); e.location.y = -1 - i * .01
    s.camera([o], azimuth=0, elevation=0, size=(48, 48)); scn = bpy.context.scene; scn.cycles.transparent_max_bounces = 8; expect(s.see_through() == ['card'], f'instanced cards: {s.see_through()}'); s.settings('draft'); expect(scn.cycles.transparent_max_bounces == 64, 'the bounces were not raised for instanced cards')
    scn.cycles.transparent_max_bounces = 16; expect(flagged(sc.check([o], quiet=True), '20 see-through surfaces'), f'{sc.check([o], quiet=True)}')
    scn.cycles.transparent_max_bounces = 128; s.settings('draft'); expect(scn.cycles.transparent_max_bounces == 128, 'a higher limit was lowered')
    img = bpy.data.images.new('cut', 4, 4); tex = m.node_tree.nodes.new('ShaderNodeTexImage'); tex.image = img; m.node_tree.links.new(tex.outputs['Alpha'], n.inputs['Alpha']); scn.cycles.transparent_max_bounces = 16; notes = sc.check([o], quiet=True); expect(flagged(notes, 'may render black') and not flagged(notes, 'renders black'), f'{notes}')
    for e in [e for e in bpy.data.objects if e.name.startswith('copy')]: bpy.data.objects.remove(e)
    g = bpy.data.node_groups.new('spread', 'GeometryNodeTree'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry'); info, line, put, end = (g.nodes.new(k) for k in ('GeometryNodeObjectInfo', 'GeometryNodeMeshLine', 'GeometryNodeInstanceOnPoints', 'NodeGroupOutput')); info.inputs[0].default_value = card
    for a, z in ((line.outputs[0], put.inputs[0]), (info.outputs['Geometry'], put.inputs['Instance']), (put.outputs[0], end.inputs[0])): g.links.new(a, z)
    holder = b.box('holder', (.1, .1, .1)); holder.modifiers.new('spread', 'NODES').node_group = g; bpy.context.view_layer.update(); expect('card' in s.see_through() or 'holder' in s.see_through(), f'cards from geometry nodes: {s.see_through()}')


@case('setups clean up after themselves, name the lamps that stay on, and a second blocker replaces the first')
def _():
    import contextlib, io
    o = ball(); s.portrait([head()]) ; s.clear(); s.daylight([o]); n = [len(getattr(bpy.data, k)) for k in ('meshes', 'materials', 'lights', 'worlds', 'collections')]
    for i in range(3): s.blocker('leaves', [o], cover=.5, seed=i); s.blocker('cloud', [o])
    expect(len([x for x in bpy.data.objects if x.name.startswith('blocker')]) == 2, 'blockers of one kind pile up'); expect(s.see_through() == [], 'the leaves of the blocker were called alpha cards')
    s.daylight([o]); now = [len(getattr(bpy.data, k)) for k in ('meshes', 'materials', 'lights', 'worlds', 'collections')]; expect(now == n, f'left in the file: {n} before, {now} after')
    lamp = bpy.data.objects.new('Light', bpy.data.lights.new('Light', 'POINT')); lamp.data.energy = 1000; bpy.context.scene.collection.objects.link(lamp); said = io.StringIO()
    with contextlib.redirect_stdout(said): s.daylight([o])
    expect('stays on' in said.getvalue() and 'Light' in said.getvalue(), f'a lamp that was left on was not named: {said.getvalue()[:200]}')


@case('fault: a dark face with a lit edge is not a back light, whatever keeps the key away; light linking and what the viewport hides are read')
def _():
    o = head(); wall = lambda at: (lambda w: (setattr(w, 'location', at), setattr(w, 'rotation_euler', at.to_track_quat('Z', 'Y').to_euler()), bpy.context.view_layer.update(), w)[-1])(b.box('wall', (3, 3, .02)))
    s.portrait([o], 'rembrandt', fill=0, rim=1); key = bpy.data.objects['key']; bpy.context.view_layer.update(); at = key.matrix_world.translation.copy(); turn = key.rotation_euler.copy(); key.rotation_euler.rotate_axis('X', math.pi)
    for asked in (None, 'rembrandt'): notes = sc.portrait([o], asked, quiet=True); expect(flagged(notes, 'no lamp lights this face', 'key points away'), f'a face lit only at its edge passed ({asked}): {notes}')
    key.rotation_euler = turn; w = wall(at * .5); notes = sc.portrait([o], quiet=True); expect(flagged(notes, 'no lamp lights this face', 'wall stands between key') and not flagged(notes, 'rim reaches'), f'the wrong lamp was blamed: {notes}')
    for hide, back in ((lambda: w.hide_set(True), lambda: w.hide_set(False)), (lambda: setattr(w, 'hide_viewport', True), lambda: setattr(w, 'hide_viewport', False))):
        hide(); bpy.context.view_layer.update(); expect(flagged(sc.portrait([o], quiet=True), 'wall: hidden in the viewport only') and flagged(sc.check([o], quiet=True), 'wall: hidden in the viewport only'), 'a wall that only the render shows went unnoticed'); back(); bpy.context.view_layer.update()
    w.hide_set(True); w.hide_render = True; expect(not flagged(sc.portrait([o], quiet=True), 'hidden in the viewport'), 'what the render hides too was reported'); w.hide_set(False); w.hide_render = False
    free = bpy.data.collections.new('no shadow'); free.objects.link(w); key.light_linking.blocker_collection = free; free.collection_objects[0].light_linking.link_state = 'EXCLUDE'; expect(sc.pattern([o])['name'] == 'rembrandt' and not flagged(sc.check([o], quiet=True), 'key cannot reach'), 'a wall that throws no shadow in this light was called in the way')
    bpy.data.objects.remove(w); drop = b.box('drop', (4, .1, 4), (0, 2, 0)); only = bpy.data.collections.new('drop only'); only.objects.link(drop); key.light_linking.receiver_collection = only; notes = sc.portrait([o], quiet=True); expect(flagged(notes, 'no lamp lights this face', 'light linking keeps key off'), f'a key linked to the backdrop only: {notes}')
    only.objects.link(o); expect(sc.pattern([o])['name'] == 'rembrandt', 'a key that is linked to the head as well'); s.portrait([o], 'back'); notes = sc.portrait([o], quiet=True); expect(flagged(notes, 'only the outline of this face') and not sc.portrait([o], 'back', quiet=True), f'back light that was asked for, and not: {notes}')


@case('a visor or a pane before the face is looked through, and what covers a face is named')
def _():
    o = head(); s.portrait([o], 'rembrandt'); bpy.context.scene.render.engine = 'CYCLES'; m = bpy.data.materials.new('glass'); n = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); n.inputs['Transmission Weight'].default_value = 1
    helm = ball(.17); helm.name = 'bowl'; helm.data.materials.clear(); helm.data.materials.append(m); expect(not sc.portrait([o], 'rembrandt', quiet=True), f'a clear bowl round the head: {sc.portrait([o], "rembrandt", quiet=True)}'); bpy.data.objects.remove(helm)
    pane = b.box('pane', (1, .004, 1), (0, -.18, 0)); pane.data.materials.append(m); expect(sc.pattern([o])['name'] == 'rembrandt', 'a clear pane before the head'); n.inputs['Transmission Weight'].default_value = 0; pane.scale = (.3, 1, .3); bpy.context.view_layer.update()
    notes = sc.portrait([o], quiet=True); expect(flagged(notes, 'too little of this face can be seen', 'pane covers it') and not flagged(notes, 'no lamp'), f'a face behind a board: {notes}')


@case('materials are read through node groups: alpha, glow, glass and the tone of skin')
def _():
    def grouped(name, make):
        g = bpy.data.node_groups.new(name, 'ShaderNodeTree'); g.interface.new_socket('Shader', in_out='OUTPUT', socket_type='NodeSocketShader'); g.interface.new_socket('Amount', in_out='INPUT', socket_type='NodeSocketFloat'); n = make(g); end = g.nodes.new('NodeGroupOutput'); g.links.new(n.outputs[0], end.inputs[0])
        m = bpy.data.materials.new(name); nt = m.node_tree; nt.nodes.clear(); u, out_ = nt.nodes.new('ShaderNodeGroup'), nt.nodes.new('ShaderNodeOutputMaterial'); u.node_tree = g; nt.links.new(u.outputs[0], out_.inputs[0]); return m, u
    o = ball(); s.world(strength=1); clear, _ = grouped('clear', lambda g: g.nodes.new('ShaderNodeBsdfTransparent')); cards = [b.add(f'card {i}', [(-1, -1 - i * .01, -1), (1, -1 - i * .01, -1), (1, -1 - i * .01, 1), (-1, -1 - i * .01, 1)], [(0, 1, 2, 3)], smooth=False, material=clear) for i in range(20)]
    s.camera([o], azimuth=0, elevation=0, size=(48, 48)); scn = bpy.context.scene; scn.render.engine = 'CYCLES'; scn.cycles.transparent_max_bounces = 16; expect(len(s.see_through(sure=True)) == 20 and flagged(sc.check([o], quiet=True), '20 see-through surfaces'), 'alpha inside a node group went unnoticed'); s.settings('draft'); expect(scn.cycles.transparent_max_bounces == 64, 'the bounces were not raised for it')
    def principled(g):
        n = g.nodes.new('ShaderNodeBsdfPrincipled'); i = g.nodes.new('NodeGroupInput'); g.links.new(i.outputs['Amount'], n.inputs['Alpha']); return n
    m, use_ = grouped('veil', principled); cards[0].data.materials[0] = m; use_.inputs['Amount'].default_value = .2; expect('card 0' in s.see_through(sure=True), 'alpha that is set on the outside of a group'); use_.inputs['Amount'].default_value = 1; expect('card 0' not in s.see_through(), 'a solid group was called see-through')
    empty(); face_ = head(tone=.5); skin, _ = grouped('skin', lambda g: g.nodes.new('ShaderNodeBsdfPrincipled')); next(n for n in skin.node_tree.nodes if n.type == 'GROUP').node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.03, .03, .03, 1); face_.data.materials[0] = skin; near(sc._tone(face_), .03, .001, 'the tone of skin inside a group')
    loose = bpy.data.materials.new('loose'); loose.node_tree.nodes.new('ShaderNodeBsdfTransparent'); face_.data.materials[0] = loose; expect(s.see_through() == [], 'a node that is not connected was counted')


@case('fault: a glow too weak to light the face does not hide that it is dark')
def _():
    o = head(); s.world(strength=0); m = bpy.data.materials.new('led'); n = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); n.inputs['Emission Strength'].default_value = 1; led = b.box('led', (.002, .002, .002), (0, -7, 0)); led.data.materials.append(m)
    notes = sc.portrait([o], quiet=True); expect(flagged(notes, 'no lamp lights this face', 'led glows, but too weakly'), f'{notes}'); expect(flagged(sc.check([o], quiet=True), 'no light to speak of', 'led glows'), f'{sc.check([o], quiet=True)}')
    led.scale = (500, 1, 500); led.location.y = -1; n.inputs['Emission Strength'].default_value = 5; bpy.context.view_layer.update(); expect(flagged(sc.portrait([o], quiet=True), 'something that glows') and not flagged(sc.check([o], quiet=True), 'no light to speak of'), 'a glowing panel of a metre lights a face')


@case('face: busts of real depth are refused, a knot of hair is not, and a name does not hide a head behind its neck')
def _():
    for wide, deep in ((.30, .22), (.40, .27), (.42, .20)):
        for parts in (False, True):
            empty(); objs = [head(), b.box('chest', (wide, deep, .4), (0, 0, -.33))]; objs = objs if parts else [one('bust', *objs)]; bpy.context.view_layer.update()
            try: s.face(objs); said = ''
            except ValueError as e: said = str(e)
            expect('head=' in said, f'a chest of {wide} by {deep} m {"in parts " * parts}was taken for a part of the head'); s.portrait(objs, 'rembrandt', head=.23); expect(sc.pattern(objs, head=.23)['name'] == 'rembrandt', f'with head=, {wide} by {deep}: {sc.pattern(objs, head=.23)}')
    empty(); bust = one('bust', head(), b.box('chest', (.42, .20, .4), (0, 0, -.33)))
    try: s.face([bust], head=.35); said = ''
    except ValueError as e: said = str(e)
    expect('smaller head=' in said, f'a head= that takes in the shoulders: {said}')
    empty(); expect(s.face([one('knot', head(), b.box('bun', (.08, .08, .08), (0, 0, .17)))])['height'] > .28, 'a head with a knot of hair')
    for name in ('Cap_Head', 'Mask', 'Head.Hair', 'Hood'):
        empty(); o = head(); o.name = name; neck = b.box('neck', (.1, .1, .15), (0, .03, -.16)); expect(s.face([neck, o])['skin'] == o, f'the head called {name} was swapped for its neck')


@case('daylight is one level without a ground too, in both engines where Eevee is there, and a failed measurement changes nothing')
def _():
    for el in (0, 10, 60):
        empty(); g = paint(b.box('g', (1, 1, .01)), 1); g.rotation_euler = s.direction(-50, el).to_track_quat('Z', 'Y').to_euler(); s.daylight([g], elevation=el); s.camera([g], azimuth=-50, elevation=max(el, 1), ortho=True, margin=1, size=(48, 36)); near(float(lum(light_on('card'))[14:22, 20:28].mean()), 1.5, .12, f'a card in the air, sun at {el} degrees')
    before = sorted(o.name for o in bpy.context.scene.objects), len(bpy.data.scenes), len(bpy.data.worlds), len(bpy.data.materials), len(bpy.data.meshes), bpy.context.scene.world; real = bpy.data.images.load; was = np.nanmean
    def broken(*a, **k): raise RuntimeError('no render')
    np.nanmean = broken; s._skies.clear()                   # a sky that was measured before would not be rendered again
    try: s.daylight([g]); said = ''
    except RuntimeError as e: said = str(e)
    finally: np.nanmean = was
    expect(said == 'no render' and before == (sorted(o.name for o in bpy.context.scene.objects), len(bpy.data.scenes), len(bpy.data.worlds), len(bpy.data.materials), len(bpy.data.meshes), bpy.context.scene.world), 'a measurement that failed took the old light away or left its scene behind')
    s.daylight([g], elevation=.5, haze=8); expect(not flagged(sc.check([g], quiet=True), 'washes out every shadow'), 'the number of a sky model was read as brightness')


@case('odd values are refused in words, a subject is not guessed among the studio\'s own things, and another scene keeps its light')
def _():
    o = ball(); s.world(); s.sky_override('#fff')
    for call, word in ((lambda: s.sky_override('#ggg'), 'is no colour'), (lambda: s.foreground([]), 'no cards'), (lambda: s.blocker(cover=50), 'from 0 to 1'), (lambda: s.daylight([o], elevation=120), 'past the zenith'), (lambda: s.daylight([o], hour=30), 'no hour 30'), (lambda: s.portrait([o], side=0), 'side is -1')):
        try: call(); said = ''
        except ValueError as e: said = str(e)
        expect(word in said, f'expected "{word}", got "{said}"')
    near(max(s._lin('#fff')), 1, 1e-6, 'the short form of a colour'); s.sunset([o]); s.camera([o], azimuth=0, margin=2.4, thirds=(-.18, 0), eye_height=.4); s.blocker('leaves', [o]); expect(not flagged(sc.check(quiet=True), 'cut off') and not flagged(sc.check(quiet=True), 'behind the camera'), f'the sun disc and the leaves were taken for the subject: {sc.check(quiet=True)}')
    here = bpy.context.scene; there = bpy.data.scenes.new('B'); there.collection.objects.link(o); bpy.context.window.scene = there; s.portrait([o]) if False else s.three_point([o]); expect(any(x.type == 'LIGHT' for x in here.objects), 'lighting one scene took the light out of another'); bpy.context.window.scene = here; bpy.data.scenes.remove(there)


@case('sunset: the camera that the check advises shows the sun for a ring, a vase and a house; a headlight stays on its car')
def _():
    for high in (.02, .3, 5):
        empty(); bpy.ops.mesh.primitive_torus_add(major_radius=high * .42, minor_radius=high * .08, rotation=(math.pi / 2, 0, .5)); o = bpy.context.object; s.sunset([o]); s.camera([o]); told = next(n for n in sc.check([o], quiet=True) if 'sun of this sunset' in n); eye = float(told.split('eye_height=')[1].split(')')[0])
        s.camera([o], azimuth=0, margin=2.4, thirds=(-.18, 0), eye_height=eye); expect(not flagged(sc.check([o], quiet=True), 'sun of this sunset'), f'{high} m: the advice does not show the sun: {sc.check([o], quiet=True)}')
    empty(); car = b.box('car', (2, 4, 1)); s.three_point([car]); s.camera([car]); lamp = bpy.data.objects.new('headlight', bpy.data.lights.new('headlight', 'SPOT')); bpy.context.scene.collection.objects.link(lamp); lamp.parent = car; lamp.location = (.7, -2, 0); s.turntable([car], 40)
    bpy.context.scene.frame_set(21); near((lamp.matrix_world.translation - Vector((.7, -2, 0))).length, 0, 1e-4, 'how far the headlight left the car'); expect(bpy.data.objects['key'].parent.get('turntable'), 'the studio lamps no longer turn')


# ------------------------------------------------------------------ air, practical lamps, rooms (issue 11)
def glowing(o, strength, color=(1, 1, 1)):
    m = bpy.data.materials.new('glow'); n = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); n.inputs['Emission Color'].default_value = (*color, 1); n.inputs['Emission Strength'].default_value = strength; n.inputs['Base Color'].default_value = (0, 0, 0, 1); o.data.materials.clear(); o.data.materials.append(m); return o


def linear(size=(48, 36), samples=64, engine='CYCLES'):
    """The light of the picture as numbers, before any look: top row first."""
    q = s.settings('draft', engine=engine, look='Standard'); r = q.render; r.resolution_percentage = 100; r.resolution_x, r.resolution_y = size; r.image_settings.file_format, r.image_settings.color_depth = 'OPEN_EXR', '32'; q.cycles.samples, q.cycles.use_denoising, q.cycles.use_adaptive_sampling = samples, False, False
    r.filepath = out(f'linear{os.getpid()}.exr'); bpy.ops.render.render(write_still=True); i = bpy.data.images.load(r.filepath, check_existing=False); a = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(a); bpy.data.images.remove(i); r.image_settings.file_format = 'PNG'; return a.reshape(size[1], size[0], 4)[::-1, :, :3]


def look(at, to, lens=35):
    d = bpy.data.cameras.new('eye'); o = bpy.data.objects.new('eye', d); bpy.context.scene.collection.objects.link(o); o.location = at; o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); d.lens = lens; d.clip_start, d.clip_end = .01, 5000; bpy.context.scene.camera = o; bpy.context.view_layer.update(); return o


def medium(name, size, at, density, kind='ShaderNodeVolumeScatter'):
    o = b.box(name, size, at); m = bpy.data.materials.new(name); nt = m.node_tree; nt.nodes.clear(); n, u = nt.nodes.new(kind), nt.nodes.new('ShaderNodeOutputMaterial'); n.inputs['Density'].default_value = density; nt.links.new(n.outputs[0], u.inputs['Volume']); o.data.materials.append(m); return o


def engines(): return ['CYCLES'] + (['EEVEE'] if have('eevee') else [])


@case('fog: visibility in metres is what the render shows, it takes no light from the scene, and the check reads the same number')
def _():
    for how in (dict(visibility=100), dict(clear=.5), dict(clear=.5, height=4)):
        empty(); s.world(strength=0); w = glowing(b.box('wall', (60, .1, 40), (0, 20, 0)), 1); eye = look((0, 0, 1), (0, 20, 1)); o = air.fog([w], color=(0, 0, 0), **how); a, z = eye.matrix_world.translation, Vector((0, 19.95, 0))
        for engine in engines(): got = float(linear(engine=engine)[17:19, 23:25].mean()); near(got, sc._air(a, Vector((0, 19.95, 1)))[0], .03, f'{engine} {how}: contrast left at 20 m, rendered against worked out')
        if 'visibility' in how: near(sc._air(a, Vector((0, 100, 1)))[0], .02, .001, 'contrast left at the visibility')
        elif 'height' not in how: near(sc._air(a, z)[0], .5, .02, 'clear= is the contrast that the subject keeps')
    empty(); s.world(strength=0); o = ball(.5, (0, 20, 3)); eye = look((0, 0, 9), (0, 20, 3)); air.fog([o], clear=.5, height=2); near(sc._air(eye.matrix_world.translation, Vector((0, 20, 3)))[0], .5, .02, 'clear= holds for fog that lies low too')
    empty(); g = paint(b.box('ground', (200, 200, .2), (0, 0, -.1)), .5); s.world(strength=.3); s.sun(-40, 30, 3); look((0, -3, 2), (0, 0, 0)); bare = float(linear()[20:30, 16:32].mean()); air.fog([g], visibility=100, color=(0, 0, 0)); near(float(linear()[20:30, 16:32].mean()) / bare / sc._air(Vector((0, -3, 2)), Vector((0, 0, 0)))[0], 1, .03, 'the light on the ground under fog, against none')


@case('fog: the ground and the sky run into each other, and the air glows toward the sun')
def _():
    empty(); g = paint(b.box('ground', (900, 900, .2), (0, 300, -.1)), .1); post = paint(b.box('post', (1, 1, 3), (0, 10, 1.5)), .1); s.world('#3060c0', '#8090a0', '#101010', .5); look((0, 0, 1.7), (0, 40, 1.7)); air.fog([post], visibility=60)
    c = linear((64, 48)); far = c[24, 4:12].mean(0); between(float(far[2] / far[0]), 1.3, 2.2, 'the blue of the fog against its red, under a blue-grey horizon'); a = lum(c); near(float(a[22, 4:12].mean()) / float(a[25, 4:12].mean()), 1, .08, 'just over the horizon against just under it')
    s.sun(180, 8, 3); air.fog([post], visibility=60); lit = lum(linear((64, 48))); expect(float(lit[14:20, 8:12].mean()) > 1.2 * float(a[14:20, 8:12].mean()), 'the air does not glow toward the sun'); expect(len([o for o in bpy.data.objects if o.get('air')]) == 1, 'a second fog was added to the first')
    expect(not flagged(sc.check([post], quiet=True), 'cannot reach'), 'the box of air was taken for a wall'); air.clear(); expect(not [o for o in bpy.data.objects if o.get('air')], 'air.clear left some')


@case('mist: a bank hides as much as it says, and what stands before it stays clear')
def _():
    for thick in (.3, .7):
        empty(); s.world(strength=0); w = glowing(b.box('wall', (60, .1, 40), (0, 30, 0)), 1); eye = look((0, 0, 2), (0, 30, 2)); air.mist((0, 15, 0), (30, 6, 5), thick, color=(0, 0, 0), patches=0); bpy.context.scene.eevee.volumetric_tile_size = '2'           # so small a picture has too few tiles of 8
        for engine in engines(): near(1 - float(linear(engine=engine)[17:19, 23:25].mean()), thick, .08, f'{engine}: what a bank of {thick} hides')
    p = glowing(b.box('post', (.6, .6, 6), (0, 6, 2)), 1); near(float(linear()[17:19, 23:25].mean()), 1, .02, 'something before the bank')


@case('shafts: a beam shows in the air in both engines, on the side of the opening only, and the room is lit as before')
def _():
    def hall():
        empty(); [paint(b.box(n, z, at), .3) for n, z, at in (('floor', (4, 6, .1), (0, 0, -.05)), ('back', (4, .1, 3), (0, 3.05, 1.5)), ('front', (4, .1, 3), (0, -3.05, 1.5)), ('left', (.1, 6, 3), (-2.05, 0, 1.5)), ('top', (4, 6, .1), (0, 0, 3.05)), ('low', (.1, 6, 1.6), (2.05, 0, .8)), ('high', (.1, 6, .6), (2.05, 0, 2.7)), ('mid', (.1, 5, .8), (2.05, -.5, 2.0)))]
        s.world(strength=.02); s.sun(80, 40, 8); look((-.6, -2.8, 1.4), (.6, 3, 1.4), 20); return [o for o in bpy.context.scene.objects if o.type == 'MESH']
    beams = []
    for engine in engines():
        bpy.context.scene.eevee.volumetric_tile_size = '2'; walls = hall(); bare = lum(linear((64, 48), 128, engine)); box_, beam = air.shafts(walls); a = lum(linear((64, 48), 128, engine)); d = a - bare; expect(float(np.percentile(d, 97)) > 6 * abs(float(np.median(d))) and float(np.percentile(d, 97)) > .012, f'{engine}: no beam: {np.percentile(d, 97):.3f} against {np.median(d):.3f} in the middle'); patch = bare >= np.percentile(bare, 99.5); near(float(a[patch].mean() / bare[patch].mean()), 1, .3, f'{engine}: the patch of sun with the beam against without'); beams.append(float(d.mean()))
    between(beams[-1] / beams[0], .35, 1.3, 'the light in the air, the last engine against Cycles, where it goes on to the walls: .42 in 5.0 and 5.1, .60 since 5.2')
    expect(not flagged(sc.check(walls, quiet=True), 'in the air'), 'the lamp for the air was judged like a lamp'); expect(bpy.context.scene.eevee.volumetric_end < 20, f'Eevee spreads its air over {bpy.context.scene.eevee.volumetric_end:.0f} m in a room of 6'); air.shafts(walls); expect(len([o for o in bpy.data.objects if o.get('air')]) == 2, 'shafts were added to shafts')


@case('practical: every kind glows in its colour and lights the subject like the key it stands for, in both engines')
def _():
    for kind, shape in (('bulb', (.1, .1, .1)), ('candle', (.02, .02, .05)), ('tube', (1.2, .03, .03)), ('screen', (.9, .02, .5)), ('neon', (.8, .02, .02))):
        empty(); s.world(strength=0); card = paint(b.box('card', (.3, .01, .3), (0, 0, 1)), 1); o = b.box('lamp', shape, (0, -2, 1)); made = rooms.practical(o, kind, [card]); bpy.context.view_layer.update(); got = sum(sc._arrives(l, Vector((0, -.005, 1)), Vector((0, -1, 0)), bpy.context.evaluated_depsgraph_get(), 1e-3) for l in made)
        near(got / (rooms.WARD * rooms.KINDS[kind][2] * float(np.dot(s._lin(rooms.KINDS[kind][1]), (.2126, .7152, .0722)))), 1, .12, f'{kind}: light on the subject against the key it stands for'); look((0, -1.2, 1.25), (0, 0, 1), 50)
        for engine in engines(): near(float(lum(linear(engine=engine))[17:20, 23:25].mean()) * math.pi / got, 1, .15, f'{engine} {kind}: rendered against worked out')
        expect(not flagged(sc.check([card], quiet=True), 'lights nothing') and not flagged(sc.check([card], quiet=True), 'shut in'), f'{kind}: {sc.check([card], quiet=True)}')
    rooms.practical(o, 'neon', [card]); expect(sum(x.type == 'LIGHT' for x in bpy.context.scene.objects) == len(made), 'a second call left the first lamps')
    m = glowing(b.box('twin', (.1, .1, .1), (3, 0, 0)), 0).data.materials[0]; o2 = b.box('other', (.1, .1, .1), (0, -1, 0)); o2.data.materials.append(m); rooms.practical(o2, 'bulb', reach=1); expect(next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Emission Strength'].default_value == 0, 'another object with the same material lit up too')


@case('windows: the openings together give the light of a key whatever their number and size, the sun comes in, and odd input is refused in words')
def _():
    for holes in ([((3, 0, 1.5), 1, 1, (-1, 0, 0))], [((3, -1, 1.5), 2, 1.4, (-1, 0, 0)), ((3, 1, 1.5), .5, 1.4, (-1, 0, 0)), ((0, 4, 1.5), 1, 2, (0, -1, 0))]):
        empty(); o = ball(.2, (0, 0, 1.5)); made = rooms.windows(holes, [o]); bpy.context.view_layer.update(); got = sum(sc._arrives(l, Vector((0, 0, 1.5)), None, None, 0) for l in made); near(got / rooms.WARD / float(np.dot(s._lin('#dbe8ff'), (.2126, .7152, .0722))), 1, .05, f'{len(holes)} openings: light at the subject, in keys')
    for turn in (0, .6):
        empty(); o = ball(.2, (0, 0, 1.5)); pane = b.box('pane', (.02, 1.2, .8), (0, 0, 0)); pane.location = (3 * math.cos(turn), 3 * math.sin(turn), 1.5); pane.rotation_euler.z = turn; l = rooms.windows([pane], [o])[0]; bpy.context.view_layer.update()
        way = -(l.matrix_world.to_3x3() @ Vector((0, 0, 1))); near(way.dot(Vector((-math.cos(turn), -math.sin(turn), 0))), 1, .001, 'the lamp shines into the room'); near(abs((l.matrix_world.to_3x3() @ Vector((1, 0, 0))).z), 0, .001, 'its long side lies along the long side of the pane'); near(l.data.size, 1.2 * .96, .02, 'the width of the lamp')
    rooms.windows([pane], [o], sun=(math.degrees(.6) + 90, 30)); expect(any(l.data.type == 'SUN' for l in s.lamps()) and not pane.visible_shadow, 'no sun, or a pane that stops it')
    for call, word in ((lambda: rooms.windows([], [o]), 'no openings'), (lambda: rooms.windows([o], [o]), 'not a flat pane'), (lambda: rooms.windows([pane], [o], sun=(-60, 30)), 'the outside of no window'), (lambda: rooms.practical(pane, 'lava', [o]), 'no kind'), (lambda: rooms.practical(pane, 'bulb'), 'for whom'), (lambda: rooms.flicker([o]), 'pass lamps'), (lambda: rooms.dusk([o], high=-1), 'over the horizon'), (lambda: air.fog([o], visibility=0), 'over 0'), (lambda: air.fog([o]), 'no camera')):
        if word == 'over 0': look((0, -5, 1), (0, 0, 1))
        if word == 'no camera': bpy.context.scene.camera = None
        try: call(); said = ''
        except ValueError as e: said = str(e)
        expect(word in said, f'expected "{word}", got "{said}"')


@case('light for one object only: receivers and blockers are followed in both engines')
def _():
    empty(); s.world(strength=0); a, c = [paint(b.box(n, (1, 1, .1), (x, 0, 0)), .8) for n, x in (('a', -.8), ('c', .8))]; look((0, 0, 5), (0, .001, 0), 40); L = s.area('key', Vector((0, 0, 0)), 1, 0, 80)
    side = lambda engine: [float(v) for v in (lum(linear(engine=engine))[14:22, 10:16].mean(), lum(linear(engine=engine))[14:22, 32:38].mean())]
    for engine in engines():
        rooms.only(L, [a]); x, y = side(engine); expect(x > .1 and y < .02 * x, f'{engine} only: {x:.3f} {y:.3f}'); L.light_linking.receiver_collection = None; rooms.spare(L, [a]); x, y = side(engine); expect(y > .1 and x < .02 * y, f'{engine} spare: {x:.3f} {y:.3f}'); L.light_linking.receiver_collection = None
    lid = b.box('lid', (4, 4, .1), (0, 0, 1.2)); lid.visible_camera = False; dark = side('CYCLES')[0]; rooms.past(L, [lid]); expect(dark < .02 and side('CYCLES')[0] > .1, 'the lid still stops the lamp')


@case('flicker ends as it began, never flashes more than the limit, and takes the glow with it; a strobe is reported')
def _():
    empty(); o = b.box('flame', (.02, .02, .05), (0, 0, 1)); c = ball(.2); look((0, -3, 1), (0, 0, .5)); lamp = rooms.practical(o, 'candle', [c])
    for kind in rooms.FLICKER:
        for frames in (24, 96, 240):
            for seed in range(6):
                lamp[0].data.animation_data_clear(); lamp[0].data.energy = 100; rooms.flicker(lamp, kind, frames, seed=seed); f = next(x for x in rooms.curves(lamp[0].data) if x.data_path == 'energy'); V = [f.evaluate(1 + i) for i in range(frames + 1)]; near(V[0], V[-1], .01, f'{kind} {frames}: the seam'); expect(min(V) > 0 and max(V) < 250, f'{kind}: from {min(V):.1f} to {max(V):.1f}'); expect(not flagged(sc.check([c], quiet=True), 'flashes'), f'{kind} {frames} {seed} was called a strobe'); expect(frames < 96 or max(V) - min(V) > 5, f'{kind} {frames}: it does not move')
    n = next(n for n in o.material_slots[0].material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); expect(rooms.curves(o.material_slots[0].material.node_tree), 'the flame itself stays still')
    lamp[0].data.animation_data_clear()
    for i in range(24): lamp[0].data.energy = 100 if i % 4 < 2 else 0; lamp[0].data.keyframe_insert('energy', frame=1 + i)
    expect(flagged(sc.check([c], quiet=True), 'flashes', 'seizure'), 'six flashes in a second passed')


@case('dusk: the light falls from day to night and the lamps come on after sunset')
def _():
    empty(); c = ball(.5); o = b.box('bulb', (.1, .1, .1), (2, 0, 1)); look((0, -4, 1), (0, 0, 0)); lamp = rooms.practical(o, 'bulb', [c]); full = lamp[0].data.energy; sun = rooms.dusk([c], 48, lamps=lamp, steps=5); scn = bpy.context.scene; said = []
    for f in (1, 25, 49): scn.frame_set(f); said.append((sun.data.energy, lamp[0].data.energy, float(lum(linear())[15:21, 21:27].mean())))
    expect(said[0][0] > 1 and said[2][0] < 1e-3, f'the sun: {said}'); expect(said[0][1] == 0 and said[1][1] == 0 and abs(said[2][1] - full) < .01 * full, f'the lamp: {said}'); expect(said[2][2] < .1 * said[0][2] and said[2][2] < .5 * said[1][2] < .5 * said[0][2], f'the ball: {said}'); expect((scn.frame_start, scn.frame_end) == (1, 49), 'the range of the scene')


@case('fault: air that hides the subject, a world full of it, and air that takes the sun away in Cycles')
def _():
    empty(); o = ball(); s.three_point([o]); s.camera([o], azimuth=0); expect(not flagged(sc.check([o], quiet=True), 'air'), 'air where there is none')
    for clear, word in ((.8, None), (.15, 'nearly drowns'), (.02, 'hides the subject')):
        air.fog([o], clear=clear); notes = sc.check([o], quiet=True); expect(flagged(notes, word) if word else not notes, f'{clear}: {notes}')
    air.clear(); box_ = medium('smoke', (30, 30, 30), (0, 0, 0), 3.0); expect(flagged(sc.check([o], quiet=True), 'hides the subject', 'smoke'), 'a box of smoke made by hand'); bpy.data.objects.remove(box_)
    s.clear(); s.sun(-40, 5, 3); box_ = medium('mist', (300, 300, 20), (0, 0, 9), .02); notes = sc.check([o], quiet=True); expect(flagged(notes, 'mist lets', 'air.fog') and not flagged(notes, 'hides'), f'a wide box that scatters the low sun away: {notes}'); bpy.data.objects.remove(box_)
    nt = bpy.context.scene.world.node_tree; v = nt.nodes.new('ShaderNodeVolumeScatter'); v.inputs['Density'].default_value = .001; nt.links.new(v.outputs[0], next(n for n in nt.nodes if n.type == 'OUTPUT_WORLD').inputs['Volume']); expect(flagged(sc.check([o], quiet=True), 'the world is filled with air'), 'a world volume under a sun'); nt.nodes.remove(v)
    bpy.context.scene.render.engine = s.eevee(); air.fog([o], clear=.5); ev = bpy.context.scene.eevee; expect(not flagged(sc.check([o], quiet=True), 'Eevee draws air'), 'the range that fog sets'); ev.volumetric_end = 1; expect(flagged(sc.check([o], quiet=True), 'Eevee draws air up to 1 m'), 'air that ends before the subject')


@case('fault: a lamp shut in by its bulb or a wall; a room with the camera in it is no trap')
def _():
    empty(); o = ball(.3); s.world(strength=.1); bulb = ball(.05, (0, -1, 1), 'bulb'); L = bpy.data.lights.new('inner', 'POINT'); L.energy = 100; L.shadow_soft_size = .02; l = bpy.data.objects.new('inner', L); bpy.context.scene.collection.objects.link(l); l.location = (0, -1, 1); s.camera([o], azimuth=30)
    expect(flagged(sc.check([o], quiet=True), 'inner is shut in by bulb', 'rooms.past'), f'{sc.check([o], quiet=True)}'); rooms.past(l, [bulb]); expect(not flagged(sc.check([o], quiet=True), 'shut in'), 'a bulb that lets the light pass'); bpy.data.objects.remove(bulb)
    wall = b.box('wall', (4, .4, 3), (0, -1, 1)); expect(flagged(sc.check([o], quiet=True), 'inner is shut in by wall'), 'a lamp in a wall'); bpy.data.objects.remove(wall)
    room_ = b.box('room', (12, 12, 6), (0, 0, 2)); expect(not flagged(sc.check([o], quiet=True), 'shut in'), f'a closed room round everything: {sc.check([o], quiet=True)}'); bpy.data.objects.remove(o); bpy.context.scene.camera.location = (3, -4, 2); expect(not flagged(sc.check([room_], quiet=True), 'shut in'), 'an empty room with the camera in it')


@case('fault: what glows and lights nothing, and what burns out to white; a drawn colour is neither')
def _():
    empty(); o = ball(.3); s.three_point([o]); s.camera([o], azimuth=0, margin=2.5); scn = bpy.context.scene; lampy = glowing(ball(.03, (.4, -.2, .3), 'bulb'), 3, (1, .6, .2)); s.settings('draft')
    expect(flagged(sc.check([o], quiet=True), 'bulb is seen to glow and lights nothing', 'rooms.practical'), f'{sc.check([o], quiet=True)}'); rooms.practical(lampy, 'bulb', [o]); expect(not flagged(sc.check([o], quiet=True), 'bulb'), f'with a lamp in it: {sc.check([o], quiet=True)}')
    rooms.practical(lampy, 'bulb', [o], shown=40); expect(flagged(sc.check([o], quiet=True), 'flat white'), 'a bulb of 40'); [bpy.data.objects.remove(x) for x in list(bpy.data.objects) if x.get('practical')]; glowing(lampy, 1); expect(not flagged(sc.check([o], quiet=True), 'bulb'), 'a colour drawn with emission was called a lamp'); glowing(lampy, 3); lampy.location.x = 50; bpy.context.view_layer.update(); expect(not flagged(sc.check([o], quiet=True), 'bulb'), 'a glow outside the picture')
    lampy.location.x = 0; panel = glowing(b.box('panel', (4, .05, 4), (0, 3, 0)), 5); bpy.context.view_layer.update(); expect(not flagged(sc.check([o], quiet=True), 'panel is seen'), 'a glowing wall lights the room in Cycles'); scn.render.engine = s.eevee(); expect(flagged(sc.check([o], quiet=True), 'panel', 'to glow and light nothing', 'practical'), 'in Eevee it does not')


def energy(o, frames): c = next(c for c in rooms.curves(o.data) if c.data_path == 'energy'); return [c.evaluate(f) for f in frames]


@case('dusk and flicker can follow one another, in either order and again, and a lamp keeps its full strength')
def _():
    empty(); c = ball(.5); s.camera([c]); hang = [b.box(f'bulb{i}', (.1, .1, .1), (2 + i, 0, 1)) for i in range(2)]; pipe = b.box('pipe', (1, .02, .02), (0, 2, 2)); L = [rooms.practical(o, 'bulb', [c])[0] for o in hang] + rooms.practical(pipe, 'neon', [c]); full = [o.data.energy for o in L]
    for _ in range(2): rooms.dusk([c], 100, lamps=L, steps=3)
    for o, f in zip(L, full): x = energy(o, (1, 101)); expect(x[0] == 0 and abs(x[1] - f) < .01 * f, f'{o.name} after two dusks: {x}, full {f}')
    glow = next(x for x in rooms.curves(pipe.material_slots[0].material.node_tree)); V = [glow.evaluate(f) for f in range(1, 102)]; expect(all(a <= b + 1e-6 for a, b in zip(V, V[1:])) and V[-1] > 2, f'the neon pipe strobes as its lamps come on: {V}'); expect(len({tuple(energy(o, range(1, 102))) for o in L[2:]}) == 1, 'the lamps of one pipe come on one by one')
    for order in ('dusk first', 'flicker first'):
        for o in L: o.data.animation_data_clear(); o.data.energy = 100; [o.data.pop(k) for k in ('full', 'on', 'flicker') if k in o.data]
        if order == 'flicker first': rooms.flicker(L[:1], 'fire', 48)
        rooms.dusk([c], 100, lamps=L, steps=3)
        if order == 'dusk first': rooms.flicker(L[:1], 'fire', 48)
        x = energy(L[0], range(1, 102)); expect(max(x[:50]) == 0 and min(x[90:]) > 30 and max(x[85:]) - min(x[85:]) > 5, f'{order}: by day {max(x[:50]):.0f}, at night {min(x[90:]):.0f} to {max(x[90:]):.0f}')
    L[0].data.animation_data_clear(); L[0].data.energy = 100; means = []
    for i in range(4): rooms.flicker(L[0], 'candle', 96, seed=1); means.append(float(np.mean(energy(L[0], range(1, 97)))))
    near(means[0], means[-1], .01, 'the mean strength after one call and after four'); rooms.dusk([c], 60, high=8, low=-2, lamps=L[:2], steps=3); x = [energy(o, (1, 61)) for o in L[:2]]; expect(all(a == 0 and z > 0 for a, z in x), f'a dusk that ends at -2: {x}')
    for k in (dict(high=5, low=5), dict(high=5, low=-9)):
        try: rooms.dusk([c], **k); said = ''
        except ValueError as e: said = str(e)
        expect('dusk:' in said, f'{k}: {said}')


@case('fog follows the sky of a dusk in either order, and the beam of an animated lamp stays as much stronger')
def _():
    def colours(): t = next(o for o in bpy.data.objects if o.get('air') == 'fog').material_slots[0].material.node_tree; got = []; [(bpy.context.scene.frame_set(f), got.append(sum(t.nodes['sun'].inputs[2].default_value[:3]) if 'sun' in t.nodes else sum(t.nodes['air'].inputs['Color'].default_value[:3]))) for f in (1, 41)]; return got
    for order in (0, 1):
        for color in (None, '#a0a8b0'):
            empty(); c = ball(.5); s.daylight([c], elevation=8); s.camera([c], azimuth=0)
            if order: air.fog([c], visibility=60, color=color); air.mist((0, 5, 0), (9, 3, 3))
            rooms.dusk([c], 40, steps=3)
            if not order: air.fog([c], visibility=60, color=color); air.mist((0, 5, 0), (9, 3, 3))
            expect(sorted(o['air'] for o in bpy.data.objects if o.get('air')) == ['fog', 'mist'], 'the fog went with the old light'); day, night = colours(); expect(night < .35 * day, f'fog at night {night:.3f}, by day {day:.3f}')
    empty(); c = ball(.5); s.camera([c]); l = s.sun(40, 40, 4); rooms.flicker(l, 'fire', 48); _, beam = air.shafts([c]); dg = bpy.context.evaluated_depsgraph_get()
    for f in (1, 9, 20): bpy.context.scene.frame_set(f); dg.update(); near(beam.evaluated_get(dg).data.energy / l.evaluated_get(dg).data.energy, 1.8 / -math.log(.85), .02, f'frame {f}: the beam against its lamp')


@case('practical: what shares a mesh or a material stays dark, only the glass glows, and the lamp moves with its bulb')
def _():
    empty(); c = ball(.2); one_, two = b.box('one', (.1, .1, .1), (0, -1, 1)), b.box('two', (.1, .1, .1), (1, -1, 1)); two.data = one_.data; glow = lambda o: sc._glows(o); rooms.practical(one_, 'bulb', [c]); expect(glow(one_) > 2 and glow(two) == 0, f'{glow(one_)} {glow(two)}'); rooms.practical(two, 'neon', [c])
    col = lambda o: tuple(next(n for n in o.material_slots[0].material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Emission Color'].default_value)[:3]; expect(col(one_) != col(two), 'the second practical took the colour of the first')
    lamp = [o for o in one_.children if o.type == 'LIGHT']; one_.name = 'renamed'; rooms.practical(one_, 'bulb', [c]); expect(len([o for o in one_.children if o.type == 'LIGHT']) == len(lamp) == 1, 'a renamed bulb got a second lamp'); one_.location.x += 3; bpy.context.view_layer.update(); near((one_.children[0].matrix_world.translation - one_.matrix_world.translation).length, 0, 1e-4, 'how far the lamp is from its bulb')
    v = b.box('lit bulb', (.1, .1, .1), (0, 1, 1)); brass, glass = bpy.data.materials.new('brass'), bpy.data.materials.new('glass'); v.data.materials.append(brass); v.data.materials.append(glass); [setattr(q, 'material_index', int(q.index > 0)) for q in v.data.polygons]; rooms.practical(v, 'bulb', [c]); expect([next(n for n in q.material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Emission Strength'].default_value > 0 for q in v.material_slots] == [False, True], 'the socket glows, or the glass does not')
    globe = ball(.2, (0, 1, 1), 'globe'); lamp = rooms.practical(v, 'bulb', [c], shade=globe); s.camera([c]); expect(not flagged(sc.check([c], quiet=True), 'shut in'), 'a closed globe keeps the light of its lamp')
    l = s.area('a', Vector((0, 0, 0)), 1, 0, 45); twin = l.copy(); bpy.context.scene.collection.objects.link(twin); rooms.only(l, [c]); twin.light_linking.receiver_collection = l.light_linking.receiver_collection; rooms.spare(twin, [v]); expect(v.name not in l.light_linking.receiver_collection.objects, 'a copied lamp changed the first'); rooms.only(l, [v]); expect([o.name for o in l.light_linking.receiver_collection.objects] == [v.name], 'only() added to what was there')


@case('windows and screens are read from their faces: turned with the turn applied')
def _():
    for tilt, turn in ((30, 0), (0, 25), (20, 45)):
        empty(); c = ball(.2, (0, 0, 1)); q = b.box('pane', (1.2, .02, .7)); from_ = Euler((math.radians(tilt), 0, math.radians(turn))).to_matrix().to_4x4(); q.data.transform(q.matrix_world.inverted() @ from_ @ q.matrix_world); q.location = (0, 3, 1); bpy.context.view_layer.update(); want = from_.to_3x3() @ Vector((0, -1, 0))
        for l in rooms.practical(q, 'screen', [c]) + rooms.windows([q], [c]): bpy.context.view_layer.update(); near(-(l.matrix_world.to_3x3().normalized() @ Vector((0, 0, 1))).dot(want), 1, .002, f'{tilt}, {turn}: the way {l.name} looks'); near(l.data.size, 1.2, .06, f'{tilt}, {turn}: its width')


@case('air is read as it renders: colour of the liquid, what the subject holds itself, faces and not corners, and odd objects do not stop the check')
def _():
    empty(); o = ball(.5); s.three_point([o]); s.camera([o], azimuth=0); air.mist((0, 20, -1), (30, 4, 5)); expect(not sc.check([o], quiet=True), f'mist behind the subject: {sc.check([o], quiet=True)}'); air.shafts([o]); sc.check([o], quiet=True); air.clear()
    glass = medium('water', (3, 1, 3), (0, -2, 0), 1, 'ShaderNodeVolumeAbsorption'); n = next(n for n in glass.data.materials[0].node_tree.nodes if n.type == 'VOLUME_ABSORPTION'); n.inputs['Color'].default_value = (.95, .98, .96, 1); expect(not flagged(sc.check([o], quiet=True), 'hides') and not flagged(sc.check([o], quiet=True), 'drowns'), 'clear water was called fog')
    for kind, k in (('VolumeScatter', dict(Color=(.5, .5, .5, 1))), ('VolumeAbsorption', dict(Color=(.5, .5, .5, 1))), ('VolumePrincipled', {}), ('VolumePrincipled', {'Absorption Color': (.5, .5, .5, 1)})):
        empty(); s.world(strength=0); glowing(b.box('wall', (.5, .1, .5), (0, 20, 0)), 100); f = medium('air', (80, 60, 60), (0, 0, 0), .05, 'ShaderNode' + kind); n = next(n for n in f.data.materials[0].node_tree.nodes if 'VOLUME' in n.type and 'OUTPUT' not in n.type); [setattr(n.inputs[a], 'default_value', v) for a, v in k.items()]; look((0, 0, 0), (0, 1, 0), 200); near(float(linear()[17:19, 23:25].mean()) / 100, sc._air(Vector((0, 0, 0)), Vector((0, 19.95, 0)))[0], .02, f'{kind} {k}: rendered against worked out')
    empty(); o = ball(.5); s.three_point([o]); s.camera([o], azimuth=0); m = bpy.data.materials.new('wax'); n = m.node_tree.nodes.new('ShaderNodeVolumeScatter'); n.inputs['Density'].default_value = 50; m.node_tree.links.new(n.outputs[0], next(x for x in m.node_tree.nodes if x.type == 'OUTPUT_MATERIAL').inputs['Volume']); o.data.materials[0] = m; expect(not flagged(sc.check([o], quiet=True), 'lets') and not flagged(sc.check([o], quiet=True), 'hides'), 'the wax of the subject was called air')
    smoke = medium('smoke', (1, 1, 1), (3, 0, 0), 1); smoke.hide_viewport = True; sc.check([o], quiet=True); smoke.hide_viewport = False; smoke.scale = (0, 0, 0); bpy.context.view_layer.update(); sc.check([o], quiet=True)
    empty(); h = paint(b.box('house', (8, 1, 6), (0, 60, 3)), .5); look((0, 0, 3), (0, 60, 3)); s.sun(-30, 40, 3); medium('column', (3.2, 2, 9), (0, 40, 3), 3); expect(flagged(sc.check([h], quiet=True), 'column hides'), f'a column before the middle of a house: {sc.check([h], quiet=True)}'); bpy.data.objects.remove(bpy.data.objects['column']); air.mist((0, 20, 0), (30, 4, 6), .5); bpy.context.scene.render.engine = s.eevee(); expect(not flagged(sc.check([h], quiet=True), 'Eevee draws air'), 'the air ends before the house, and so may the range')


@case('a lamp behind paper, in a torch or larger than what is in its middle is not shut in; glows that no one sees, or that belong to the subject, are not lamps')
def _():
    def lamp(kind='POINT', at=(0, -1.5, 1), r=.02): L = bpy.data.lights.new('inner', kind); L.energy = 100; o = bpy.data.objects.new('inner', L); setattr(L, 'shadow_soft_size', r); bpy.context.scene.collection.objects.link(o); o.location = at; bpy.context.view_layer.update(); return o
    empty(); o = ball(.3); s.world(strength=.1); s.camera([o], azimuth=30); shut = lambda objs=(o,): flagged(sc.check(list(objs) if objs else None, quiet=True), 'shut in'); l = lamp(); paper = ball(.2, (0, -1.5, 1), 'paper'); expect(shut(), 'a ball round a lamp'); m = bpy.data.materials.new('paper'); nt = m.node_tree; t_ = nt.nodes.new('ShaderNodeBsdfTranslucent'); nt.links.new(t_.outputs[0], next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL').inputs[0]); paper.data.materials.clear(); paper.data.materials.append(m); expect(not shut(), 'a paper lantern')
    bpy.data.objects.remove(paper); l.data.shadow_soft_size = .3; core = ball(.05, (0, -1.5, 1), 'core'); expect(not shut(), 'a lamp larger than the ball in its middle'); bpy.data.objects.remove(core); bpy.data.objects.remove(l); l = lamp('SPOT'); l.data.spot_size = math.radians(30); bpy.ops.mesh.primitive_cylinder_add(radius=.1, depth=1.6, location=(0, -1.5, .4)); can = bpy.context.object; can.name = 'can'; expect(shut(), 'a spot in a can that is closed'); q = __import__('bmesh').new(); q.from_mesh(can.data); q.faces.ensure_lookup_table(); q.faces.remove(min(q.faces, key=lambda f: f.calc_center_median().z)); q.to_mesh(can.data); q.free(); can.data.update(); expect(not shut(), 'a spot in a can that is open below')
    bpy.data.objects.remove(l); bpy.data.objects.remove(can); l = lamp(); room_ = b.box('set', (6, 6, 5), (0, 0, 1)); bpy.context.scene.camera.location = (8, -14, 3); bpy.data.objects.remove(o); expect(not shut(()), 'a closed set seen from outside, with no subject named')
    empty(); robot = ball(.4); eye = glowing(ball(.03, (0, -.4, .1), 'eye'), 4); s.three_point([robot]); s.camera([robot, eye], azimuth=0); expect(not sc.check([robot, eye], quiet=True), f'the eye of a robot: {sc.check([robot, eye], quiet=True)}'); eye.location.y = .6; bpy.context.view_layer.update(); expect(not flagged(sc.check([robot], quiet=True), 'eye'), 'a glow behind the subject'); spare_ = bpy.data.materials.new('unused'); next(n for n in spare_.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Emission Strength'].default_value = 20; robot.data.materials.append(spare_); expect(not sc.check([robot], quiet=True), 'a material that no face has')
    cu = bpy.data.curves.new('neon', 'CURVE'); cu.dimensions = '3D'; sp = cu.splines.new('POLY'); sp.points.add(1); sp.points[0].co, sp.points[1].co = (-.3, -.6, .2, 1), (.3, -.6, .2, 1); cu.bevel_depth = .02; pipe = bpy.data.objects.new('pipe', cu); bpy.context.scene.collection.objects.link(pipe); cu.materials.append(spare_); s.camera([robot], azimuth=0, margin=2); expect(flagged(sc.check([robot], quiet=True), 'pipe glows', 'flat white') and flagged(sc.check([robot], quiet=True), 'pipe is seen'), 'neon made of a curve'); hollow = bpy.data.objects.new('hollow', bpy.data.meshes.new('hollow')); hollow.data.materials.append(spare_); bpy.context.scene.collection.objects.link(hollow); sc.check([robot], quiet=True)


@case('fault: a strobe in three keys that repeat, in a sign that glows, or that only half goes out')
def _():
    empty(); o = ball(.3); s.camera([o]); l = s.area('lamp', Vector((0, 0, 0)), 1, 0, 45); d = l.data
    def keys(thing, path, high, low, step):
        for i in range(3): setattr(thing, path, high if i % 2 == 0 else low); thing.keyframe_insert(path, frame=1 + i * step)
        [c.modifiers.new('CYCLES') for c in rooms.curves(thing.id_data if hasattr(thing, 'id_data') else thing)]
    keys(d, 'energy', 100, 0, 1); expect(flagged(sc.check([o], quiet=True), 'lamp flashes'), 'three keys that repeat'); d.animation_data_clear(); keys(d, 'energy', 100, 55, 1); expect(flagged(sc.check([o], quiet=True), 'lamp flashes'), 'a lamp that goes down to 55 %'); d.animation_data_clear(); keys(d, 'energy', 100, 0, 24); expect(not flagged(sc.check([o], quiet=True), 'flashes'), 'one flash in two seconds'); d.animation_data_clear()
    sign = glowing(b.box('sign', (.5, .1, .2), (0, 1, .5)), 2); n = next(n for n in sign.data.materials[0].node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); keys(n.inputs['Emission Strength'], 'default_value', 2, 0, 2); expect(flagged(sc.check([o], quiet=True), 'sign flashes'), 'a sign that glows at 6 Hz')


def _sinks(turn, high, low):
    """A dusk, and that nothing in the picture gets brighter on the way."""
    empty(); h = paint(b.box('house', (8, 6, 5), (0, 0, 2.5)), .5); paint(b.box('ground', (600, 600, .2), (0, 0, -.1)), .2); s.camera([h], azimuth=0, eye_height=1.6, margin=3); rooms.dusk([h], 100, high=high, low=low, azimuth=turn); h.hide_render = high > 20; V = []          # a wall does get brighter when a high sun comes down to face it
    for f in range(1, 102, 5 if high > 20 else 10): bpy.context.scene.frame_set(f); a = lum(linear((32, 24), 48)); V.append((float(a.mean()), float(a[20:].mean()), float(a[:4].mean()), float(a[5:10].mean())))
    for i, what in enumerate(('picture', 'ground', 'top of the sky', 'middle of the sky')): expect(all(y[i] < (1.08 if i == 3 else 1.04) * min(x[i] for x in V[:n + 1]) for n, y in enumerate(V[1:])) and .01 * V[0][i] < V[-1][i] < .75 * V[0][i] and V[-1][2] > .1 * V[0][2], f'azimuth {turn}, {high} to {low}: the {what} goes {[round(v[i], 3) for v in V]}')


@case('dusk: no part of the picture gets brighter while the sun sinks, wherever the camera looks, and a morning is the same the other way')
def _():
    for turn, high, low in ((-50, 8, -6), (150, 8, -6), (0, 12, 0)): _sinks(turn, high, low)
    empty(); c = ball(.5); s.camera([c]); at = lambda: [(bpy.context.scene.frame_set(f), round(bpy.context.scene.world.node_tree.animation_data.action.name and next(n for n in bpy.context.scene.world.node_tree.nodes if n.type == 'BACKGROUND').inputs[1].default_value, 4))[1] for f in (1, 31, 61)]; L = rooms.dusk([c], 60, steps=5).data; E = next(x for x in rooms.curves(L) if x.data_path == 'energy'); K = [k.co[0] for k in E.keyframe_points if k.type != 'BREAKDOWN' and k.co[1] > 0]; p, q = K[-2:]; lit = E.evaluate(p), E.evaluate(q); near(E.evaluate((p + q) / 2) / math.sqrt(lit[0] * lit[1]), 1, .01, f'the sun half way between two steps, {lit}'); down = at(); rooms.dusk([c], 60, high=-6, low=8, steps=5); up = at(); near(max(abs(x - y) / x for x, y in zip(down, reversed(up))), 0, .02, f'an evening {down} against a morning {up}')


@case('dusk from a high sun: the sky does not flare on the way down, on the side of the sun and on the other')
def _():
    for turn in (-50, 150): _sinks(turn, 60, -6)


@case('windows: glass in the opening does not turn the view black, a second room keeps the first, and nothing is touched when an opening is refused')
def _():
    empty(); t = ball(.2, (0, 0, 1)); g = bpy.data.materials.new('glass'); n = g.node_tree.nodes; x = n.new('ShaderNodeBsdfGlass'); g.node_tree.links.new(x.outputs[0], next(q for q in n if q.type == 'OUTPUT_MATERIAL').inputs[0]); pane = b.box('pane', (1.2, .01, 1), (0, 3, 1)); pane.data.materials.append(g); look((0, -2, 1), (0, 3, 1), 80)
    for engine in engines(): rooms.windows([pane], [t]); t.hide_render = True; got = float(lum(linear(engine=engine))[16:20, 22:26].mean()); t.hide_render = False; expect(got > 1, f'{engine}: the view through the glass is {got:.3f}')
    curtain = b.box('curtain', (1, .01, 1), (2, 3, 1)); paint(curtain, .5); rooms.windows([curtain], [t]); expect(curtain.visible_camera, 'a curtain was hidden'); first = [o for o in s.lamps()]; block = b.box('block', (1, 1, 1), (-3, 0, 1)); other = b.box('other pane', (1, .01, 1), (0, 3, 1))
    try: rooms.windows([other, block], [t]); said = ''
    except ValueError as e: said = str(e)
    expect('block is a block' in said and other.visible_shadow and [o for o in s.lamps()] == first, f'a refused opening left something changed: {said}'); rooms.windows([other], [t], add=True); expect(len(s.lamps()) == 2, 'the light of the first room is gone'); rooms.windows([other], [t], fill=.15); near(sc._sky(bpy.context.scene.world)[1], .15, .001, 'fill=')


@case('practical: the lamps of a tube stand along it, and what glows through an Emission node or under a shade follows too')
def _():
    empty(); c = ball(.2); bpy.ops.mesh.primitive_cylinder_add(radius=.015, depth=1.2, location=(0, -2, 1), rotation=(0, math.pi / 2, 0)); tube = bpy.context.object; X = sorted(l.matrix_world.translation.x for l in rooms.practical(tube, 'tube', [c])); gaps = [y - x for x, y in zip(X, X[1:])]; expect(len(X) == 8 and max(gaps) < .25 and min(gaps) > .06 and X[0] < -.45 and X[-1] > .45, f'the lamps of the tube stand at {[round(x, 2) for x in X]}')
    for fed in (False, True):
        o = b.box('bulb', (.1, .1, .1), (0, -1, 1)); m = bpy.data.materials.new('hot'); nt = m.node_tree; e = nt.nodes.new('ShaderNodeEmission'); e.inputs[1].default_value = 50; end = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        if fed: v = nt.nodes.new('ShaderNodeValue'); v.outputs[0].default_value = 30; p_ = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); p_.inputs['Emission Color'].default_value = (1, 1, 1, 1); nt.links.new(v.outputs[0], p_.inputs['Emission Strength'])
        else: nt.links.new(e.outputs[0], end.inputs[0])
        o.data.materials.append(m); L = rooms.practical(o, 'bulb', [c], shown=2); near(sc._glows(o), 2, .01, f'how bright it looks, fed by a node {fed}'); rooms.flicker(L, 'fire', 48); bpy.context.scene.frame_set(9); near(sc._glows(o) / 2, L[0].data.energy / L[0].data['full'], .01, 'the glow against the lamp'); bpy.context.scene.frame_set(1); bpy.data.objects.remove(o)
    bulb = b.box('bulb', (.1, .1, .1), (0, -1, 1)); shade = paint(b.box('shade', (.3, .3, .02), (0, -1, 1.2)), .5); own = shade.data.materials[0]; L = rooms.practical(bulb, 'bulb', [c], shade=shade); bulb.name = 'another name'; rooms.dusk([c], 40, lamps=L, steps=3); G = [(bpy.context.scene.frame_set(f), sc._glows(bulb), sc._glows(shade))[1:] for f in (1, 41)]; expect(G[0] == (0, 0) and G[1][0] > 2 and G[1][1] > .5, f'bulb and shade by day and at night: {G}')
    rooms.practical(bulb, 'bulb', [c]); expect(shade.material_slots[0].material == own and shade.visible_diffuse, 'a shade that is no longer one still glows'); kept = bpy.data.collections.new('shines past me'); before = len(bpy.data.collections)
    for _ in range(4): l = rooms.practical(bulb, 'bulb', [c])[0]; rooms.only(l, [c])
    expect(len(bpy.data.collections) == before + 1 and kept.name in bpy.data.collections, f'left behind: {[x.name for x in bpy.data.collections]}'); box_ = bpy.data.collections.new('props'); bpy.context.scene.collection.children.link(box_); box_.objects.link(bulb); bpy.context.scene.collection.objects.unlink(bulb); l = rooms.practical(bulb, 'bulb', [c])[0]; box_.hide_render = True; expect(l.name not in s.shown(), 'the lamp shines on when the collection of its bulb is switched off')


@case('flicker: it goes round for the whole shot, keeps under the limit at any frame rate, wavers on top of your own keys, and takes a new strength')
def _():
    empty(); c = ball(.2); s.camera([c]); l = s.area('lamp', Vector((0, 0, 0)), 1, 0, 45); d = l.data; scn = bpy.context.scene; base = d.energy; rooms.flicker(l, 'fire', 48); near(max(abs(x - y) for x, y in zip(energy(l, range(1, 49)), energy(l, range(145, 193)))), 0, base * .001, 'the fourth round against the first'); expect(max(energy(l, range(150, 190))) - min(energy(l, range(150, 190))) > .05 * base, 'it stands still after the loop')
    for fps, frames in ((24, 12), (60, 48), (25, 9), (12, 24)):
        scn.render.fps = fps
        for kind in rooms.FLICKER:
            for amount in (1, 2):
                for seed in range(12): d.animation_data_clear(); d.energy = 100; rooms.flicker(l, kind, frames, amount=amount, seed=seed); n = rooms.blinks(energy(l, range(1, 4 * fps)), fps); expect(n <= 3, f'{kind}, {frames} frames at {fps}, amount {amount}, seed {seed}: {n} flashes in a second')
    scn.render.fps = 24; d.animation_data_clear()
    for f, v in ((1, 0), (50, 100), (100, 0)): d.energy = v; d.keyframe_insert('energy', frame=f)
    for _ in range(2): rooms.flicker(l, 'candle', 48); V = energy(l, (1, 50, 100)); expect(V[0] < 1 and V[2] < 1 and 60 < V[1] < 140, f'the fade of the lamp became {V}')
    d.animation_data_clear(); d.energy = 100; rooms.flicker(l, 'candle', 48); one_ = np.mean(energy(l, range(1, 49))); d.energy = 500; rooms.flicker(l, 'candle', 48); near(float(np.mean(energy(l, range(1, 49))) / one_), 5, .05, 'five times the strength'); scn.frame_set(20); rooms.flicker(l, 'candle', 48); near(float(np.mean(energy(l, range(1, 49))) / one_), 5, .05, 'a call from another frame')


@case('light linking of your own stays as it was, a single object will do, and an empty list is refused')
def _():
    empty(); wall, vase = b.box('wall', (3, .1, 3)), ball(.2); l = s.area('lamp', Vector((0, 0, 0)), 1, 0, 45); inner, outer = bpy.data.collections.new('inner'), bpy.data.collections.new('outer'); inner.objects.link(wall); outer.children.link(inner); outer.collection_children[0].light_linking.link_state = 'EXCLUDE'; l.light_linking.receiver_collection = outer
    rooms.spare(l, vase); c = l.light_linking.receiver_collection; expect(c != outer and c.collection_children[0].light_linking.link_state == 'EXCLUDE', 'a wall that was spared is lit'); rooms.only(l, vase); expect([o.name for o in l.light_linking.receiver_collection.objects] == [vase.name], 'only() with one object')
    for f in (rooms.only, rooms.spare, rooms.past):
        try: f(l, []); said = ''
        except ValueError as e: said = str(e)
        expect('no objects' in said, f'{f.__name__} with an empty list: "{said}"')
    look((0, -5, 1), (0, 0, 0)); _, beam = air.shafts([wall], l); expect(beam.light_linking.receiver_collection is None and l.light_linking.receiver_collection, 'the beam lights the vase and not the dust')


@case('low fog and valleys: the fog is as thick as the check says when one looks down, reaches as far as the ground does, and lies under the subject too')
def _():
    empty(); s.world(strength=0); glowing(b.box('ground', (400, 400, .1), (0, 0, -.05)), 1); x = b.box('sub', (1, 1, 1), (0, 0, .5)); eye = look((0, -60, 20), (0, 0, 0), 50); air.fog([x], clear=.5, height=2, color=(0, 0, 0)); bpy.context.scene.eevee.volumetric_tile_size = '2'
    for engine in engines(): got = float(linear(engine=engine)[19:21, 20:28].mean()); want = sc._air(Vector((0, -60, 20)), Vector((0, -4, 0)))[0]; near(got, want, .05 if engine == 'CYCLES' else .12, f'{engine}: looking down on low fog, rendered against worked out')
    empty(); g = b.box('ground', (600, 600, .1), (0, 0, -.05)); x = b.box('sub', (1, 1, 2), (0, 0, 1)); look((0, -30, 25), (0, 0, 0)); air.fog([x], visibility=60, height=2.5); K = [sc._air(Vector((0, -30, 25)), Vector((0, y, 0)))[0] for y in (25, 60, 120, 200)]; expect(all(b_ <= a_ + .001 for a_, b_ in zip(K, K[1:])), f'the farther ground is the clearer: {K}')
    empty(); hill = b.box('hill', (20, 20, 150), (0, 0, 75)); hut = b.box('hut', (3, 3, 3), (0, 0, 151.5)); b.box('valley', (2000, 2000, 1), (0, 0, -.5)); look((0, -30, 153), (0, 0, 152)); air.fog([hut], visibility=300); expect(sc._air(Vector((0, -30, 153)), Vector((0, -420, 0)))[0] < .01, 'the valley is clear of fog'); eye = look((0, -60, 1.7), (0, 0, 100)); hut.location.z = 100; bpy.context.view_layer.update(); air.fog([hut], clear=.5); near(sc._air(Vector((0, -60, 1.7)), Vector((0, 0, 100)))[0], .5, .02, 'a camera under its subject')


@case('fog in a room has the light of the room, haze leaves the sky its blue, a morning keeps its glow, and settings and odd numbers are looked after')
def _():
    empty(); t = ball(.2, (0, 0, 1)); look((0, -2, 1), (0, 3, 1)); rooms.windows([((2, 0, 1.5), 1, 1, (-1, 0, 0))], [t]); f = air.fog([t], clear=.8); between(f['light'] / rooms.WARD * math.pi, .1, .6, 'the fog in a room against a white card'); near(sc._air(Vector((0, -2, 1)), Vector((300, 0, 1)))[0], sc._air(Vector((0, -2, 1)), Vector((3, -1.98, 1)))[0], .1, 'the view outside through the fog of the room'); expect(not flagged(sc.check([t], quiet=True), 'washes'), f'{sc.check([t], quiet=True)}'); air.fog([t], clear=.6, color=(3, 3, 3)); expect(flagged(sc.check([t], quiet=True), 'washes the picture out'), f'glaring fog: {sc.check([t], quiet=True)}')
    empty(); h = paint(b.box('hut', (4, 4, 4), (0, 60, 2)), .3); paint(b.box('ground', (9000, 9000, .2), (0, 0, -.1)), .2); look((0, 0, 1.7), (0, 60, 14)); s.world('#2050b0', '#a0b0c0', '#202020', 1.0); bare = linear()[2, :].mean(0); air.fog([h], visibility=3000, color='#c0c8d0'); blue = linear()[2, :].mean(0); expect(blue[2] / blue[0] > .6 * bare[2] / bare[0], f'the sky lost its blue: {bare} to {blue}'); expect(sc._air(Vector((0, 0, 1.7)), Vector((0, 3000, 1.7)))[0] < .05, 'the haze is no haze')
    empty(); air.clear(); c = ball(.5, (0, 5, 1)); look((0, -4, 1), (0, 5, 1)); ev, cy = bpy.context.scene.eevee, bpy.context.scene.cycles; was = lambda: (cy.volume_biased, ev.use_volume_custom_range, ev.volumetric_samples, ev.use_volumetric_shadows, round(ev.volumetric_end, 3)); first = was(); air.fog([c], visibility=60); rooms.dusk([c], 40, high=-6, low=8, azimuth=180, steps=3); fog_ = next(o for o in bpy.data.objects if o.get('air') == 'fog'); nt = fog_.material_slots[0].material.node_tree; bpy.context.scene.frame_set(41); expect('sun' in nt.nodes and max(nt.nodes['sun'].inputs[1].default_value) > .5, 'a morning without its glow'); air.fog([c], visibility=np.float32(80), height=np.float32(2), patches=np.float64(3), color=Vector((.2, .3, .4))); air.mist(np.array((0, 3, 0)), np.array((3, 1, 1)), np.float32(.5), color=Color((.2, .3, .4))); expect(was() != first, 'nothing was set'); air.clear(); expect(was() == first, f'air.clear left the settings at {was()}, not {first}')
    keep = air.fog([c], visibility=60)
    for bad in (dict(color=(1, 2)), dict(patches=-1), dict(visibility=-5)):
        try: air.fog([c], **bad); said = ''
        except ValueError as e: said = str(e)
        expect(said and keep.name in bpy.data.objects, f'{bad}: refused in words "{said}", and the old fog stays')


@case('the check says when it cannot read the air, does not take fog for the subject, leaves small and far lights alone, and finds a bulb on its socket')
def _():
    def patchy(m, world=False): nt = m.node_tree; [nt.nodes.remove(n) for n in list(nt.nodes)] if not world else None; n, u, q = nt.nodes.new('ShaderNodeVolumeScatter'), None, nt.nodes.new('ShaderNodeTexNoise'); u = next((x for x in nt.nodes if x.type == 'OUTPUT_WORLD'), None) if world else nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(q.outputs[0], n.inputs['Density']); nt.links.new(n.outputs[0], u.inputs['Volume'])
    empty(); o = ball(.5); s.three_point([o]); s.camera([o], azimuth=0); box_ = b.box('cloud', (20, 20, 20)); m = bpy.data.materials.new('cloud'); patchy(m); box_.data.materials.append(m); expect(flagged(sc.check([o], quiet=True), 'cloud could not be read'), f'{sc.check([o], quiet=True)}'); bpy.data.objects.remove(box_); patchy(bpy.context.scene.world, True); expect(flagged(sc.check([o], quiet=True), 'the world could not be read'), 'a patchy world')
    empty(); o = ball(.5); s.three_point([o]); s.camera([o], azimuth=0); medium('smoke', (30, 30, 30), (0, 0, 0), 3.0); expect(flagged(sc.check(quiet=True), 'hides the subject'), f'a box of smoke, and no subject named: {sc.check(quiet=True)}')
    empty(); o = ball(.5); s.three_point([o]); s.camera([o], azimuth=0, margin=2); led = glowing(ball(.004, (.6, -.3, .3), 'led'), 4); far = [glowing(b.box(f'far{i}', (1, .1, 1), (20 * i, 300, 10)), 3) for i in (-1, 1)]; expect(not flagged(sc.check([o], quiet=True), 'lights nothing'), f'{sc.check([o], quiet=True)}'); flame = glowing(b.box('flame', (.06, .06, .15), (.7, -.4, .3)), 4); expect(flagged(sc.check([o], quiet=True), 'flame is seen'), 'a flame with no lamp'); L = bpy.data.lights.new('fire', 'POINT'); L.energy = 50; L.shadow_soft_size = .02; l = bpy.data.objects.new('fire', L); bpy.context.scene.collection.objects.link(l); l.location = (.7, -.4, .43); expect(not flagged(sc.check([o], quiet=True), 'flame is seen'), 'a lamp just over its flame')
    empty(); o = ball(.3); s.world(strength=.1); s.camera([o], azimuth=30); bulb = ball(.05, (0, -2, 1), 'bulb'); [bulb.data.polygons[0]]; bm_ = bmesh.new(); bm_.from_mesh(bulb.data); [bm_.verts.remove(v) for v in [v for v in bm_.verts if v.co.z < -.035]]; bm_.to_mesh(bulb.data); bm_.free(); b.box('socket', (.08, .08, .06), (0, -2, .94)); l = bpy.data.objects.new('inner', L); L.energy = 100; bpy.context.scene.collection.objects.link(l); l.location = (0, -2, 1); expect(flagged(sc.check([o], quiet=True), 'inner is shut in by bulb, socket', 'rooms.past'), f'{sc.check([o], quiet=True)}')


@case('air in a wide scene: the sky is hazed in Cycles whatever the clip end of the camera, low fog in Eevee does not thin out with the size of the ground, and a camera that moves keeps the fog near it')
def _():
    for vis in (800, 3000):
        empty(); air.clear(); s.world('#2050b0', '#a0b0c0', '#202020', 1.0); x = b.box('hut', (4, 4, 4), (0, 60, 2)); paint(b.box('ground', (9000, 9000, .2), (0, 0, -.1)), .2); eye = look((0, 0, 1.7), (0, 60, 20)); eye.data.clip_end = 1000; bare = linear()[3, :].mean(0); air.fog([x], visibility=vis, height=0, color=(.9, .1, .1)); got = linear()[3, :].mean(0); expect(got[0] > bare[0] + .1, f'visibility {vis}: the top of the sky {bare} became {got}'); expect(not flagged(sc.check([x], quiet=True), 'before the sky'), 'the clip end was raised')
    eye.data.clip_end = 500; expect(flagged(sc.check([x], quiet=True), 'before the sky', 'clip end'), 'air past the clip end went unnoticed'); air.clear(); between(eye.data.clip_end, 999, 1001, 'air.clear and the clip end')
    ends = []
    for wide in (150, 3000): empty(); air.clear(); b.box('ground', (wide, wide, .1), (0, 0, -.05)); x = b.box('sub', (1, 1, 1), (0, 0, .5)); look((0, -60, 20), (0, 0, 0), 50); air.fog([x], clear=.5, height=2); ends.append(bpy.context.scene.eevee.volumetric_end)
    near(ends[0], ends[1], 1, 'the range of Eevee over 150 m of ground against 3000'); expect(ends[1] < 400, f'the range ends at {ends[1]:.0f} m')
    if have('eevee'):
        got = []
        for wide in (150, 3000): empty(); air.clear(); s.world(strength=0); glowing(b.box('ground', (wide, wide, .1), (0, 0, -.05)), 1); x = b.box('sub', (1, 1, 1), (0, 0, .5)); look((0, -60, 20), (0, 0, 0), 50); air.fog([x], clear=.5, height=2, color=(0, 0, 0)); got.append(float(linear(engine='EEVEE')[19:21, 20:28].mean()))
        near(got[0], got[1], .02, 'low fog over 150 m of ground against 3000'); near(got[1], sc._air(Vector((0, -60, 20)), Vector((0, -4, 0)))[0], .12, 'and as thick as the check says')
    empty(); air.clear(); x = b.box('sub', (1, 1, 1), (0, 0, .5)); eye = look((0, -60, 40), (0, 0, 0)); ev = bpy.context.scene.eevee; air.fog([x], visibility=30, height=2); expect(ev.volumetric_start > 5, 'a camera that stands still wastes its slices'); bpy.context.scene.render.engine = s.eevee(); expect(not flagged(sc.check([x], quiet=True), 'draws air from'), 'nothing is lost yet'); eye.location = (0, -15, 1.5); eye.rotation_euler = (math.pi / 2, 0, 0); bpy.context.view_layer.update(); expect(flagged(sc.check([x], quiet=True), 'draws air from'), 'a camera in the fog that Eevee leaves out')
    ev.volumetric_samples = 16; ev.volumetric_start = .1; eye.location = (0, -60, 40); eye.rotation_euler = (Vector((0, 0, 0)) - Vector((0, -60, 40))).to_track_quat('-Z', 'Y').to_euler(); bpy.context.view_layer.update(); air.fog([x], clear=.5, height=2); ev.volumetric_samples = 16; expect(flagged(sc.check([x], quiet=True), 'slices of air'), 'slices longer than the layer'); eye.keyframe_insert('location', frame=1); air.fog([x], clear=.5, height=2); near(ev.volumetric_start, eye.data.clip_start, .05, 'the start for a camera with keys')


@case('fog takes a scene for a room only where rooms.windows lit one, and clear= gives haze the same low lie as visibility=')
def _():
    empty(); x = ball(.5, (0, 0, .5)); s.camera([x]); s.world(strength=.05); s.sun(40, 35, 2); s.sky_override('#30486a'); f = air.fog([x], clear=.5); expect(f['light'] > .02 and f.dimensions.z > 5, f'a night outdoors: {f["light"]:.3f}, {f.dimensions.z:.1f} m high')
    rooms.windows([((3, 0, 1.5), 1, 1, (-1, 0, 0))], [x], strength=.1, fill=.15); f = air.fog([x], clear=.8); between(f['light'] / (.1 * rooms.WARD / math.pi), .1, .6, 'fog in a dim room against a white card there'); s.world(strength=.3); air.fog([x], clear=.8); expect(next(o for o in bpy.data.objects if o.get('air') == 'fog')['light'] > .1, 'the room was left and its light stayed')
    empty(); x = b.box('far', (5, 5, 5), (0, 500, 2.5)); look((0, 0, 1.7), (0, 500, 2)); f = air.fog([x], clear=.8, color='#c0c8d0'); between(f['height'], 100, 500, 'the height of the haze'); near(sc._air(Vector((0, 0, 1.7)), Vector((0, 500, 2.5)))[0], .8, .02, 'what the subject keeps')


@case('dusk keeps the lamps that it is given, also those of studio, and measures the sky once for all banks of mist')
def _():
    empty(); x = ball(.5); s.camera([x]); s.three_point([x]); L = s.lamps(); rooms.dusk([x], 50, lamps=L, steps=3); expect(all(energy(o, (1, 51))[0] == 0 < energy(o, (1, 51))[1] for o in L), 'the lamps of three_point'); air.fog([x], visibility=60, color='#806040'); nt = next(o for o in bpy.data.objects if o.get('air')).material_slots[0].material.node_tree
    for f in (1, 51): bpy.context.scene.frame_set(f); c = nt.nodes['sun'].inputs[2].default_value if 'sun' in nt.nodes else nt.nodes['air'].inputs['Color'].default_value; near(c[0] / c[2], s._lin('#806040')[0] / s._lin('#806040')[2], .02, f'frame {f}: the hue of a fog with a colour of its own')
    did = []; old = air.horizon; air.horizon = lambda *a: did.append(1) or old(*a)
    try: air.mist((0, 3, 0), (3, 1, 1)); air.mist((0, 4, 0), (3, 1, 1))
    finally: air.horizon = old
    expect(len(did) <= 2, f'the sky was rendered {len(did)} times for two banks of mist')
    try: rooms.dusk([x], lamps=[x]); said = ''
    except ValueError as e: said = str(e)
    expect('takes lamps' in said, 'a mesh for a lamp')


@case('windows and practical: one sun for two rooms, the first view stays, a screen looks where it is told, and values that make no sense are refused before anything changes')
def _():
    empty(); x = ball(.2, (0, 0, 1)); A, B = ((3, 0, 1.5), 1, 1, (-1, 0, 0)), ((3, 9, 1.5), 1, 1, (-1, 0, 0)); bpy.context.scene.cycles.diffuse_bounces = 4; rooms.windows([A], [x], sun=(75, 32), outside=3); expect(bpy.context.scene.cycles.diffuse_bounces >= 8, 'the corners of a room stay dark'); seen = lambda: bpy.context.scene.world.node_tree.nodes['sky override seen'].inputs[1].default_value; was = seen(); rooms.windows([B], [x], sun=(75, 32), strength=.2, add=True); expect(sum(o.data.type == 'SUN' for o in s.lamps()) == 1 and len(s.lamps()) == 3 and seen() == was, f'{[o.name for o in s.lamps()]}, view {was} to {seen()}'); rooms.windows([A], [x], strength=.2, fill=.15); near(sc._sky(bpy.context.scene.world)[1], .03, .001, 'the fill goes with the strength')
    p_ = b.box('screen', (.9, .02, .5), (0, -2, 1)); l = rooms.practical(p_, 'screen', [x], facing=(0, -1, 0))[0]; bpy.context.view_layer.update(); near((l.matrix_world.to_3x3().normalized() @ Vector((0, 0, 1))).y, 1, .01, 'a screen that faces away from what it lights'); bulb = b.box('bulb', (.1, .1, .1), (1, -1, 1)); made = rooms.practical(bulb, 'bulb', [x]); n = len(bpy.data.objects); look((0, -5, 1), (0, 0, 1)); fog_ = air.fog([x], visibility=50); n += 2
    for f in (lambda: rooms.practical(bulb, 'bulb', []), lambda: rooms.practical(bulb, 'bulb', [x], strength=-1), lambda: rooms.practical(bulb, 'bulb', reach=-3), lambda: rooms.windows([((3, 0, 1), 1, 1, (0, 0, 0))], [x]), lambda: rooms.windows([A], [x], strength=0), lambda: air.fog([x], visibility=float('nan')), lambda: air.fog([x], visibility=float('inf'))):
        try: f(); said = ''
        except ValueError as e: said = str(e)
        expect(said and len(bpy.data.objects) == n and made[0].name in bpy.data.objects and fog_.name in bpy.data.objects, f'refused with "{said}", {len(bpy.data.objects)} objects of {n}')


@case('the check: a strip that glows, a haze box before the sun, a facade in one finding, a lamp without its bulb, and strobes by hiding or by colour')
def _():
    empty(); o = ball(.5); paint(b.box('ground', (20, 20, .1), (0, 0, -.6)), .5); s.three_point([o]); s.camera([o], azimuth=0, margin=3); bpy.context.scene.render.engine = 'CYCLES'; glowing(b.box('strip', (1.5, .012, .012), (0, .8, 1)), 3); expect(flagged(sc.check([o], quiet=True), 'strip is seen to glow'), f'{sc.check([o], quiet=True)}')
    empty(); o = ball(.5); s.sun(-30, 40, 3); s.camera([o], azimuth=0); medium('haze box', (30, 30, 30), (0, 0, 0), .003, 'ShaderNodeVolumePrincipled'); expect(not flagged(sc.check([o], quiet=True), 'haze box'), f'{sc.check([o], quiet=True)}')
    empty(); o = ball(.5); s.three_point([o]); s.camera([o], azimuth=0, margin=2); [glowing(b.box(f'pane{i}', (.3, .05, .3), (-1.5 + .5 * i, 3, .5)), 3) for i in range(7)]; bpy.context.scene.render.engine = s.eevee(); N = [n for n in sc.check([o], quiet=True) if 'glow' in n]; expect(len(N) == 1 and '7 things' in N[0], f'{N}')
    empty(); o = ball(.5); s.camera([o], azimuth=0); bulb = b.box('bulb', (.1, .1, .1), (0, -1, 1)); rooms.practical(bulb, 'bulb', [o]); expect(not flagged(sc.check([o], quiet=True), 'out of nothing'), 'a bulb that is there'); bulb.hide_render = True; expect(flagged(sc.check([o], quiet=True), 'out of nothing'), 'a hidden bulb'); bpy.data.objects.remove(bulb); expect(flagged(sc.check([o], quiet=True), 'out of nothing'), 'a deleted bulb')
    for how in ('hide', 'colour'):
        empty(); o = ball(.5); s.camera([o]); l = s.area('lamp', Vector((0, 0, 0)), 1, 0, 45)
        for i in range(24):
            if how == 'hide': l.hide_render = i % 4 > 1; l.keyframe_insert('hide_render', frame=1 + i)
            else: l.data.color = (1, 1, 1) if i % 4 < 2 else (0, 0, 0); l.data.keyframe_insert('color', frame=1 + i)
        expect(flagged(sc.check([o], quiet=True), 'lamp flashes'), f'a strobe by {how}')


@case('flicker: 1 in the mean, no new strength where only the frame changed; shafts on a practical outlive the next call and get their shadows; blocker leaves no lists')
def _():
    empty(); c = ball(.2); s.camera([c]); l = s.area('lamp', Vector((0, 0, 0)), 1, 0, 45); l.data.energy = 100; scn = bpy.context.scene
    for kind in rooms.FLICKER:
        for seed in range(4): l.data.animation_data_clear(); l.data.energy = 100; rooms.flicker(l, kind, 96, seed=seed); near(float(np.mean(energy(l, range(1, 97)))), 100, .5, f'{kind}: the mean strength')
    full = l.data['full']; scn.frame_set(31); scn.frame_current = 60; rooms.flicker(l, 'neon', 96); near(l.data['full'], full, 1e-3, 'the full strength after a change of frame')
    bulb = b.box('bulb', (.1, .1, .1), (0, -1, 1)); lamp = rooms.practical(bulb, 'bulb', [c])[0]; scn.eevee.use_volumetric_shadows = False; _, beam = air.shafts([c], lamp); expect(scn.eevee.use_volumetric_shadows, 'no shadows in air'); name = beam.name; rooms.practical(bulb, 'bulb', [c]); expect(name in bpy.data.objects, 'the beam went with the old lamp')
    empty(); c = ball(.5); s.camera([c]); [bpy.data.collections.remove(x) for x in list(bpy.data.collections)]
    for _ in range(4): s.three_point([c]); s.blocker('leaves', [c])
    s.clear(); expect(not [x for x in bpy.data.collections if x.name.startswith('shines past')], f'left behind: {[x.name for x in bpy.data.collections]}')


main()
