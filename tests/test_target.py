"""What a character is built for (drawn, game or film): written by hero, printed on every sheet, reported when it is missing, and the two
mixes figure_check refuses to pass in silence: edited normals that snap under a sun that moves, and a fan of triangles at the mouth.
"""
SECONDS = 150
import bpy, bmesh, math
from mathutils import Matrix, Vector
from harness import case, expect, flagged, main, use, out
use('blender-modeling', 'blender-textures', 'blender-cel-shading', 'blender-character-modeling', 'blender-art-director')
import build as b, figure as f, figure_check as fc, toon as t, finding, hero, review


def head(name='head'):
    o = f.Head(size=.24).mesh; o.name = name; return o


def eyes():
    """Two small balls where the eyes are: by their names the head is a character's."""
    got = []
    for x, n in ((.04, 'eye.L'), (-.04, 'eye.R')):
        o = b.box(n, (.03, .01, .02)); o.location = (x, -.11, .10); got.append(o)
    return got


def own_normals(o):
    bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update(); n = [v.normal.copy() for v in bm.verts]; bm.free(); return n


def flat_front(o, planes=False):
    """The front of the face drawn for one light: all of it straight ahead, or in two flat planes."""
    o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons)); n = own_normals(o)
    def turned(v, k):
        if k.y >= -.25: return k
        return Vector((math.copysign(.5, v.co.x), -.866, 0)) if planes else Vector((0, -1, 0))
    o.data.normals_split_custom_set_from_vertices([turned(v, n[v.index]).normalized() for v in o.data.vertices]); return o


def snaps(notes): return flagged(notes, 'snap on and off')
def aside(notes): return flagged(notes, 'more than 75 degrees')
def untargeted(notes): return flagged(notes, 'no target stated')


def shade(o, target='game'): return fc.face_shade([o], target, quiet=True)


def monkey():
    bpy.ops.mesh.primitive_monkey_add(size=.24); o = bpy.context.object
    o.modifiers.new('s', 'SUBSURF').levels = 2; bpy.ops.object.modifier_apply(modifier='s'); o.name = 'head'; return o


def crate():
    o = b.box('crate', (1, 1, 1), round=.05); o.data.materials.append(bpy.data.materials.new('wood')); return o


@case('fault: edited normals that snap on and off are a should fix for the game target, and a note with none stated')
def _():
    for planes in (False, True):
        o = flat_front(head(f'head {planes}'), planes); got = shade(o)
        expect(snaps(got) and got[0].severity == 'should fix' and got[0].object == o.name, f'planes={planes}: {got}')
    o = flat_front(head()); got = shade(o, None); expect(snaps(got) and got[0].severity == 'note' and flagged(got, 'no target is stated'), f'with none stated: {got}')
    expect(not shade(o, 'drawn') and not shade(o, 'film'), 'a face drawn for one light was reported for a target that chooses its light')
    try: fc.face_shade([o], 'anime', quiet=True); expect(False, 'a target that does not exist was taken')
    except ValueError: pass


@case('round normals are no fault: a ball or an egg on a head, through a glTF file, and hard edges from another program')
def _():
    for k, edit in enumerate((lambda o: None, lambda o: t.round_normals(o), lambda o: t.round_normals(o, amount=.45), lambda o: t.round_normals(o, squash=(1, 1, 1.4)))):
        o = head(f'head{k}'); o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons)); edit(o); expect(not shade(o), f'edit {k}: {shade(o)}')
    o = t.round_normals(head('face')); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = .05; bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='d')
    o.data.set_sharp_from_angle(angle=math.radians(30)); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); p = out('face.glb'); bpy.ops.export_scene.gltf(filepath=p, use_selection=True)
    bpy.data.objects.remove(o); bpy.ops.import_scene.gltf(filepath=p); got = [x for x in bpy.context.scene.objects if x.type == 'MESH' and 'face' in x.name]
    expect(got and got[0].data.has_custom_normals and not shade(got[0]), f'{got} {[shade(x) for x in got]}')


