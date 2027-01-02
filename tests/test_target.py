"""What a character is built for (drawn, game or film): written by hero, printed on every sheet, reported when it is missing, and the two
mixes figure_check refuses to pass in silence: edited normals that snap under a sun that moves, and a fan of triangles at the mouth.
"""
SECONDS = 300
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
    for other in ('drawn', 'film', None): expect(aside(shade(o, other)), f'{other}: {shade(o, other)}')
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
    body = f.body(1.2, 5); h = f.Head(size=body.head_size, at=body.head_at).mesh; h.name = 'head'; flat_front(h); ball = flat_front(head('crate')); del ball['kit figure']
    said = lambda **k: fc.check(body, parts=[h, ball], quiet=True, **k)
    got = said(); expect(snaps(got) and not flagged([x for x in got if x.object == 'crate'], 'snap'), f'{[x for x in got if x.check == "figure_check.face_shade"]}')
    h['hero target'] = 'drawn'; expect(not snaps(said()), 'the written target was not read'); expect(snaps(said(target='game')), 'target= does not override')
    ball['hero target'] = 'drawn'; del h['hero target'], h['kit figure']; h.name = 'thing'; expect(snaps(fc.check(body, parts=[h], kinds={'face': [h]}, quiet=True)), 'kinds= does not name a face')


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
    r = hero.build(parts, out('aim/a'), target='film', **more); expect(not untargeted(r['notes']) and all(o['hero target'] == 'film' for o in r['parts']) and all(p['hero target'] == 'film' for p in parts), f'{r["notes"]}')
    r = hero.build(parts, out('aim/a'), **more); expect(all(o.get('hero target') == 'film' for o in r['parts']), 'the second build lost the target')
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
    expect('target: head: film, two: not stated' in words(), f'one stated and one not: {words()}')


def bare(o):
    """The kit's head without the kit's word that it is one."""
    del o['kit figure']; return o


def clear():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)


def skinned(o, name='skin'): o.data.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name)); return o


@case('fault: a sound box head is quiet at every size and however finely it is cut, and a small flat face is still found')
def _():
    for size in (.01, .05, .24, 10):
        clear(); o = b.box('head', (size,) * 3); expect(o and not shade(o), f'{size} m: {shade(o)}')
        clear(); o = flat_front(f.Head(size=size).mesh); expect(snaps(shade(o)), f'a flat front on a head of {size} m')
    for cuts in (1, 3):
        clear(); o = applied(b.box('head', (.24,) * 3)); o.data.attributes.remove(o.data.attributes['custom_normal'])
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .1], cuts=cuts, use_grid_fill=True); bm.to_mesh(o.data); bm.free()
        weighted(smooth(o)); expect(not shade(o), f'cut {cuts} times: {shade(o)}')


