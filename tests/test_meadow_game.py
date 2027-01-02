"""blender-nature, the drawn meadow in a game: a tree at three levels keeps its outline, and game.export writes a meadow that holds the unlit
paint, the masks and the grass as places. Every case reads the finished mesh, the written files or a render, not the settings.
"""
SECONDS = 150
import io, json, math, os, shutil, struct, subprocess
import numpy as np
from harness import ROOT, case, expect, near, between, metric, flagged, main, use, out, pixels, reset, godot
use('blender-nature')
import bpy
from mathutils import Vector
import drawn, flora, game, land, nature_check as nc, tree

SUN = (-.6, -.4, .7)


def stage(sun=SUN):
    """The scene a drawn meadow is rendered in."""
    sc = reset(); sc.render.engine = 'BLENDER_EEVEE'; sc.view_settings.view_transform = 'Standard'
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.25, .45, .7, 1); land.sun(sun); return sc


def camera():
    sc = bpy.context.scene; cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = 32; cam.location = (.5, -7.5, 3.4); cam.rotation_euler = (Vector((0, .8, 1.1)) - cam.location).to_track_quat('-Z', 'Y').to_euler(); sc.render.resolution_x, sc.render.resolution_y = 320, 200; sc.eevee.taa_render_samples = 8


def shot(name):
    sc = bpy.context.scene; sc.render.filepath = out(name); bpy.ops.render.render(write_still=True); return pixels(sc.render.filepath)[..., :3] * 255


def small():
    """A 6 m meadow with one young oak: every kind of paint, grass as a scatter."""
    stage(); g = land.ground((6, 6), path=[(-3, -1.5), (0, 0), (3, 2)])
    land.boulder((1.0, .8, .6), at=(-1.4, .6, 0), moss=.5, on=g); land.rock((.5, .4, .3), at=(1.3, -.5, 0), seed=4, on=g)
    land.verge(g, per_m2=60); flora.cover(g, [land.tuft(seed=i) for i in range(2)], per_m2=20, avoid=land.keep_off(g))
    t = tree.grow('oak', height=3.5, detail=.03, at=(.9, 1.8, 0), seed=2); drawn.foliage(t, land.painted('leaf'), cards=350); drawn.trunk(t); t.wood.data.materials[0] = land.painted('bark')
    return g, t


def state():
    sc = bpy.context.scene
    return (sorted(o.name for o in bpy.data.objects), sorted(m.name for m in bpy.data.meshes), sorted(i.name for i in bpy.data.images if i.type != 'RENDER_RESULT'), sc.render.engine,
            {o.name: [m.name for m in o.data.materials if m] for o in bpy.data.objects if o.type == 'MESH'}, {o.name: [a.name for a in o.data.attributes] for o in bpy.data.objects if o.type == 'MESH'})


_made = {}


def exported():
    """The small meadow written once, with what the scene held before and after and what Blender itself has in it."""
    if _made: return _made
    g, t = small(); camera(); bpy.context.view_layer.update(); before = state()
    path = out('meadow.glb'); r = game.export(path, pixels={'turf': 256, 'rock': 128}); after = state()
    dg = bpy.context.evaluated_depsgraph_get()
    places = np.array([np.array(i.matrix_world.translation) for i in dg.object_instances if i.is_instance and i.parent and i.parent.original.get('nature') == 'cover'])
    me = t.leaves.data; co = np.array([v.co for v in me.vertices], float); vn = np.array([n.vector for n in me.vertex_normals]); lv = np.array([l.vertex_index for l in me.loops]); ln = np.array([n.vector for n in me.corner_normals]); vn[lv] = ln
    _made.update(path=path, result=r, before=before, after=after, places=places, crown=(co, vn), original=shot('original.png'))
    return _made


def surfaces(path):
    """{mesh name: (material's extras.meadow, {attribute: numbers}, material)} of a written .glb."""
    j, get = game.read(path); got = {}
    for m in j['meshes']:
        for i, p in enumerate(m['primitives']):
            mat = j['materials'][p['material']]
            got[m['name'] + (f'/{i}' if i else '')] = (mat.get('extras', {}).get('meadow'), {k: get(v) for k, v in p['attributes'].items()}, mat)
    return got


