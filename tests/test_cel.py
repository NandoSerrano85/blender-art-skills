"""blender-cel-shading: flat colours come out exactly as chosen, shadows are two clean tones that follow the light, outlines have the width
asked for, and cel_check catches each fault it claims to catch. The pictures need Eevee, which needs a graphics context (see run.py).
"""
import colorsys, math
from harness import case, expect, near, between, metric, flagged, main, use, out, pixels
use('blender-modeling', 'blender-cel-shading', 'blender-lighting-render')
import bpy
import numpy as np
from mathutils import Vector
import build as b, toon as t, cel_check as cc, studio as s

SIZE = (160, 120)


def ball(radius=.5, name='ball', material=None, at=(0, 0, 0)):
    return b.lathe(name, [(0, -radius)] + [(radius * math.cos(a), radius * math.sin(a)) for a in [-1.5708 + 3.1416 * k / 24 for k in range(1, 24)]] + [(0, radius)], at=at, segments=48, material=material)


def hexs(rgb): return '#%02x%02x%02x' % tuple(int(round(float(x) * 255)) for x in rgb[:3])


def srgb(h): return np.array([int(h.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def render(name, objs, azimuth=0, elevation=0, transparent=True, size=SIZE):
    t.setup(size, transparent=transparent); bpy.context.scene.eevee.taa_render_samples = 16
    s.camera(objs, azimuth=azimuth, elevation=elevation, size=size, margin=1.4)
    sc = bpy.context.scene; sc.render.filepath = out(name + '.png'); bpy.ops.render.render(write_still=True)
    return pixels(sc.render.filepath)


def share(a, colour, tol=.03):
    """The share of the opaque pixels that carry this colour."""
    solid = a[..., 3] > .99
    return float((np.abs(a[..., :3] - srgb(colour)).max(-1) < tol)[solid].mean()) if solid.any() else 0.0


# ------------------------------------------------------------------ no picture needed
@case('a worked-out shadow is darker, richer and turned toward blue-violet; a light is paler')
def _():
    for c in ('#e2574c', '#ffe0cc', '#6fbf4a', '#f3e6c8', '#ffffff', '#808080'):
        sh = t.shadow_of(c); h0, s0, v0 = colorsys.rgb_to_hsv(*srgb(c)); h1, s1, v1 = colorsys.rgb_to_hsv(*srgb(sh))
        expect(v1 < v0 * .85, f'{c}: the shadow {sh} is not darker')
        expect(s1 >= s0 - .01 and s1 > .05, f'{c}: the shadow {sh} is greyer than the colour (dirty, not shaded)')
        if s0 > .15: expect(abs(((.70 - h1 + .5) % 1) - .5) <= abs(((.70 - h0 + .5) % 1) - .5) + 1e-6, f'{c}: the shadow {sh} turned away from blue-violet')
        li = colorsys.rgb_to_hsv(*srgb(t.light_of(c))); expect(li[2] >= v0 and li[1] <= s0 + .01, f'{c}: light_of is not paler')


@case('setup gives exact colours: Standard view, no look, Eevee')
def _():
    t.setup((800, 600), transparent=True); sc = bpy.context.scene
    expect(sc.view_settings.view_transform == 'Standard' and sc.view_settings.look == 'None' and sc.render.engine.startswith('BLENDER_EEVEE'), f'{sc.view_settings.view_transform}, {sc.view_settings.look}, {sc.render.engine}')
    expect(sc.render.film_transparent and sc.render.image_settings.color_mode == 'RGBA', 'transparent=True did not set RGBA')
    t.setup((800, 600), supersample=2); expect(sc.render.resolution_percentage == 200, 'supersample=2 did not double the render size')


@case('px turns pixels into a world width at any distance, lens and camera kind')
def _():
    from bpy_extras.object_utils import world_to_camera_view
    o = ball(); sc = bpy.context.scene
    for lens, ortho in ((35, False), (85, False), (50, True)):
        cam = s.camera([o], lens=lens, ortho=ortho, size=(1600, 1200)); w = t.px(4, o, cam); right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
        a, c = world_to_camera_view(sc, cam, o.matrix_world.translation), world_to_camera_view(sc, cam, o.matrix_world.translation + right * w)
        near((c.x - a.x) * 1600, 4, .15, f'pixels covered by px(4) with a {lens} mm {"ortho " if ortho else ""}camera')


@case('ink grows an inside-out shell of the width asked for, last in the stack')
def _():
    o = ball(material=t.toon('red', '#e2574c')); b.subdivide(o, 1, 1); m = t.ink(o, .02, '#3a2a35')
    expect(o.modifiers[-1] == m and m.type == 'SOLIDIFY' and m.use_flip_normals and abs(abs(m.thickness) - .02) < 1e-6, f'ink modifier: {m.type}, flip {m.use_flip_normals}, thickness {m.thickness}')
    expect(o.data.materials[m.material_offset].name.startswith('ink') and o.data.materials[m.material_offset].use_backface_culling, 'the shell does not use a back-face-culled ink material')
    t.ink(o, .01); expect(len([x for x in o.modifiers if x.name.startswith('ink')]) == 1 and abs(abs(o.modifiers['ink'].thickness) - .01) < 1e-6, 'a second call should replace the line, not add one')
    try: t.ink(ball(name='bare'), .01); expect(False, 'a line on an object with no colour was accepted')
    except ValueError: pass


@case('round_normals turns every normal away from the centre; paint writes the grey map')
def _():
    o = b.box('cube', (1, 1, 1)); b.bake(o); t.round_normals(o, (0, 0, 0)); o.data.update()
    worst = min((l.normal.dot(o.data.vertices[l.vertex_index].co.normalized()) for l in o.data.loops), default=1)
    expect(worst > .98, f'a corner normal still differs from the ball\'s by {math.degrees(math.acos(max(-1, min(1, worst)))):.0f} degrees')
    t.paint(o, lambda p, n: 1.0 if p.z > 0 else 0.0); a = o.data.attributes['shade']
    expect({round(x.value) for x in a.data} == {0, 1}, 'paint did not write both values')


# ------------------------------------------------------------------ pictures
@case('a flat colour in the picture is the colour on the palette', needs='eevee', slow=True)
def _():
    worst = 0
    for i, c in enumerate(('#e2574c', '#2f9c95', '#ffe0cc', '#3a2a35', '#f6ead8')):
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
        o = ball(material=t.flat(f'flat{i}', c)); a = render(f'flat{i}', [o]); mid = a[60, 80, :3]
        d = float(np.abs(mid - srgb(c)).max()); worst = max(worst, d)
        expect(d < 2.5 / 255, f'{c} came out as {hexs(mid)}')
    metric('flat colour: largest error', worst * 255, better='lower', unit='of 255')


@case('a toon ball is two flat tones, lit on the side the light is on', needs='eevee', slow=True)
def _():
    lit, dark = '#e2574c', t.shadow_of('#e2574c'); o = ball(material=t.toon('red', lit)); L = t.light((-1, -.15, .2))
    a = render('two_tones', [o]); sl, sd = share(a, lit), share(a, dark)
    expect(sl > .3 and sd > .3, f'lit tone covers {sl:.0%}, shadow tone {sd:.0%}')
    expect(sl + sd > .93, f'{1 - sl - sd:.0%} of the ball is neither the light nor the shadow colour')
    left, right = a[40:80, 45:70, :3].mean((0, 1)), a[40:80, 92:115, :3].mean((0, 1))
    expect(np.abs(left - srgb(lit)).max() < .05 and np.abs(right - srgb(dark)).max() < .08, f'light from the left: left side is {hexs(left)}, right side is {hexs(right)}')
    r = cc.tones(out('two_tones.png'), quiet=True); expect(len(r['tones']) == 2 and not r['notes'], f'{r}')
    metric('toon ball: share that is neither tone', 1 - sl - sd, better='lower')
    t.light((1, -.15, .2)); b2 = render('two_tones_turned', [o]); left2 = b2[40:80, 45:70, :3].mean((0, 1))
    expect(np.abs(left2 - srgb(dark)).max() < .08, f'after turning the light to the right the left side is {hexs(left2)}, not the shadow colour')


@case('tones: the bands of a gradient saved with 8 bits are not taken for flat tones')
def _():
    """No renderer: the pictures are painted here, so the count is the same on every machine. Blender 4's Eevee dithers less than 5's, and its
    soft shading fell into bands that each passed for a tone (8 % counted in between on 4.5, where 5.3 gave 19 %)."""
    def paint(name, tone):                                  # a disc on a clear ground; tone(x) gives the grey-green at x from 0 to 1 across it
        n = 160; y, x = np.mgrid[0:n, 0:n]; inside = (x - 80) ** 2 + (y - 80) ** 2 < 60 ** 2; t = np.clip((x - 20) / 120, 0, 1)
        lit, dark = np.array([111, 191, 74]), np.array([46, 141, 39]); k = tone(t)[..., None]
        rgb = np.round(lit * (1 - k) + dark * k) / 255; a = np.dstack([rgb, np.ones((n, n))]) * inside[..., None]
        img = bpy.data.images.new(name, n, n, alpha=True); img.pixels.foreach_set(a.astype(np.float32).ravel()); img.filepath_raw, img.file_format = out(name + '.png'), 'PNG'; img.save()
        return cc.tones(out(name + '.png'), quiet=True)
    hard = paint('painted_two_tones', lambda t: (t > .6).astype(float))
    expect(len(hard['tones']) == 2 and hard['between'] < .02 and not hard['notes'], f'two flat tones read as {len(hard["tones"])} tones with {hard["between"]:.0%} in between: {hard["notes"]}')
    soft = paint('painted_soft', lambda t: np.clip((t - .3) / .5, 0, 1))
    expect(soft['between'] > .3 and flagged(soft['notes'], 'soft 3D'), f'a gradient across half the disc was counted as flat: {soft["between"]:.0%} in between, tones {soft["tones"]}')
    expect(len(soft['tones']) <= 3, f'the bands of the gradient were listed as tones: {soft["tones"]}')
    near_pair = paint('painted_close', lambda t: (t > .6) * .25)                 # two designed tones a quarter of the way apart are still two tones
    expect(len(near_pair['tones']) == 2 and near_pair['between'] < .02, f'two close flat tones: {near_pair}')


@case('at moves the shadow edge and soft widens it', needs='eevee', slow=True)
def _():
    lit = '#6fbf4a'; shares = []
    for at in (-.4, 0, .4):
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
        o = ball(material=t.toon(f'g{at}', lit, at=at)); t.light((-1, -1, .3)); shares.append(share(render(f'at_{at}', [o]), lit))
    expect(shares[0] > shares[1] + .08 > shares[2] + .16, f'lit share at at=-0.4, 0, 0.4: {[round(x, 2) for x in shares]}')
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    o = ball(material=t.toon('soft', lit, soft=1.0)); t.light((-1, -.15, .2)); a = render('soft', [o]); r = cc.tones(out('soft.png'), quiet=True)
    expect(r['between'] > .3 and flagged(r['notes'], 'soft 3D'), f'a soft edge as wide as the ball was counted as flat: {r["between"]:.0%} in between')
    metric('soft ball: share between the tones', r['between'])


@case('the outline is as wide as asked, all the way round', needs='eevee', slow=True)
def _():
    lit, line = '#ffe0cc', '#3a2a35'; o = ball(material=t.toon('skin', lit, at=-1)); t.setup(SIZE, transparent=True); cam = s.camera([o], size=SIZE, margin=1.4)
    want = 3; t.ink(o, t.px(want, o, cam)); sc = bpy.context.scene; sc.eevee.taa_render_samples = 16; sc.render.filepath = out('ink.png'); bpy.ops.render.render(write_still=True)
    a = pixels(sc.render.filepath); ink = (np.abs(a[..., :3] - srgb(line)).max(-1) < .2) & (a[..., 3] > .5)
    widths = [int(ink[60, :80].sum()), int(ink[60, 80:].sum()), int(ink[:60, 80].sum()), int(ink[60:, 80].sum())]
    expect(all(want - 1.6 <= w <= want + 1.6 for w in widths), f'asked for {want} pixels; left, right, top, bottom are {widths}')
    expect(share(a, lit, .06) > .7, 'the line covers the colour')
    metric('ink: widest error against 3 pixels asked', max(abs(w - want) for w in widths), better='lower', unit='px')


@case('cast=True takes a hard shadow from another object', needs='eevee', slow=True)
def _():
    lit = '#f6ead8'; ground = b.box('ground', (3, 3, .1), (0, 0, -.05), material=t.toon('ground', lit, cast=True, at=-.9)); post = b.box('post', (.3, .3, 1), (0, 0, .5), material=t.flat('post', '#2f9c95'))
    t.light((-1, 0, 1), cast=True); expect(not cc.check(quiet=True) or not flagged(cc.check(quiet=True), 'sun'), f'{cc.check(quiet=True)}')
    a = render('cast', [ground], elevation=89, transparent=False, size=(160, 160)); dark = srgb(t.shadow_of(lit))
    sun_side, shade_side = a[80, 30:60, :3].mean(0), a[80, 100:125, :3].mean(0)          # light from -X: the shadow falls toward +X, right in the picture
    expect(np.abs(sun_side - srgb(lit)).max() < .06, f'the open ground is {hexs(sun_side)}, not {lit}')
    expect(np.abs(shade_side - dark).max() < .1, f'the ground behind the post is {hexs(shade_side)}, not the shadow colour {hexs(dark)}')


@case('the sky runs from its top colour to its horizon colour down the frame', needs='eevee', slow=True)
def _():
    o = ball(.05, material=t.flat('dot', '#ffffff')); t.sky('#4fa3e0', '#d9f0f5', low=0, high=1); a = render('sky', [o], transparent=False)
    top, low = a[3, 20, :3], a[-4, 20, :3]
    expect(np.abs(top - srgb('#4fa3e0')).max() < .08 and np.abs(low - srgb('#d9f0f5')).max() < .08, f'top of the frame is {hexs(top)}, bottom is {hexs(low)}')


# ------------------------------------------------------------------ fault injection: cel_check must name each of these
def stage():
    o = ball(material=t.toon('red', '#e2574c')); t.light((-1, -1, .6)); t.setup((1600, 1200)); cam = s.camera([o], size=(1600, 1200)); t.ink(o, t.px(3, o, cam)); return o


@case('a scene set up with the kit passes')
def _():
    stage(); expect(not cc.check(quiet=True), f'{cc.check(quiet=True)}')


@case('fault: AgX, a look, or exposure greys the flat colours')
def _():
    stage(); v = bpy.context.scene.view_settings
    try: v.view_transform = 'AgX'
    except TypeError: v.view_transform = 'Filmic'
    expect(flagged(cc.check(quiet=True), 'view transform'), 'AgX went unnoticed')
    v.view_transform = 'Standard'; v.exposure = .8; expect(flagged(cc.check(quiet=True), 'exposure'), 'exposure 0.8 went unnoticed')


@case('fault: cast-shadow materials in Cycles, or with no sun')
def _():
    o = ball(material=t.toon('cast', '#e2574c', cast=True)); t.setup(); s.camera([o])
    expect(flagged(cc.check(quiet=True), 'no sun'), 'cast=True with no sun went unnoticed')
    t.light((-1, -1, 1), cast=True); expect(not cc.check(quiet=True), f'{cc.check(quiet=True)}')
    bpy.context.scene.render.engine = 'CYCLES'; expect(flagged(cc.check(quiet=True), 'only Eevee'), 'cast=True in Cycles went unnoticed')


@case('fault: the light empty was deleted')
def _():
    stage(); bpy.data.objects.remove(bpy.data.objects[t.LIGHT]); bpy.context.view_layer.update()
    expect(flagged(cc.check(quiet=True), 'lost its light'), 'a toon material whose light is gone went unnoticed')


@case('fault: a flat-shaded round object')
def _():
    o = stage()
    for p in o.data.polygons: p.use_smooth = False
    expect(flagged(cc.check(quiet=True), 'flat shaded'), 'a faceted ball went unnoticed')
    cube = b.box('cube', (1, 1, 1), (2, 0, 0), material=t.toon('c', '#6fbf4a'))
    expect(not flagged(cc.check([cube], quiet=True), 'flat shaded'), 'a cube was told to shade smooth')


@case('fault: an outline far too thick, too thin, on an unevenly scaled object, or measured for another size')
def _():
    o = stage(); cam = bpy.context.scene.camera
    t.ink(o, t.px(20, o, cam)); expect(flagged(cc.check(quiet=True), 'sticker'), 'a 20 pixel outline went unnoticed')
    t.ink(o, t.px(.2, o, cam)); expect(flagged(cc.check(quiet=True), 'vanish'), 'a 0.2 pixel outline went unnoticed')
    t.ink(o, t.px(3, o, cam)); o.scale = (1, 1, 2.5); expect(flagged(cc.check(quiet=True), 'scaled unevenly'), 'an outline on a stretched object went unnoticed')
    o.scale = (1, 1, 1); bpy.context.scene.render.resolution_percentage = 50; expect(flagged(cc.check(quiet=True), 'measured for the full size'), 'a half-size render with outlines went unnoticed')


@case('fault: too few samples, and transparency without alpha')
def _():
    stage(); sc = bpy.context.scene; sc.eevee.taa_render_samples = 1; expect(flagged(cc.check(quiet=True), 'jagged'), '1 sample went unnoticed')
    sc.eevee.taa_render_samples = 32; sc.render.film_transparent = True; expect(flagged(cc.check(quiet=True), 'keeps no alpha'), 'transparent film saved as RGB went unnoticed')


main()