@case('edited normals are read as the object renders: from a modifier, on a turned object, and beside an outline')
def _():
    o = head(); donor = flat_front(head('donor')); donor.hide_render = True
    m = o.modifiers.new('normals', 'DATA_TRANSFER'); m.object = donor; m.use_loop_data = True; m.data_types_loops = {'CUSTOM_NORMAL'}; m.loop_mapping = 'TOPOLOGY'
    expect(not o.data.has_custom_normals and snaps(shade(o)), f'normals brought by a modifier: {shade(o)}')
    o = flat_front(head('turned head')); o.data.transform(Matrix.Rotation(math.radians(90), 4, 'X')); o.rotation_euler = (math.radians(-90), 0, 0)      # Y up in the mesh, stood up by the object
    bpy.context.view_layer.update(); expect(snaps(shade(o)), f'turned: {shade(o)}')
    o = t.round_normals(head('inked head')); o.data.materials.append(bpy.data.materials.new('skin')); t.ink_mesh(o, .003); expect(not shade(o), f'an outline in the mesh: {shade(o)}')


@case('fault: a small drawn patch on a round face is found')
def _():
    o = t.round_normals(head()); n = own_normals(o); per = [None] * len(o.data.vertices)
    for l, c in zip(o.data.loops, [c.vector.copy() for c in o.data.corner_normals]): per[l.vertex_index] = c
    for i in sorted(range(len(n)), key=lambda i: n[i].y)[:int(.22 * sum(k.y < -.25 for k in n))]: per[i] = Vector((0, -1, 0))
    o.data.normals_split_custom_set_from_vertices(per); expect(snaps(shade(o)), f'a fifth of the front straight ahead: {shade(o)}')
    o = flat_front(head('turned away')); o.data.transform(Matrix.Rotation(math.pi, 4, 'Z')); expect(snaps(shade(o)), f'a head that looks away: {shade(o)}')


def applied(o):
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
    return o


def smooth(o, on=True): o.data.polygons.foreach_set('use_smooth', [on] * len(o.data.polygons)); return o


def weighted(o): o.modifiers.new('w', 'WEIGHTED_NORMAL').weight = 100; return o


def through_gltf(o):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); p = out('quiet.glb'); bpy.ops.export_scene.gltf(filepath=p, use_selection=True)
    bpy.data.objects.remove(o); bpy.ops.import_scene.gltf(filepath=p); return bpy.context.selected_objects[0]


def worn(o, wide, high):
    p = b.box('plate', (wide, .006, high)); p.location = (0, -.125, .12); bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); p.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.join(); return o


@case('low-poly and box shaped heads, weighted normals, glasses and a mask hear nothing')
def _():
    def box(bevel, seg=3): return applied(b.box('head', (.24, .22, .24), round=bevel, segments=seg))
    def ball(n): bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=n, radius=.12); o = bpy.context.object; o.name = 'head'; return o
    made = [('flat low-poly through glTF', lambda: through_gltf(smooth(ball(2), False))), ('weighted low-poly', lambda: weighted(smooth(ball(2))))]
    for bevel, seg in ((.005, 3), (.02, 3), (.045, 2), (.06, 3)):
        made += [(f'box {bevel} {seg}', lambda bevel=bevel, seg=seg: weighted(smooth(box(bevel, seg)))),
                 (f'box {bevel} {seg} through glTF', lambda bevel=bevel, seg=seg: through_gltf(weighted(smooth(box(bevel, seg))))),
                 (f'flat box {bevel} through glTF', lambda bevel=bevel, seg=seg: through_gltf(smooth(box(bevel, seg), False)))]
    for what, wide, high in (('glasses', .16, .05), ('mask', .18, .14)):
        made += [(f'{what}, then round', lambda w=wide, h=high: t.round_normals(worn(smooth(head()), w, h))),
                 (f'{what} on a round head', lambda w=wide, h=high: worn(t.round_normals(head()), w, h)),
                 (f'{what}, weighted', lambda w=wide, h=high: weighted(worn(smooth(head()), w, h)))]
    for name, make in made:
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
        got = shade(make()); expect(not got, f'{name}: {got}')