def picture(path, mat):
    from PIL import Image
    j, _ = game.read(path); raw = open(path, 'rb').read(); data = raw[28 + struct.unpack('<I', raw[12:16])[0]:]
    v = j['bufferViews'][j['images'][j['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']]['source']]['bufferView']]
    return np.array(Image.open(io.BytesIO(data[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']])).convert('RGB'), float)


def edited(name, change, source='meadow.glb'):
    """A copy of the written files in a folder of its own, with the JSON of one .glb changed."""
    m = exported(); folder = out('edited_' + name); shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder)
    for f in m['result']['files']: shutil.copy(f, folder)
    p = os.path.join(folder, source); raw = open(p, 'rb').read(); n = struct.unpack('<I', raw[12:16])[0]; j = json.loads(raw[20:20 + n]); change(j)
    text = json.dumps(j).encode(); text += b' ' * (-len(text) % 4); rest = raw[20 + n:]
    open(p, 'wb').write(struct.pack('<4sII', b'glTF', 2, 20 + len(text) + len(rest)) + struct.pack('<I4s', len(text), b'JSON') + text + rest)
    return os.path.join(folder, 'meadow.glb')


def tris(o): return sum(len(p.vertices) - 2 for p in o.data.polygons)


# ------------------------------------------------------------------ levels of a tree
_trees = {}


def levels():
    if not _trees or bpy.data.objects.get('near wood mark') is None:
        stage(); leaf = land.painted('leaf'); _trees.clear()
        for lv in drawn.LEVELS:
            t = tree.grow('oak', detail=.15, seed=3, name=lv); drawn.foliage(t, leaf, level=lv, seed=2); _trees[lv] = t
        bpy.context.scene.collection.objects.link(bpy.data.objects.new('near wood mark', None))      # gone when another case empties the scene
    return _trees


def silhouette(t, away, turn, trees, up=12.0, lines=1080, view=40.0):
    """The tree black on nothing as a picture of `lines` lines and a `view` degree camera shows it from `away` metres: -> a mask."""
    sc = bpy.context.scene; cam = sc.camera
    if cam is None: cam = bpy.data.objects.new('eye', bpy.data.cameras.new('eye')); sc.collection.objects.link(cam); sc.camera = cam
    for x in trees.values():
        for o in (x.wood, x.leaves): o.hide_render = x is not t
    d = Vector((math.cos(math.radians(up)) * math.cos(math.radians(turn)), math.cos(math.radians(up)) * math.sin(math.radians(turn)), math.sin(math.radians(up))))
    high = trees['near'].facts['height']; pixel = away * 2 * math.tan(math.radians(view) / 2) / lines; side = high * 1.6; res = int(round(side / pixel))
    cam.location = Vector((0, 0, high * .55)) + d * away; cam.rotation_mode = 'QUATERNION'; cam.rotation_quaternion = (-d).to_track_quat('-Z', 'Y'); cam.data.angle = 2 * math.atan(side / 2 / away)
    sc.render.resolution_x = sc.render.resolution_y = res; sc.render.engine = 'CYCLES'; sc.cycles.samples = 4; sc.cycles.use_denoising = False; sc.render.film_transparent = True
    sc.render.filepath = out('outline.png'); bpy.ops.render.render(write_still=True); return pixels(sc.render.filepath)[..., 3] > .5


@case('a tree at three levels: each within its budget, the crown as wide and as high, the same trunk foot and the same masses')
def _():
    got = levels(); count = {lv: tris(t.wood) + tris(t.leaves) for lv, t in got.items()}
    expect(count['middle'] <= 8_000 and count['far'] <= 2_000 and count['far'] < count['middle'] < count['near'] / 20, f'triangles: {count}')
    def box(o): P = np.array([o.matrix_world @ v.co for v in o.data.vertices]); return P.min(0), P.max(0)
    lo, hi = box(got['near'].leaves); span = hi - lo
    def foot(o):
        P = np.array([v.co for v in o.data.vertices]); q = P[P[:, 2] < .4]; return np.ptp(q[:, 0]), np.ptp(q[:, 1])
    for lv in ('middle', 'far'):
        t = got[lv]; a, b = box(t.leaves)
        expect(np.abs((b - a) / span - 1).max() < .1 and np.abs((a + b) / 2 - (lo + hi) / 2).max() < .06 * span.max(), f'{lv}: the crown is {b - a} at {(a + b) / 2}, near is {span} at {(lo + hi) / 2}')
        near(max(foot(t.wood)) / max(foot(got['near'].wood)), 1, .25, f'{lv}: width of the trunk foot')
        mass = np.empty(len(t.leaves.data.vertices), np.int32); t.leaves.data.attributes['mass'].data.foreach_get('value', mass); was = np.empty(len(got['near'].leaves.data.vertices), np.int32); got['near'].leaves.data.attributes['mass'].data.foreach_get('value', was)
        expect(set(mass) == set(was), f'{lv}: other masses than near: {set(mass) ^ set(was)}')
        expect(t.leaves.data.materials[0] is got['near'].leaves.data.materials[0], f'{lv}: another paint')
        metric(f'triangles of a {lv} tree', count[lv], better='lower')
    metric('triangles of a near tree', count['near'])


@case('where two levels swap, their outlines differ in under 14 % of what they cover, from four sides and a little above', slow=True)
def _():
    got = levels()
    for (a, b), away in drawn.SWAP.items():
        worst = 0; areas = []
        for turn in (0, 90, 180, 270):
            A = silhouette(got[a], away, turn, got); B = silhouette(got[b], away, turn, got)
            expect(A.sum() > 400 * (40 / away) ** 2, f'no outline at {away} m: {A.sum()} pixels')
            worst = max(worst, (A ^ B).sum() / (A | B).sum()); areas.append(B.sum() / A.sum())
        expect(worst < .14, f'{a} and {b} at {away} m differ in {worst:.1%} of their outline')
        expect(.88 < np.mean(areas) < 1.12, f'{b} covers {np.mean(areas):.2f} of what {a} covers at {away} m')
        metric(f'outline that differs, {a} against {b}', round(float(worst), 3), better='lower')
    for t in got.values():
        for o in (t.wood, t.leaves): o.hide_render = False


@case('a tree given at the wrong level is reported, and what a level cannot have is refused')
def _():
    got = levels()
    expect(not nc.level(got['middle'], quiet=True) and not nc.level(got['far'], quiet=True) and not nc.level(got['near'], quiet=True), 'a tree at its own level is reported')
    over = nc.level(got['near'], 'middle', quiet=True); expect(flagged(over, 'over its budget') and over[0].severity == 'must fix', f'a near tree used as middle: {over}')
    under = nc.level(got['far'], 'near', quiet=True); expect(flagged(under, "made at level 'far'"), f'a far tree used as near: {under}')
    def refused(f, word):
        try: f()
        except ValueError as e: expect(word in str(e), f'refused, but it says: {e}'); return
        raise AssertionError(f'nothing was refused; expected {word!r}')
    refused(lambda: drawn.foliage(got['near'], None, level='mid'), 'one of')
    refused(lambda: drawn.foliage(got['near'], None, level='far', cards=100), "level='near'")
    refused(lambda: drawn.trunk(got['middle']), 'near tree only')


# ------------------------------------------------------------------ the written meadow
@case('the written meadow holds the unlit paint: the path is earth beside green, no material is a white glow, the crown has its two greens', needs='pillow')
def _():
    m = exported(); path = m['path']; expect(not game.check(path, quiet=True), f'the check objects to its own export: {game.check(path, quiet=True)}')
    got = surfaces(path); kinds = {e['kind'] for e, _, _ in got.values() if e}
    expect({'turf', 'rock', 'bark', 'leaf', 'grass'} <= kinds and all(e for e, _, _ in got.values()), f'kinds in the file: {kinds}')
    for name, (e, a, mat) in got.items(): expect(max(mat.get('emissiveFactor', [0, 0, 0])) == 0, f'{name}: it glows')
    e, a, mat = next(v for v in got.values() if v[0]['kind'] == 'turf' and 'TEXCOORD_0' in v[1] and 'baseColorTexture' in v[2]['pbrMetallicRoughness'])
    img = picture(path, mat); h, w = img.shape[:2]; uv = a['TEXCOORD_0']; c = img[np.clip((uv[:, 1] * h).astype(int), 0, h - 1), np.clip((uv[:, 0] * w).astype(int), 0, w - 1)]
    soil = a['TEXCOORD_1'][:, 1]; on, off = c[soil > .9].mean(0), c[soil < .1].mean(0)
    green = np.array([[int(x[i:i + 2], 16) for i in (1, 3, 5)] for x in land.PAINT['turf'][:2]])
    expect(((off > green.min(0) - 20) & (off < green.max(0) + 20)).all(), f'the turf beside the path is {off.round()}: it must be the paint as it is, between its greens {green.tolist()}, not lit or shaded')
    expect(on[0] > on[1] + 5 and off[1] > off[0] + 15, f'the path must be earth ({on.round()}) and the ground beside it green ({off.round()})')
    e, a, mat = next(v for v in got.values() if v[0]['kind'] == 'leaf')
    col = a['COLOR_0'][:, :3]; greens = np.array([land.lin(x)[:3] for x in land.PAINT['leaf'][:2]]); lo, hi = greens.min(0) - .02, greens.max(0) + .02
    expect(((col >= lo) & (col <= hi)).all(), f'the leaf paint must be between its two greens, without light or shade: {col.min(0)} .. {col.max(0)}, greens {greens}')
    expect(np.ptp(col[:, 1]) > .02, 'every cluster of leaves has one tint: they differ')


@case('the masks arrive in the channels the table names: open, wind, soil, mass; normals as the crown was given them')
def _():
    m = exported(); got = surfaces(m['path'])
    for e, a, _ in got.values():
        uv = a['TEXCOORD_1']
        if e['kind'] == 'leaf':
            open_ = a['COLOR_0'][:, 3]; expect(open_.min() < .35 and open_.max() > .85, f'open in the alpha: {open_.min():.2f} .. {open_.max():.2f}')
            ball = uv[:, 1] * 64 - .5; expect(np.abs(ball - ball.round()).max() < .05 and len(set(ball.round())) > 8 and ball.min() > -.1 and ball.max() < 40, 'the mass of each leaf, (number + 0.5) / 64')
        if e['kind'] in ('bark', 'leaf'):
            z = a['POSITION'][:, 1]; wind_ = uv[:, 0]; low = wind_[z < z.min() + .15]
            expect(wind_.max() > .25 and np.corrcoef(z, wind_)[0, 1] > .85, f'{e["kind"]}: wind grows with height')
            if e['kind'] == 'bark': expect(low.max() < .02, f'the foot of the trunk moves: {low.max():.2f}')
        if e['kind'] == 'turf' and np.ptp(a['POSITION'][:, 0]) > 5:       # the ground: on the path where it was drawn, not off it
            at = a['POSITION'][:, [0, 2]] * (1, -1)
            for spot, soil in (((0, 0), 1.0), ((-2.4, 2.4), 0.0), ((2.4, -2.4), 0.0)): near(float(uv[np.linalg.norm(at - spot, axis=1) < .25, 1].mean()), soil, .1, f'soil at {spot}')
    a = next(v[1] for v in got.values() if v[0]['kind'] == 'leaf'); P = a['POSITION'] @ np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]]); N = a['NORMAL'] @ np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])
    co, vn = m['crown']; key = {tuple(k): n for k, n in zip(np.round(co, 3), vn)}; pairs = [(n, key[tuple(k)]) for k, n in zip(np.round(P, 3), N) if tuple(k) in key]
    expect(len(pairs) > len(P) * .9, f'only {len(pairs)} of {len(P)} points of the crown are where Blender has them')
    off = np.degrees(np.arccos(np.clip([float(np.dot(a_, b)) for a_, b in pairs], -1, 1))); expect(np.percentile(off, 95) < 2, f'normals of the masses: 1 in 20 is more than {np.percentile(off, 95):.1f} degrees off')


