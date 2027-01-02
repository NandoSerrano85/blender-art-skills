"""blender-cel-shading: flat colours come out exactly as chosen, shadows are two clean tones that follow the light, outlines have the width
asked for, and cel_check catches each fault it claims to catch. The pictures need Eevee, which needs a graphics context (see run.py).
"""
SECONDS = 310
import colorsys, json, math, os
from harness import case, expect, near, between, metric, flagged, main, use, out, pixels, Skip, gltf_problems, have
use('blender-modeling', 'blender-cel-shading', 'blender-lighting-render')
import bpy
import bmesh
import numpy as np
from mathutils import Quaternion, Vector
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


@case('layers paint other colours where an attribute is over a half, each over those before it, with its own shadow tone')
def _():
    n = 40; V = [(x / n * 4 - 2, y / n * 2 - 1, 0) for y in range(n + 1) for x in range(n + 1)]
    F = [(y * (n + 1) + x, y * (n + 1) + x + 1, (y + 1) * (n + 1) + x + 1, (y + 1) * (n + 1) + x) for y in range(n) for x in range(n)]
    me = bpy.data.meshes.new('land'); me.from_pydata(V, [], F); o = bpy.data.objects.new('land', me); bpy.context.scene.collection.objects.link(o)
    for name, f in (('right', lambda p: float(p[0] > 0)), ('far', lambda p: float(p[0] > 1))):
        a = me.attributes.new(name, 'FLOAT', 'POINT'); a.data.foreach_set('value', [f(p) for p in V])
    sc = bpy.context.scene; cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.location = (0, 0, 5); cam.data.type = 'ORTHO'; cam.data.ortho_scale = 4
    sc.render.resolution_x, sc.render.resolution_y = 160, 80; sc.render.engine = 'CYCLES'; sc.cycles.samples = 1; sc.cycles.use_denoising = False; sc.view_settings.view_transform = 'Standard'
    for from_, want in (((0, 0, 1), ('#c04030', '#30a050', '#3050c0')), ((0, 0, -1), ('#401008', '#0a3a18', '#0c1448'))):
        t.light(from_); m = t.toon('land', '#c04030', shadow='#401008', layers=[('right', '#30a050', '#0a3a18'), ('far', '#3050c0', '#0c1448')]); me.materials.clear(); me.materials.append(m)
        sc.render.filepath = out('layers.png'); bpy.ops.render.render(write_still=True); a = pixels(sc.render.filepath)
        for column, colour in zip((30, 100, 145), want): near(float(np.abs(a[40, column, :3] - srgb(colour)).max()), 0, .03, f'column {column}, light from z {from_[2]}: {hexs(a[40, column, :3])} instead of {colour}')
    soft = me.attributes.new('soft', 'FLOAT', 'POINT'); soft.data.foreach_set('value', [min(1.0, max(0.0, float(p[0]) / 2 + .5)) for p in V])          # a mask that fades over 2 m, as painted ones do
    t.light((0, 0, 1)); m = t.toon('soft land', '#c04030', shadow='#401008', layers=[('soft', '#30a050', '#0a3a18')]); me.materials.clear(); me.materials.append(m); sc.render.filepath = out('soft.png'); bpy.ops.render.render(write_still=True); a = pixels(sc.render.filepath)
    first = [int(np.argmax(row)) for row in np.abs(a[:, :, :3] - srgb('#30a050')).max(2) < .03 if row.any()]; expect(len(first) > 60 and np.ptp(first) >= 4, f'the edge of a layer is ruled: over {len(first)} rows it starts at columns {min(first, default=0)} to {max(first, default=0)}')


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


def _doc(path):
    import json, struct
    with open(path, 'rb') as fh: d = fh.read()
    return json.loads(d[20:20 + struct.unpack('<I', d[12:16])[0]])


def _keyed(o):
    """Give an object one shape key that makes it wider and taller on top, and return the key."""
    o.shape_key_add(name='Basis'); k = o.shape_key_add(name='big'); k.value = 0
    for v in o.data.vertices: k.data[v.index].co = Vector((v.co.x * 1.4, v.co.y, v.co.z * (1.3 if v.co.z > 0 else 1)))
    return k


def _keyed_ball(name='ball'):
    o = ball(name=name, material=t.toon('red', '#e2574c')); return o, _keyed(o)


