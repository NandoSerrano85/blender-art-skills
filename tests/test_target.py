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
    expect(not found(pole(11)) and found(pole(13)), 'the count of 12')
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
    l, ahead, notes = built('drawn', 'pbr_ultra'); expect(flagged(notes, 'not on the light part', 'pbr_ultra'), f'{notes}')
    keep = hero._carry; hero._carry = lambda s, light: False
    try: expect(flagged(built('drawn')[2], 'could not be carried'), 'a loss was not said')
    finally: hero._carry = keep
    clear(); h = skinned(flat_front(head())); o = skinned(head('flat'), 'skin'); o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons))
    expect(not hero._carry(h, o) is False, 'a carry onto the same shape'); bpy.ops.mesh.primitive_cube_add(size=.2, location=(0, 0, .12)); o = bpy.context.object; expect(hero._carry(h, o) is False, 'normals carried onto another shape were called sound')


main()