@case('grass goes as a few tufts and a list of places: where Blender has its instances, and no field of real meshes')
def _():
    m = exported(); path = m['path']; data = json.load(open(path[:-4] + '.meadow.json')); g = data['grass']; rows = np.fromfile(path[:-4] + '.grass.bin', np.float32).reshape(-1, 14)
    expect(g['count'] == len(rows) == len(m['places']) > 300, f"{g['count']} in the list, {len(rows)} rows, {len(m['places'])} instances in Blender")
    want = m['places'] @ np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]); have = rows[:, [3, 7, 11]]
    for axis in range(3): near(float(np.abs(np.sort(have[:, axis]) - np.sort(want[:, axis])).max()), 0, .002, f'places of the tufts, axis {axis}')
    between(float(rows[:, 13].mean()), .06, .21, 'share of dry tufts'); between(g['per_m2'], 10, 200, 'tufts to a square metre')
    j, _ = game.read(path[:-4] + '.grass.glb'); expect(len(j['meshes']) == len(g['meshes']) >= 2 and all(game._triangles(j, i) < 500 for i in range(len(j['meshes']))), f'the kinds of tuft, each small: {len(j["meshes"])}')
    expect(os.path.getsize(path) < 12e6, f'the meadow is {os.path.getsize(path):,} bytes')
    metric('bytes of the small meadow', os.path.getsize(path), better='lower'); metric('tufts of the small meadow', len(rows))