def turned_share(share, degrees):
    """A ball with this share of its surface turned away from its own normals by so many degrees."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=.12); o = smooth(bpy.context.object); o.name = 'head'; me = o.data
    chosen = sorted(me.polygons, key=lambda p: p.center.z, reverse=True); whole = sum(p.area for p in me.polygons); got = 0; per = [c.vector.copy() for c in me.corner_normals]
    for p in chosen:
        if got >= share * whole: break
        got += p.area
        for i in p.loop_indices: per[i] = Matrix.Rotation(math.radians(degrees), 3, per[i].orthogonal()) @ per[i]
    me.normals_split_custom_set(per); return o


@case('fault: the limits from both sides: 5 % turned over 75 degrees, and 10 points of snapping')
def _():
    for share, degrees, said in ((.03, 85, False), (.08, 85, True), (.2, 68, False)):
        clear(); got = shade(turned_share(share, degrees), 'drawn'); expect(bool(aside(got)) == said, f'{share:.0%} turned {degrees}: {got}')
    for share, said in ((.1, False), (.22, True)):
        clear(); o = t.round_normals(head()); n = own_normals(o); per = [None] * len(o.data.vertices)
        for l, c in zip(o.data.loops, [c.vector.copy() for c in o.data.corner_normals]): per[l.vertex_index] = c
        for i in sorted(range(len(n)), key=lambda i: n[i].y)[:int(share * sum(k.y < -.25 for k in n))]: per[i] = Vector((0, -1, 0))
        o.data.normals_split_custom_set_from_vertices(per); expect(bool(snaps(shade(o))) == said, f'{share:.0%} of the front: {shade(o)}')


@case('fault: a sun that goes over the head is looked at too')
def _():
    o = flat_front(head()); o.data.transform(Matrix.Rotation(math.radians(-90), 4, 'X')); expect(snaps(shade(o)), f'a head that lies on its back: {shade(o)}')
    o = t.round_normals(head('two')); o.data.transform(Matrix.Rotation(math.radians(-90), 4, 'X')); expect(not shade(o), f'{shade(o)}')


@case('fault: the normals are read with what the render uses, and the object is left as it was')
def _():
    o = flat_front(head()); donor = o; o = head('two'); o.data.materials.append(bpy.data.materials.new('skin')); donor.hide_render = True
    m = o.modifiers.new('normals', 'DATA_TRANSFER'); m.object = donor; m.use_loop_data = True; m.data_types_loops = {'CUSTOM_NORMAL'}; m.loop_mapping = 'TOPOLOGY'
    t.ink(o, .003); ink = next(x for x in o.modifiers if x.type == 'SOLIDIFY'); m.show_viewport = False
    for mat in o.data.materials:
        if mat.name.startswith('ink '): mat.name = 'line'              # known as an outline by its modifier, not only by its material
    meshes = len(bpy.data.meshes); got = shade(o); expect(snaps(got), f'for renders only: {got}')
    expect(ink.show_viewport and not m.show_viewport and len(bpy.data.meshes) == meshes, f'left changed: ink {ink.show_viewport}, {m.show_viewport}, {len(bpy.data.meshes) - meshes} meshes')
    m.show_viewport, m.show_render = True, False; expect(not shade(o), f'for the viewport only: {shade(o)}')
    m.show_render = True; with_ink = [str(x) for x in shade(o)]; o.modifiers.remove(ink); expect([str(x) for x in shade(o)] == with_ink, f'the outline was measured: {with_ink} {shade(o)}')
    real = bpy.data.meshes.new_from_object
    o = head('three'); o.modifiers.new('s', 'SUBSURF').levels = 0; o.modifiers['s'].render_levels = 1; fc.face_shade([o], 'game', quiet=True); expect(o.modifiers['s'].levels == 0, 'the viewport level stayed changed')


@case('fault: a fan is found on a head that looks anywhere: turned, told by its eyes or front=, mirrored, flat from a file, in one mesh with its body')
def _():
    found = lambda o, **k: fc.mouth_fan([o], quiet=True, **k)
    for size in (.01, .24, 5):
        clear(); o = fan(head()); o.data.transform(Matrix.Scale(size / .24, 4)); expect(found(o), f'a head of {size} m'); clear(); expect(not found(f.Head(size=size).mesh), f'a sound head of {size} m')
    for degrees in (50, 180):
        R = Matrix.Rotation(math.radians(degrees), 4, 'Z')
        clear(); o = fan(head()); o.rotation_euler = (0, 0, math.radians(degrees)); bpy.context.view_layer.update(); expect(found(o), f'the object turned {degrees}')
        clear(); o = fan(head()); es = eyes(); o.data.transform(R)
        for e in es: e.location = R @ e.location
        bpy.context.view_layer.update(); expect(found(o, eyes=es) and found(o, front=R @ Vector((0, -1, 0))), f'the mesh turned {degrees}')
    clear(); o = fan(head())
    for v in o.data.vertices:
        if abs(v.co.x) < 1e-3: v.co.x = 0
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_inner=True); bm.to_mesh(o.data); bm.free()
    o.modifiers.new('m', 'MIRROR'); expect(found(o), 'half a head and a Mirror modifier')
    clear(); expect(found(through_gltf(smooth(fan(head()), False))), 'flat shaded, through glTF: every triangle has its own points')
    clear(); body = f.body(1.2, 5); sz, at = body.head_size, body.head_at; h = f.Head(size=sz, at=at).mesh
    bm = bmesh.new(); bm.from_mesh(h.data); bm.normal_update()
    gone = [q for q in bm.faces if .10 * sz < q.calc_center_median().z - at.z < .36 * sz and abs(q.calc_center_median().x) < .16 * sz and q.calc_center_median().y < at.y]
    bmesh.ops.poke(bm, faces=bmesh.ops.dissolve_faces(bm, faces=gone)['region']); bm.to_mesh(h.data); bm.free()
    es = eyes()
    for e, x in zip(es, (1, -1)): e.location = (x * .17 * sz, at.y - .45 * sz, at.z + .42 * sz)
    bpy.ops.object.select_all(action='DESELECT'); h.select_set(True); body.mesh.select_set(True); bpy.context.view_layer.objects.active = body.mesh; bpy.ops.object.join(); bpy.context.view_layer.update()
    expect(found(body.mesh, eyes=es), 'one mesh with its body')
    said = fc.check(body, parts=es, quiet=True); expect(flagged(said, 'meet at one point at the mouth'), f'figure_check.check: {[x for x in said if x.check == "figure_check.mouth_fan"]}')


def ball(r, at, segments=32, rings=16, name='head'):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=r); o = bpy.context.object; o.name = name
    o.data.transform(Matrix.Rotation(math.radians(90), 4, 'X')); o.data.transform(Matrix.Translation(at)); return o


def joined(a, c):
    bpy.ops.object.select_all(action='DESELECT'); a.select_set(True); c.select_set(True); bpy.context.view_layer.objects.active = a; bpy.ops.object.join(); return a


@case('fault: noses, muzzles and fans away from the mouth are not reported, and the count is held from both sides')
def _():
    found = lambda o: fc.mouth_fan([o], quiet=True)
    clear(); h = ball(.12, (0, 0, .12)); bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=.02, depth=.04); c = bpy.context.object
    c.data.transform(Matrix.Rotation(math.radians(90), 4, 'X')); c.data.transform(Matrix.Translation((0, -.135, .10))); expect(not found(joined(h, c)), f'a cone nose: {found(h)}')
    clear(); o = ball(.12, (0, 0, 0), 16); o.data.transform(Matrix.Rotation(math.radians(30), 4, 'X'))
    tip = max(o.data.vertices, key=lambda v: v.co.dot((0, -math.cos(math.radians(30)), -math.sin(math.radians(30))))); tip.co *= 1.4; expect(not found(o), f'a nose that is part of the head: {found(o)}')
    clear(); h = joined(ball(.12, (0, 0, .12), 24, 12), ball(.045, (0, -.115, .085), name='muzzle')); expect(not found(h), f'a muzzle ball set on: {found(h)}')
    def pole(segments, around='X', degrees=30):                  # a ball with a pole turned to the front, low: a fan of exactly so many
        clear(); o = ball(.12, (0, 0, 0), segments); o.data.transform(Matrix.Rotation(math.radians(degrees), 4, around)); return o
    expect(not found(pole(14)) and found(pole(15)), 'the count of 15')
    o = pole(24); o.data.transform(Matrix.Rotation(math.radians(50), 4, 'Z')); expect(not fc.mouth_fan([o], quiet=True, front=(0, -1, 0)), 'a fan at the side of the face')


@case('fault: nothing is a character that nobody said is one: landscapes and props hear nothing by their names')
def _():
    for one, other in (('cliff face', 'cave mouth'), ('rock face', 'tunnel mouth'), ('shower head', 'hair dryer'), ('hammer head', 'needle eye'), ('hair brush head', 'arrow head')):
        clear(); parts = [skinned(b.box(n, (.2, .1, .1), round=.01)) for n in (one, other)]; hero.mark(parts, 'pbr_ultra')
        got = hero.check(parts, quiet=True); expect('target' not in finding.stamp() and not untargeted(got) and not aside(got) and not flagged(got, 'no face part'), f'{one}, {other}: {finding.stamp().get("target")}')
    b_ = f.body(1.2, 5); h = f.Head(size=b_.head_size, at=b_.head_at).mesh; light = f.retopo(b_)
    expect([o.get('kit figure') for o in (b_.mesh, h, light.mesh)] == ['body', 'head', 'body'], 'the kit does not mark what it builds')


@case('fault: every road by which somebody says it is a character')
def _():
    h = skinned(bare(head())); hero.mark([h], 'pbr_ultra'); asked = lambda **k: untargeted(hero.check([h], quiet=True, **k))
    expect(not asked(), 'an unmarked ball was asked'); expect(asked(face=[h]) and asked(kinds={'face': [h]}), 'face= or kinds= is no word')
    body = f.body(1.2, 5); expect(untargeted(hero.check([h], figure=body, quiet=True)), 'figure= is no word')
    clear(); h = skinned(bare(flat_front(head('Cube.003')))); hero.mark([h], 'pbr_ultra')
    for k in ({'face': [h]}, {'kinds': {'face': [h]}}): expect(snaps(hero.check([h], target='game', quiet=True, **k)), f'a face named by {list(k)} was not looked at')
    body = f.body(1.2, 5); expect(snaps(hero.check([h], figure=body, face=[h], target='game', quiet=True)), 'figure= with face=')
    expect(not snaps(hero.check([h], figure=body, face=[h], target='drawn', quiet=True)), 'target= did not reach figure_check')
    got = hero.check([h], target='game', quiet=True); expect(flagged(got, 'no face part was found'), f'a character without a face part: {got}')
    clear(); o = fan(head()); skinned(o); hero.mark([o], 'pbr_ultra'); expect(flagged(hero.check([o], quiet=True), 'meet at one point at the mouth'), 'hero.check does not look for a fan')


@case('fault: a wrong word is refused as an argument and reported on an object')
def _():
    prop = crate(); hero.mark([prop], 'pbr_ultra')
    for call in (lambda: hero.check([prop], target='anime', quiet=True), lambda: hero.build([prop], out('aim/c'), target='anime', quiet=True), lambda: hero.mark([prop], 'pbr_ultra', target='anime')):
        try: call(); expect(False, 'a target that does not exist was taken')
        except ValueError: pass
    h = skinned(flat_front(head())); hero.mark([h], 'pbr_ultra'); h['hero target'] = 'Game'
    for got in (hero.check([h], quiet=True), fc.check(f.body(1.2, 5), parts=[h], quiet=True)):
        expect(flagged(got, "none of game, drawn, film: 'Game'") and snaps(got) and not untargeted(got), f'{got}')
        expect(sum('none of game' in x.seen for x in got) == 1, 'said twice')
    expect(sum('none of game' in x.seen for x in hero.check([h], figure=f.body(1.2, 5), quiet=True)) == 1, 'said twice with figure=')
    e = skinned(eyes()[0]); hero.mark([e], 'pbr_ultra', asset=h.name, target='film'); h['hero target'] = 'drawn'
    got = hero.check([h, e], quiet=True); expect(flagged(got, 'state different targets') and not untargeted(got), f'{got}')
    expect(not flagged(hero.check([h, e], target='game', quiet=True), 'different targets'), 'target= did not settle it')


@case('fault: two assets each keep the target that was given for both')
def _():
    one, two = skinned(head('one head')), skinned(head('two head')); hero.mark([one], 'pbr_ultra'); hero.mark([two], 'pbr_ultra')
    expect(len([x for x in hero.check([one, two], quiet=True) if untargeted([x])]) == 2, 'two assets, two without')
    expect(not untargeted(hero.check([one, two], target='game', quiet=True)), 'target= was lost with two assets')


@case('fault: the sheet prints the targets of what is on it, each by name when they differ')
def _():
    sc = bpy.context.scene; a, c = head('ann'), head('bob'); hero.mark([a], 'pbr_ultra', target='game'); hero.mark([c], 'pbr_ultra', target='drawn')
    said = lambda **k: finding.stamp(**k).get('target')
    x = bare(head('xia')); hero.mark([x], 'pbr_ultra', target='film'); expect(said(shown=[x]) == 'film', 'a target mark alone is no word'); bpy.data.objects.remove(x)
    expect(said() == 'ann: game, bob: drawn', said()); expect(said(shown=[a]) == 'game' and said(shown=[crate()]) is None, f'{said(shown=[a])}')
    words = finding._in_words(finding.stamp(shown=[a])); expect(words.index('target: game') == len(words) - 2, f'{words}')
    c.hide_render = True; expect(said() == 'game', f'hidden: {said()}'); c.hide_render = False
    col = bpy.data.collections.new('off'); sc.collection.children.link(col); sc.collection.objects.unlink(c); col.objects.link(c)
    col.hide_render = True; expect(said() == 'game', f'a collection off for renders: {said()}'); col.hide_render = False
    bpy.context.view_layer.layer_collection.children['off'].exclude = True; expect(said() == 'game', f'an excluded collection: {said()}')
    other = bpy.data.scenes.new('other'); expect(said(scene=other) is None, f'another scene: {said(scene=other)}')
    clear(); prop = crate(); hero.mark([prop], 'pbr_ultra'); expect(said() is None, f'a marked prop: {said()}')
    pics = []
    for i, word in enumerate(('drawn', 'game', 'film')):
        s = {**finding.stamp(), 'target': word}; img = bpy.data.images.new('p', 8, 8); p = out(f'aim/p{i}.png'); img.filepath_raw = p; img.file_format = 'PNG'; img.save(); finding.mark(p, s); pics.append(p)
    got = finding.stamp_of(pics); expect(got.get('target') == 'drawn, game, film', f'{got.get("target")}')


@case('fault: review sheets of one of two characters print only that one', slow=True)
def _():
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 1; sc.render.resolution_x = sc.render.resolution_y = 64
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); cam.location = (0, -2, .15); cam.rotation_euler = (math.pi / 2, 0, 0); sc.camera = cam
    a, c = head('ann'), head('bob'); c.location.x = .4; hero.mark([a], 'pbr_ultra', target='game'); hero.mark([c], 'pbr_ultra', target='drawn')
    for name, make in (('sheet', lambda p: review.sheet(p, subject=[a], cell=64, turns=False, samples=1)), ('views', lambda p: review.views(p, [a], cell=64, names=('front',), samples=1))):
        p = out(f'aim/one_{name}.png'); make(p); expect(finding.marked(p)['target'] == 'game', f'{name}: {finding.marked(p).get("target")}')


@case('fault: hero.build does what the target says to the face: game rounds it, film leaves it, drawn carries its normals over', slow=True)
def _():
    def built(target, mode='stylized_toon'):
        clear(); h = skinned(flat_front(head())); r = hero.build([h], out(f'aim/n_{target}_{mode}'), mode, target=target, faces=1500, size=32, ao_samples=2, quiet=True, line=0)
        l = r['parts'][0]; me = l.data; ahead = sum(p.area for p in me.polygons if all(me.corner_normals[i].vector.angle(Vector((0, -1, 0))) < .1 for i in p.loop_indices)) / sum(p.area for p in me.polygons)
        return l, ahead, r['notes']
    l, ahead, notes = built('drawn'); expect(ahead > .25 and not flagged(notes, 'not on the light part'), f'drawn: {ahead:.2f} of it faces ahead, {notes}')
    expect(l.get('kit figure') == 'head', 'the kit\'s word did not go over')
    l, ahead, notes = built('film'); expect(ahead < .2 and not l.data.has_custom_normals, f'film: {ahead:.2f}')
    l, ahead, notes = built('game'); expect(l.data.has_custom_normals and ahead < .1, f'game: {ahead:.2f}')
    l, ahead, notes = built('drawn', 'pbr_ultra'); expect(not flagged(notes, 'not on the light part'), f'the baked map carries them: {notes}')
    keep = hero._carry; hero._carry = lambda s, light: False
    try: expect(flagged(built('drawn')[2], 'could not be carried'), 'a loss was not said')
    finally: hero._carry = keep
    clear(); h = skinned(flat_front(head())); o = skinned(head('flat'), 'skin'); o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons))
    expect(not hero._carry(h, o) is False, 'a carry onto the same shape'); bpy.ops.mesh.primitive_cube_add(size=.2, location=(0, 0, .12)); o = bpy.context.object; expect(hero._carry(h, o) is False, 'normals carried onto another shape were called sound')


def two_eyes():
    got = eyes()
    for o in got: skinned(o, 'eye')
    return got


BUILD = dict(faces=800, size=32, ao_samples=2, quiet=True)


@case('fault: in pbr_ultra too the target decides the shade: a film bakes the face without the drawn normals, drawn keeps them', slow=True)
def _():
    import numpy as np
    sc = bpy.context.scene

    def setup():
        sc.render.engine = 'CYCLES'; sc.cycles.samples = 4; sc.render.resolution_x = sc.render.resolution_y = 96; sc.render.film_transparent = True; sc.view_settings.view_transform = 'Standard'
        cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); cam.location = (0, -2, .12); cam.rotation_euler = (math.pi / 2, 0, 0); cam.data.type = 'ORTHO'; cam.data.ortho_scale = .3; sc.camera = cam
        sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun); sun.rotation_euler = (math.radians(70), 0, math.radians(75)); sun.data.energy = 3

    def seen(o, grey):
        for x in sc.objects:
            if x.type == 'MESH': x.hide_render = x is not o
        o.hide_set(False); keep = [m for m in o.data.materials]
        for i in range(len(keep)):                                  # the same grey on every head, the baked normal map left in
            nt = keep[i].node_tree; p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
            for name, value in (('Base Color', grey), ('Roughness', .9), ('Metallic', 0.0)):
                for link in list(p.inputs[name].links): nt.links.remove(link)
                p.inputs[name].default_value = value
        path = out('aim/seen.png'); sc.render.filepath = path; bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(path); px = np.empty(img.size[0] * img.size[1] * 4, np.float32); img.pixels.foreach_get(px); bpy.data.images.remove(img); return px.reshape(-1, 4)

    def material():
        m = bpy.data.materials.new('grey'); m.use_nodes = True; return m

    def apart(a, b): on = (a[:, 3] > .5) & (b[:, 3] > .5); return float(np.abs(a[on, 0] - b[on, 0]).mean())
    for target, faces in (('film', 800), ('film', 1500), ('drawn', 1500), ('game', 1500)):             # at 800 the light mesh has only the map
        clear(); setup(); grey = (.5, .5, .5, 1)
        drawn = flat_front(head('drawn head')); plain = head('plain head'); smooth(plain); h = flat_front(head()); h.data.materials.append(material())
        for o in (drawn, plain): o.data.materials.append(material())
        kept = len(h.modifiers)
        r = hero.build([h], out('aim/u'), 'pbr_ultra', target=target, faces=faces, size=256, ao_samples=2, quiet=True); l = r['parts'][0]
        expect(h.data.has_custom_normals and h.data.name != l.data.name and len(h.modifiers) == kept, 'the detailed part was changed')
        pictures = seen(l, grey), seen(drawn, grey), seen(plain, grey); to_drawn, to_plain = apart(pictures[0], pictures[1]), apart(pictures[0], pictures[2])
        if target == 'film': expect(to_plain < .5 * to_drawn and not l.data.has_custom_normals, f'film: {to_drawn:.3f} from the drawn head, {to_plain:.3f} from the unedited one')
        else: expect(to_drawn < .6 * to_plain, f'{target}: {to_drawn:.3f} from the drawn head, {to_plain:.3f} from the unedited one')
        said = r['notes']; expect(bool(snaps(said)) == (target == 'game') and not flagged(said, 'not on the light part') and not flagged(said, 'no normals were edited'), f'{target}: {said}')


@case('fault: drawn with no edited normals is said, and a film with face= and a modifier keeps the mesh\'s own', slow=True)
def _():
    h = skinned(head()); r = hero.build([h, *two_eyes()], out('aim/v'), 'stylized_toon', target='drawn', **BUILD)
    said = [x for x in r['notes'] if 'no normals were edited on this face' in x]; l = r['parts'][0]
    expect(len(said) == 1 and said[0].severity == 'should fix' and said[0].object == l.name and not l.data.has_custom_normals, f'{r["notes"]}')
    o = head('levels'); sub = o.modifiers.new('s', 'SUBSURF'); sub.levels = 0; sub.render_levels = 1; sub.show_viewport = False; n = len(o.data.polygons)
    with hero._own_normals([o]): expect(len(o.data.polygons) > 3 * n, f'the copy is not what the render uses: {len(o.data.polygons)}')
    expect(len(o.data.polygons) == n and sub.show_render and not sub.show_viewport and sub.levels == 0, 'left changed')
    clear(); donor = flat_front(head('donor')); h = skinned(head('Cube.003'))
    m = h.modifiers.new('normals', 'DATA_TRANSFER'); m.object = donor; m.use_loop_data = True; m.data_types_loops = {'CUSTOM_NORMAL'}; m.loop_mapping = 'TOPOLOGY'; m.show_viewport = False
    r = hero.build([h], out('aim/w'), 'stylized_toon', target='film', face=[h], **BUILD); l = r['parts'][0]
    expect(not l.data.has_custom_normals and m.show_render and not m.show_viewport, f'{l.data.has_custom_normals} {m.show_viewport}')
    clear(); h = skinned(flat_front(head())); o = skinned(head('low head'), 'skin'); flat_front(o)
    r = hero.build([h], out('aim/x'), 'stylized_toon', target='film', low={h: o}, **{**BUILD, 'faces': 9000}); expect(not r['parts'][0].data.has_custom_normals, 'a low= mesh kept its drawn normals in a film')


@case('fault: the face to round goes by its name or face=, and a kit head left out is said', slow=True)
def _():
    h = skinned(head('mio')); r = hero.build([h, *two_eyes()], out('aim/m'), 'stylized_toon', **BUILD); l = r['parts'][0]
    expect(not l.data.has_custom_normals and flagged(r['notes'], 'not rounded', l.name) and l.get('kit figure') == 'head', f'{r["notes"]}')
    r = hero.build([h], out('aim/m'), 'stylized_toon', face=[h], **BUILD); expect(r['parts'][0].data.has_custom_normals and not flagged(r['notes'], 'not rounded'), f'face= was not rounded: {r["notes"]}')
    clear(); h = skinned(bare(head('thing'))); r = hero.build([h], out('aim/n'), 'stylized_toon', face=[h], **BUILD); expect(untargeted(r['notes']), 'face= makes no character in build')
    clear(); h = skinned(bare(head())); h['hero target'] = 'Game'; r = hero.build([h], out('aim/o'), 'stylized_toon', **BUILD)
    expect(flagged(r['notes'], "none of game, drawn, film: 'Game'"), f'a wrong word on a part: {r["notes"]}')


@case('fault: a carried face is judged at 20 degrees over all but a tenth, and the detailed part stays hidden')
def _():
    h = skinned(flat_front(head()))
    def light(share, degrees):
        o = skinned(flat_front(head('low')), 'skin'); me = o.data; per = [c.vector.copy() for c in me.corner_normals]; whole = sum(p.area for p in me.polygons); got = 0
        for p in sorted(me.polygons, key=lambda p: p.center.z):
            if got >= share * whole: break
            got += p.area
            for i in p.loop_indices: per[i] = Matrix.Rotation(math.radians(degrees), 3, per[i].orthogonal()) @ per[i]
        me.normals_split_custom_set(per); return o
    keep = bpy.ops.object.modifier_apply
    for share, degrees, sound in ((.06, 90, True), (.16, 90, False), (.6, 14, True), (.6, 28, False)):
        o = light(share, degrees); h.hide_set(True)
        class Ops:                                                   # the transfer left out: what is compared is the light mesh as it is
            def __getattr__(self, n): return (lambda **k: o.modifiers.clear()) if n == 'modifier_apply' else getattr(real.object, n)
        real = bpy.ops
        bpy.ops = type('B', (), {'object': Ops()})()
        try: got = hero._carry(h, o)
        finally: bpy.ops = real
        expect(got == sound and h.hide_get(), f'{share:.0%} off by {degrees}: {got}, hidden {h.hide_get()}'); bpy.data.objects.remove(o)


@case('fault: a detailed part named in face= or kinds= stands for its light one in hero.check', slow=True)
def _():
    h = skinned(flat_front(head('Cube.003'))); r = hero.build([h], out('aim/p'), 'stylized_toon', target='game', face=[h], **BUILD)
    for k in ({'face': [h]}, {'kinds': {'face': [h]}}):
        got = hero.check([h], quiet=True, **k); expect(not snaps(got), f'the hidden part was judged by {list(k)}: {got}')


@case('fault: what is instanced is on the sheet, and a picture without a target is not stated beside one with')
def _():
    sc = bpy.context.scene; a = head('ann'); hero.mark([a], 'pbr_ultra', target='game')
    col = bpy.data.collections.new('cast'); inner = bpy.data.collections.new('inner'); col.children.link(inner)
    o = head('bob'); hero.mark([o], 'pbr_ultra', target='film'); sc.collection.objects.unlink(o); inner.objects.link(o)
    e = bpy.data.objects.new('e', None); e.instance_type = 'COLLECTION'; e.instance_collection = col; sc.collection.objects.link(e)
    said = lambda **k: finding.stamp(**k).get('target')
    expect(said() == 'ann: game, bob: film' and said(shown=[e]) == 'film', f'{said()}, {said(shown=[e])}')
    o.hide_render = True; expect(said() == 'game', f'hidden in an instance: {said()}'); o.hide_render = False
    paths = []
    for name, s in (('one', {**finding.stamp(shown=[a])}), ('two', {k: v for k, v in finding.stamp().items() if k != 'target'})):
        p = out(f'aim/{name}.png'); img = bpy.data.images.new(name, 4, 4); img.filepath_raw = p; img.file_format = 'PNG'; img.save(); finding.mark(p, s); paths.append(p)
    expect(finding.stamp_of(paths)['target'] == 'game, not stated' and finding.stamp_of(paths[1:]).get('target') is None, f'{finding.stamp_of(paths)}')
    keep = finding.stamp(); finding.mark(paths[1], {**keep, 'engine': 'OTHER', 'target': 'film'})
    got = finding.stamp_of(paths); expect('speaks of' in got and got['scene']['target'] == 'game, film', f'made in different ways: {got}')


@case('fault: a wrong word does not hide the good one, two targets in one asset are both printed, a hidden parent hides its children')
def _():
    sc = bpy.context.scene; a, c = head('ann'), head('bob'); hero.mark([a, c], 'pbr_ultra', asset='pair'); a['hero target'] = 'game'; c['hero target'] = 'Film'
    expect(finding.stated([a, c])[0] == 'game' and len(finding.stated([a, c])[1]) == 1, f'{finding.stated([a, c])}')
    c['hero target'] = 'film'; expect(finding.aimed([a, c]) == ['film, game'], f'{finding.aimed([a, c])}')
    top = bpy.data.collections.new('top'); low = bpy.data.collections.new('low'); top.children.link(low); sc.collection.children.link(top)
    sc.collection.objects.unlink(c); low.objects.link(c); a['hero asset'] = 'one'; c['hero asset'] = 'two'; bpy.context.view_layer.update()
    top.hide_render = True; expect(finding.stamp()['target'] == 'game', f'{finding.stamp()["target"]}')
    top.hide_render = False; c.hide_render = True; expect(finding.stamp(shown=[a, c])['target'] == 'game', 'shown= printed what the render hides')


@case('fault: mark without target= keeps the old one, the clean words carry it, and two assets keep face=')
def _():
    one = skinned(bare(flat_front(head('Cube.001')))); two = skinned(bare(flat_front(head('Cube.002'))))
    hero.mark([one], 'pbr_ultra', target='game'); hero.mark([two], 'pbr_ultra', target='game'); hero.mark([one], 'pbr_ultra')
    expect(one.get('hero target') == 'game', 'a second mark wiped the target')
    got = hero.check([one, two], face=[one, two], quiet=True); expect(len([x for x in got if snaps([x])]) == 2, f'face= with two assets: {got}')
    real = finding.done; kept = []
    finding.done = lambda *a, **k: (kept.append(a), real(*a, **k))[1]
    try: hero.check([one], target='drawn', quiet=True)
    finally: finding.done = real
    expect(any('target drawn' in str(a) for a in kept), f'{kept[-1][-1] if kept else None}')


@case('fault: hero.check hands the eyes to the mouth check')
def _():
    body = f.body(1.2, 5); sz, at = body.head_size, body.head_at; es = []
    for e, x in zip(eyes(), (1, -1)): e.location = (x * .17 * sz, at.y - .45 * sz, at.z + .42 * sz); es.append(skinned(e, 'eye'))
    got = []; real = fc.mouth_fan
    fc.mouth_fan = lambda objects, **k: (got.append(k.get('eyes')), [])[1]
    try:
        h = skinned(head()); hero.mark([h, *es], 'pbr_ultra'); hero.check([h, *es], quiet=True)
    finally: fc.mouth_fan = real
    expect(got and {o.name for o in got[-1]} == {'eye.L', 'eye.R'}, f'{got}')


@case('fault: the render\'s levels are read, an error leaves the modifiers as they were, and what is hidden from the viewport is not looked at')
def _():
    o = head(); m = o.modifiers.new('s', 'SUBSURF'); m.levels = 0; m.render_levels = 1
    with fc._as_rendered(o) as me: expect(len(me.polygons) > 3 * len(o.data.polygons), f'{len(me.polygons)} faces, not the render\'s')
    d = o.modifiers.new('d', 'DECIMATE'); d.show_viewport = False
    try:
        with fc._as_rendered(o): raise KeyError('x')
    except KeyError: pass
    expect(m.levels == 0 and not d.show_viewport and m.show_viewport, f'{m.levels} {d.show_viewport} {m.show_viewport}')
    o = flat_front(head('two')); o.modifiers.new('t', 'TRIANGULATE'); o.hide_viewport = True
    for call in (shade(o), fc.mouth_fan([o], quiet=True)): expect(flagged(call, 'was not looked at') and len(call) == 1, f'{call}')
    o.hide_viewport = False; col = bpy.data.collections.new('off'); bpy.context.scene.collection.children.link(col); bpy.context.scene.collection.objects.unlink(o); col.objects.link(o)
    bpy.context.view_layer.update(); expect(snaps(shade(o)), 'a collection that is shown')
    bpy.context.view_layer.layer_collection.children['off'].exclude = True; expect(flagged(shade(o), 'was not looked at'), f'{shade(o)}')
    bpy.context.view_layer.layer_collection.children['off'].exclude = False; col.hide_viewport = True; expect(flagged(shade(o), 'was not looked at'), f'{shade(o)}')
    o.modifiers.clear(); expect(snaps(shade(o)), 'without modifiers there is nothing to work out')


@case('fault: figure_check says when it found no face, passes front= on, and retopo marks its skin')
def _():
    body = f.body(1.2, 5); got = fc.check(body, quiet=True); expect(not flagged(got, 'no face part was found'), f'a body without a head has no face to miss: {got}')
    h = f.Head(size=body.head_size, at=body.head_at).mesh; bpy.ops.object.select_all(action='DESELECT'); h.select_set(True); body.mesh.select_set(True); bpy.context.view_layer.objects.active = body.mesh; bpy.ops.object.join()
    got = fc.check(body, quiet=True); expect(flagged(got, 'no face part was found'), f'a head joined into its body: {got}')
    clear(); body = f.body(1.2, 5)
    expect(not flagged(fc.check(body, parts=[f.Head(size=body.head_size, at=body.head_at).mesh], quiet=True), 'no face part was found'), 'a face was there')
    seen = []; real = fc.mouth_fan
    fc.mouth_fan = lambda objects, **k: (seen.append(k.get('front')), [])[1]
    try: fc.check(body, quiet=True, front=(1, 0, 0))
    finally: fc.mouth_fan = real
    expect(seen == [(1, 0, 0)], f'{seen}')
    clear(); body = f.body(1.2, 5); light = f.retopo(body); expect(light.mesh.get('kit figure') == 'body', 'retopo')


@case('fault: the largest piece is the one with the most surface, and an unevenly scaled object is read as it stands')
def _():
    o = t.round_normals(monkey()); extra = applied(b.box('dense', (.01,) * 3, round=.004, segments=40)); extra.location = (0, 0, .5)
    bpy.ops.object.select_all(action='DESELECT'); extra.select_set(True); o.select_set(True); bpy.context.view_layer.objects.active = o
    expect(len(extra.data.loops) > len(o.data.loops) or len(extra.data.loops) > 5000, f'{len(extra.data.loops)} {len(o.data.loops)}')
    bpy.ops.object.join(); expect(aside(shade(o)), f'ears, beside a dense small piece: {shade(o)}')
    o = head('flat'); o.data.transform(Matrix.Scale(4, 4, (0, 0, 1))); o.scale = (1, 1, .25); bpy.context.view_layer.update()
    n = fc._normals(flat_front(o)); expect(n is not None, 'no normals')
    co, place, at, face, after, total, start, area, world = fc._shape(o, o.data)
    mine = world(fc._read(o.data.polygons, 'normal', wide=3))
    bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world); bm.normal_update(); theirs = [q.normal.copy() for q in bm.faces]; bm.free()
    expect(min(Vector(a).dot(b_) for a, b_ in zip(mine, theirs)) > .99, 'normals of a scaled object')


@case('fault: a mouth fan must be flat, its edit must be more than a few degrees, and with eyes the whole face is not the mouth')
def _():
    o = fan(head()); n = [v.normal.copy() for v in o.data.vertices]
    o.data.normals_split_custom_set_from_vertices([Matrix.Rotation(math.radians(10), 3, k.orthogonal()) @ k for k in n]); expect(not fc.mouth_fan([o], quiet=True), 'ten degrees is an edit')
    o.data.normals_split_custom_set_from_vertices([Matrix.Rotation(math.radians(1), 3, k.orthogonal()) @ k for k in n]); expect(fc.mouth_fan([o], quiet=True), 'one degree is none')
    clear(); o = fan(head()); es = eyes(); low = fan(head('low'), z=(.55, .80), x=.25); expect(not fc.mouth_fan([low], quiet=True, eyes=es), 'a fan above the eyes was taken for the mouth')
    clear(); o = ball(.12, (0, 0, 0), 24); o.data.transform(Matrix.Rotation(math.radians(30), 4, 'X'))
    ax = Vector((0, -math.cos(math.radians(30)), -math.sin(math.radians(30)))); tip = max(o.data.vertices, key=lambda v: v.co.dot(ax))
    ring = [v for v in o.data.vertices if v is not tip and (v.co - tip.co).length < .025]
    u = ax.orthogonal().normalized(); w = ax.cross(u); ring.sort(key=lambda v: math.atan2((v.co - tip.co).dot(w), (v.co - tip.co).dot(u)))
    for v in ring[:8:2]: v.co += ax * .006                     # about six tenths of it stays flat
    o.data.update(); got = fc.mouth_fan([o], quiet=True); expect(not got, f'a fan of which half stands steep: {got}')


main()
