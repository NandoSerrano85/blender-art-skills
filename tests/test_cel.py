"""blender-cel-shading: flat colours come out exactly as chosen, shadows are two clean tones that follow the light, outlines have the width
asked for, and cel_check catches each fault it claims to catch. The pictures need Eevee, which needs a graphics context (see run.py).
"""
import colorsys, math
from harness import case, expect, near, between, metric, flagged, main, use, out, pixels, Skip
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


def _doc(path):
    import json, struct
    with open(path, 'rb') as fh: d = fh.read()
    return json.loads(d[20:20 + struct.unpack('<I', d[12:16])[0]])


def _keyed_ball(name='ball'):
    """A ball with a toon colour and one shape key that makes it larger."""
    o = ball(name=name, material=t.toon('red', '#e2574c')); o.shape_key_add(name='Basis'); k = o.shape_key_add(name='big'); k.value = 0
    for v in o.data.vertices: k.data[v.index].co = v.co * 1.3
    return o, k


@case('leaving Blender: a cel, a flat and an ink material are each told what a file holds of them, and none is told to bake')
def _():
    use('blender-textures'); import material_check as mc, procedural as pr
    o = ball(material=t.toon('skin', '#ffe0cc', shadow='#f0a9a3')); t.ink(o, .02)
    kinds = {'skin': 'toon', 'ink #3a2a35': 'ink'}
    mats = {'cast': t.toon('cast', '#ffe0cc', cast=True, rim=.5), 'brush': t.toon('brush', '#7fb069', texture='brush', deep=True, shine=.4), 'band': t.toon('band', '#5b3a29', band=(.3, .1, '#f1d7a8'), paint='shade')}
    for m in (*o.data.materials, *mats.values()):
        want = kinds.get(m.name, 'toon'); expect(mc.drawn(m) == want, f'{m.name} is read as {mc.drawn(m)}, not {want}')
        expect(not mc.material_notes(m), f'{m.name} is reported when nothing is being exported: {mc.material_notes(m)}')
        notes = mc.material_notes(m, export=True)
        expect(len(notes) == 1 and not flagged(notes, 'bake to pictures first'), f'{m.name} bound for a file: {notes}')
        if want == 'toon': expect(flagged(notes, 'cel material', 'do not bake', 'rendered frames'), f'{m.name}: {notes}')
        else: expect(flagged(notes, 'ink line', 'ink_mesh'), f'{m.name}: {notes}')
    said = mc.material_notes(o.data.materials[0], export=True)[0]
    expect('#ffe0cc' in said and '#f0a9a3' in said, f'the note should name the two colours to rebuild the look from: {said}')
    worked = mc.material_notes(mats['cast'], export=True)[0]; expect('#ffe0cc' in worked and t.shadow_of('#ffe0cc') in worked, f'a shadow colour that was worked out is named too: {worked}')
    hand = bpy.data.materials.new('hand made'); hand.use_nodes = True; nt = hand.node_tree; nt.nodes.clear()      # the toon material of most tutorials: diffuse, Shader to RGB, a stepped ramp
    d, s2, r, o2 = (nt.nodes.new('ShaderNode' + k) for k in ('BsdfDiffuse', 'ShaderToRGB', 'ValToRGB', 'OutputMaterial')); nt.links.new(d.outputs[0], s2.inputs[0]); nt.links.new(s2.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], o2.inputs[0])
    expect(mc.drawn(hand) == 'toon' and flagged(mc.material_notes(hand, export=True), 'cel material', 'do not bake'), f'a hand-made toon material: {mc.drawn(hand)}, {mc.material_notes(hand, export=True)}')
    red = t.flat('red', '#e2574c'); lamp = t.flat('lamp', '#ffffff', 8)
    expect(mc.drawn(red) == 'flat' and flagged(mc.material_notes(red, export=True), 'unlit'), f'a flat colour bound for a file: {mc.material_notes(red, export=True)}')
    expect(mc.drawn(lamp) is None and not mc.material_notes(lamp, export=True), f'a lamp is meant to glow: {mc.material_notes(lamp, export=True)}')
    plain = bpy.data.materials.new('plain'); plain.use_nodes = True
    expect(cc.leaving([ball(name='plain ball', material=plain)], quiet=True) == [], f'nothing of the kit is on a plain ball: {cc.leaving([bpy.data.objects["plain ball"]], quiet=True)}')
    expect(mc.drawn(plain) is None and not mc.material_notes(plain, export=True), 'an ordinary material was taken for a drawn one')
    wood = pr.wood('oak'); expect(mc.drawn(wood) is None and flagged(mc.material_notes(wood, export=True), 'bake to pictures first'), 'a procedural material must still be told to bake')
    said = cc.leaving([o], quiet=True); expect(len(said) == 2 and flagged(said, 'skin: the file holds none of its tones', '#ffe0cc', '#f0a9a3', 'do not bake') and flagged(said, 'ball: its outline is a modifier', 'unless modifiers are applied', 'ink_mesh'), f'the cel kit\'s own word on what leaves Blender: {said}')
    rows = dict(mc.check([o], quiet=True, export=True)); expect(flagged(rows.get('skin', []), 'cel material') and flagged(rows.get('ink #3a2a35', []), 'ink line'), f'the check on the object: {rows}')