@case('game.check reports a white glow, a lost attribute, white colours and a field of real grass')
def _():
    m = exported(); mats = game.read(m['path'])[0]['materials']
    def glow(j): j['materials'][0].update(emissiveFactor=[1, 1, 1]); j['materials'][0]['pbrMetallicRoughness']['baseColorFactor'] = [0, 0, 0, 1]
    def lost(j):
        for me in j['meshes']: me['primitives'][0]['attributes'].pop('TEXCOORD_1', None)
    def field(j): j['accessors'][j['meshes'][0]['primitives'][0]['indices']]['count'] = 90_000
    def silent(j):
        for x in j['materials']: x.pop('extras', None)
    for change, word, where in ((glow, 'white glow', 'meadow.glb'), (lost, 'TEXCOORD_1 is missing', 'meadow.glb'), (silent, 'says nothing for the shader', 'meadow.glb'), (field, 'is no tuft', 'meadow.grass.glb')):
        notes = game.check(edited(word.split()[0], change, where), quiet=True); expect(flagged(notes, word), f'nothing says {word!r}: {notes}')
    def grassy(j):                                           # the ground, said to be grass and as heavy as a field of it
        me = next(x for x in j['meshes'] if x['name'].startswith('ground')); p = me['primitives'][0]; j['materials'][p['material']]['extras']['meadow']['kind'] = 'grass'; j['accessors'][p['indices']]['count'] = 90_000
    notes = game.check(edited('field', grassy), quiet=True); expect(flagged(notes, 'field of real grass'), f'nothing says a field: {notes}')
    p = edited('short', lambda j: None); open(p[:-4] + '.grass.bin', 'r+b').truncate(560)
    expect(flagged(game.check(p, quiet=True), 'places'), 'a cut list of places is not seen')