def _hand(name, tail='ramp', emission=False, picture=False, group=False):
    """A toon material made by hand, as tutorials make them: a diffuse shader turned into a colour, then cut into steps."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); o = nt.nodes.new('ShaderNodeOutputMaterial'); tree = nt
    if group:
        tree = bpy.data.node_groups.new(name + ' group', 'ShaderNodeTree'); tree.interface.new_socket('Colour', in_out='OUTPUT', socket_type='NodeSocketColor'); go = tree.nodes.new('NodeGroupOutput')
    d, s2 = tree.nodes.new('ShaderNodeBsdfDiffuse'), tree.nodes.new('ShaderNodeShaderToRGB'); tree.links.new(d.outputs[0], s2.inputs[0])
    if tail == 'ramp':
        r = tree.nodes.new('ShaderNodeValToRGB'); tree.links.new(s2.outputs[0], r.inputs[0]); col = r.outputs[0]
    else:                                                   # a comparison and a mix: no ramp anywhere
        bw, g, mx = tree.nodes.new('ShaderNodeRGBToBW'), tree.nodes.new('ShaderNodeMath'), tree.nodes.new('ShaderNodeMix'); g.operation = 'GREATER_THAN'; mx.data_type = 'RGBA'
        tree.links.new(s2.outputs[0], bw.inputs[0]); tree.links.new(bw.outputs[0], g.inputs[0]); tree.links.new(g.outputs[0], mx.inputs[0]); mx.inputs[6].default_value = (.2, .1, .3, 1); mx.inputs[7].default_value = (.9, .5, .4, 1); col = mx.outputs[2]
        if picture:
            im = bpy.data.images.new('skin.png', 8, 8); im.filepath_raw = out('skin.png'); im.file_format = 'PNG'; im.save()
            tx = tree.nodes.new('ShaderNodeTexImage'); tx.image = im; tree.links.new(tx.outputs[0], mx.inputs[7])
    if group:
        tree.links.new(col, go.inputs[0]); gn = nt.nodes.new('ShaderNodeGroup'); gn.node_tree = tree; col = gn.outputs[0]
    if emission:
        e = nt.nodes.new('ShaderNodeEmission'); nt.links.new(col, e.inputs[0]); nt.links.new(e.outputs[0], o.inputs[0])
    else: nt.links.new(col, o.inputs[0])
    return m


def _kinds():
    """One material of every kind the detector knows, with the kind it must be given and how it must arrive in a .glb."""
    use('blender-textures'); import procedural as pr
    plain = bpy.data.materials.new('plain'); plain.use_nodes = True
    return [(t.toon('kit toon', '#ffe0cc', shadow='#f0a9a3', deep=True, rim=.4), 'toon', 'white glow'), (t.toon('kit cast', '#ffe0cc', cast=True), 'toon', 'white glow'),
            (t.toon('kit brush', '#7fb069', texture='brush', shine=.4), 'toon', 'white glow'), (t.toon('kit band', '#5b3a29', band=(.3, .1, '#f1d7a8'), paint='shade'), 'toon', 'white glow'),
            (_hand('ramp'), 'toon', 'unlit'), (_hand('compare and mix', 'math'), 'toon', 'unlit'), (_hand('compare, mix, glow', 'math', emission=True), 'toon', 'white glow'),
            (_hand('in a group', group=True), 'toon', 'unlit'), (_hand('with a picture', 'math', emission=True, picture=True), 'toon', 'pictures'),
            (t.flat('kit flat', '#e2574c'), 'unlit', 'unlit'), (t.flat('bright flat', '#e2574c', 2), 'unlit', 'unlit'), (t.flat('kit lamp', '#ffffff', 8, light=True), 'glow', 'glow'), (t.flat('weak lamp', '#ffeecc', .5, light=True), 'glow', 'glow'),
            (t.flat('lamp of one', '#ffeecc', 1, light=True), 'glow', 'glow'),
            (plain, None, 'colour'), (pr.wood('oak'), None, 'blank')]


@case('leaving Blender: every kind of drawn material is told what a file holds of it, and none is told to bake')
def _():
    use('blender-textures'); import material_check as mc, leaving as lv
    for m, kind, arrives in _kinds():
        expect(lv.drawn(m) == kind, f'{m.name} is read as {lv.drawn(m)}, not {kind}')
        expect(not mc.material_notes(m), f'{m.name} is reported when nothing is being exported: {mc.material_notes(m)}')
        notes = mc.material_notes(m, export=True)
        if kind == 'toon': expect(len(notes) == 1 and flagged(notes, 'cel material', 'do not bake', 'rendered frames') and not flagged(notes, 'bake to pictures first'), f'{m.name} bound for a file: {notes}')
        elif kind == 'glow': expect(len(notes) == 1 and flagged(notes, 'emission node', 'right for a light', 'toon.flat'), f'{m.name} bound for a file: {notes}')
        elif m.name == 'bright flat': expect(len(notes) == 1 and flagged(notes, 'flat colour at strength 2', 'marks it unlit', 'no file holds the strength', 'light=true'), f'a flat colour brighter than 1 bound for a file: {notes}')
        elif kind == 'unlit': expect(not notes, f'{m.name} arrives as it looks, yet: {notes}')
        elif m.name == 'oak': expect(flagged(notes, 'bake to pictures first'), 'a procedural material must still be told to bake')
        else: expect(not notes, f'an ordinary material was reported: {notes}')
    said = lv.note(bpy.data.materials['kit toon'])
    expect(all(w in said for w in ('base #ffe0cc', 'shadow #f0a9a3', 'deep ', 'rim #fff4dc')), f'the note should name the colours the material was made with: {said}')
    expect(t.shadow_of('#ffe0cc') in lv.note(bpy.data.materials['kit cast']), 'a shadow colour that was worked out is named too')
    expect('skin.png' in lv.note(bpy.data.materials['with a picture']) and '#' not in lv.note(bpy.data.materials['with a picture']), f'a material whose colours come from a picture names the picture, not colours: {lv.note(bpy.data.materials["with a picture"])}')
    expect('strength 8' in lv.note(bpy.data.materials['kit lamp']) and 'strength 0.5' in lv.note(bpy.data.materials['weak lamp']), 'a glow is told its strength, whatever it is: nothing is guessed from the number')
    o = ball(material=bpy.data.materials['kit toon']); t.ink(o, .02); ink = o.data.materials[1]
    expect(lv.drawn(ink) == 'ink' and flagged(mc.material_notes(ink, export=True), 'ink line', 'ink_mesh'), f'the ink material: {lv.drawn(ink)}, {mc.material_notes(ink, export=True)}')
    said = cc.leaving([o], quiet=True); expect(len(said) == 2 and flagged(said, 'kit toon: a cel material', '#ffe0cc', 'do not bake') and flagged(said, 'ball: its outline is a modifier', 'unless modifiers are applied', 'ink_mesh'), f'the cel kit\'s own word on what leaves Blender: {said}')
    expect(said[0] == 'kit toon: ' + mc.material_notes(o.data.materials[0], export=True)[0], 'cel_check.leaving and material_check must say the same sentence about the same material')
    expect(cc.leaving([ball(name='plain ball', material=bpy.data.materials['plain']), ball(name='flat ball', material=bpy.data.materials['kit flat'])], quiet=True) == [], 'a plain ball and a flat colour arrive as they look')
    import shot_check
    flat = bpy.data.objects['flat ball']
    for o2 in [x for x in bpy.data.objects if x.type == 'MESH' and x != flat]: bpy.data.objects.remove(o2)         # the lighting check looks at every object in the scene
    s.camera([flat]); notes = shot_check.check([flat], quiet=True); expect(not flagged(notes, 'no light to speak of'), f'a flat colour shines by itself, so a scene of flat colours needs no lamp: {notes}')
    flat.data.materials[0] = bpy.data.materials['plain']
    expect(flagged(shot_check.check([flat], quiet=True), 'no light to speak of'), 'with only a shaded ball and no lamp the lighting check must object, or the line above proves nothing')


def _awkward():
    """Node graphs as people really leave them, each with the kind the detector must give it and how it arrives in a .glb (measured on
    Blender 5.0 and 5.3; where the two differ both are named). The detector must read each as the exporter does."""
    def mat(name):
        m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); return m, nt, nt.nodes.new('ShaderNodeOutputMaterial')
    def toon(tree):
        d, c, r = tree.nodes.new('ShaderNodeBsdfDiffuse'), tree.nodes.new('ShaderNodeShaderToRGB'), tree.nodes.new('ShaderNodeValToRGB'); tree.links.new(d.outputs[0], c.inputs[0]); tree.links.new(c.outputs[0], r.inputs[0]); return r
    def surface(nt):
        p = nt.nodes.new('ShaderNodeBsdfPrincipled'); p.inputs['Base Color'].default_value = (.2, .5, .8, 1); return p
    def group(name, kind, make):
        g = bpy.data.node_groups.new(name, 'ShaderNodeTree'); g.interface.new_socket('Out', in_out='OUTPUT', socket_type=kind); g.links.new(make(g), g.nodes.new('NodeGroupOutput').inputs[0]); return g
    def red(tree):
        k = tree.nodes.new('ShaderNodeBackground'); k.inputs[0].default_value = (.8, .1, .1, 1); return k.outputs[0]
    rows = []
    m, nt, o = mat('toon by a reroute'); rr = nt.nodes.new('NodeReroute'); nt.links.new(toon(nt).outputs[0], rr.inputs[0]); nt.links.new(rr.outputs[0], o.inputs[0]); rows.append((m, 'toon', ('unlit',)))
    inner = group('inner', 'NodeSocketColor', lambda g: toon(g).outputs[0])
    def wrap(g):
        n = g.nodes.new('ShaderNodeGroup'); n.node_tree = inner; return n.outputs[0]
    m, nt, o = mat('toon in a group in a group'); n = nt.nodes.new('ShaderNodeGroup'); n.node_tree = group('outer', 'NodeSocketColor', wrap); nt.links.new(n.outputs[0], o.inputs[0]); rows.append((m, 'toon', ('unlit',)))
    m, nt, o = mat('flat by a reroute'); rr = nt.nodes.new('NodeReroute'); nt.links.new(red(nt), rr.inputs[0]); nt.links.new(rr.outputs[0], o.inputs[0]); rows.append((m, 'unlit', ('unlit',)))
    m, nt, o = mat('flat in a group'); n = nt.nodes.new('ShaderNodeGroup'); n.node_tree = group('wrapper', 'NodeSocketShader', red); nt.links.new(n.outputs[0], o.inputs[0]); rows.append((m, 'unlit', ('unlit',)))
    for name, kind in (('surface mixed with toon', 'ShaderNodeMixShader'), ('surface added to toon', 'ShaderNodeAddShader')):
        m, nt, o = mat(name); e, mx = nt.nodes.new('ShaderNodeEmission'), nt.nodes.new(kind); nt.links.new(toon(nt).outputs[0], e.inputs[0])
        nt.links.new(surface(nt).outputs[0], mx.inputs[-2]); nt.links.new(e.outputs[0], mx.inputs[-1]); nt.links.new(mx.outputs[0], o.inputs[0]); rows.append((m, 'mixed', ('colour',)))
    m, nt, o = mat('surface beside a stray toon'); nt.links.new(surface(nt).outputs[0], o.inputs[0]); toon(nt); rows.append((m, None, ('colour',)))
    m, nt, o = mat('toon on the output not in use'); nt.links.new(toon(nt).outputs[0], o.inputs[0]); o.is_active_output = False
    o2 = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(surface(nt).outputs[0], o2.inputs[0]); o2.is_active_output = True; rows.append((m, None, ('colour',)))
    m, nt, o = mat('toon switched off'); d, c = nt.nodes.new('ShaderNodeBsdfDiffuse'), nt.nodes.new('ShaderNodeShaderToRGB'); c.mute = True; nt.links.new(d.outputs[0], c.inputs[0]); nt.links.new(c.outputs[0], o.inputs[0])
    rows.append((m, None, ('blank', 'unlit')))              # 5.3 writes a bare material, 5.0 a white unlit one: neither holds any tone
    m, nt, o = mat('nothing wired'); surface(nt); rows.append((m, None, ('blank',)))
    m, nt, o = mat('picture node left empty'); p = surface(nt); nt.links.new(nt.nodes.new('ShaderNodeTexImage').outputs[0], p.inputs['Base Color']); nt.links.new(p.outputs[0], o.inputs[0]); rows.append((m, None, ('blank',)))
    m, nt, o = mat('picture whose file is gone'); p = surface(nt); tx = nt.nodes.new('ShaderNodeTexImage'); im = bpy.data.images.new('gone.png', 8, 8); im.source = 'FILE'; im.filepath = '//no_such_file.png'; tx.image = im
    nt.links.new(tx.outputs[0], p.inputs['Base Color']); nt.links.new(p.outputs[0], o.inputs[0]); rows.append((m, None, ('blank',)))
    for name, disk in (('picture kept in the .blend', False), ('picture on disk', True)):
        m, nt, o = mat(name); p = surface(nt); tx = nt.nodes.new('ShaderNodeTexImage'); im = bpy.data.images.new(name + '.png', 8, 8); tx.image = im
        if disk: im.filepath_raw = out('on_disk.png'); im.file_format = 'PNG'; im.save()
        nt.links.new(tx.outputs[0], p.inputs['Base Color']); nt.links.new(p.outputs[0], o.inputs[0]); rows.append((m, None, ('pictures',)))
    return rows


@case('leaving Blender: awkward node graphs are read as the exporter reads them, and a picture with no UV map is named whatever it feeds', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    use('blender-character-animation', 'blender-textures'); import rig_check as rc, leaving as lv, material_check as mc, pbr
    rows = _awkward()
    for i, (m, kind, arrives) in enumerate(rows):
        expect(lv.drawn(m) == kind, f'{m.name} is read as {lv.drawn(m)}, not {kind}'); o = ball(name=m.name, material=m, at=(2 * i, 0, 0)); pbr.box_uv(o)
    said = lv.note(bpy.data.materials['surface mixed with toon'])
    expect(said and all(w in said for w in ('keeps the surface', 'plain white glow over it', 'not in the file')) and said == lv.note(bpy.data.materials['surface added to toon']), f'a surface with a cel branch: {said}')
    expect(mc.material_notes(bpy.data.materials['surface mixed with toon'], export=True) == [said], 'material_check says the same sentence')
    for name in ('surface beside a stray toon', 'toon on the output not in use', 'flat by a reroute', 'flat in a group'):
        expect(lv.note(bpy.data.materials[name]) is None and not flagged(mc.material_notes(bpy.data.materials[name], export=True), 'cel material'), f'{name} arrives as it looks, yet: {mc.material_notes(bpy.data.materials[name], export=True)}')
    expect(lv.pictures(bpy.data.materials['picture node left empty']) == [], 'a picture node with no picture names no picture')
    path = out('awkward.glb'); bpy.ops.export_scene.gltf(filepath=path); r = rc.gltf_report(path); d = {m['name']: m for m in _doc(path)['materials']}
    for m, kind, arrives in rows:
        got = r['materials'].get(m.name); expect(got in arrives, f'{m.name} arrives as {got}, not {" or ".join(arrives)}: {d.get(m.name)}')
        if kind: expect(got in lv.EXPECT[kind], f'{m.name} is {kind} before the export and {got} after: leaving.EXPECT says {lv.EXPECT[kind]}')
    mixed = d['surface mixed with toon']; expect(mixed.get('emissiveFactor') == [1, 1, 1] and abs(mixed['pbrMetallicRoughness']['baseColorFactor'][2] - .8) < .01, f'the surface with a white glow over it: {mixed}')
    expect(d['flat in a group']['pbrMetallicRoughness']['baseColorFactor'][:3] == d['flat by a reroute']['pbrMetallicRoughness']['baseColorFactor'][:3], 'a flat colour arrives the same through a group and through a reroute')
    expect(flagged(r['notes'], 'nothing wired', 'arrives plain white') and not flagged(r['notes'], 'no uv map'), f'{r["notes"]}')
    if have('gltf-validator'): expect(gltf_problems(path) == [], f'every one of these files is sound glTF: {gltf_problems(path)}')
    # a picture on a mesh with no UV map, feeding a flat colour, a glow and a surface: Blender 5.3 and 5.0 write it differently, and each way is invalid
    from harness import reset
    reset(); names = []
    for name, node in (('flat picture', 'ShaderNodeBackground'), ('glow picture', 'ShaderNodeEmission'), ('surface picture', 'ShaderNodeBsdfPrincipled')):
        for uv in (False, True):
            m = bpy.data.materials.new(name + (' mapped' if uv else '')); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); o, k, tx = nt.nodes.new('ShaderNodeOutputMaterial'), nt.nodes.new(node), nt.nodes.new('ShaderNodeTexImage')
            tx.image = bpy.data.images.new(m.name + '.png', 8, 8); nt.links.new(tx.outputs[0], k.inputs[0]); nt.links.new(k.outputs[0], o.inputs[0]); ob = ball(name=m.name, material=m, at=(2 * len(names), 0, 0)); names.append(m.name)
            if uv: pbr.box_uv(ob)
            else:
                while ob.data.uv_layers: ob.data.uv_layers.remove(ob.data.uv_layers[0])
    path = out('pictures_no_uv.glb'); bpy.ops.export_scene.gltf(filepath=path); r = rc.gltf_report(path); note = next((n for n in r['notes'] if 'no UV map' in n), '')
    expect(all(n in note for n in ('flat picture', 'glow picture', 'surface picture')) and 'mapped' not in note and 'Unwrap the mesh' in note, f'all three pictures without a UV map must be named, and none of the mapped ones: {note}')
    expect(all(r['materials'][n] == 'pictures' for n in names), f'{r["materials"]}')
    if have('gltf-validator'): bad = gltf_problems(path); expect(len(bad) == 3 and all('TEXCOORD' in x or 'texCoord' in x for x in bad), f'the validator objects to the same three and nothing else: {bad}')


@case('leaving Blender: every kind of material arrives in a .glb as the detector says, read back from the file', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    use('blender-character-animation', 'blender-textures'); import rig_check as rc, leaving as lv
    kinds = _kinds()
    for i, (m, kind, arrives) in enumerate(kinds): ball(name=m.name, material=m, at=(2 * i, 0, 0))
    path = out('kinds.glb'); bpy.ops.export_scene.gltf(filepath=path); r = rc.gltf_report(path); d = {m['name']: m for m in _doc(path)['materials']}
    for m, kind, arrives in kinds:
        got = r['materials'].get(m.name); expect(got == arrives, f'{m.name} arrives as {got}, not {arrives}: {d.get(m.name)}')
        if kind: expect(got in lv.EXPECT[kind], f'{m.name} is {kind} before the export and {got} after: leaving.EXPECT says {lv.EXPECT[kind]}')
    flat = d['kit flat']; expect('KHR_materials_unlit' in flat.get('extensions', {}) and not flat.get('emissiveFactor'), f'a flat colour must be marked unlit, with no glow: {flat}')
    near(flat['pbrMetallicRoughness']['baseColorFactor'][0], t.lin('#e2574c')[0], .002, 'red of the flat colour in the file')
    expect(d['kit toon'].get('emissiveFactor') == [1, 1, 1] and max(d['kit toon']['pbrMetallicRoughness']['baseColorFactor'][:3]) == 0, f'the cel material in the file: {d["kit toon"]}')
    expect('emissiveTexture' in d['with a picture'], f'a picture mixed into the tones was written as: {d["with a picture"]}')
    white = next(n for n in r['notes'] if 'plain white glow' in n)
    expect('do not bake' in white.lower() and 'kit ' in white and not any(w in white for w in ('kit flat', 'lamp', 'plain,', 'ramp')), f'{white}')
    expect(flagged(r['notes'], 'oak arrives plain white', 'bake_set') and r['required'] == [], f'{r["notes"]}, required {r["required"]}')
    if have('gltf-validator'):                              # CI has it (tests/test_animation.py fails without); elsewhere the rest of this case still runs
        bad = gltf_problems(path)                           # Blender 5.3 writes texture coordinate set -1; 5.0 writes set 0 on a part with no TEXCOORD_0
        expect(len(bad) == 1 and 'emissiveTexture' in bad[0] and ('texCoord' in bad[0] or 'TEXCOORD' in bad[0]), f'the ball has no UV map, so the validator should object to the picture and to nothing else: {bad}')
    expect(flagged(r['notes'], 'with a picture has a picture and its mesh has no uv map', 'not valid gltf'), f'the read-back must name what the validator found: {r["notes"]}')
    use('blender-textures'); import pbr
    pbr.box_uv(bpy.data.objects['with a picture']); bpy.ops.export_scene.gltf(filepath=path); r = rc.gltf_report(path)
    expect(not flagged(r['notes'], 'no uv map'), f'with a UV map the read-back has nothing to say of it: {r["notes"]}')
    if have('gltf-validator'): expect(gltf_problems(path) == [], f'with a UV map the file must be valid: {gltf_problems(path)}')


@case('leaving Blender: the outline, the shape keys and the lights of a cel piece, read back from the file', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    use('blender-character-animation'); import rig_check as rc
    o, k = _keyed_ball(); t.ink(o, .02); t.light((-.5, -.6, .6), cast=True)
    area = bpy.data.objects.new('area', bpy.data.lights.new('area', 'AREA')); bpy.context.scene.collection.objects.link(area)
    said = cc.leaving(quiet=True)
    expect(flagged(said, 'ball: its outline is a modifier', 'throws the shape keys away', 'shape keys and all') and flagged(said, 'area lights are not written'), f'{said}')
    expect(flagged(said, 'a sun is in the file at 68,300 lux', '100 w/m2', '683 lm/w', 'no stronger'), f'the sun\'s number is a change of unit and must be said so: {said}')
    path = out('cel_default.glb'); bpy.ops.export_scene.gltf(filepath=path, export_lights=True); r = rc.gltf_report(path); d = _doc(path)
    expect(len(d['meshes']) == 1 and len(d['meshes'][0]['primitives']) == 1 and r['shape_keys'] == 1, f'with the exporter as it comes, the shape key is kept and the outline shell is not written: {[len(m["primitives"]) for m in d["meshes"]]}')
    expect([l['type'] for l in r['lights']] == ['directional'], f'the area light is not written, the sun is: {r["lights"]}')
    near(r['lights'][0]['intensity'], 68300, 1, 'intensity in the file of the kit\'s sun of strength 100, in lux'); expect(r['lights'][0]['unit'] == 'lux' and abs(r['lights'][0]['w_per_m2'] - 100) < .01 and r['lights'][0]['lm_per_w'] == 683, f'the report gives the sun back in Blender\'s unit: {r["lights"]}')
    expect(flagged(r['notes'], 'a sun is in the file at 68,300 lux', '683 lm/w'), f'the read-back must say the same of the sun: {r["notes"]}')
    bpy.ops.export_scene.gltf(filepath=out('no_lights.glb')); expect(rc.gltf_report(out('no_lights.glb'))['lights'] == [], 'lights are left out of an export unless asked for')
    path2 = out('cel_applied.glb'); bpy.ops.export_scene.gltf(filepath=path2, export_apply=True); r2 = rc.gltf_report(path2); d2 = _doc(path2)
    expect(len(d2['meshes'][0]['primitives']) == 2 and r2['shape_keys'] == 0, f'with modifiers applied the shell is written and the shape key is gone: {[len(m["primitives"]) for m in d2["meshes"]]}, {r2["shape_keys"]} keys')
    t.ink_mesh(o, .02); expect(not flagged(cc.leaving(quiet=True), 'outline is a modifier'), f'the outline is in the mesh now: {cc.leaving(quiet=True)}')
    path3 = out('cel_ink_mesh.glb'); bpy.ops.export_scene.gltf(filepath=path3); r3 = rc.gltf_report(path3); d3 = _doc(path3); mesh = d3['meshes'][0]
    expect(len(d3['meshes']) == 1 and [len(p.get('targets', [])) for p in mesh['primitives']] == [1, 1], f'one mesh in two parts, each with the shape key: {[(m["name"], [len(p.get("targets", [])) for p in m["primitives"]]) for m in d3["meshes"]]}')
    expect(len(mesh.get('weights', [])) == 1 and r3['shape_keys'] == 1, f'one set of shape-key weights for skin and outline together: {mesh.get("weights")}')
    ink = d3['materials'][mesh['primitives'][1]['material']]; expect(ink['name'].startswith('ink') and not ink.get('doubleSided'), f'the outline must arrive one-sided, or it covers the ball: {ink}')
    expect(r3['materials'].get(ink['name']) == 'glow' and r3['required'] == [], f'{r3["materials"]}, required {r3["required"]}')
    if have('gltf-validator'): expect(gltf_problems(path, path2, path3) == [], f'the Khronos validator: {gltf_problems(path, path2, path3)}')


@case('the outline inside the mesh: inside out, closed, as wide as asked in every shape, and it comes out again')
def _():
    use('blender-modeling'); import mesh_check as mk, bmesh
    o, k = _keyed_ball(); g = o.vertex_groups.new(name='half'); g.add([v.index for v in o.data.vertices if v.co.z > 0], 1.0, 'REPLACE'); tris0 = mk.check([o], quiet=True)[1]; t.ink(o, .02)
    n, faces0 = len(o.data.vertices), len(o.data.polygons); rest = [v.co.copy() for v in o.data.vertices]; big = [d.co.copy() for d in k.data]
    added = t.ink_mesh(o, .05); me = o.data
    expect(added == faces0 and len(me.vertices) == 2 * n and not o.modifiers.get('ink'), f'{added} faces added to {faces0}, {len(me.vertices)} points from {n}; modifier still there: {bool(o.modifiers.get("ink"))}')
    mark = [a.value for a in me.attributes[t.SHELL].data]; expect(sum(mark) == faces0, f'{sum(mark)} faces are marked as shell, of {faces0} added')
    slot = [m.name for m in me.materials].index('ink #3a2a35'); expect(all((p.material_index == slot) == bool(mark[p.index]) for p in me.polygons), 'the shell faces, and only they, carry the ink material')
    up = max(range(n), key=lambda i: rest[i].z); expect(len(me.shape_keys.key_blocks) == 2 and [g_.group for g_ in me.vertices[n + up].groups] == [g.index], 'the shape keys or the vertex groups did not come along')
    for name, src in (('at rest', rest), ('with the shape key on', big)):
        pts = [d.co for d in me.shape_keys.key_blocks['Basis' if name == 'at rest' else 'big'].data]
        gap = sorted((pts[n + i] - src[i]).length for i in range(n))
        between(gap[0], .0499, .0501, f'thinnest outline {name}'); between(gap[-1], .0499, .0501, f'thickest outline {name}')
        expect(all((pts[i] - src[i]).length < 1e-6 for i in range(n)), f'the skin itself moved {name}')
        N = me.shape_keys.key_blocks['Basis' if name == 'at rest' else 'big'].normals_vertex_get()
        expect(min((pts[n + i] - src[i]).normalized().dot(Vector(N[3 * i:3 * i + 3])) for i in range(n)) > .9999, f'{name} the outline does not stand straight off the surface of that shape')
    bm = bmesh.new(); bm.from_mesh(me); lay = bm.faces.layers.int.get(t.SHELL); shell = [f for f in bm.faces if f[lay]]; skin = [f for f in bm.faces if not f[lay]]
    expect(not any(e.is_boundary for f in shell for e in f.edges), 'the shell has open edges: it tore')
    centre = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
    expect(all(f.normal.dot(f.calc_center_median() - centre) < 0 for f in shell) and all(f.normal.dot(f.calc_center_median() - centre) > 0 for f in skin), 'the shell must face inward and the skin outward')
    bm.free()
    near(cc.shell_width(o), .05, .001, 'outline width measured on the finished mesh')
    rows, tris = mk.check([o], quiet=True); expect(not rows[0][2] and tris == 2 * tris0, f'the mesh check must judge the skin without its outline, and count every triangle: {rows}, {tris} triangles')
    t.ink_mesh(o, .03); expect(len(o.data.vertices) == 2 * n, f'a second call must replace the outline, not add one: {len(o.data.vertices)} points'); near(cc.shell_width(o), .03, .001, 'outline width after a second call')
    t.ink_mesh(o, .05, group='half'); me = o.data; top = max(range(n), key=lambda i: rest[i].z); low = min(range(n), key=lambda i: rest[i].z)
    near((me.vertices[n + top].co - rest[top]).length, .05, .001, 'outline where the width group is 1'); near((me.vertices[n + low].co - rest[low]).length, 0, 1e-6, 'outline where the width group is 0')
    expect(t.ink_mesh(o, 0) == 0 and len(o.data.vertices) == n and t.SHELL not in o.data.attributes and len(o.data.shape_keys.key_blocks) == 2 and 'ink_mesh' not in o, 'width 0 must take the outline out and leave the mesh as it was')
    expect(all((o.data.vertices[i].co - rest[i]).length < 1e-6 for i in range(n)) and all((k.data[i].co - big[i]).length < 1e-6 for i in range(n)), 'taking the outline out moved the skin or its shape key')
    t.ink_mesh(o, .05); t.ink(o, .02); expect(len(o.data.vertices) == n and o.modifiers.get('ink'), 'ink() must take an outline out of the mesh before it adds its modifier')
    for bad, why in ((lambda: t.ink_mesh(bpy.data.objects[t.LIGHT], .01), 'something that is not a mesh'), (lambda: t.ink_mesh(ball(name='bare'), .01), 'an object with no colour')):
        try: bad(); expect(False, f'an outline in the mesh of {why} was accepted')
        except ValueError: pass


@case('fault: an outline in the mesh that a later modifier thins, or an uneven scale stretches, is reported')
def _():
    use('blender-modeling')
    cube = b.box('cube', (1.4, 1.4, 1.4), round=0, material=t.toon('red', '#e2574c')); t.ink_mesh(cube, .05)
    near(cc.shell_width(cube), .05, .002, 'outline width on a cube with hard edges'); expect(not flagged(cc.check([cube], quiet=True), 'once the modifiers have run'), f'a plain cube: {cc.check([cube], quiet=True)}')
    sub = cube.modifiers.new('smooth', 'SUBSURF'); sub.levels = sub.render_levels = 2; got = cc.shell_width(cube)
    expect(got < .04, f'a coarse cube under Subdivision should lose much of its line; it is {got:.3f}')
    notes = cc.check([cube], quiet=True); expect(flagged(notes, 'cube: the outline in its mesh was asked 0.05 wide', 'once the modifiers have run', 'subsurf'), f'{notes}')
    expect(flagged(cc.leaving([cube], quiet=True), 'cube: subsurf is a modifier, so the file holds the mesh without it'), f'{cc.leaving([cube], quiet=True)}')
    def reach(path, **how):                                 # how far the ink part reaches from the middle, read from the exported file
        bpy.ops.export_scene.gltf(filepath=path, **how); d = _doc(path); part = d['meshes'][0]['primitives'][1]
        expect(d['materials'][part['material']]['name'].startswith('ink '), 'the second part of the mesh should be the outline'); return max(d['accessors'][part['attributes']['POSITION']]['max'])
    kept = reach(out('cube_sub.glb')); near(kept, .7 + .05 / 3 ** .5, .001, 'reach of the outline in a file written with Subdivision left as a modifier: the cube\'s own, a full line')
    thin = reach(out('cube_sub_applied.glb'), export_apply=True); expect(thin < .65, f'with Apply Modifiers the file holds the subdivided cube and its thinner line; the outline reaches {thin:.3f}')
    metric('outline reach in the file, Subdivision as a modifier / applied', round(kept / thin, 2), '', 'a file keeps the full line unless modifiers are applied')
    def line(path, **how):                                  # the gap between skin and outline along an axis, read from the exported file
        bpy.ops.export_scene.gltf(filepath=path, **how); d = _doc(path); a, i = [max(d['accessors'][p['attributes']['POSITION']]['max']) for p in d['meshes'][0]['primitives']]; return i - a
    near(line(out('cube_stored_applied.glb'), export_apply=True), .025, .004, 'outline in a file with Subdivision applied, sized for the stored mesh: half of 0.05')
    t.ink_mesh(cube, .05, modifiers=True); near(cc.shell_width(cube), .05, .0015, 'outline sized for the modifiers, once they have run'); grown = cube['ink_mesh_scale']; expect(1.8 < grown < 2.3, f'the stored shell should be about twice as wide, it is {grown:.2f} times')
    expect(not flagged(cc.check([cube], quiet=True), 'outline in its mesh'), f'an outline sized for its modifiers has the width asked: {cc.check([cube], quiet=True)}')
    expect(flagged(cc.leaving([cube], quiet=True), 'cube: its outline was sized for its modifiers (subsurf)', 'without apply modifiers holds that wider line', 'without modifiers=true'), f'{cc.leaving([cube], quiet=True)}')
    near(line(out('cube_fit_applied.glb'), export_apply=True), .05, .004, 'outline in a file with Subdivision applied, sized for the modifiers')
    near(line(out('cube_fit_stored.glb')), .05 * grown / 3 ** .5, .003, 'outline in a file without Apply Modifiers, sized for the modifiers: the wider stored one')
    sub.show_viewport = sub.show_render = False; bpy.context.view_layer.update()
    expect(flagged(cc.check([cube], quiet=True), 'cube: the outline in its mesh was sized for its modifiers', 'changed since', 'modifiers=true) again'), f'the modifier was switched off after the outline was sized for it: {cc.check([cube], quiet=True)}')
    t.ink_mesh(cube, .05); expect('ink_mesh_scale' in cube and cube['ink_mesh_scale'] == 1 and abs(cc.shell_width(cube, stored=True) - .05) < 1e-4, 'asking again without modifiers=True goes back to the stored width')
    cube.modifiers.remove(sub); cube.scale = (1, .5, 2); bpy.context.view_layer.update()
    expect(flagged(cc.check([cube], quiet=True), 'cube is scaled unevenly'), f'an unevenly scaled object with its outline in the mesh: {cc.check([cube], quiet=True)}')
    o = ball(name='tapered', material=t.toon('red', '#e2574c')); g = o.vertex_groups.new(name='line')
    for v in o.data.vertices: g.add([v.index], .2 if v.co.z < .1 else 1.0, 'REPLACE')
    t.ink_mesh(o, .03, group='line'); expect(not flagged(cc.check([o], quiet=True), 'outline in its mesh'), f'a width scaled by a vertex group is not a thinned line: {cc.check([o], quiet=True)}')
    o = ball(name='fine', material=t.toon('red', '#e2574c')); t.ink_mesh(o, .03); s2 = o.modifiers.new('smooth', 'SUBSURF'); s2.levels = 1
    expect(not flagged(cc.check([o], quiet=True), 'once the modifiers have run'), f'a fine mesh keeps its line under Subdivision ({cc.shell_width(o):.4f} of 0.03): {cc.check([o], quiet=True)}')


@case('the outline inside the mesh on awkward meshes: open, an inner face, a face of no area, loose parts, UV seams, two materials, scale with a shape key')
def _():
    import bmesh
    from mathutils.bvhtree import BVHTree
    use('blender-modeling')
    def made(name, verts, faces, edges=()):
        me = bpy.data.meshes.new(name); me.from_pydata(verts, edges, faces); me.update(); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); me.materials.append(t.toon('m ' + name, '#ffe0cc')); return o
    def open_edges(me, shell):
        mark = me.attributes[t.SHELL].data; n = {}
        for p in me.polygons:
            if bool(mark[p.index].value) == shell:
                for k in p.edge_keys: n[k] = n.get(k, 0) + 1
        return sorted(n.values())
    square = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
    cube = b.box('inner', (1, 1, 1), round=0, material=t.toon('c', '#ffe0cc')); bm = bmesh.new(); bm.from_mesh(cube.data); vs = sorted(bm.verts, key=lambda v: tuple(v.co)); bm.faces.new([vs[0], vs[1], vs[7], vs[6]]); bm.to_mesh(cube.data); bm.free()
    seamed = b.box('seamed', (1, 1, 1), round=0, material=t.toon('u', '#ffe0cc')); use('blender-textures'); import pbr; pbr.box_uv(seamed)
    two = ball(name='two', material=t.toon('top', '#ffe0cc')); two.data.materials.append(t.toon('bottom', '#7fb069'))
    for p in two.data.polygons: p.material_index = int(p.center.z < .5)
    for o in (made('open', square, [(0, 1, 2, 3)]), cube, made('no area', square + [(.5, 0, 0)], [(0, 4, 2, 3), (4, 1, 2), (0, 1, 4)]),
              made('loose', square + [(3, 3, 3), (4, 4, 4), (5, 5, 5)], [(0, 1, 2, 3)], edges=[(4, 5)]), seamed, two):
        me = o.data; n, f = len(me.vertices), len(me.polygons); before = [v.co.copy() for v in me.vertices]; slots = [p.material_index for p in me.polygons]; edges = len(me.edges); on = len({i for p in me.polygons for i in p.vertices})
        added = t.ink_mesh(o, .05); me = o.data; mark = me.attributes[t.SHELL].data
        expect(added == f and len(me.vertices) == n + on, f'{o.name}: {added} shell faces for {f} faces, and {len(me.vertices) - n} new points for the {on} that carry a face (a loose point or edge gets no outline)')
        expect(all(math.isfinite(c) for v in me.vertices for c in v.co) and all((me.vertices[i].co - before[i]).length < 1e-6 for i in range(n)), f'{o.name}: the skin moved, or a point is not a number')
        gaps = sorted(min((me.vertices[j].co - c).length for c in before) for j in range(n, len(me.vertices))); expect(gaps and abs(gaps[0] - .05) < 1e-5 and abs(gaps[-1] - .05) < 1e-5, f'{o.name}: every point of the shell stands 0.05 off its own point, not {gaps[0]:.4f} to {gaps[-1]:.4f}')
        expect(open_edges(me, True) == open_edges(me, False), f'{o.name}: the shell must be open exactly where the skin is, and share an edge among as many faces')
        expect([p.material_index for p in me.polygons if not mark[p.index].value] == slots, f'{o.name}: the skin lost its materials')
        expect(t.ink_mesh(o, 0) == 0 and len(o.data.vertices) == n and len(o.data.edges) == edges and [p.material_index for p in o.data.polygons] == slots, f'{o.name}: the outline did not come out again cleanly ({len(o.data.vertices)} points for {n}, {len(o.data.edges)} edges for {edges})')
    if hasattr(bpy.ops.export_scene, 'gltf'):
        t.ink_mesh(seamed, .05); bpy.ops.object.select_all(action='DESELECT'); seamed.select_set(True); bpy.ops.export_scene.gltf(filepath=out('seamed.glb'), use_selection=True); d = _doc(out('seamed.glb'))
        counts = [d['accessors'][p['attributes']['POSITION']]['count'] for p in d['meshes'][0]['primitives']]; expect(len(counts) == 2 and counts[0] == counts[1] > 8, f'at UV seams the file splits the 8 points of the skin, and the outline into exactly as many: {counts}')
    for scale, even in (((-1, 1, 1), True), ((1, .5, 2), False), ((-1.5, .6, 1), False)):
        o, k = _keyed_ball(f'scaled {scale}'); o.scale = scale; k.value = 1; bpy.context.view_layer.update(); n = len(o.data.vertices); t.ink_mesh(o, .05)
        ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); pts = [o.matrix_world @ v.co for v in me.vertices]; mark = me.attributes[t.SHELL].data
        tree = BVHTree.FromPolygons(pts, [tuple(p.vertices) for p in me.polygons if not mark[p.index].value]); gaps = sorted(tree.find_nearest(pts[i])[3] for i in range(n, 2 * n)); ev.to_mesh_clear()
        if even: expect(gaps[0] > .0495 and gaps[-1] < .0505, f'a mirrored scale with the shape key on: the line in the world runs from {gaps[0]:.4f} to {gaps[-1]:.4f}, not 0.05')
        else: expect(gaps[-1] / gaps[0] > 1.5 and flagged(cc.check([o], quiet=True), 'is scaled unevenly'), f'scale {scale} with the shape key on: the line runs from {gaps[0]:.4f} to {gaps[-1]:.4f} and the check says {cc.check([o], quiet=True)}')


@case('the outline inside the mesh is drawn where the modifier draws it: sphere, hard edges, shape key, mirror, mirrored scale, a bent arm, two materials, a grazing view', needs='eevee', slow=True)
def _():
    use('blender-modeling'); import bmesh, math
    from mathutils import Vector
    from harness import reset

    def line(kind, real, value=0):
        reset(); mat = t.toon('red', '#e2574c'); t.light((-.5, -.6, .6))
        o = b.box('cube', (1, 1, 1), round=0, material=mat) if kind == 'cube' else ball(material=mat)
        if kind == 'cube': o.rotation_euler = (.5, .3, .6)
        if kind == 'mirror':
            bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x < -1e-5], context='VERTS'); bm.to_mesh(o.data); bm.free(); o.modifiers.new('mirror', 'MIRROR').use_clip = True
        if kind == 'flipped': o.scale = (-1, 1, 1); o.rotation_euler = (.3, .2, .4)
        if kind in ('ball', 'cube'): _keyed(o).value = value
        if kind == 'two':                                   # two materials on one mesh
            o.data.materials.append(t.toon('green', '#7fb069'))
            for p in o.data.polygons: p.material_index = int(p.center.z < .5)
        if kind == 'slab': bpy.data.objects.remove(o); o = b.box('slab', (1.2, 1.2, .08), round=0, material=mat)         # seen almost edge on
        if kind == 'arm':                                   # a skinned mesh half way through a clip: bent 40 degrees with its shape key at one half
            bpy.data.objects.remove(o); bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=.2, depth=1.6, location=(0, 0, .8)); o = bpy.context.object
            bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.subdivide(number_cuts=9); bpy.ops.object.mode_set(mode='OBJECT'); bpy.ops.object.shade_smooth(); bpy.ops.object.transform_apply(location=True); o.data.materials.append(mat)
            ad = bpy.data.armatures.new('rig'); rig = bpy.data.objects.new('rig', ad); bpy.context.scene.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
            lo = ad.edit_bones.new('lower'); lo.head = (0, 0, 0); lo.tail = (0, 0, .8); up = ad.edit_bones.new('upper'); up.head = (0, 0, .8); up.tail = (0, 0, 1.6); up.parent = lo; bpy.ops.object.mode_set(mode='OBJECT')
            gl, gu = o.vertex_groups.new(name='lower'), o.vertex_groups.new(name='upper')
            for v in o.data.vertices: w = min(1, max(0, (v.co.z - .6) / .4)); gl.add([v.index], 1 - w, 'REPLACE'); gu.add([v.index], w, 'REPLACE')
            o.parent = rig; o.modifiers.new('Armature', 'ARMATURE').object = rig; o.shape_key_add(name='Basis'); k = o.shape_key_add(name='fat'); k.value = .5
            for v in o.data.vertices: k.data[v.index].co = Vector((v.co.x * 1.5, v.co.y * 1.5, v.co.z))
            pb = rig.pose.bones['upper']; pb.rotation_mode = 'XYZ'; pb.rotation_euler = (math.radians(40), 0, 0); bpy.context.view_layer.update()
        t.ink_mesh(o, .04) if real else t.ink(o, .04)
        a = render(f'ink_{kind}_{int(real)}_{int(value)}', [o], transparent=False, size=(200, 200), azimuth=70 if kind == 'arm' else 20, elevation=2 if kind == 'slab' else 10)
        return np.abs(a[..., :3] - srgb('#3a2a35')).max(-1) < .08
    worst = 1.0
    for kind, value in (('ball', 0), ('ball', 1), ('cube', 0), ('cube', 1), ('mirror', 0), ('flipped', 0), ('arm', 0), ('two', 0), ('slab', 0)):
        mod, mesh = line(kind, False, value), line(kind, True, value); both = (mod & mesh).sum() / max((mod | mesh).sum(), 1); worst = min(worst, both)
        expect(mod.sum() > 150, f'{kind}: the modifier line itself is missing ({int(mod.sum())} pixels)')
        expect(both >= .95, f'{kind}, shape key {value}: the two lines share {both:.3f} of their pixels (modifier {int(mod.sum())}, in the mesh {int(mesh.sum())}); a line of the same size in another place would share far less')
    half = line('ball', True); moved = np.roll(half, 6, axis=1); expect((half & moved).sum() / (half | moved).sum() < .7, 'the comparison must fail for a line shifted by 6 pixels, or it proves nothing')
    metric('ink_mesh: least share of ink pixels in common with the modifier line', round(float(worst), 3), better='higher')


@case('a flat colour is a Background node: it renders as an Emission node does, in Eevee and in Cycles', needs='eevee', slow=True)
def _():
    def glow(name, c):
        m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
        e, o = nt.nodes.new('ShaderNodeEmission'), nt.nodes.new('ShaderNodeOutputMaterial'); e.inputs[0].default_value = t.lin(c); nt.links.new(e.outputs[0], o.inputs[0]); return m

    def shot(make, engine):
        from harness import reset
        reset(); o = ball(material=make('red', '#e2574c'), at=(0, 0, .5)); ground = b.box('ground', (4, 4, .1), (0, 0, -.05)); gm = bpy.data.materials.new('g'); gm.use_nodes = True; ground.data.materials.append(gm)
        sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 3; sun.rotation_euler = (.8, 0, .5); bpy.context.scene.collection.objects.link(sun)
        t.setup((120, 90), transparent=False); sc = bpy.context.scene; s.camera([o], elevation=25, size=(120, 90), margin=2.5)
        if engine == 'CYCLES': sc.render.engine = 'CYCLES'; sc.cycles.samples = 32; sc.cycles.seed = 3; sc.cycles.use_denoising = False; sc.cycles.use_adaptive_sampling = False
        else: sc.eevee.taa_render_samples = 16
        sc.render.filepath = out(f'flat_{make.__name__}_{engine}.png'); bpy.ops.render.render(write_still=True); return pixels(sc.render.filepath)[..., :3]
    expect([n.type for n in t.flat('a', '#e2574c').node_tree.nodes if n.type != 'OUTPUT_MATERIAL'] == ['BACKGROUND'] and [n.type for n in t.flat('l', '#ffffff', 8, light=True).node_tree.nodes if n.type != 'OUTPUT_MATERIAL'] == ['EMISSION'], 'flat() is a Background node, and an Emission node when it is said to be a light')
    kinds = {(st, light): [n.type for n in t.flat(f'f{st}{light}', '#ffffff', st, light=light).node_tree.nodes if n.type != 'OUTPUT_MATERIAL'][0] for st in (.5, 1, 1.0001, 8) for light in (False, True)}
    expect(all(k == ('EMISSION' if light else 'BACKGROUND') for (st, light), k in kinds.items()), f'which node flat() makes must follow `light` alone, never the strength: {kinds}')
    for engine in ('BLENDER_EEVEE', 'CYCLES'):
        a, c = shot(t.flat, engine), shot(glow, engine); d = float(np.abs(a - c).max()) * 255
        expect(np.abs(a[45, 60] - srgb('#e2574c')).max() < .02, f'{engine}: the flat colour is {hexs(a[45, 60])}, not #e2574c')
        expect(d <= 1.0, f'{engine}: a flat colour and an Emission node differ by up to {d:.2f} steps of 255, here and in what they light around them')
    metric('flat colour against an Emission node in Cycles: largest difference', round(d, 3), better='lower', unit='/255')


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


# ------------------------------------------------------------------ the hero mode stylized_toon
def paint_picture():
    n = 32; i = bpy.data.images.new('paint', n, n); a = np.ones((n, n, 4), np.float32); a[:, : n // 2, :3] = srgb('#e2574c'); a[:, n // 2:, :3] = srgb('#4c8fe2'); i.pixels.foreach_set(a.ravel()); return i


@case('a toon hero passes with stepped materials, lines and one shadow edge; a soft material, no line or crumbled shadows are reported')
def _():
    head = ball(.5, 'head', t.toon('skin', '#f0c8a8')); hair = ball(.3, 'hair', t.toon('hair', '#5a3a2a'), at=(0, 0, .5)); h = lambda: cc.hero([head, hair], quiet=True)['notes']
    expect(flagged(h(), 'no part has an outline'), 'a toon hero without lines passed'); t.ink(head, .01); expect(flagged(h(), 'without an outline', 'hair'), 'one part without a line went unnoticed'); t.ink(hair, .01); expect(not h(), f'a sound toon hero was reported: {h()}')
    soft = bpy.data.materials.new('soft'); hair.data.materials[0] = soft; expect(flagged(h(), 'soft', 'shaded softly'), 'a Principled material passed as toon'); hair.data.materials[0] = t.toon('blur', '#5a3a2a', soft=.6); expect(flagged(h(), 'run into each other'), 'tones that run together went unnoticed')
    lumpy = ball(.5, 'face', t.toon('skin2', '#f0c8a8'))
    for v in lumpy.data.vertices: v.co *= 1 + .2 * math.sin(14 * v.co.x) * math.sin(14 * v.co.y) * math.sin(14 * v.co.z + 1)
    lumpy.data.polygons.foreach_set('use_smooth', [True] * len(lumpy.data.polygons)); t.ink(lumpy, .01)
    before = cc.shade_pieces(lumpy); expect(before > 3 and flagged(cc.hero([lumpy], quiet=True)['notes'], 'patches'), f'a lumpy face: {before} patches'); t.round_normals(lumpy); expect(cc.shade_pieces(lumpy) == 2, f'{cc.shade_pieces(lumpy)} patches after round_normals')


@case('cel_check.check reads the toon mark on the object')
def _():
    o = ball(.5, 'x', t.toon('a', '#aa5544')); t.setup(SIZE); expect(not flagged(cc.check([o], quiet=True), 'no part has an outline'), 'an unmarked ball was held to the hero list'); o['hero'] = 'stylized_toon'; expect(flagged(cc.check([o], quiet=True), 'no part has an outline'), 'the mark was not read')


@case('a toon material with a picture shows its colours as painted in the light, and darker in the shadow', needs=('eevee',))
def _():
    o = ball(.5); uv = o.data.uv_layers.new(name='UVMap')
    for l in o.data.loops: v = o.data.vertices[l.vertex_index].co; uv.data[l.index].uv = (.25 if v.x < 0 else .75, .5)
    t.light((0, -1, 0)); o.data.materials.clear(); o.data.materials.append(t.toon('p', '#cc8877', picture=paint_picture())); a = render('toon_picture', [o]); h, w = a.shape[:2]
    for x, want in ((.4, '#e2574c'), (.6, '#4c8fe2')): near(float(np.abs(a[h // 2, int(x * w), :3] - srgb(want)).max()), 0, .02, f'the paint {want} in the light')
    t.light((0, 1, 0)); a = render('toon_picture_dark', [o]); dark = a[h // 2, int(.4 * w), :3]; expect(dark.sum() < .92 * srgb('#e2574c').sum() and dark[0] > dark[2], f'the shadow of the red paint is {hexs(dark)}')


# ------------------------------------------------------------------ the look file, written from the materials
def _look(objs, name='l', glb=False):
    """Write the look of these objects (beside a .glb of the whole scene when asked): (the dictionary, the report)."""
    import look, json
    stem = out(name)
    for old in (stem + '.glb', stem + '.look.json'): os.path.exists(old) and os.remove(old)
    if glb: bpy.ops.export_scene.gltf(filepath=stem + '.glb', export_format='GLB')
    r = t.look(objs, stem + '.look.json')
    return look.load(stem + '.look.json'), r


def _mats(d): return {m['name']: m for m in d['materials']}


def _lit(direction=(-.6, -.6, .6), cast=False):
    t.setup((400, 400)); t.light(direction, cast=cast); bpy.context.scene.render.dither_intensity = 0


@case('look file: every field is what the material was made with, read back from its nodes')
def _():
    _lit(); o = ball(material=t.toon('full', '#e2574c', shadow='#802040', deep='#400a20', deep_at=-.4, at=.1, soft=.05, shine=.6, shine_size=.2, highlight='#ffeedd', rim=.5, rim_color='#ccddff', rim_width=.25, fade=('#aaccee', -1.0, 2.0)))
    d, r = _look([o]); m = _mats(d)['full']
    expect(m['kind'] == 'toon', f'{m}')
    want = {'base': '#e2574c', 'shadow': '#802040', 'at': .1, 'soft': .05, 'base_picture': False, 'light': 'toon light'}
    expect({k: m[k] for k in want} == want, f'{m}')
    expect(m['deep'] == {'colour': '#400a20', 'at': -.4, 'soft': .05}, f'{m["deep"]}')
    expect(m['fade'] == {'colour': '#aaccee', 'from': -1.0, 'to': 2.0}, f'{m["fade"]}')
    near(m['highlight']['edge'], 1 - .2 * .2 * .5, 1e-5, 'highlight edge'); near(m['highlight']['soft'], .004 + .05 * .1, 1e-5, 'highlight soft')
    expect(m['highlight']['colour'] == '#ffeedd' and abs(m['highlight']['strength'] - .6) < 1e-5, f'{m["highlight"]}')
    expect(m['rim'] == {'colour': '#ccddff', 'strength': .5, 'edge': .75, 'soft': .03}, f'{m["rim"]}')
    want = np.array((-.6, .6, .6)) / np.linalg.norm((.6, .6, .6))
    expect(np.abs(np.array(d['lights']['toon light']['towards']) - want).max() < 1e-4, f'the light in glTF axes is {d["lights"]}')
    expect(d['picture'] == {'width': 400, 'height': 400} and d['view']['transform'] == 'Standard' and not d['outlines'] and not d['not_carried'], f'{d["picture"]} {d["view"]} {d["not_carried"]}')


@case('look file: a value changed by hand is the value in the file')
def _():
    _lit(); mat = t.toon('skin', '#ffe0cc', shadow='#f0a9a3'); o = ball(material=mat)
    mix = next(n for n in mat.node_tree.nodes if n.bl_idname == 'ShaderNodeMix'); mix.inputs[6].default_value = t.lin('#123456')
    step = next(n for n in mat.node_tree.nodes if n.bl_idname == 'ShaderNodeMapRange'); step.inputs[1].default_value = .3; step.inputs[2].default_value = .5
    d, r = _look([o]); m = _mats(d)['skin']
    expect(m['shadow'] == '#123456' and m['base'] == '#ffe0cc' and m['at'] == .4 and m['soft'] == .2, f'the edit is not in the file: {m}')
    expect(mat['cel']['shadow'] == '#f0a9a3', 'the note the kit left on the material is old: the file must not be read from it')


def _edit(mat, kind, socket, value, nth=0):
    n = [n for n in mat.node_tree.nodes if n.bl_idname == 'ShaderNode' + kind][nth]; n.inputs[socket].default_value = value


def _spoilt():
    """Hand edits that the file has no field for: (what, how it is made, words of the reason)."""
    def wire(mat, frm, to, i): mat.node_tree.links.new(frm.outputs[0], to.inputs[i])
    def nodes(mat, kind): return [n for n in mat.node_tree.nodes if n.bl_idname == 'ShaderNode' + kind]
    def emission(m): _edit(m, 'Emission', 'Strength', .6)
    def extra(m):
        mix = m.node_tree.nodes.new('ShaderNodeHueSaturation'); em = nodes(m, 'Emission')[0]; src = em.inputs['Color'].links[0].from_socket
        m.node_tree.links.new(src, mix.inputs['Color']); m.node_tree.links.new(mix.outputs[0], em.inputs['Color'])
    def normal(m):
        dot = next(n for n in nodes(m, 'VectorMath') if n.operation == 'DOT_PRODUCT'); bump = m.node_tree.nodes.new('ShaderNodeNormalMap')
        m.node_tree.links.new(bump.outputs[0], dot.inputs[0])
    def gate(m):
        n = [n for n in nodes(m, 'MapRange') if abs(n.inputs[1].default_value + .1) < 1e-5][0]; n.inputs[2].default_value = .9
    def undriven(m): m.node_tree.animation_data.drivers.remove(m.node_tree.animation_data.drivers[0])
    def bright(m): nodes(m, 'Mix')[0].inputs[7].default_value = (2.0, .5, .5, 1)
    def hard(m): n = nodes(m, 'MapRange')[0]; n.inputs[1].default_value = n.inputs[2].default_value = .02
    def muted(m): nodes(m, 'Mix')[0].mute = True
    return [('emission strength', emission, ('Strength', '0.6')), ('a node put in', extra, ('Mix',)), ('a normal map wired in', normal, ('NewGeometry',)),
            ('the rim gate', gate, ('From Max', '0.9')), ('a light direction no longer driven', undriven, ('light',)), ('a colour over 1', bright, ('outside 0 to 1',)),
            ('an edge of no width', hard, ('wide',)), ('a muted node', muted, ('muted',))]


@case('look file: an edit that no field can hold makes the entry unread, and says where')
def _():
    for what, spoil, words in _spoilt():
        bpy.ops.wm.read_factory_settings(use_empty=True); _lit()
        good = t.toon('good', '#e2574c', rim=.5); bad = t.toon('bad', '#e2574c', rim=.5)
        spoil(bad); d, r = _look([ball(material=good), ball(material=bad, name='b2', at=(2, 0, 0))]); m = _mats(d)
        expect(m['good']['kind'] == 'toon', f'{what}: the untouched twin must still be read: {m["good"]}')
        expect(m['bad']['kind'] == 'unread' and all(w in m['bad']['why'] for w in words), f'{what}: {m["bad"]}')
        expect(any(n.severity == 'should fix' and 'bad' in n for n in r['notes']), f'{what}: not said: {r["notes"]}')


@case('look file: a picture as the colour is held as the factor on it, also where a channel of the base is nought')
def _():
    _lit()
    img = bpy.data.images.new('paint', 8, 8); img.pixels = [.8, .5, .2, 1] * 64; img.pack()
    red = t.toon('red picture', '#ff0000', shadow='#a00000', picture=img); o = ball(material=red)
    d, r = _look([o]); m = _mats(d)['red picture']
    expect(m['kind'] == 'toon' and m['base_picture'] and 'base' not in m and 'shadow' not in m, f'{m}')
    near(m['shade_multiply'][0], t.lin('#a00000')[0] / 1.0, 1e-4, 'the factor on red'); expect(m['shade_multiply'][1:] == [0, 0], f'{m["shade_multiply"]}')


@case('look file: PBR, flat, glow, mixed and ink beside toon: each becomes its kind, and a scene with no toon says so by having none')
def _():
    _lit()
    pbr = bpy.data.materials.new('wood'); pbr.use_nodes = True
    mixed = bpy.data.materials.new('mixed'); mixed.use_nodes = True; nt = mixed.node_tree; bsdf = nt.nodes['Principled BSDF']; add = nt.nodes.new('ShaderNodeAddShader'); s = nt.nodes.new('ShaderNodeShaderToRGB'); e = nt.nodes.new('ShaderNodeEmission')
    d_ = nt.nodes.new('ShaderNodeBsdfDiffuse'); nt.links.new(d_.outputs[0], s.inputs[0]); nt.links.new(s.outputs[0], e.inputs[0]); nt.links.new(bsdf.outputs[0], add.inputs[0]); nt.links.new(e.outputs[0], add.inputs[1]); nt.links.new(add.outputs[0], nt.nodes['Material Output'].inputs[0])
    mats = [pbr, t.flat('red flat', '#e2574c'), t.flat('dim', '#e2574c', strength=.5), t.flat('lamp', '#ffffff', light=True), mixed]
    objs = [ball(name=f'o{i}', material=m, at=(i * 2, 0, 0)) for i, m in enumerate(mats)]
    d, r = _look(objs, glb=True); m = _mats(d)
    expect({k: v['kind'] for k, v in m.items()} == {'wood': 'file', 'red flat': 'file', 'dim': 'file', 'lamp': 'file', 'mixed': 'unread'}, f'{m}')
    expect(m['dim']['strength'] == .5 and 'strength' not in m['red flat'] and d['not_carried'] == ['strength'] and not d['lights'] and not d['outlines'], f'{m["dim"]} {d["not_carried"]}')
    expect(not [n for n in r['notes'] if n.severity == 'must fix'], f'{r["notes"]}')


@case('look file: two materials alike, one material on two objects, a linked copy, and names with spaces, slashes and other letters')
def _():
    _lit()
    a = t.toon('skin one', '#ffe0cc'); b_ = t.toon('skin/two ü 猫', '#ffe0cc')
    x, y = ball(name='left ball', material=a), ball(name='right/ball', material=b_, at=(2, 0, 0)); z = ball(name='third', material=a, at=(4, 0, 0))
    copy = z.copy(); copy.name = 'linked copy'; bpy.context.scene.collection.objects.link(copy); copy.location.x = 6
    d, r = _look([x, y, z, copy], glb=True); m = _mats(d)
    expect(set(m) == {'skin one', 'skin/two ü 猫'}, f'{list(m)}')
    parts = sorted(tuple(p['node']) for p in m['skin one']['parts'])
    expect(parts == [('left ball',), ('linked copy',), ('third',)] and [p['node'] for p in m['skin/two ü 猫']['parts']] == [['right/ball']], f'{parts} {m["skin/two ü 猫"]["parts"]}')
    expect(not [n for n in r['notes'] if n.severity == 'must fix'], f'{r["notes"]}')
    left = _look([x, y], name='some', glb=True)[1]          # the file holds four objects and only two were given: the materials are all there
    expect(not [n for n in left['notes'] if n.severity == 'must fix'], f'{left["notes"]}')
    gone = _look([y], name='short', glb=True)[1]
    expect(any(n.severity == 'must fix' and 'skin one' in n for n in gone['notes']), f'a material of the .glb with no entry was not named: {gone["notes"]}')


@case('look file: a file that is there is written over whole, and a place that cannot be written is said')
def _():
    import look
    _lit(); o = ball(material=t.toon('skin', '#ffe0cc')); path = out('over.look.json')
    with open(path, 'w') as f: f.write('{"format": "blender-art-skills/look", "version": "1.0", "old": "' + 'x' * 10000 + '"}')
    t.look([o], path); expect(_mats(look.load(path))['skin']['base'] == '#ffe0cc' and not os.path.exists(path + '.part'), 'the old file was not replaced')
    blocked = out('a_folder.look.json'); os.makedirs(blocked, exist_ok=True)
    for bad in (os.path.join(path, 'x.look.json'), blocked):  # a folder that is a file, and a file that is a folder: both also stop a user who may write anywhere
        try: t.look([o], bad); expect(False, f'{bad} was written')
        except OSError as e: expect('could not be written' in str(e), str(e))
    expect(not os.path.exists(blocked + '.part'), 'a part of a file was left behind')


@case('look file: a cast shadow edge is one value of n.L worked out from the sun, and without one sun there is none')
def _():
    _lit(cast=True); o = ball(material=t.toon('c', '#ffe0cc', cast=True, at=-.3)); world = bpy.context.scene.world; bpy.context.scene.world = None
    d, r = _look([o]); m = _mats(d)['c']
    near(m['cast']['at'], 2 * math.pi / 100, 1e-5, 'cast.at'); near(m['cast']['soft'], .8 * math.pi / 100, 1e-5, 'cast.soft')
    expect(m['at'] == -.3 and d['not_carried'] == ['cast_by_others'], f'{m} {d["not_carried"]}')
    sun = next(x for x in bpy.data.objects if x.type == 'LIGHT'); sun.data.energy = 50
    near(_mats(_look([o])[0])['c']['cast']['at'], 2 * math.pi / 50, 1e-5, 'cast.at with half the sun')
    w = bpy.data.worlds.new('w'); bpy.context.scene.world = w; L = bpy.data.lights.new('p', 'POINT'); bpy.context.scene.collection.objects.link(bpy.data.objects.new('p', L))
    expect({'world_light', 'other_lamps'} <= set(_look([o])[0]['not_carried']), 'what else moves the edge was not listed')
    second = sun.copy(); bpy.context.scene.collection.objects.link(second)
    m = _mats(_look([o])[0])['c']; expect(m['kind'] == 'unread' and '2 suns' in m['why'] and 'base' not in m, f'{m}')
    bpy.data.objects.remove(second); bpy.data.objects.remove(sun)
    m = _mats(_look([o])[0])['c']; expect(m['kind'] == 'unread' and '0 suns' in m['why'], f'{m}')


@case('look file: outline widths, from a modifier and from the mesh, under scale, taper and a modifier that thins them')
def _():
    _lit(); bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 600, 900
    cam = bpy.data.cameras.new('cam'); cam.type = 'ORTHO'; cam.ortho_scale = 9; c = bpy.data.objects.new('cam', cam); bpy.context.scene.collection.objects.link(c)
    c.location = (0, -10, 0); c.rotation_euler = (math.pi / 2, 0, 0); bpy.context.scene.camera = c
    mat = t.toon('m', '#ffe0cc')
    def one(name, at): return ball(name=name, material=mat, at=at)
    plain, shell, even, uneven, thin = one('plain', (-3, 0, 0)), one('shell', (0, 0, 0)), one('even', (3, 0, 0)), one('uneven', (0, 0, 2)), one('tapered', (3, 0, 2))
    t.ink(plain, .02); t.ink_mesh(shell, .03, '#224466'); even.scale = (2, 2, 2); t.ink(even, .02); uneven.scale = (3, 1, .5); t.ink(uneven, .02); t.ink(thin, .04, taper=(-.5, .5))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-3, 0, 2)); cube = bpy.context.object; cube.name = 'cube'; cube.data.materials.append(mat)
    cube.modifiers.new('s', 'SUBSURF').levels = 2; t.ink_mesh(cube, .05)
    d, r = _look([plain, shell, even, uneven, thin, cube]); o = {x['node'][-1]: x for x in d['outlines']}
    expect(not o['plain']['in_mesh'] and o['shell']['in_mesh'] and o['shell']['colour'] == '#224466', f'{o}')
    near(o['plain']['width_m'], .02, 1e-5, 'a modifier'); near(o['shell']['width_m'], .03, .001, 'a shell'); near(o['even']['width_m'], .04, 1e-5, 'under scale 2')
    near(o['uneven']['width_m'], .02 * 4.5 / 3, 1e-5, 'the mean under uneven scale'); expect(o['uneven']['not_carried'] == ['uneven_scale'] and not o['even']['not_carried'], f'{o["uneven"]} {o["even"]}')
    expect('tapered_lines' in o['tapered']['not_carried'], f'{o["tapered"]}')
    near(o['cube']['width_m'], .05, .004, 'the cube holds the width as stored'); expect(o['cube']['width_blender_m'] < .035 and 'width_blender_m' not in o['shell'], f'{o["cube"]} {o["shell"]}')
    near(o['plain']['width_px'], .02 * 900 / 9, .01, 'pixels, the longer side fitting'); cam.sensor_fit = 'HORIZONTAL'
    near({x['node'][-1]: x for x in _look([plain])[0]['outlines']}['plain']['width_px'], .02 * 600 / 9, .01, 'pixels, the width fitting')
    cam.type = 'PERSP'; c.location = (0, 10, 0); expect(_look([plain])[0]['outlines'][0]['width_px'] is None, 'behind the camera there is no width')
    bpy.context.scene.camera = None; expect(_look([plain])[0]['outlines'][0]['width_px'] is None, 'no camera, no width')


@case('look file: crease lines are named only when the .glb does not hold them, and a world of colour bands as a sky')
def _():
    _lit(); bpy.ops.mesh.primitive_cube_add(); o = bpy.context.object; o.data.materials.append(t.toon('m', '#ffe0cc')); t.creases(o, .02)
    expect(_look([o])[0]['not_carried'] == ['creases'], 'the lines are not in a file of the object alone')
    d, r = _look([o] + list(o.children), glb=True); expect(d['not_carried'] == [] and 'line #3a2a35' in _mats(d), f'{d["not_carried"]} {list(_mats(d))}')
    t.sky(); expect(_look([o])[0]['not_carried'] == ['creases', 'sky'], f'{_look([o])[0]["not_carried"]}')


@case('look file: a light that turns with a bone is written in the bone\'s axes, and without the .glb it is said to be left out')
def _():
    import look
    _lit((-1, -1, 1)); o = ball(material=t.toon('m', '#ffe0cc')); arm = bpy.data.armatures.new('a'); rig = bpy.data.objects.new('rig', arm); bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT'); e = arm.edit_bones.new('head'); e.head, e.tail = (0, 0, 0), (.3, .2, 1); e.roll = .7; bpy.ops.object.mode_set(mode='OBJECT')
    lamp = bpy.data.objects['toon light']; lamp.parent = rig; lamp.parent_type = 'BONE'; lamp.parent_bone = 'head'; bpy.context.view_layer.update()
    at_rest = np.array(lamp.matrix_world.to_3x3().col[2].normalized())
    pb = rig.pose.bones['head']; pb.rotation_mode = 'XYZ'; pb.rotation_euler = (1.4, .3, -1.2); bpy.context.view_layer.update()
    posed = np.array(lamp.matrix_world.to_3x3().col[2].normalized()); expect(np.abs(posed - at_rest).max() > .2, 'the pose must turn the light')
    d, r = _look([o], glb=True); l = d['lights']['toon light']
    expect(l['follows'] == ['rig', 'head'], f'{l}')
    doc = look.gltf(out('l.glb')); got = np.array(look.node_turn(doc, l['follows'], l['towards']))
    q = next(n for n in doc['nodes'] if n.get('name') == 'head')
    want = np.array((at_rest[0], at_rest[2], -at_rest[1]))       # the file holds its nodes with the armature at rest, so the light is written as it stands there
    expect(np.abs(got - want).max() < 1e-3, f'{got} is not the light with the bone at rest, {want}')
    expect(d['not_carried'] == [], f'{d["not_carried"]}')
    d, r = _look([o]); expect(d['lights']['toon light']['follows'] is None and d['not_carried'] == ['light_follows'], f'{d["lights"]} {d["not_carried"]}')


@case('look file: a working space other than Linear Rec.709 is refused, and so are two materials of one name')
def _():
    _lit(); o = ball(material=t.toon('skin', '#ffe0cc')); lib = out('lib.blend'); bpy.data.libraries.write(lib, {o.data.materials[0]})
    with bpy.data.libraries.load(lib, link=True) as (have_, want): want.materials = ['skin']
    linked = next(m for m in bpy.data.materials if m.library); other = ball(name='other', material=linked, at=(2, 0, 0))
    def refused(objs, *words):
        path = out('refused.look.json'); os.path.exists(path) and os.remove(path)
        try: t.look(objs, path)
        except ValueError as e: expect(all(w in str(e) for w in words) and not os.path.exists(path), f'{e}; written: {os.path.exists(path)}'); return
        expect(False, f'not refused: {words}')
    refused([o, other], 'two materials are called skin')
    expect(_mats(_look([other])[0])['skin']['base'] == '#ffe0cc', 'the linked material alone is read')
    bpy.ops.wm.set_working_color_space(working_space='ACEScg'); expect(bpy.data.colorspace.working_space != 'Linear Rec.709', 'the working space did not change')
    refused([o], 'Linear Rec.709', bpy.data.colorspace.working_space)


# ------------------------------------------------------------------ what review round 1 found: each of these gave a wrong value with no word
@case('look file: two lights of one name, one of them linked from another file, are two lights')
def _():
    _lit((.7, -.6, .3)); mat = t.toon('theirs', '#ffe0cc'); lib = out('lamp.blend'); bpy.data.libraries.write(lib, {mat})
    bpy.ops.wm.read_factory_settings(use_empty=True); _lit((-.7, -.6, .3))
    with bpy.data.libraries.load(lib, link=True) as (have_, want): want.materials = ['theirs']
    mine = t.toon('mine', '#ffe0cc'); theirs = next(m for m in bpy.data.materials if m.library)
    d, r = _look([ball(material=mine), ball(material=theirs, name='b2', at=(2, 0, 0))]); m = _mats(d)
    expect(m['mine']['light'] != m['theirs']['light'] and len(d['lights']) == 2, f'{m["mine"]["light"]}, {m["theirs"]["light"]}: {d["lights"]}')
    expect(d['lights'][m['mine']['light']]['towards'][0] < 0 < d['lights'][m['theirs']['light']]['towards'][0], f'{d["lights"]}')


def _cast_entry(change=None):
    bpy.ops.wm.read_factory_settings(use_empty=True); _lit(cast=True); o = ball(material=t.toon('c', '#ffe0cc', cast=True)); bpy.context.scene.world = None
    sun = bpy.data.objects['toon light sun']; change and change(sun)
    d, _ = _look([o]); return _mats(d)['c'], d


@case('look file: the sun is read whole: its strength on surfaces, whether it renders, its angle, its colour and exposure, where it faces')
def _():
    base = 2 * math.pi / 100
    near(_cast_entry()[0]['cast']['at'], base, 1e-5, 'as made')
    near(_cast_entry(lambda o: setattr(o.data, 'diffuse_factor', .1))[0]['cast']['at'], base * 10, 1e-4, 'diffuse at 0.1')
    near(_cast_entry(lambda o: setattr(o.data, 'color', (1, 0, 0)))[0]['cast']['at'], base / .2126, 1e-4, 'a red sun')
    near(_cast_entry(lambda o: setattr(o.data, 'exposure', -1))[0]['cast']['at'], base * 2, 1e-4, 'exposure -1')
    def hidden(o):
        c = bpy.data.collections.new('off'); bpy.context.scene.collection.children.link(c); c.objects.link(o); bpy.context.scene.collection.objects.unlink(o); c.hide_render = True
    def turned(o): o.parent = None; o.rotation_euler = (2.5, 0, 0); bpy.context.view_layer.update()
    for what, change, word in (('a sun hidden by its collection', hidden, '0 suns'), ('a sun hidden for renders', lambda o: setattr(o, 'hide_render', True), '0 suns'), ('a soft sun', lambda o: setattr(o.data, 'angle', .3), 'angle'),
                               ('a sun facing elsewhere', turned, 'face along'), ('a linked sun', lambda o: setattr(o.light_linking, 'receiver_collection', bpy.data.collections.new('r')), 'linked')):
        m = _cast_entry(change)[0]; expect(m['kind'] == 'unread' and word in m['why'], f'{what}: {m}')


def _wiring():
    """More edits that render differently and that no field holds: (what, how, words of the reason)."""
    def mix(m): return next(n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeMix')
    def muted_link(m): next(l for l in m.node_tree.links if l.to_node == mix(m) and l.to_socket == mix(m).inputs[0]).is_muted = True
    def second(m):
        nt = m.node_tree; o = nt.nodes.new('ShaderNodeOutputMaterial'); o.target = 'EEVEE'; e = nt.nodes.new('ShaderNodeEmission'); nt.links.new(e.outputs[0], o.inputs[0])
    def empty(m):
        o = m.node_tree.nodes.new('ShaderNodeOutputMaterial'); o.is_active_output = True
    def wired(socket):
        def f(m):
            nt = m.node_tree; out_ = nt.get_output_node('EEVEE'); v = nt.nodes.new('ShaderNodeValue'); nt.links.new(v.outputs[0], out_.inputs[socket])
        return f
    def clamped(m): mix(m).clamp_result = True
    def other_highlight(m):
        lamp = t.light((0, -1, 0), 'second'); c = [n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeCombineXYZ']
        new = m.node_tree.nodes.new('ShaderNodeCombineXYZ')
        for i in range(3):
            d = new.inputs[i].driver_add('default_value').driver; d.type, d.expression = 'SCRIPTED', 'v'; v = d.variables.new(); v.name, v.type = 'v', 'SINGLE_PROP'; v.targets[0].id, v.targets[0].data_path = lamp, f'matrix_world[2][{i}]'
        add = next(n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeVectorMath' and n.operation == 'ADD')
        norm = add.inputs[0].links[0].from_node; other = m.node_tree.nodes.new('ShaderNodeVectorMath'); other.operation = 'NORMALIZE'
        m.node_tree.links.new(new.outputs[0], other.inputs[0]); m.node_tree.links.new(other.outputs[0], add.inputs[0])
    return [('a muted link', muted_link, 'muted'), ('a second output for Eevee', second, 'another Material Output'), ('an active output with nothing wired', empty, 'another Material Output'),
            ('a wired volume', wired('Volume'), 'Volume'), ('a wired displacement', wired('Displacement'), 'Displacement'), ('a clamped mix', clamped, 'clamp'), ('another light in the highlight', other_highlight, 'another light')]


@case('look file: a muted link, another output, a wired volume, a clamp and a second light in the highlight make the entry unread')
def _():
    for what, spoil, word in _wiring():
        bpy.ops.wm.read_factory_settings(use_empty=True); _lit()
        bad = t.toon('bad', '#e2574c', shine=.5); o = ball(material=bad)
        expect(_mats(_look([o])[0])['bad']['kind'] == 'toon', f'{what}: sound before the edit'); spoil(bad)
        m = _mats(_look([o])[0])['bad']; expect(m['kind'] == 'unread' and word in m['why'], f'{what}: {m}')


@case('look file: a picture that is partly see-through, wired from its alpha or read as linear is unread')
def _():
    def picture(alpha):
        img = bpy.data.images.new('p', 4, 4, alpha=True); img.pixels = [.8, .6, .4, alpha] * 16; img.pack(); return img
    def read(alpha, change=None):
        bpy.ops.wm.read_factory_settings(use_empty=True); _lit(); mat = t.toon('p', '#cc9966', picture=picture(alpha)); change and change(mat); return _mats(_look([ball(material=mat)])[0])['p']
    def from_alpha(m):
        tex = next(n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE')
        for l in list(m.node_tree.links):
            if l.from_node == tex: to = l.to_socket; m.node_tree.links.new(tex.outputs['Alpha'], to)
    def linear(m): next(n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE').image.colorspace_settings.name = 'Non-Color'
    expect(read(1.0)['kind'] == 'toon', 'an opaque picture with an alpha channel is read')
    for what, m, word in (('alpha 0.5', read(.5), 'see-through'), ('the alpha socket as colour', read(1.0, from_alpha), 'plain picture'), ('a picture read as linear', read(1.0, linear), 'not sRGB')):
        expect(m['kind'] == 'unread' and word in m['why'], f'{what}: {m}')


def _lines(objs, name='l', glb=False):
    d, r = _look(objs, name=name, glb=glb); return {x['node'][-1]: x for x in d['outlines']}, d, r


@case('look file: outlines of curves, of two modifiers, of a line grown half outward and of a group that leaves most points bare')
def _():
    _lit(); mat = t.toon('m', '#ffe0cc')
    cu = bpy.data.curves.new('lock', 'CURVE'); cu.dimensions, cu.bevel_depth = '3D', .1; sp = cu.splines.new('POLY'); sp.points.add(1); sp.points[1].co = (0, 0, 1, 1)
    lock = bpy.data.objects.new('lock', cu); bpy.context.scene.collection.objects.link(lock); cu.materials.append(mat); t.ink(lock, .03)
    half = ball(name='half', material=mat, at=(2, 0, 0)); t.ink(half, .08).offset = 0
    two = ball(name='two', material=mat, at=(4, 0, 0)); t.ink(two, .03); m2 = two.modifiers.new('wide', 'SOLIDIFY'); m2.thickness, m2.offset, m2.use_flip_normals, m2.material_offset = .08, 1, True, 1
    bare = ball(name='bare', material=mat, at=(6, 0, 0)); g = bare.vertex_groups.new(name='w')
    for v in bare.data.vertices: g.add([v.index], 1.0 if v.co.z > .3 else 0.0, 'REPLACE')
    t.ink_mesh(bare, .04, group='w')
    o, d, r = _lines([lock, half, two, bare])
    expect(set(o) == {'lock', 'half', 'two', 'bare'}, f'an outline was lost without a word: {sorted(o)}')
    near(o['lock']['width_m'], .03, 1e-5, 'a curve'); near(o['half']['width_m'], .04, 1e-5, 'half of it grows outward'); near(o['two']['width_m'], .08, 1e-5, 'the wide line is the one seen')
    near(o['bare']['width_m'], .04, .004, 'a line on a few points'); expect('tapered_lines' in o['bare']['not_carried'], f'{o["bare"]}')


@case('look file: an outline that no field can describe is listed with the reason')
def _():
    _lit(); o = ball(material=t.toon('m', '#ffe0cc')); t.ink(o, .03)
    em = next(n for n in bpy.data.materials['ink #3a2a35'].node_tree.nodes if n.type == 'EMISSION'); em.inputs['Color'].default_value = (2, 0, 0, 1)
    lines, d, r = _lines([o]); expect('outside 0 to 1' in lines['ball'].get('why', ''), f'{d["outlines"]}')
    expect(any(n.severity == 'should fix' and 'outline of ball' in n for n in r['notes']), f'{r["notes"]}')


@case('look file: an even line on an unevenly scaled object is not tapered, and a taper of half is')
def _():
    _lit(); mat = t.toon('m', '#ffe0cc')
    even = ball(name='even', material=mat); t.ink_mesh(even, .04); even.scale = (1, .6, 1.4)
    taper = ball(name='taper', material=mat, at=(3, 0, 0)); g = taper.vertex_groups.new(name='w')
    for v in taper.data.vertices: g.add([v.index], .55 if v.co.z > 0 else 1.0, 'REPLACE')
    t.ink_mesh(taper, .04, group='w'); mod = ball(name='mod', material=mat, at=(6, 0, 0)); g = mod.vertex_groups.new(name='w')
    for v in mod.data.vertices: g.add([v.index], .5, 'REPLACE')
    t.ink(mod, .04, group='w'); o = _lines([even, taper, mod])[0]
    expect('tapered_lines' not in o['even']['not_carried'] and 'tapered_lines' in o['taper']['not_carried'], f'{o["even"]} {o["taper"]}')
    near(o['mod']['width_m'], .02, 1e-5, 'a group that halves the whole line'); expect('tapered_lines' not in o['mod']['not_carried'], f'{o["mod"]}')


@case('look file: an instance is as wide as its node is scaled, and a shell that Apply Modifiers wrote into the .glb is in the mesh')
def _():
    _lit(); o = ball(name='Ball', material=t.toon('m', '#ffe0cc')); t.ink(o, .05); c = bpy.data.collections.new('grp'); c.objects.link(o); bpy.context.scene.collection.objects.unlink(o)
    e = bpy.data.objects.new('inst', None); e.instance_type, e.instance_collection = 'COLLECTION', c; bpy.context.scene.collection.objects.link(e); e.scale = (3, 3, 3)
    lines, d, r = _lines([o], name='inst', glb=True); near(lines['Ball']['width_m'], .15, 1e-4, 'an instance three times the size'); expect(lines['Ball']['in_mesh'] is False, f'{lines}')
    again = e.copy(); again.name = 'inst two'; bpy.context.scene.collection.objects.link(again); again.scale = (2, 2, 2); again.location = (4, 0, 0); bpy.context.view_layer.update()
    d = _look([o], name='two_inst', glb=True)[0]; got = sorted((x['node'][0], round(x['width_m'], 4)) for x in d['outlines'])
    expect(got == [('inst', .15), ('inst two', .1)], f'one outline for each instance, at its own size: {got}')
    stem = out('applied'); bpy.ops.export_scene.gltf(filepath=stem + '.glb', export_format='GLB', export_apply=True); t.look([o], stem + '.look.json')
    import look
    got = look.load(stem + '.look.json')['outlines']; expect([x['in_mesh'] for x in got] == [True, True], f'the file holds the shell, so it must not be drawn twice: {got}')


@case('look file: a value that something moves is listed as animation, whether by a strip, a driver or a thickness')
def _():
    def start():
        bpy.ops.wm.read_factory_settings(use_empty=True); _lit(); mat = t.toon('m', '#ffe0cc'); o = ball(material=mat); t.ink(o, .02); return mat, o
    mat, o = start(); expect('animation' not in _look([o])[0]['not_carried'], 'nothing moves')
    def strip(idb, path, index=-1):
        idb.keyframe_insert(path, frame=1) if index < 0 else idb.keyframe_insert(path, index=index, frame=1)
        ad = idb.animation_data; a = ad.action; track = ad.nla_tracks.new(); track.strips.new('s', 1, a); ad.action = None
    def colour_strip(mat, o): strip(mat.node_tree, next(n for n in mat.node_tree.nodes if n.type == 'MIX').inputs[6].path_from_id('default_value'))
    def colour_driver(mat, o): d = next(n for n in mat.node_tree.nodes if n.type == 'MIX').inputs[6].driver_add('default_value', 0).driver; d.expression = 'frame / 250'
    def lamp_strip(mat, o): strip(bpy.data.objects['toon light'], 'rotation_quaternion')
    def thickness(mat, o): o.keyframe_insert('modifiers["ink"].thickness', frame=1)
    for what, move in (('a colour on a strip', colour_strip), ('a colour by a driver', colour_driver), ('a light on a strip', lamp_strip), ('a thickness with keys', thickness)):
        mat, o = start(); move(mat, o); got = _look([o])[0]['not_carried']; expect('animation' in got, f'{what}: {got}')


@case('look file: a parented light with a constraint of its own is said to follow less than it does')
def _():
    _lit(); o = ball(material=t.toon('m', '#ffe0cc')); parent = bpy.data.objects.new('turner', None); bpy.context.scene.collection.objects.link(parent)
    lamp = bpy.data.objects['toon light']; parent.rotation_euler = (0, 0, 1.0); lamp.parent = parent; bpy.context.view_layer.update()
    d, _ = _look([o], name='par', glb=True); l = d['lights']['toon light']; expect(l['follows'] == ['turner'] and 'light_follows' not in d['not_carried'], f'an object parent: {l} {d["not_carried"]}')
    at = np.array(lamp.matrix_world.to_3x3().col[2].normalized()); import look
    got = np.array(look.node_turn(look.gltf(out('par.glb')), l['follows'], l['towards'])); expect(np.abs(got - (at[0], at[2], -at[1])).max() < 1e-3, f'{got}')
    lamp.constraints.new('LIMIT_ROTATION'); expect('light_follows' in _look([o], name='par', glb=True)[0]['not_carried'], 'a constraint on a parented light went unsaid')


@case('look file: a file kind that the .glb does not hold says why: procedural, a wired strength, a colour over 1')
def _():
    _lit()
    wood = bpy.data.materials.new('wood'); wood.use_nodes = True; nt = wood.node_tree; noise = nt.nodes.new('ShaderNodeTexNoise'); nt.links.new(noise.outputs[0], nt.nodes['Principled BSDF'].inputs['Base Color'])
    wired = t.flat('wired', '#e2574c'); v = wired.node_tree.nodes.new('ShaderNodeValue'); bg = next(n for n in wired.node_tree.nodes if n.type == 'BACKGROUND'); wired.node_tree.links.new(v.outputs[0], bg.inputs['Strength'])
    over = t.flat('over', '#e2574c'); next(n for n in over.node_tree.nodes if n.type == 'BACKGROUND').inputs['Color'].default_value = (3, 1, 0, 1)
    plain = t.flat('plain', '#e2574c')
    objs = [ball(name=f'o{i}', material=m, at=(2 * i, 0, 0)) for i, m in enumerate((wood, wired, over, plain))]
    for glb in (False, True):
        d, r = _look(objs, name='why', glb=glb); m = _mats(d)
        expect(all(m[k].get('why') for k in ('wood', 'wired', 'over')) and 'why' not in m['plain'], f'glb {glb}: {m}')
        expect(sum(1 for n in r['notes'] if 'does not arrive' in n) == 3, f'{r["notes"]}')


@case('look file: paint, brush, hatch, dots and the hair band are listed as left out, by name')
def _():
    _lit(); head = dict(band=(.1, .2, '#ffffff'))
    for name, kw in (('paint', {'paint': 'w'}), ('brush', {'texture': 'brush'}), ('hatch', {'texture': 'hatch'}), ('dots', {'texture': 'dots'}), ('band', head)):
        d, _ = _look([ball(name=name, material=t.toon(name, '#ffe0cc', **kw))])
        expect(d['materials'][0]['kind'] == 'toon' and d['materials'][0]['not_carried'] == [name] and d['not_carried'] == [name], f'{name}: {d["materials"][0]} {d["not_carried"]}')


@case('look file: a fade that runs downward keeps its direction, sizes follow the resolution percentage, and other files are not written over')
def _():
    _lit(); o = ball(material=t.toon('m', '#ffe0cc', fade=('#aaccee', 1.0, -1.0))); t.ink(o, .02); bpy.context.scene.render.resolution_percentage = 50
    cam = bpy.data.cameras.new('cam'); cam.type, cam.ortho_scale = 'ORTHO', 4; c = bpy.data.objects.new('cam', cam); bpy.context.scene.collection.objects.link(c); c.location = (0, -10, 0); c.rotation_euler = (math.pi / 2, 0, 0); bpy.context.scene.camera = c
    d, _ = _look([o]); m = _mats(d)['m']
    expect(m['fade'] == {'colour': '#aaccee', 'from': 1.0, 'to': -1.0}, f'{m.get("fade")}'); expect(d['picture'] == {'width': 200, 'height': 200}, f'{d["picture"]}')
    near(d['outlines'][0]['width_px'], .02 * 200 / 4, .01, 'pixels of the picture as rendered')
    for text in ('my notes', '{"format": "something else"}'):
        path = out('theirs.look.json')
        with open(path, 'w') as f: f.write(text)
        try: t.look([o], path); expect(False, f'a file that is no look file was written over: {text}')
        except OSError as e: expect('not a look file' in str(e), str(e))
        with open(path) as f: expect(f.read() == text, 'its text changed')


# ------------------------------------------------------------------ what review round 2 found, and the settings no one thought of
def _fresh(cast=True, **kw):
    bpy.ops.wm.read_factory_settings(use_empty=True); t.setup((400, 300)); _lit(cast=cast); bpy.context.scene.world = None
    mat = t.toon('m', '#e2574c', cast=cast, **kw); return mat, ball(material=mat)


def _found(d): return ' | '.join(d['findings'])


@case('look file: a sound scene of the kit has nothing the writer does not understand')
def _():
    for glb in (False, True):
        mat, o = _fresh(deep=True, shine=.4, rim=.4, fade=('#aaccee', -1, 1)); t.ink(o, .02)
        img = bpy.data.images.new('p', 8, 8); img.pixels = [.8, .6, .4, 1] * 64; img.pack()
        b = ball(name='b', material=t.toon('pic', '#cc9966', picture=img), at=(3, 0, 0)); t.ink_mesh(b, .03)
        d, r = _look([o, b], name='sound', glb=glb)
        expect(d['findings'] == [] and not [n for n in r['notes'] if n.severity != 'note'], f'glb {glb}: {d["findings"]} {r["notes"]}')


@case('look file: a setting that nobody wrote code for is named when it is not at its default')
def _():
    sc_ = lambda: bpy.context.scene; sun = lambda: bpy.data.objects['toon light sun']
    for what, change, word in (
            ('a material override', lambda: setattr(bpy.context.view_layer, 'material_override', bpy.data.materials.new('clay')), 'Material Override'),
            ('stamped text', lambda: setattr(sc_().render, 'use_stamp', True), 'Stamp'),
            ('pixels that are not square', lambda: setattr(sc_().render, 'pixel_aspect_x', 2), 'Pixel Aspect'),
            ('a hidden view layer', lambda: setattr(bpy.context.view_layer, 'use_solid', False), 'view layer:'),
            ('freestyle lines', lambda: setattr(sc_().render, 'use_freestyle', True), 'Freestyle'),
            ('another renderer', lambda: setattr(sc_().render, 'engine', 'CYCLES'), 'Engine'),
            ('a sun scaled away to one side', lambda: setattr(sun(), 'scale', (1, 2, 1)), 'sun toon light sun'),
            ('a picture sampled Cubic', lambda: None, 'Cubic')):
        mat, o = _fresh()
        if word == 'Cubic':
            img = bpy.data.images.new('p', 8, 8); img.pixels = [.8, .6, .4, 1] * 64; img.pack()
            o.data.materials[0] = mat = t.toon('m', '#cc9966', picture=img); next(n for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE').interpolation = 'Cubic'
        change(); bpy.context.view_layer.update(); d, r = _look([o])
        expect(word in _found(d) and any(n.severity == 'should fix' and word in n for n in r['notes']), f'{what}: {d["findings"]}')


@case('look file: view curves and white balance are recorded, and a view look, exposure or gamma that is not plain is said')
def _():
    for what, change, key, value in (('curves', lambda v: setattr(v, 'use_curve_mapping', True), 'curves', True), ('white balance', lambda v: setattr(v, 'use_white_balance', True), 'white_balance', True),
                                    ('exposure', lambda v: setattr(v, 'exposure', .5), 'exposure', .5), ('gamma', lambda v: setattr(v, 'gamma', 1.2), 'gamma', 1.2),
                                    ('a look', lambda v: (setattr(v, 'view_transform', 'AgX'), setattr(v, 'look', 'AgX - Punchy')), 'look', 'AgX - Punchy')):
        mat, o = _fresh(); change(bpy.context.scene.view_settings); d, r = _look([o])
        expect(d['view'][key] == value and any(n.severity == 'should fix' and 'plain view' in n for n in r['notes']), f'{what}: {d["view"]}')


@case('look file: the light is the one at the frame the clips start, whatever frame the scene stands at, which is put back')
def _():
    for bone in (False, True):
        got = []
        for frame in (1, 13):
            bpy.ops.wm.read_factory_settings(use_empty=True); _lit(); sc = bpy.context.scene; o = ball(material=t.toon('m', '#ffe0cc')); lamp = bpy.data.objects['toon light']
            arm = bpy.data.armatures.new('A'); rig = bpy.data.objects.new('rig', arm); sc.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
            bpy.ops.object.mode_set(mode='EDIT'); b = arm.edit_bones.new('head'); b.head, b.tail, b.roll = (0, 0, 1), (.4, .3, 2), .7; bpy.ops.object.mode_set(mode='OBJECT')
            o.parent = rig; g = o.vertex_groups.new(name='head'); g.add([v.index for v in o.data.vertices], 1, 'REPLACE'); o.modifiers.new('a', 'ARMATURE').object = rig
            lamp.parent = rig
            if bone: lamp.parent_type, lamp.parent_bone = 'BONE', 'head'
            mover = rig.pose.bones['head'] if bone else rig; mover.rotation_mode = 'XYZ'
            for f, a in ((1, 0.0), (13, 1.2)): mover.rotation_euler = (0, 0, a) if not bone else (a, .3 * a, 0); mover.keyframe_insert('rotation_euler', frame=f)
            sc.frame_start, sc.frame_end = 1, 13; sc.frame_set(frame); d, _ = _look([o], name='clip', glb=True); l = d['lights']['toon light']
            expect(sc.frame_current == frame and l['follows'], f'frame {sc.frame_current}, {l}'); got.append(l['towards'])
            sc.frame_set(1); import look
            at = lamp.matrix_world.to_3x3().col[2].normalized(); drawn = look.node_turn(look.gltf(out('clip.glb')), l['follows'], l['towards'])       # the node as the .glb holds it
            expect(np.abs(np.subtract(drawn, (at.x, at.z, -at.y))).max() < 1e-3, f'{"bone" if bone else "object"}: the engine would light it from {drawn}, and Blender from {tuple(at)} in its own axes')
        expect(np.abs(np.subtract(*got)).max() < 1e-4, f'{"bone" if bone else "object"}: at frame 1 {got[0]}, at frame 13 {got[1]}')


@case('look file: a sun that does not light surfaces, a clamp on direct light and its intensity are taken into account')
def _():
    base = 2 * math.pi / 100
    m = _cast_entry(lambda o: setattr(o, 'visible_diffuse', False))[0]; expect(m['kind'] == 'unread' and '0 suns' in m['why'], f'{m}')
    m = _cast_entry(lambda o: setattr(bpy.context.scene.eevee, 'clamp_surface_direct', .3))[0]; expect(m['kind'] == 'unread' and 'Clamp' in m['why'], f'{m}')
    if hasattr(bpy.context.scene.eevee, 'direct_light_intensity'):
        near(_cast_entry(lambda o: setattr(bpy.context.scene.eevee, 'direct_light_intensity', 2.5))[0]['cast']['at'], base / 2.5, 1e-5, 'direct light at 2.5')
    near(_cast_entry(lambda o: setattr(o.data, 'angle', .0005))[0]['cast']['at'], base, 1e-5, 'an angle too small to see')
    expect(_cast_entry(lambda o: setattr(o.data, 'angle', .01))[0]['kind'] == 'unread', 'half a degree softens the edge')
    def tilted(a):
        def f(o): o.parent = None; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = bpy.data.objects['toon light'].rotation_quaternion @ Quaternion((1, 0, 0), a)
        return f
    expect(_cast_entry(tilted(.005))[0]['kind'] == 'toon' and _cast_entry(tilted(.05))[0]['kind'] == 'unread', 'a sun 0.3 degrees off is the same, 3 degrees off is not')


@case('look file: suns inside an instanced collection light the scene too')
def _():
    def instanced(keep):
        mat, o = _fresh(); sun = bpy.data.objects['toon light sun']; c = bpy.data.collections.new('suns')
        new = sun if not keep else sun.copy()
        if keep: new.parent = None; new.matrix_world = sun.matrix_world.copy()
        else: bpy.context.scene.collection.objects.unlink(sun); m = sun.matrix_world.copy(); sun.parent = None; sun.matrix_world = m
        c.objects.link(new); e = bpy.data.objects.new('i', None); e.instance_type, e.instance_collection = 'COLLECTION', c; bpy.context.scene.collection.objects.link(e)
        bpy.context.view_layer.update(); return _mats(_look([o])[0])['m']
    one = instanced(False); expect(one['kind'] == 'toon' and 'cast' in one, f'the only sun is in an instance: {one}')
    two = instanced(True); expect(two['kind'] == 'unread' and '2 suns' in two['why'], f'a second sun in an instance: {two}')


@case('look file: a toon material whose name starts with "ink " keeps its outline, and a renamed ink material is still the ink')
def _():
    _lit(); o = ball(material=t.toon('ink bottle', '#203080')); t.ink(o, .05); d, r = _look([o], name='bottle', glb=True)
    expect([x['in_mesh'] for x in d['outlines']] == [False] and not [n for n in r['notes'] if n.severity == 'must fix'], f'{d["outlines"]} {r["notes"]}')
    bpy.data.materials['ink #3a2a35'].name = 'line black'; stem = out('black'); bpy.ops.export_scene.gltf(filepath=stem + '.glb', export_format='GLB', export_apply=True)
    t.look([o], stem + '.look.json'); import look
    got = look.load(stem + '.look.json')['outlines']; expect([x['in_mesh'] for x in got] == [True], f'the shell is in the file: {got}')


def _pictured(alpha_at, mode='STRAIGHT', extension='REPEAT', scale=.85, u_shift=0.0):
    """A square with one toon material and a 32 x 32 picture: alpha 0.5 where alpha_at(column, row), UVs over `scale` of the square."""
    bpy.ops.wm.read_factory_settings(use_empty=True); _lit(); img = bpy.data.images.new('p', 32, 32, alpha=True)
    img.pixels = [c for y in range(32) for x in range(32) for c in (.8, .5, .2, .5 if alpha_at(x, y) else 1.0)]; img.pack(); img.alpha_mode = mode
    mat = t.toon('m', '#cc8833', picture=img); next(n for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE').extension = extension
    bpy.ops.mesh.primitive_plane_add(); o = bpy.context.object; o.data.materials.append(mat)
    for l in o.data.uv_layers[0].uv: l.vector = (l.vector.x * scale + u_shift, l.vector.y * scale)
    return _mats(_look([o])[0])['m']


@case('look file: a see-through part of a picture counts only where the faces use it, and only where Blender darkens it')
def _():
    margin = lambda x, y: x >= 28
    for what, m in (('a clear margin that no face uses', _pictured(margin)), ('channel packed', _pictured(lambda x, y: True, mode='CHANNEL_PACKED')), ('alpha ignored', _pictured(lambda x, y: True, mode='NONE'))):
        expect(m['kind'] == 'toon', f'{what}: refused: {m}')
    for what, m in (('a margin that the faces reach', _pictured(margin, scale=1.0)), ('one texel in the middle of the faces', _pictured(lambda x, y: (x, y) == (13, 9))),
                    ('premultiplied', _pictured(lambda x, y: True, mode='PREMUL')), ('UVs that repeat into it', _pictured(margin, u_shift=-.9))):
        expect(m['kind'] == 'unread' and 'see-through' in m['why'], f'{what}: {m}')


@case('look file: a picture cut off outside the UV square, a tiled picture and a picture wired to other coordinates are unread')
def _():
    m = _pictured(lambda x, y: False, extension='CLIP'); expect(m['kind'] == 'toon', f'Clip with UVs inside the square changes nothing: {m}')
    m = _pictured(lambda x, y: False, extension='CLIP', u_shift=.5); expect(m['kind'] == 'unread' and 'Clip' in m['why'], f'{m}')
    mat, o = _fresh(cast=False); img = bpy.data.images.new('u', 8, 8, tiled=True); o.data.materials[0] = tiled = t.toon('u', '#cc9966', picture=img)
    m = _mats(_look([o])[0])['u']; expect(m['kind'] == 'unread' and 'UDIM' in m['why'], f'{m}')
    import look
    doc = {'asset': {'version': '2.0'}, 'nodes': [{'name': 'ball', 'mesh': 0}], 'meshes': [{'primitives': [{'material': 0}, {'material': 1}]}], 'materials': [{'name': 'u.1001'}, {'name': 'u.1002'}]}
    with open(out('udim.gltf'), 'w') as f: json.dump(doc, f)
    d = look.build([o], out('udim.gltf')); expect(sorted(e['name'] for e in d['materials']) == ['u.1001', 'u.1002'] and {e['kind'] for e in d['materials']} == {'unread'}, f'the tiles of one material: {d["materials"]}')
    mat, o = _fresh(cast=False); img = bpy.data.images.new('p', 8, 8); o.data.materials[0] = wired = t.toon('w', '#cc9966', picture=img)
    nt = wired.node_tree; tex = next(n for n in nt.nodes if n.type == 'TEX_IMAGE'); nt.links.new(nt.nodes.new('ShaderNodeNewGeometry').outputs['Position'], tex.inputs[0])
    m = _mats(_look([o])[0])['w']; expect(m['kind'] == 'unread' and 'plain picture' in m['why'], f'{m}')


def _cube_line(after=None, setting=None):
    bpy.ops.wm.read_factory_settings(use_empty=True); _lit(); bpy.ops.mesh.primitive_cube_add(); o = bpy.context.object; o.data.materials.append(t.toon('m', '#ffe0cc'))
    m = t.ink(o, .1); setting and setting(m); after and after(o); return o


@case('look file: a line that a later modifier or a setting of the modifier reshapes is measured')
def _():
    def width(o, glb=False): return _look([o], name='cube', glb=glb)[0]['outlines'][0]['width_m']
    near(width(_cube_line()), .1, 1e-5, 'as toon.ink makes it')
    sub = lambda o: setattr(o.modifiers.new('s', 'SUBSURF'), 'levels', 2)
    got = width(_cube_line(after=sub)); expect(.03 < got < .07, f'under a Subdivision the line is about half: {got}')
    got = width(_cube_line(setting=lambda m: setattr(m, 'use_even_offset', True))); near(got, .1732, .002, 'even offset at a cube corner')
    near(width(_cube_line(setting=lambda m: setattr(m, 'thickness_clamp', 2.0))), .1, .002, 'a clamp that does not bite')
    o = _cube_line(after=sub); stem = out('subline'); bpy.ops.export_scene.gltf(filepath=stem + '.glb', export_format='GLB', export_apply=True); t.look([o], stem + '.look.json')
    import look
    line = look.load(stem + '.look.json')['outlines'][0]; expect(line['in_mesh'] and .03 < line['width_m'] < .07, f'{line}')


@case('look file: a shell thinned by hand is listed as tapered, whatever was noted when it was made')
def _():
    _lit(); o = ball(material=t.toon('m', '#ffe0cc')); t.ink_mesh(o, .04)
    mesh = o.data; slot = next(i for i, m in enumerate(mesh.materials) if m.name.startswith('ink'))
    for i in {v for p in mesh.polygons if p.material_index == slot for v in p.vertices}:
        v = mesh.vertices[i]
        if v.co.z > .2: v.co *= 1 - .035 / v.co.length
    d, _ = _look([o]); expect('tapered_lines' in d['outlines'][0]['not_carried'], f'{d["outlines"]}')


@case('look file: outlines of objects that were not passed, and modifiers the .glb may not hold, are named')
def _():
    _lit(); mat = t.toon('m', '#ffe0cc'); a = ball(name='fish', material=mat); b = ball(name='fin', material=mat, at=(3, 0, 0)); c = ball(name='weed', material=mat, at=(6, 0, 0)); t.ink(b, .02)
    stem = out('two'); bpy.ops.export_scene.gltf(filepath=stem + '.glb', export_format='GLB'); import look
    d = look.build([a], stem + '.glb'); expect('fin' in _found(d) and 'weed' not in _found(d), f'{d["findings"]}')
    mat, o = _fresh(cast=False); o.modifiers.new('still', 'SUBSURF').levels = 0; d = _look([o], name='mods', glb=True)[0]; expect(d['findings'] == [], f'a modifier that changes nothing: {d["findings"]}')
    o.modifiers.new('smoother', 'SUBSURF').levels = 1; d = _look([o], name='mods', glb=True)[0]; expect('smoother' in _found(d), f'{d["findings"]}')
    stem = out('applied_mods'); bpy.ops.export_scene.gltf(filepath=stem + '.glb', export_format='GLB', export_apply=True)
    d = look.build([o], stem + '.glb'); expect('smoother' not in _found(d), f'the export applied it: {d["findings"]}')
    mat, o = _fresh(cast=False); m = o.modifiers.new('turn', 'NORMAL_EDIT'); m.mix_factor = .5
    d = _look([o])[0]; expect('turn' in _found(d), f'a modifier that only turns normals: {d["findings"]}')


@case('look file: a toon material wired in a loop is unread, and nothing recurses without end')
def _():
    _lit(); mat = t.toon('m', '#ffe0cc'); o = ball(material=mat); nt = mat.node_tree
    a, b = nt.nodes.new('ShaderNodeVectorMath'), nt.nodes.new('ShaderNodeVectorMath'); nt.links.new(a.outputs[0], b.inputs[0]); nt.links.new(b.outputs[0], a.inputs[0])
    em = next(n for n in nt.nodes if n.type == 'EMISSION'); nt.links.new(a.outputs[0], em.inputs['Color'])
    import look
    expect(look.drawn([o]) in (True, False), 'drawn() answers'); m = _mats(_look([o])[0])['m']; expect(m['kind'] in ('unread', 'file'), f'{m}')


@case('look file: an instance keeps its place and uneven scale, and a node written as a matrix is read')
def _():
    _lit(); o = ball(name='Ball', material=t.toon('m', '#ffe0cc')); t.ink(o, .05); c = bpy.data.collections.new('grp'); c.objects.link(o); bpy.context.scene.collection.objects.unlink(o)
    e = bpy.data.objects.new('inst', None); e.instance_type, e.instance_collection = 'COLLECTION', c; bpy.context.scene.collection.objects.link(e); e.scale = (1, 2, 3); e.location = (1, 2, 3)
    d = _look([o], name='uneven', glb=True)[0]; line = d['outlines'][0]; near(line['width_m'], .1, 1e-4, 'the mean of 1, 2 and 3'); expect('uneven_scale' in line['not_carried'], f'{line}')
    import look
    doc = look.gltf(out('uneven.glb')); paths = look.node_paths(doc); index = {tuple(p): i for i, p in enumerate(paths)}; i = index[('inst', 'Ball')]
    plain = look._node_world(doc, paths, index, i)
    for n in doc['nodes']:
        if n.get('name') == 'inst':
            n.pop('scale'); n.pop('translation'); n.pop('rotation', None); n['matrix'] = [1, 0, 0, 0, 0, 3, 0, 0, 0, 0, 2, 0, 1, 3, -2, 1]
    got = look._node_world(doc, paths, index, i); expect(np.allclose(got[0], plain[0]) and np.allclose(got[1], plain[1]), f'{got} against {plain}')


@case('look file: a hidden ink modifier, a group turned the other way, a muted driver and track, an animated sun')
def _():
    _lit(); o = ball(material=t.toon('m', '#ffe0cc')); mod = t.ink(o, .04); mod.show_render = False
    expect(_look([o])[0]['outlines'] == [], 'a modifier that does not render draws nothing')
    mod.show_render = True; g = o.vertex_groups.new(name='w')
    for v in o.data.vertices: g.add([v.index], .75, 'REPLACE')
    mod.vertex_group, mod.invert_vertex_group = 'w', True; near(_look([o])[0]['outlines'][0]['width_m'], .01, 1e-5, 'an inverted group')
    mat = o.data.materials[0]; mix = next(n for n in mat.node_tree.nodes if n.type == 'MIX')
    d = mix.inputs[6].driver_add('default_value', 0); d.driver.expression = 'frame / 250'; d.mute = True
    expect('animation' not in _look([o])[0]['not_carried'], 'a muted driver moves nothing'); d.mute = False; expect('animation' in _look([o])[0]['not_carried'], 'a driver')
    mat.node_tree.animation_data.drivers.remove(d); mix.inputs[6].keyframe_insert('default_value', frame=1); ad = mat.node_tree.animation_data
    track = ad.nla_tracks.new(); track.strips.new('s', 1, ad.action); ad.action = None; track.mute = True
    expect('animation' not in _look([o])[0]['not_carried'], 'a muted track moves nothing')
    mat, o = _fresh(); sun = bpy.data.objects['toon light sun']; sun.data.keyframe_insert('energy', frame=1)
    expect('animation' in _look([o])[0]['not_carried'], 'a cast sun with keys')


@case('look file: a deep or rim step that reads another light, and an ink of another strength, are unread or said')
def _():
    for layer, kw in (('deep', {'deep': True}), ('rim', {'rim': .5})):
        mat, o = _fresh(cast=False, **kw); nt = mat.node_tree
        mixes = [n for n in nt.nodes if n.type == 'MIX']
        if layer == 'deep':
            mix = next(n for n in mixes if n.inputs[7].links and n.inputs[7].links[0].from_node.type == 'MIX'); step = mix.inputs[0].links[0].from_node
        else:
            mix = next(n for n in mixes if n.inputs[0].links and n.inputs[0].links[0].from_node.type == 'MATH'); step = mix.inputs[0].links[0].from_node.inputs[0].links[0].from_node.inputs[1].links[0].from_node
        v = nt.nodes.new('ShaderNodeValue'); nt.links.new(v.outputs[0], step.inputs[0])
        m = _mats(_look([o])[0])['m']; expect(m['kind'] == 'unread' and 'light value' in m['why'], f'{layer}: {m}')
    _lit(); o = ball(material=t.toon('n', '#ffe0cc')); t.ink(o, .03)
    next(n for n in bpy.data.materials['ink #3a2a35'].node_tree.nodes if n.type == 'EMISSION').inputs['Strength'].default_value = .5
    lines = _look([o])[0]['outlines']; expect('why' in lines[0], f'an ink at half strength: {lines}')


@case('look file: an instance is as wide in pixels as where it stands, nodes that arrive white are said, and a squashed parent gives no follows')
def _():
    _lit(); o = ball(name='Ball', material=t.toon('m', '#ffe0cc')); t.ink(o, .05); c = bpy.data.collections.new('grp'); c.objects.link(o); bpy.context.scene.collection.objects.unlink(o)
    e = bpy.data.objects.new('inst', None); e.instance_type, e.instance_collection = 'COLLECTION', c; bpy.context.scene.collection.objects.link(e); e.location = (0, 10, 0)
    sc = bpy.context.scene; sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 400, 400, 100
    cam = bpy.data.cameras.new('cam'); cam.angle = math.pi / 2; k = bpy.data.objects.new('cam', cam); sc.collection.objects.link(k); k.location = (0, -10, 0); k.rotation_euler = (math.pi / 2, 0, 0); sc.camera = k
    near(_look([o], name='far', glb=True)[0]['outlines'][0]['width_px'], .05 * 200 / 20, .01, 'an instance 20 m off')

    _lit(); glow = bpy.data.materials.new('glow'); glow.use_nodes = True; nt = glow.node_tree; facing = nt.nodes.new('ShaderNodeLayerWeight')         # no exporter can write a value that depends on the eye
    nt.links.new(facing.outputs['Facing'], nt.nodes['Principled BSDF'].inputs['Base Color'])
    m = _mats(_look([ball(material=glow)], name='white', glb=True)[0])['glow']; expect(m['kind'] == 'file' and 'plain white' in m.get('why', ''), f'{m}')

    _lit(); o = ball(material=t.toon('m', '#ffe0cc')); p = bpy.data.objects.new('squash', None); bpy.context.scene.collection.objects.link(p); bpy.data.objects['toon light'].parent = p
    d = _look([o], name='sq', glb=True)[0]; expect(d['lights']['toon light']['follows'] == ['squash'], f'{d["lights"]}')
    p.scale = (1, 2, 1); bpy.context.view_layer.update(); d = _look([o], name='sq', glb=True)[0]
    expect(d['lights']['toon light']['follows'] is None and 'light_follows' in d['not_carried'], f'{d["lights"]}')


def _rebuilt(objs, stored_normal=False, edit=None):
    """Render these, then rebuild every material from the look file alone (tests/look_rebuild.py) and render again: the share of the figure's
    pixels that differ by more than 8 of 255."""
    import look_rebuild
    d, _ = _look(objs, name='rebuild', glb=True); edit and edit(d)
    sc = bpy.context.scene
    def shot(n):
        sc.render.filepath = out(n + '.png'); bpy.ops.render.render(write_still=True); return pixels(sc.render.filepath)
    a = shot('original'); look_rebuild.apply(d, stored_normal); b_ = shot('rebuilt')
    on = (a[..., 3] > .5) | (b_[..., 3] > .5)
    return float((np.abs(a - b_).max(-1)[on] > 8.5 / 255).mean())


def _stage(cast=False):
    bpy.ops.wm.read_factory_settings(use_empty=True); _lit(cast=cast)
    sc = bpy.context.scene; sc.render.film_transparent = True; sc.render.image_settings.color_mode = 'RGBA'; sc.eevee.taa_render_samples = 16
    cam = bpy.data.cameras.new('cam'); cam.type = 'ORTHO'; cam.ortho_scale = 2.6; c = bpy.data.objects.new('cam', cam); sc.collection.objects.link(c)
    c.location = (0, -6, 0); c.rotation_euler = (math.pi / 2, 0, 0); sc.camera = c


def _smooth(o):
    o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons)); return o


@case('look file: a toon ball rebuilt from the file alone looks as it did', needs='eevee', slow=True)
def _():
    _stage(); o = _smooth(ball(radius=1, material=t.toon('full', '#e2574c', deep=True, shine=.5, rim=.5, fade=('#aaccee', -1, 1))))
    share = _rebuilt([o]); metric('look file: rebuilt ball, pixels that differ', share, 'lower'); expect(share < .005, f'{share:.2%} of the ball differs')
    def run(edit):                                           # every part of the formula, left out one at a time
        _stage(); return _rebuilt([_smooth(ball(radius=1, material=t.toon('full', '#e2574c', deep=True, shine=.5, rim=.5, fade=('#aaccee', -1, 1))))], edit=edit)
    def without(key): return lambda d: d['materials'][0].pop(key)
    def moved(key, by): return lambda d: d['materials'][0].__setitem__(key, by(d['materials'][0][key]))
    seen = {what: run(edit) for what, edit in (('rim', without('rim')), ('highlight', without('highlight')), ('deep', without('deep')), ('fade', without('fade')), ('base', moved('base', lambda v: '#c04030')),
                                             ('shadow', moved('shadow', lambda v: '#402020')), ('at', moved('at', lambda v: v + .08)), ('soft', moved('soft', lambda v: .25)))}
    expect(all(x > .007 for x in seen.values()), f'the comparison does not see each part left out: { {k: f"{v:.2%}" for k, v in seen.items()} }')


@case('look file: cast=True moves the shadow edge of the object itself, and the file\'s cast edge rebuilds it', needs='eevee', slow=True)
def _():
    def run(edit=None):
        _stage(cast=True); bpy.context.scene.world = None
        return _rebuilt([_smooth(ball(radius=1, material=t.toon('c', '#ffe0cc', shadow='#802040', cast=True, at=-.3)))], edit=edit)
    share = run(); expect(share < .005, f'{share:.2%} differs')
    def without(d): del d['materials'][0]['cast']
    share = run(without); expect(share > .02, f'without the cast edge the rebuild should differ, and {share:.2%} does')


@case('look file: looking into an open bowl, the normal of a back face is the stored one negated', needs='eevee', slow=True)
def _():
    def run(stored):
        _stage(); o = _smooth(ball(radius=1, material=t.toon('in', '#70b060', rim=.6, shine=.5)))
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().y < -.1], context='FACES'); bm.to_mesh(o.data); bm.free()
        return _rebuilt([o], stored_normal=stored)
    share = run(False); expect(share < .005, f'{share:.2%} differs')
    share = run(True); expect(share > .1, f'with the normal as stored the inside should be wrong, and {share:.2%} differs')


main()