@case('leaving Blender: what a .glb holds of a cel piece (white glow, no modifier outline, or no shape keys), read back from the file', slow=True)
def _():
    if not hasattr(bpy.ops.export_scene, 'gltf'): raise Skip('needs the glTF exporter (the add-on io_scene_gltf2)')
    use('blender-character-animation', 'blender-textures'); import rig_check as rc, procedural as pr
    o, k = _keyed_ball(); t.ink(o, .02); flat = ball(name='flat', material=t.flat('flat red', '#e2574c'), at=(2, 0, 0)); oak = ball(name='oak', material=pr.wood('oak'), at=(4, 0, 0))
    lamp = ball(name='lamp', material=t.flat('lamp', '#ffffff', 8), at=(6, 0, 0)); t.light((-.5, -.6, .6), cast=True)
    area = bpy.data.objects.new('area', bpy.data.lights.new('area', 'AREA')); bpy.context.scene.collection.objects.link(area)
    said = cc.leaving(quiet=True)
    expect(flagged(said, 'red: the file holds none') and flagged(said, 'flat red: a flat colour arrives as a glow') and flagged(said, 'area lights are not written') and not any(n.startswith(('lamp', 'oak')) for n in said), f'{said}')
    expect(flagged(said, 'ball: its outline is a modifier', 'throws the shape keys away', 'shape keys and all'), f'an outline on a mesh with shape keys: {said}')
    path = out('cel_default.glb'); bpy.ops.export_scene.gltf(filepath=path, export_lights=True); r = rc.gltf_report(path); d = _doc(path)
    expect(r['materials'] == {'red': 'white glow', 'flat red': 'glow', 'oak': 'blank', 'lamp': 'glow'}, f'how the materials arrive: {r["materials"]}')
    expect(flagged(r['notes'], 'red arrives as a plain white glow', 'do not bake') and flagged(r['notes'], 'oak arrives plain white', 'bake_set'), f'{r["notes"]}')
    expect(not any('lamp' in n or 'flat red' in n for n in r['notes']), f'a lamp and a flat colour are not faults: {r["notes"]}')
    expect(d['materials'][0].get('emissiveFactor') == [1, 1, 1] and max(d['materials'][0]['pbrMetallicRoughness']['baseColorFactor'][:3]) == 0, f'the cel material in the file: {d["materials"][0]}')
    mesh = next(m for m in d['meshes'] if len(m['primitives'][0].get('targets', [])) == 1)
    expect(len(mesh['primitives']) == 1 and r['shape_keys'] == 1, f'with the exporter as it comes, the shape key is kept and the outline shell is not written: {[len(m["primitives"]) for m in d["meshes"]]}')
    lights = d.get('extensions', {}).get('KHR_lights_punctual', {}).get('lights', [])
    expect([l['type'] for l in lights] == ['directional'], f'the area light is not written, the sun is: {lights}')
    between(lights[0]['intensity'], 60000, 75000, 'intensity in the file of the kit\'s sun of strength 100')
    path = out('cel_applied.glb'); bpy.ops.export_scene.gltf(filepath=path, export_apply=True); r2 = rc.gltf_report(path); d2 = _doc(path)
    expect(max(len(m['primitives']) for m in d2['meshes']) == 2 and r2['shape_keys'] == 0, f'with modifiers applied the shell is written and the shape key is gone: {[len(m["primitives"]) for m in d2["meshes"]]}, {r2["shape_keys"]} keys')
    shell = t.ink_mesh(o, .02); expect(not flagged(cc.leaving(quiet=True), 'outline is a modifier'), f'the outline is a mesh now: {cc.leaving(quiet=True)}'); path = out('cel_ink_mesh.glb'); bpy.ops.export_scene.gltf(filepath=path); r3 = rc.gltf_report(path); d3 = _doc(path)
    keyed = [m for m in d3['meshes'] if len(m['primitives'][0].get('targets', [])) == 1]
    expect(len(keyed) == 2, f'the ball and its outline mesh should both arrive with the shape key: {[(m["name"], len(m["primitives"][0].get("targets", []))) for m in d3["meshes"]]}')
    ink = next(m for m in d3['materials'] if m['name'].startswith('ink')); expect(not ink.get('doubleSided'), f'the outline must arrive one-sided, or it covers the ball: {ink}')
    expect(r3['materials'].get(ink['name']) == 'glow' and r3['required'] == [], f'{r3["materials"]}, required {r3["required"]}')