@case('the export leaves the scene as it was, does not bake the sun, and refuses a scatter that was made real')
def _():
    m = exported(); expect(m['before'] == m['after'], 'the scene is not as it was: ' + str([a != b for a, b in zip(m['before'], m['after'])]))
    g, t = small(); land.sun((.8, .2, .35)); other = out('other_sun.glb'); game.export(other, pixels={'turf': 256, 'rock': 128}); a, b = surfaces(m['path']), surfaces(other)
    for name, (e, att, _) in a.items():
        if 'COLOR_0' in att and e['kind'] in ('leaf', 'bark'): expect(att['COLOR_0'].shape == b[name][1]['COLOR_0'].shape and np.abs(att['COLOR_0'] - b[name][1]['COLOR_0']).max() < .01, f'{name}: the paint changed when the sun moved')
    cover = next(o for o in bpy.context.scene.objects if o.get('nature') == 'cover' and 'place' in o.modifiers)
    n = cover.modifiers['place'].node_group.nodes; last = next(x for x in n if x.type == 'GROUP_OUTPUT'); real = n.new('GeometryNodeRealizeInstances'); ng = cover.modifiers['place'].node_group
    was = last.inputs[0].links[0].from_socket; ng.links.new(was, real.inputs[0]); ng.links.new(real.outputs[0], last.inputs[0])
    try: game.export(out('real.glb'))
    except ValueError as e: expect('real' in str(e), f'refused, but it says: {e}')
    else: raise AssertionError('a scatter made real was written')