@case('fault: a ball over ears that stick out is a note, and a head without such parts hears nothing')
def _():
    o = t.round_normals(monkey()); got = shade(o); expect(aside(got) and not snaps(got) and got[0].severity == 'note', f'{got}')
    o = t.round_normals(head('head2')); expect(not aside(shade(o)), f'{shade(o)}')


def fan(o, z=(.10, .36), x=.16):
    """A mouth made by hand as a fan: the faces round the mouth become one, and it is poked."""
    bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update(); s = .24
    gone = [q for q in bm.faces if z[0] * s < q.calc_center_median().z < z[1] * s and abs(q.calc_center_median().x) < x * s and q.calc_center_median().y < 0]
    one = bmesh.ops.dissolve_faces(bm, faces=gone)['region']; bmesh.ops.poke(bm, faces=one); bm.to_mesh(o.data); bm.free(); o.data.update(); return o


@case('fault: a fan of triangles at the mouth with the mesh\'s own normals is reported, and with edited ones it is not')
def _():
    o = fan(head()); got = fc.mouth_fan([o], quiet=True); expect(flagged(got, 'meet at one point at the mouth', 'not edited') and got[0].severity == 'should fix', f'{got}')
    t.round_normals(o); expect(not fc.mouth_fan([o], quiet=True), 'a fan with edited normals was reported')
    o = fan(head('head2')); o.data.normals_split_custom_set_from_vertices([v.normal.copy() for v in o.data.vertices]); expect(o.data.has_custom_normals and fc.mouth_fan([o], quiet=True), 'custom normals that are the mesh\'s own were taken for an edit')


@case('sound heads have no mouth fan: triangulated, decimated, remeshed, and many triangles on the forehead')
def _():
    def tri(o):
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.to_mesh(o.data); bm.free(); return o
    def apply(o, kind, **k):
        m = o.modifiers.new('m', kind); [setattr(m, n, v) for n, v in k.items()]; bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier=m.name); return o
    for name, o in (('triangulated', tri(head('head a'))), ('decimated', apply(head('head b'), 'DECIMATE', ratio=.1)), ('remeshed', tri(apply(head('head c'), 'REMESH', mode='VOXEL', voxel_size=.008))),
                    ('hand made', tri(monkey()))):
        expect(not fc.mouth_fan([o], quiet=True), f'{name}: {fc.mouth_fan([o], quiet=True)}')
    o = fan(head('head d'), z=(.55, .80), x=.25); expect(not fc.mouth_fan([o], quiet=True), 'a fan on the forehead was taken for a mouth')


@case('figure_check.check looks at the face parts with the target written on them, and at no other object')
def _():
    body = f.body(1.2, 5); h = f.Head(size=body.head_size, at=body.head_at).mesh; h.name = 'head'; flat_front(h); ball = flat_front(head('crate'))
    said = lambda **k: fc.check(body, parts=[h, ball], quiet=True, **k)
    got = said(); expect(snaps(got) and not flagged([x for x in got if x.object == 'crate'], 'snap'), f'{[x for x in got if x.check == "figure_check.face_shade"]}')
    h['hero target'] = 'drawn'; expect(not snaps(said()), 'the written target was not read'); expect(snaps(said(target='game')), 'target= does not override')
    ball['hero target'] = 'drawn'; del h['hero target']; h.name = 'thing'; expect(snaps(fc.check(body, parts=[h], kinds={'face': [h]}, quiet=True)), 'kinds= does not name a face')