@case('the outline as a mesh of its own: inside out, with the groups and shape keys of the object, and it replaces the modifier')
def _():
    o, k = _keyed_ball(); g = o.vertex_groups.new(name='half'); g.add([v.index for v in o.data.vertices if v.co.z > 0], 1.0, 'REPLACE'); t.ink(o, .02)
    shell = t.ink_mesh(o, .05); dg = bpy.context.evaluated_depsgraph_get()
    expect(shell.name == 'ball ink' and not o.modifiers.get('ink'), f'{shell.name}; the modifier line is still there: {bool(o.modifiers.get("ink"))}')
    expect([m.name for m in shell.data.materials] == ['ink #3a2a35'] and shell.data.materials[0].use_backface_culling, f'{[m.name for m in shell.data.materials]}')
    expect(shell.vertex_groups.get('half') is not None and len(shell.data.shape_keys.key_blocks) == 2, 'the groups or the shape keys did not come along')
    for i in (0, len(o.data.polygons) // 2):
        expect(o.data.polygons[i].normal.dot(shell.data.polygons[i].normal) < -.9, 'the shell is not turned inside out')
    out_by = [(shell.data.vertices[i].co - o.data.vertices[i].co).length for i in range(len(o.data.vertices))]
    between(min(out_by), .049, .051, 'thinnest outline of the shell at rest'); between(max(out_by), .049, .051, 'thickest outline of the shell at rest')
    big = shell.data.shape_keys.key_blocks['big'].data; grown = [(big[i].co - o.data.shape_keys.key_blocks['big'].data[i].co).length for i in range(len(o.data.vertices))]
    between(min(grown), .049, .051, 'thinnest outline of the shell with the shape key on')
    k.value = 1; bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    near(shell.evaluated_get(dg).data.shape_keys.key_blocks['big'].value, 1.0, 1e-4, 'the shell\'s shape key when the object\'s is set to 1')
    part = t.ink_mesh(_keyed_ball('other')[0], .05, group='nothing here')
    thin = t.ink_mesh(o, .05, group='half'); top = max(range(len(o.data.vertices)), key=lambda i: o.data.vertices[i].co.z); low = min(range(len(o.data.vertices)), key=lambda i: o.data.vertices[i].co.z)
    near((thin.data.vertices[top].co - o.data.vertices[top].co).length, .05, .001, 'outline where the width group is 1'); near((thin.data.vertices[low].co - o.data.vertices[low].co).length, 0, 1e-6, 'outline where the width group is 0')
    try: t.ink_mesh(bpy.data.objects[t.LIGHT] if t.LIGHT in bpy.data.objects else t.light((0, 0, 1)), .01); expect(False, 'an outline mesh of something that is not a mesh was accepted')
    except ValueError: pass


@case('the outline as a mesh draws the same line as the modifier, at rest and with a shape key on', needs='eevee', slow=True)
def _():
    def line(real, value):
        from harness import reset
        reset(); o, k = _keyed_ball(); k.value = value; t.light((-.5, -.6, .6))
        shell = t.ink_mesh(o, .04) if real else t.ink(o, .04) and None
        a = render(f'ink_mesh_{int(real)}_{int(value)}', [o, shell] if real else [o], transparent=False, size=(200, 200)); ink = srgb('#3a2a35')      # frame the line too, as the modifier's is
        return int((np.abs(a[..., :3] - ink).max(-1) < .08).sum())
    for value in (0, 1):
        mod, mesh = line(False, value), line(True, value)
        expect(mod > 150, f'the modifier line itself is missing ({mod} pixels)'); expect(abs(mesh - mod) <= .03 * mod, f'shape key {value}: the modifier draws {mod} ink pixels, the mesh {mesh}')
    metric('ink_mesh: ink pixels against the modifier line, shape key on', mesh / mod, unit='x')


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