@case('the meadow read back with the engine recipe looks as the paint in Blender does', needs='eevee')
def _():
    m = exported(); stage(); camera(); game.load(m['path'], SUN); got = shot('read_back.png'); diff = np.abs(got - m['original'])
    expect(diff.mean() < 5 and (diff.max(2) > 40).mean() < .04, f'the picture differs by {diff.mean():.1f} of 255 in the mean, {(diff.max(2) > 40).mean():.1%} of it by more than 40')
    metric('mean difference of the read-back picture, of 255', round(float(diff.mean()), 2), better='lower')


@case('Godot builds the meadow: the shader compiles, every surface has it, the grass is a MultiMesh', needs='godot')
def _():
    m = exported(); proj = out('godot_meadow'); shutil.rmtree(proj, ignore_errors=True); os.makedirs(proj); scripts = os.path.join(ROOT, 'skills', 'blender-nature', 'scripts')
    for f in (*m['result']['files'], os.path.join(scripts, 'meadow.gd'), os.path.join(scripts, 'meadow.gdshader')): shutil.copy(f, proj)
    open(os.path.join(proj, 'project.godot'), 'w').write('config_version=5\n')
    open(os.path.join(proj, 'load.gd'), 'w').write('''extends SceneTree
func _initialize() -> void:
	var m: Node3D = load("res://meadow.gd").build("res://meadow.glb")
	var out := {"uniforms": load("res://meadow.gdshader").get_shader_uniform_list().size(), "surfaces": 0, "shaded": 0, "fields": 0, "instances": 0}
	for mi in m.find_children("*", "MeshInstance3D", true, false):
		for s in mi.mesh.get_surface_count():
			out["surfaces"] += 1
			if mi.mesh.surface_get_material(s) is ShaderMaterial: out["shaded"] += 1
	for f in m.find_children("*", "MultiMeshInstance3D", true, false):
		out["fields"] += 1
		out["instances"] += f.multimesh.instance_count
	print("RESULT ", JSON.stringify(out))
	m.free()
	quit()
''')
    exe = godot(); subprocess.run([exe, '--headless', '--import', '--path', proj], capture_output=True, text=True, timeout=300)
    r = subprocess.run([exe, '--headless', '--path', proj, '--script', 'load.gd'], capture_output=True, text=True, timeout=300)
    expect('SHADER ERROR' not in r.stdout + r.stderr, f'the shader does not compile: {(r.stdout + r.stderr)[-900:]}')
    line = next((l for l in r.stdout.splitlines() if l.startswith('RESULT ')), None); expect(line, f'Godot gave no answer: {r.stdout[-300:]} {r.stderr[-900:]}'); got = json.loads(line[7:])
    expect(got['uniforms'] >= 10 and got['shaded'] == got['surfaces'] >= 5 and got['fields'] == len(json.load(open(m['path'][:-4] + '.meadow.json'))['grass']['meshes']) and got['instances'] == len(m['places']), f'Godot has {got}')


if __name__ == '__main__': main()