@case('fault: a character with no target stated is reported, not guessed; props and a hammer hear nothing')
def _():
    h = head(); h.data.materials.append(bpy.data.materials.new('skin')); parts = [h, *eyes()]; hero.mark(parts, 'pbr_ultra')
    got = [x for x in hero.check(parts, quiet=True) if untargeted([x])]; expect(len(got) == 1 and got[0].severity == 'should fix', f'{got}')
    expect(all('hero target' not in o for o in parts), 'a target was filled in')
    expect(not untargeted(hero.check(parts, target='film', quiet=True)), 'target= of check was not heard'); hero.mark(parts, 'pbr_ultra', target='game'); expect(not untargeted(hero.check(parts, quiet=True)), 'the mark was not heard')
    hero.mark([parts[1]], 'pbr_ultra', asset=h.name, target='film'); expect(flagged(hero.check(parts, quiet=True), 'different targets'), 'two targets on one asset passed')
    hero.mark(parts, None); expect(not any('hero target' in o for o in parts), 'the target stayed after the mark was taken off')
    prop = crate(); hammer = b.box('hammer head', (.2, .1, .1), round=.01); hammer.data.materials.append(bpy.data.materials.new('iron'))
    for o in (prop, hammer):
        hero.mark([o], 'pbr_ultra'); expect(not untargeted(hero.check([o], quiet=True)), f'{o.name} was asked for a target')
    try: hero.mark([prop], 'pbr_ultra', target='anime'); expect(False, 'a target that does not exist was taken')
    except ValueError: pass


@case('hero.check of a character without figure= still looks at its face')
def _():
    h = flat_front(head()); h.data.materials.append(bpy.data.materials.new('skin')); parts = [h, *eyes()]; hero.mark(parts, 'pbr_ultra', target='game')
    expect(snaps(hero.check(parts, quiet=True)), f'{hero.check(parts, quiet=True)}'); hero.mark(parts, 'pbr_ultra', target='drawn'); expect(not snaps(hero.check(parts, quiet=True)), 'a drawn face was held to the game')


@case('hero.build writes the target on the light parts, and reports a character without one', slow=True)
def _():
    def made():
        h = head(f'head'); h.data.materials.append(bpy.data.materials.new('skin')); e = eyes()
        for o in e: o.data.materials.append(bpy.data.materials.new('eye'))
        return [h, *e]
    more = dict(faces=800, size=32, ao_samples=2, quiet=True)
    parts = made(); r = hero.build(parts, out('aim/a'), **more); expect(untargeted(r['notes']) and not any('hero target' in o for o in r['parts']), f'{r["notes"]}')
    r = hero.build(parts, out('aim/a'), target='film', **more); expect(not untargeted(r['notes']) and all(o['hero target'] == 'film' for o in r['parts']) and not any('hero target' in p for p in parts), f'{r["notes"]}')
    hero.mark(parts, 'pbr_ultra', target='drawn'); r = hero.build(parts, out('aim/a'), **more); expect(all(o.get('hero target') == 'drawn' for o in r['parts']), 'the target of the parts did not go over')
    r = hero.build([crate()], out('aim/b'), **more); expect(not untargeted(r['notes']), 'a crate was asked for a target')


@case('every review sheet prints the target: stated, not stated for a character, nothing for a prop', slow=True)
def _():
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 1; sc.render.resolution_x = sc.render.resolution_y = 64
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); cam.location = (0, -2, .15); cam.rotation_euler = (math.pi / 2, 0, 0); sc.camera = cam
    prop = crate(); prop.location = (1, 0, 0)
    words = lambda: ' | '.join(finding._in_words(finding.stamp()))
    expect('target' not in finding.stamp() and 'target' not in words(), f'a prop: {words()}')
    h = head(); parts = [h, *eyes()]; expect('target: not stated' in words(), words())
    hero.mark(parts, 'pbr_ultra', target='game'); expect('target: game' in words() and 'not stated' not in words(), words())
    for name, make in (('sheet', lambda p: review.sheet(p, subject=parts, cell=64, turns=False, samples=1)), ('views', lambda p: review.views(p, parts, cell=64, names=('front',), samples=1))):
        p = out(f'aim/{name}.png'); make(p); expect(finding.marked(p).get('target') == 'game', f'{name}: {finding.marked(p)}')
    hero.mark(parts, None); bare = finding.stamp(); del bare['target']; finding.mark(p, bare); expect('target' not in finding.marked(p), 'a target that is no longer so stayed in the picture')
    other = [head('head two'), *eyes()]; hero.mark(parts, 'pbr_ultra', target='film'); hero.mark(other, 'pbr_ultra', asset='two')
    expect('target: film, not stated' in words(), f'one stated and one not: {words()}')


main()
