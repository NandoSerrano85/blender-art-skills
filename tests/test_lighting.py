"""blender-lighting-render: every light setup exposes a subject sensibly at any size, the camera frames what it is given, the settings do what
they say, and shot_check catches each fault it claims to catch.
"""
import math, os
from harness import case, expect, near, between, metric, flagged, main, use, out, pixels, have
use('blender-modeling', 'blender-lighting-render', 'blender-art-director')
import bpy
import numpy as np
from mathutils import Vector
import build as b, studio as s, shot_check as sc, finish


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


main()
