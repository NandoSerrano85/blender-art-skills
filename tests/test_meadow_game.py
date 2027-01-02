"""blender-nature, the drawn meadow in a game: game.export writes a meadow that holds the unlit paint, the masks, the leaf cards and the
grass as places. Every case reads the finished mesh, the written files or a render, not the settings.
"""
SECONDS = 101
import base64, io, json, math, os, re, shutil, struct, subprocess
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
    t = tree.grow('oak', height=3.5, detail=.03, at=(.9, 1.8, 0), seed=2); drawn.foliage(t, land.painted('leaf'), level='near'); t.wood.data.materials[0] = land.painted('bark')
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
    matrices = np.array([(game.C @ np.array(i.matrix_world) @ game.C.T)[:3].ravel() for i in dg.object_instances if i.is_instance and i.parent and i.parent.original.get('nature') == 'cover'])
    me = t.leaves.data; co = np.array([v.co for v in me.vertices], float); vn = np.array([n.vector for n in me.vertex_normals]); lv = np.array([l.vertex_index for l in me.loops]); ln = np.array([n.vector for n in me.corner_normals]); vn[lv] = ln
    _made.update(matrices=matrices, path=path, result=r, before=before, after=after, places=places, crown=(co, vn), original=shot('original.png'))
    return _made


def squares(m):
    """The squares of 9 m that each kind of tuft stands in: one MultiMesh each in Godot."""
    rows = game.places(m['path'][:-4] + '.places.json')
    return len({(int(r[12]), math.floor(r[3] / 9), math.floor(r[11] / 9)) for r in rows})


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


def picture_alpha(path, mat):
    from PIL import Image
    j, _ = game.read(path); raw = open(path, 'rb').read(); data = raw[28 + struct.unpack('<I', raw[12:16])[0]:]
    v = j['bufferViews'][j['images'][j['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']]['source']]['bufferView']]
    return np.array(Image.open(io.BytesIO(data[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']])).convert('RGBA'))[..., 3]


def edited(name, change, source='meadow.glb'):
    """A copy of the written files in a folder of its own, with the JSON of one .glb changed."""
    m = exported(); folder = out('edited_' + name); shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder)
    for f in m['result']['files']: shutil.copy(f, folder)
    p = os.path.join(folder, source); raw = open(p, 'rb').read(); n = struct.unpack('<I', raw[12:16])[0]; j = json.loads(raw[20:20 + n]); change(j)
    text = json.dumps(j).encode(); text += b' ' * (-len(text) % 4); rest = raw[20 + n:]
    open(p, 'wb').write(struct.pack('<4sII', b'glTF', 2, 20 + len(text) + len(rest)) + struct.pack('<I4s', len(text), b'JSON') + text + rest)
    return os.path.join(folder, 'meadow.glb')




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
            open_ = a['COLOR_0'][:, 3]; expect(e.get('card') and 'TEXCOORD_0' in a, 'leaf cards without their picture');  expect(open_.min() < .35 and open_.max() > .85, f'open in the alpha: {open_.min():.2f} .. {open_.max():.2f}')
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


@case('the leaf cards go as a picture that cuts out', needs='pillow')
def _():
    m = exported(); got = surfaces(m['path'])
    e, a, mat = next(v for v in got.values() if v[0]['kind'] == 'leaf'); img = picture_alpha(m['path'], mat)
    expect(mat.get('alphaMode') == 'MASK' and mat.get('doubleSided') and 'baseColorTexture' in mat['pbrMetallicRoughness'], f'the leaf material of the file does not cut out: {mat}')
    between(float((img > 127).mean()), .25, .75, 'share of the picture in the file that is leaf')


@case('grass goes as a few tufts and a list of places: where Blender has its instances, and no field of real meshes')
def _():
    m = exported(); path = m['path']; data = json.load(open(path[:-4] + '.meadow.json')); g = data['grass']; rows = game.places(path[:-4] + '.places.json')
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
    def bare(j):
        for x in j['materials']:
            if x['extras']['meadow'].get('card'): del x['pbrMetallicRoughness']['baseColorTexture']
    def silent(j):
        for x in j['materials']: x.pop('extras', None)
    for change, word, where in ((glow, 'white glow', 'meadow.glb'), (lost, 'TEXCOORD_1 is missing', 'meadow.glb'), (silent, 'says nothing for the shader', 'meadow.glb'), (bare, 'lost the picture', 'meadow.glb'), (field, 'is no tuft', 'meadow.grass.glb')):
        notes = game.check(edited(word.split()[0], change, where), quiet=True); expect(flagged(notes, word), f'nothing says {word!r}: {notes}')
    def grassy(j):                                           # the ground, said to be grass and as heavy as a field of it
        me = next(x for x in j['meshes'] if x['name'].startswith('ground')); p = me['primitives'][0]; j['materials'][p['material']]['extras']['meadow']['kind'] = 'grass'; j['accessors'][p['indices']]['count'] = 90_000
    notes = game.check(edited('field', grassy), quiet=True); expect(flagged(notes, 'field of real grass'), f'nothing says a field: {notes}')
    p = edited('short', lambda j: None); f = p[:-4] + '.places.json'; said = json.load(open(f)); said['float32'] = said['float32'][:7468]; json.dump(said, open(f, 'w'))
    expect(flagged(game.check(p, quiet=True), 'places'), 'a cut list of places is not seen')


@case('the export leaves the scene as it was, does not bake the sun, and refuses a scatter that was made real')
def _():
    m = exported(); expect(m['before'] == m['after'], 'the scene is not as it was: ' + str([a != b for a, b in zip(m['before'], m['after'])]))
    g, t = small(); land.sun((.8, .2, .35)); other = out('other_sun.glb'); how = dict(game.GRASS_SHADE); game.GRASS_SHADE.update(ground=0.0, foot=1.0)      # a second time: another sun, and no grass shade
    try: game.export(other, pixels={'turf': 256, 'rock': 128})
    finally: game.GRASS_SHADE.update(how)
    a, b = surfaces(m['path']), surfaces(other)
    def ground(path, got):
        e, att, mat = next(v for k, v in got.items() if k.startswith('ground')); img = picture(path, mat); h, w = img.shape[:2]; uv = att['TEXCOORD_0']
        c = img[np.clip((uv[:, 1] * h).astype(int), 0, h - 1), np.clip((uv[:, 0] * w).astype(int), 0, w - 1)]; soil = att['TEXCOORD_1'][:, 1]; return c[soil < .1].mean(), c[soil > .9].mean(), c.mean(1), att
    (turf, path_, shaded, att), (bare, bare_path, plain, _) = ground(m['path'], a), ground(other, b)
    off_path = att['TEXCOORD_1'][:, 1] < .1; between(float(np.corrcoef((shaded / np.maximum(plain, 1))[off_path], att['COLOR_0'][off_path, 3])[0, 1]), -1, -.6, 'the ground is darkest where the grass stands thickest')
    def blades(path):                                             # (foot, tip): mean colour of the tufts' points low on the blade and high
        j, get = game.read(path[:-4] + '.grass.glb'); att = [x['primitives'][0]['attributes'] for x in j['meshes']]; col = np.concatenate([get(x['COLOR_0'])[:, 1] for x in att]); along = np.concatenate([get(x['TEXCOORD_1'])[:, 1] for x in att])
        return col[along < .15].mean(), col[along > .85].mean()
    (foot, tip), (bare_foot, bare_tip) = blades(m['path']), blades(other)
    between(float(foot / bare_foot), .5, .75, 'the foot of a blade against the same blade without its shade'); near(float(tip / bare_tip), 1, .03, 'its tip')
    between(float(turf / bare), .75, .96, 'the ground under the grass against the same ground without its shade'); near(float(path_ / bare_path), 1, .04, 'the path, where no grass stands')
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
	var cards := 0
	var shadows := 0
	var kinds := {}
	var ends := {}
	for f in m.find_children("*", "MultiMeshInstance3D", true, false):
		ends[snappedf(f.visibility_range_end, 0.1)] = true
	for mi in m.find_children("*", "MeshInstance3D", true, false):
		for s in mi.mesh.get_surface_count():
			var mat: ShaderMaterial = mi.mesh.surface_get_material(s)
			kinds[str(mi.name) + ("/%d" % s if s > 0 else "")] = mat.get_shader_parameter("kind")
	out["kinds"] = kinds
	out["ends"] = ends.keys()
	if out["surfaces"] == 0:          # the files of a lost export: nothing more to ask
		print("RESULT ", JSON.stringify(out))
		quit()
		return
	var level: Node3D = load("res://meadow.gd").build("res://meadow.glb", null, 40.0, 120.0)
	var first: MeshInstance3D = level.find_children("*", "MeshInstance3D", true, false)[0]
	out["range"] = [first.visibility_range_begin, first.visibility_range_end]
	level.free()
	for mi in m.find_children("*", "MeshInstance3D", true, false):
		for s in mi.mesh.get_surface_count():
			if mi.mesh.surface_get_material(s).get_shader_parameter("card") == true: cards += 1
	for f in m.find_children("*", "MultiMeshInstance3D", true, false):
		if f.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF: shadows += 1
	out["cards"] = cards
	out["grass_shadows"] = shadows
	print("RESULT ", JSON.stringify(out))
	m.free()
	quit()
''')
    exe = godot(); subprocess.run([exe, '--headless', '--import', '--path', proj], capture_output=True, text=True, timeout=300)
    r = subprocess.run([exe, '--headless', '--path', proj, '--script', 'load.gd'], capture_output=True, text=True, timeout=300)
    expect('SHADER ERROR' not in r.stdout + r.stderr, f'the shader does not compile: {(r.stdout + r.stderr)[-900:]}')
    line = next((l for l in r.stdout.splitlines() if l.startswith('RESULT ')), None); expect(line, f'Godot gave no answer: {r.stdout[-300:]} {r.stderr[-900:]}'); got = json.loads(line[7:])
    expect(got['uniforms'] >= 10 and got['shaded'] == got['surfaces'] >= 5 and got['fields'] == squares(m) and got['instances'] == len(m['places']) and got['cards'] == 1 and got['grass_shadows'] == 0, f'Godot has {got}')
    rows = game.places(m['path'][:-4] + '.places.json'); kinds = {n: k for n, k in got['kinds'].items()}
    painted = {name: e for name, (e, _, _) in surfaces(m['path']).items()}; expect({painted[n]['kind'] for n in kinds} >= {'turf', 'rock', 'leaf', 'bark'}, f'surfaces in Godot: {kinds}')
    for n, k in kinds.items():
        want = {'rock': 1, 'leaf': 2, 'grass': 3}.get(painted[n]['kind'], 0)
        expect(k == want, f'{n} is painted as {painted[n]["kind"]} and lit as kind {k}')
    expect(got['range'] == [40.0, 120.0], f"build(begin, end) gives the meshes {got['range']}")
    expect(got['ends'] == [40.0 + 13.5], f"a square of grass is left out past {got['ends']} m")
    for gone, word in (('meadow.places.json', 'places where'), ('meadow.grass.glb', 'grass.glb is missing'), ('meadow.meadow.json', 'meadow.json is missing')):
        os.remove(os.path.join(proj, gone))
        if os.path.exists(side := os.path.join(proj, gone + '.import')): os.remove(side)          # else Godot serves what it imported before
        r = subprocess.run([exe, '--headless', '--path', proj, '--script', 'load.gd'], capture_output=True, text=True, timeout=120)
        expect(word in r.stdout + r.stderr, f'{gone} is lost and Godot does not say it: {(r.stdout + r.stderr)[-600:]}')

# ------------------------------------------------------------------ what the scene holds, and what of it is written
def stone(name='stone'):
    """A 4 m ground and one boulder on it: a meadow that is quick to write."""
    stage(); g = land.ground((4, 4)); b = land.boulder((.8, .6, .5), at=(0, 0, 0), on=g); b.name = name; return g, b


def meshes(path): j, _ = game.read(path); return {n['name']: game._triangles(j, n['mesh']) for n in j['nodes'] if 'mesh' in n}


def small_export(name): return game.export(out(name + '.glb'), pixels={'turf': 64, 'rock': 64})


def says(findings, word): return any(word in str(f) for f in findings)


@case("'//meadow.glb' is written beside the .blend, and is refused before the .blend is saved")
def _():
    stone(); was = os.getcwd(); os.chdir(os.path.dirname(out('x')))      # were it not refused, it would be written where the test runs
    try: game.export('//meadow.glb')
    except ValueError as e: expect('saved' in str(e), f'refused, but it says: {e}')
    else: raise AssertionError('a // path was taken with no .blend to stand beside')
    finally: os.chdir(was)
    folder = out('saved'); shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, 'a.blend'))
    game.export('//meadow.glb', pixels={'turf': 64, 'rock': 64}); expect(os.path.exists(os.path.join(folder, 'meadow.glb')), 'nothing beside the .blend')
    expect(not game.check('//meadow.glb', quiet=True), 'game.check does not find it by the same name')


@case('what is written is the mesh as its modifiers leave it: Array, Mirror and Displace')
def _():
    _, b = stone(); me = b.data; one = sum(len(p.vertices) - 2 for p in me.polygons)
    a = b.modifiers.new('a', 'ARRAY'); a.count = 3; a.relative_offset_displace = (1.5, 0, 0); small_export('array'); near(meshes(out('array.glb'))['stone'], 3 * one, 2, 'triangles of an Array of 3')
    b.modifiers.clear(); b.location.x = 1.0; b.modifiers.new('m', 'MIRROR').mirror_object = bpy.data.objects.new('middle', None); bpy.context.scene.collection.objects.link(b.modifiers['m'].mirror_object)
    small_export('mirror'); near(meshes(out('mirror.glb'))['stone'], 2 * one, 2, 'triangles of a Mirror')
    b.modifiers.clear(); b.location.x = 0; small_export('still'); d = b.modifiers.new('d', 'DISPLACE'); d.direction = 'X'; d.strength = 1.0; d.mid_level = 0.0; small_export('pushed')
    at = lambda n: surfaces(out(n + '.glb'))['stone'][1]['POSITION'][:, 0].mean()
    near(float(at('pushed') - at('still')), 1.0, .02, 'metres a Displace moved the stone in the file')


@case('a crown comes with its wood, hidden things stay out, and what is not written is named')
def _():
    g, b = stone(); t = tree.grow('oak', height=2.5, detail=.03, at=(1, 1, 0), seed=2); drawn.foliage(t, land.painted('leaf'), level='far'); t.wood.data.materials[0] = land.painted('bark')
    bpy.ops.mesh.primitive_monkey_add(size=.4); bpy.context.object.name = 'Hero'; c = land.boulder((.4, .4, .3), at=(-1, -1, 0), on=g); c.name = 'put away'; c.hide_render = True
    r = game.export(out('chosen.glb'), objects=[g, b, t.wood], pixels={'turf': 64, 'rock': 64}); got = meshes(out('chosen.glb'))
    expect(t.leaves.name in got and t.wood.name in got, f'the wood was asked for and its crown did not come: {list(got)}')
    expect(says(r['notes'], 'Hero'), f"a model that is not written is not named: {r['notes']}")
    r = small_export('all'); expect('put away' not in meshes(out('all.glb')), 'a hidden stone was written')


@case('a meadow loaded to compare is not written again')
def _():
    stone(); flora.cover(bpy.data.objects['ground'], [land.tuft(seed=0)], per_m2=8); first = small_export('first'); n = len(meshes(out('first.glb')))
    game.load(out('first.glb')); r = small_export('again'); near(len(meshes(out('again.glb'))), n, 0, 'meshes of the second export')
    near(len(game.places(out('again.places.json'))), len(game.places(out('first.places.json'))), 0, 'tufts of the second export')


@case('a picture tree on its way into a game is named, and a tree for a game that lost its card paint is a must')
def _():
    stone(); t = tree.grow('oak', height=2.5, detail=.01, seed=2, at=(1, 1, 0)); drawn.foliage(t, land.painted('leaf'), cards=400); t.wood.data.materials[0] = land.painted('bark'); r = small_export('picture')
    for who, f in (('export', r['notes']), ('check', game.check(out('picture.glb'), quiet=True))): expect(says(f, "level='near'"), f'{who} lets a picture tree pass: {f}')
    stone(); t = tree.grow('oak', height=2.5, detail=.01, seed=2, at=(1, 1, 0)); drawn.foliage(t, land.painted('leaf'), level='near'); t.wood.data.materials[0] = land.painted('bark'); t.leaves.data.materials[0] = land.painted('leaf'); r = small_export('plain')
    for who, f in (('export', r['notes']), ('check', game.check(out('plain.glb'), quiet=True))): expect(flagged(f, 'lost their paint') and any(x.severity == 'must fix' for x in f), f'{who} writes solid squares without a word: {f}')


@case("the user's bake settings, samples and selection come back, and do not stop the export")
def _():
    g, b = stone(); sc = bpy.context.scene; sc.render.bake.use_selected_to_active = True; sc.cycles.samples = 77
    for o in sc.objects: o.select_set(o == b)
    bpy.context.view_layer.objects.active = b; before = state(); small_export('settings')
    expect(sc.render.bake.use_selected_to_active and sc.cycles.samples == 77, f'settings not put back: {sc.render.bake.use_selected_to_active}, {sc.cycles.samples} samples')
    expect([o.name for o in bpy.context.selected_objects] == [b.name] and bpy.context.view_layer.objects.active == b, 'the selection is not as it was')
    expect(state() == before, 'the scene is not as it was')


@case('one pair of tints of the scene is the pair written; paint that is not of land.py and a missing mask are named')
def _():
    stage(); g = land.ground((4, 4), material=land.painted('turf', sun='#ffcc88', shade='#223366')); r = small_export('tints')
    data = json.load(open(out('tints.meadow.json'))); expect((data['sun'], data['shade']) == ('#ffcc88', '#223366'), f"the json says {data['sun']}, {data['shade']}")
    b = land.boulder((.8, .6, .5), on=g); r = small_export('two'); expect(says(r['notes'], 'several pairs'), f"two pairs and no word: {r['notes']}")
    m = bpy.data.materials.new('my own'); b.data.materials[0] = m; g.data.attributes.remove(g.data.attributes['soil']); r = small_export('own')
    expect(says(r['notes'], 'my own'), f"paint that is not of land.py is not named: {r['notes']}"); expect(says(r['notes'], "'soil'"), f"ground without soil passes: {r['notes']}")


@case('the load order on the page loads: each script as a module, in that order, with none on the path')
def _():
    page = open(os.path.join(ROOT, 'skills', 'blender-nature', 'SKILL.md'), encoding='utf-8').read(); folder = os.path.join(ROOT, 'skills', 'blender-nature', 'scripts')
    names = re.findall(r'`(\w+)`', next(l for l in page.splitlines() if 'send every file as a module' in l).split('before your own code:')[1])
    expect(len(names) >= 11 and 'game' in names, f'the page names {names}')
    import sys, types
    was = {n: sys.modules.pop(n) for n in names if n in sys.modules}; path = list(sys.path); sys.path[:] = [p for p in path if os.path.abspath(p) != folder]
    try:
        for name in names:
            m = types.ModuleType(name); sys.modules[name] = m; m.__file__ = name + '.py'
            with open(os.path.join(folder, name + '.py'), encoding='utf-8') as f: exec(compile(f.read(), name + '.py', 'exec'), m.__dict__)
    except ImportError as e: raise AssertionError(f'the order of the page does not load: {name} says {e}')
    finally:
        for n in names: sys.modules.pop(n, None)
        sys.modules.update(was); sys.path[:] = path


@case('grass hidden in the viewport is written whole and stays hidden; collections that are off are not written; what has no faces is named')
def _():
    g, b = stone(); sc = bpy.context.scene; tufts = [land.tuft(seed=0)]
    one = flora.cover(g, tufts, per_m2=8, seed=1); two = flora.cover(g, [land.tuft(seed=1)], per_m2=8, seed=2); total = one['count'] + two['count']
    aside = bpy.data.collections.new('aside'); sc.collection.children.link(aside); sc.collection.objects.unlink(two); aside.objects.link(two); bpy.context.view_layer.update()
    one.hide_set(True); two.hide_viewport = True; bpy.context.view_layer.layer_collection.children['aside'].hide_viewport = True
    r = small_export('hidden'); near(len(game.places(out('hidden.places.json'))), total, 0, 'tufts of two hidden fields'); bpy.context.view_layer.update()
    expect(one.hide_get() and two.hide_viewport and two.name not in sc.collection.objects, 'the fields were not hidden again')
    off = bpy.data.collections.new('off'); sc.collection.children.link(off); off.hide_render = True
    left = bpy.data.collections.new('left out'); sc.collection.children.link(left)
    for c, name in ((off, 'switched off'), (left, 'not in the layer')):
        x = land.boulder((.4, .4, .3), at=(-1, -1, 0), on=g); x.name = name; sc.collection.objects.unlink(x); c.objects.link(x)
    bpy.context.view_layer.layer_collection.children['left out'].exclude = True
    small_export('off'); expect(not {'switched off', 'not in the layer'} & set(meshes(out('off.glb'))), f"a collection that is off was written: {list(meshes(out('off.glb')))}")
    t = tree.grow('birch', height=3.0, detail=.03, at=(1, 1, 0)); t.wood.data.materials[0] = land.painted('bark'); r = small_export('birch')
    expect(says(r['notes'], t.leaves.name) and any(x.severity != 'note' for x in r['notes'] if t.leaves.name in str(x)), f"the leaves are lost without a word: {r['notes']}")
    stale = small_export('birch2'); flora_ = [o for o in sc.objects if o.get('nature') == 'cover']
    for o in flora_: o.hide_render = True
    r = small_export('hidden'); expect(says(r['notes'], 'earlier export'), f"the old grass files stay without a word: {r['notes']}")


@case('a far tree raises no false alarm, a tuft name of the user is no clash, a path object is taken, and the sun the paint reads is written')
def _():
    import pathlib
    g, _ = stone(); flora.cover(g, [land.tuft(seed=0)], per_m2=8); mine = bpy.data.objects.new('tuft_00', None); bpy.context.scene.collection.objects.link(mine)
    for o in [o for o in bpy.context.scene.objects if o.type == 'LIGHT']: bpy.data.objects.remove(o)
    lamp = bpy.data.objects.new('my sun', bpy.data.lights.new('my sun', 'SUN')); bpy.context.scene.collection.objects.link(lamp); lamp.data.energy = 100.0; lamp.rotation_euler = (math.radians(60), 0, math.radians(90))
    t = tree.grow('oak', detail=.15, seed=1); drawn.foliage(t, land.painted('leaf'), level='far'); t.wood.data.materials[0] = land.painted('bark'); bpy.context.view_layer.update()
    r = game.export(pathlib.Path(out('far.glb')), pixels={'turf': 64, 'rock': 64}); f = game.check(out('far.glb'), quiet=True); expect(not f, f'a far tree of full size: {f}')
    data = json.load(open(out('far.meadow.json'))); way = lamp.matrix_world.to_3x3() @ Vector((0, 0, 1))
    near(float(np.abs(np.array(data['sun_direction']) - (way.x, way.z, -way.y)).max()), 0, .002, "the direction of the user's own sun")
    expect(mine.name == 'tuft_00', 'the object of the user was renamed')


@case('the mass of each card, the colours of the user and the weight of a rock arrive in the file')
def _():
    stage(); g = land.ground((4, 4)); t = tree.grow('oak', height=2.5, detail=.03, seed=2, at=(1, 1, 0))
    drawn.foliage(t, land.painted('leaf', colors=('#a03020', '#c05030', '#e0a040')), level='near'); me = t.leaves.data
    mass = np.empty(len(me.vertices), np.int32); me.attributes['mass'].data.foreach_get('value', mass); small_export('red')
    e, a, _ = next(v for k, v in surfaces(out('red.glb')).items() if (v[0] or {}).get('kind') == 'leaf'); col = a['COLOR_0'][:, :3]
    expect((col[:, 0] > col[:, 1] + .03).all(), f"the user's red leaves are written {col.mean(0).round(2)}")
    P = np.array([v.co for v in me.vertices]); at = {tuple(k): m for k, m in zip(np.round(P @ np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]), 3), mass)}      # the file holds each mesh in its own space
    pairs = [(at[k], round(float(v) * 64 - .5)) for p, v in zip(a['POSITION'], a['TEXCOORD_1'][:, 1]) if (k := tuple(np.round(p, 3))) in at]
    expect(len(pairs) > len(a['POSITION']) * .9 and np.mean([x == y for x, y in pairs]) > .99, f'the mass of a card is not its ball: {len(pairs)} found, {np.mean([x == y for x, y in pairs]):.2f} agree')


@case('a lost file is a finding, not a crash')
def _():
    m = exported()
    for gone, word in (('meadow.places.json', 'places.json'), ('meadow.grass.glb', 'grass.glb'), ('meadow.glb', 'meadow.glb is missing')):
        p = edited('lost_' + gone.replace('.', '_'), lambda j: None); os.remove(os.path.join(os.path.dirname(p), gone))
        f = game.check(p, quiet=True); expect(flagged(f, word) and any(x.severity == 'must fix' for x in f), f'{gone} is gone and check says {f}')
    def put(name, text):
        p = edited(name.replace('.', '_') + '_bad', lambda j: None); open(os.path.join(os.path.dirname(p), name), 'w').write(text); return game.check(p, quiet=True)
    os.remove((p := edited('no_json', lambda j: None))[:-4] + '.meadow.json'); expect(flagged(game.check(p, quiet=True), 'meadow.json'), 'a lost meadow.json')
    expect(flagged(put('meadow.places.json', '{"float32": "AAA'), 'cannot be read'), 'a cut places.json')
    n = len(game.places(exported()['path'][:-4] + '.places.json'))
    expect(flagged(put('meadow.places.json', json.dumps({'float32': base64.b64encode(bytes(56 * n)).decode()})), 'no size'), 'places that are all zero')


@case('copies of a tree share their meshes in the file')
def _():
    g, _ = stone(); t = tree.grow('oak', height=2.5, detail=.03, seed=2, at=(1, 1, 0)); drawn.foliage(t, land.painted('leaf'), level='far'); t.wood.data.materials[0] = land.painted('bark')
    for at in ((-1.2, 1, 0), (-1, -1.2, 0)):
        w = t.wood.copy(); c = t.leaves.copy(); bpy.context.scene.collection.objects.link(w); bpy.context.scene.collection.objects.link(c); c.parent = w; c.matrix_parent_inverse = t.leaves.matrix_parent_inverse.copy(); w.location = at
    small_export('grove'); j, _ = game.read(out('grove.glb')); crowns = {n['mesh'] for n in j['nodes'] if n.get('extras', {}).get('nature') == 'crown'}
    expect(sum(n.get('extras', {}).get('nature') == 'crown' for n in j['nodes']) == 3 and len(crowns) == 1, f'3 trees of one mesh are written as {len(crowns)} crowns')


@case('the json, the masks and the card picture say what the scene has: sun, level distances, moss, grass cover, rows in no order')
def _():
    m = exported(); path = m['path']; data = json.load(open(path[:-4] + '.meadow.json')); got = surfaces(path)
    way = Vector(SUN).normalized(); near(float(np.abs(np.array(data['sun_direction']) - (way.x, way.z, -way.y)).max()), 0, .002, 'sun direction, y up')
    expect(data['levels'] == {'near>middle': 40.0, 'middle>far': 120.0}, f"level distances {data['levels']}")
    moss = max(float(a['TEXCOORD_1'][:, 1].max()) for e, a, _ in got.values() if e['kind'] == 'rock'); between(moss, .2, 1.0, 'moss mask of the mossy boulder')
    rows = game.places(path[:-4] + '.places.json'); x, z = rows[:, 3], rows[:, 11]
    between(float(max(abs(np.corrcoef(np.arange(len(rows)), v)[0, 1]) for v in (x, z))), 0, .12, 'a row and where its tuft stands go together: the rows are in an order')
    want = m['matrices']
    order = lambda a: a[np.lexsort((np.round(a[:, 11], 3), np.round(a[:, 3], 3)))]; near(float(np.abs(order(rows[:, :12]) - order(want)).max()), 0, .002, 'turn and size of the tufts against Blender')
    e, a, _ = next(v for k, v in got.items() if k.startswith('ground')); cover = a['COLOR_0'][:, 3]; P = a['POSITION'][:, [0, 2]]; T = rows[:, [3, 11]]
    thick = np.array([(np.linalg.norm(T - p, axis=1) < .35).sum() for p in P[::7]]); between(float(np.corrcoef(thick, cover[::7])[0, 1]), .6, 1.0, 'grass cover of the ground against the tufts that stand there')
    img = np.array(land.card_picture().pixels[:], np.float32).reshape(-1, 4); between(float(img[img[:, 3] < .5][:, 0].min()), .5, 1.0, 'grey behind the leaves, so that no dark rim comes with the mipmaps')


@case('the numbers of the Godot shader are the numbers of game.py')
def _():
    code = open(os.path.join(ROOT, 'skills', 'blender-nature', 'scripts', 'meadow.gdshader')).read()
    def of(name): return tuple(float(x) for x in re.search(rf'uniform vec\d {name}\b[^=]*= vec\d\(([^)]*)\)', code)[1].split(','))
    for name, want in (('step_', game.STEP), ('rock_full', game.ROCK_FULL), ('grass_low', game.GRASS_LOW), ('grass_far', game.GRASS_FAR)): expect(of(name) == tuple(float(v) for v in want), f'{name} is {of(name)} in the shader, {want} in game.py')
    L = game.LEAF
    for text in (f"opened - 0.5) * {L['open_gain']}", f"smoothstep({L['half'][0]}, {L['half'][1]}, l)", f"smoothstep({L['full'][0]}, {L['full'][1]}, l)", f"full * {L['highlight']}", f"{L['deep']} * shade_tint", f"shade_tint, {L['between']})"):
        expect(text in code, f'the leaf light of game.py ({text}) is not in the shader')


@case('the inside of a game crown is darker than its leaves, and many masses stay within the budget of far')
def _():
    stage(); t = tree.grow('oak', detail=.15, seed=1); drawn.foliage(t, land.painted('leaf'), level='near'); me = t.leaves.data
    op = np.empty(len(me.vertices), np.float32); me.attributes['open'].data.foreach_get('value', op); uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers['picture'].data.foreach_get('uv', uv); lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lv)
    core = np.zeros(len(op), bool); core[lv[np.abs(uv.reshape(-1, 2) - land.CARD_SOLID).max(1) < 1e-5]] = True
    between(float(op[~core].mean() - op[core].mean()), .35, 2, 'how much more open the leaves are than the dark inside')
    t = tree.grow('oak', detail=.15, seed=1, name='many'); drawn.foliage(t, land.painted('leaf'), level='far', masses=100); f = nc.level(t, quiet=True); expect(not f, f'100 masses break the budget of far: {f}')
    me = t.leaves.data; uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers['picture'].data.foreach_get('uv', uv); cards = int((np.abs(uv.reshape(-1, 2) - land.CARD_SOLID).max(1) > 1e-5).sum()) // 4
    between(cards, 500, 1100, 'leaf cards left beside the dark balls of 100 masses')
    have = sum(len(p.vertices) - 2 for o in (t.wood, t.leaves) for p in o.data.polygons); crown_ = sum(len(p.vertices) - 2 for p in t.leaves.data.polygons)
    was = drawn.LEVELS['far']; drawn.LEVELS['far'] = (crown_ + have) // 2
    try: expect(flagged(nc.level(t, quiet=True), 'budget'), 'the budget counts the crown alone: the wood is triangles too')
    finally: drawn.LEVELS['far'] = was


@case('a tree for a game is not read as a grown one by nature_check.check')
def _():
    for species, level in (('beech', 'far'), ('maple', 'middle'), ('beech', 'near')):
        stage(); t = tree.grow(species, detail=.1, seed=5); drawn.foliage(t, land.painted('leaf'), level=level); t.wood.data.materials[0] = land.painted('bark')
        bad = [f for f in nc.check(t, quiet=True) if f.severity != 'note']; expect(not bad, f'{species} at {level}: {bad}')



# ------------------------------------------------------------------ drawn by Godot
DRAW = '''extends SceneTree
# draws the scene that the page's script builds, as written and changed: one picture for each change, and what the first tufts are
var frames := 0
var shot := 0
var scene: Node3D
var meadow: Node3D
var cam: Camera3D
var sun: DirectionalLight3D
var weak: DirectionalLight3D
var eye := Transform3D()
var shine := Transform3D()
const SHOTS := ["as_written", "low_sun", "moved", "second_sun", "far", "far_bare", "bare", "night"]
var tufts: Array = []
var uniforms := {}
var objects := {}

func setup() -> void:
	scene = load("res://main.gd").new()
	sun = DirectionalLight3D.new(); sun.name = "DirectionalLight3D"; scene.add_child(sun)
	cam = Camera3D.new(); scene.add_child(cam)
	cam.keep_aspect = Camera3D.KEEP_WIDTH; cam.fov = rad_to_deg(2.0 * atan(36.0 / 2.0 / 32.0))
	eye = Transform3D(Basis(), Vector3(0.5, 3.4, 7.5)).looking_at(Vector3(0, 1.1, -0.8))
	var env := Environment.new(); env.background_mode = Environment.BG_COLOR; env.background_color = Color8(137, 179, 220)
	var we := WorldEnvironment.new(); we.environment = env; scene.add_child(we)
	root.size = Vector2i(320, 200)
	root.add_child(scene)
	cam.transform = eye; cam.current = true
	meadow = scene.get_child(scene.get_child_count() - 1)
	shine = sun.transform
	for field in meadow.find_children("grass_0_*", "MultiMeshInstance3D", true, false):
		for i in mini(8, field.multimesh.instance_count):
			var t: Transform3D = field.multimesh.get_instance_transform(i)
			tufts.append([t.basis.x.x, t.basis.y.x, t.basis.z.x, t.origin.x, t.basis.x.y, t.basis.y.y, t.basis.z.y, t.origin.y, t.basis.x.z, t.basis.y.z, t.basis.z.z, t.origin.z])
	for mi in meadow.find_children("*", "MeshInstance3D", true, false):
		var m: ShaderMaterial = mi.mesh.surface_get_material(0)
		var said := []
		for name in ["sun_tint", "shade_tint", "far_ground"]:
			var v = m.get_shader_parameter(name)
			said.append(null if v == null else [v.x, v.y, v.z] if v is Vector3 else [v.r, v.g, v.b])
		uniforms[str(mi.name)] = said

func change(what: String) -> void:
	meadow.transform = Transform3D(); cam.transform = eye; sun.transform = shine; cam.far = 4000.0
	if weak != null: weak.queue_free(); weak = null
	var grass := meadow.find_children("*", "MultiMeshInstance3D", true, false)
	for f in grass: f.visible = not what.ends_with("bare")
	if what == "moved":      # the meadow moved, turned and made twice as large, the camera and the sun with it: the same picture
		var by := Transform3D(Basis(Vector3.UP, 2.1).scaled(Vector3(2, 2, 2)), Vector3(100, 0, -40))
		meadow.transform = by
		cam.transform = Transform3D((by.basis * eye.basis).orthonormalized(), by * eye.origin)
		sun.transform = Transform3D(Basis(Vector3.UP, 2.1) * shine.basis, shine.origin)
	if what == "low_sun":      # the same bearing, 8 degrees above the ground
		var way := shine.basis.z
		var flat := Vector3(way.x, 0, way.z).normalized() * cos(deg_to_rad(8.0))
		sun.look_at_from_position((flat + Vector3.UP * sin(deg_to_rad(8.0))) * 10.0, Vector3.ZERO)
	if what == "night":      # the sun 30 degrees under the ground
		var under := shine.basis.z
		var level := Vector3(under.x, 0, under.z).normalized() * cos(deg_to_rad(30.0))
		sun.look_at_from_position((level - Vector3.UP * sin(deg_to_rad(30.0))) * 10.0, Vector3.ZERO)
	if what == "second_sun":
		weak = DirectionalLight3D.new(); scene.add_child(weak); weak.light_energy = 0.1
		weak.look_at_from_position(Vector3(5, 3, -4), Vector3.ZERO)
	if what.begins_with("far"):      # sixty metres away through a narrow lens: the same framing, and every tuft gone
		var aim := Vector3(0, 1.1, -0.8)
		var back := (eye.origin - aim).normalized()
		cam.transform = Transform3D(eye.basis, aim + back * 60.0)
		cam.fov = rad_to_deg(2.0 * atan(36.0 / 2.0 / 32.0 * eye.origin.distance_to(aim) / 60.0))
		sun.directional_shadow_max_distance = 100.0
	else:
		cam.fov = rad_to_deg(2.0 * atan(36.0 / 2.0 / 32.0)); sun.directional_shadow_max_distance = 100.0

func _process(_d: float) -> bool:
	frames += 1
	if frames == 1: setup(); change(SHOTS[0])
	if frames < 8 or (frames - 8) % 6 != 0: return false
	root.get_texture().get_image().save_png("res://%s.png" % SHOTS[shot])
	objects[SHOTS[shot]] = root.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE, Viewport.RENDER_INFO_OBJECTS_IN_FRAME)
	shot += 1
	if shot == SHOTS.size():
		var dry := 0
		for f in meadow.find_children("*", "MultiMeshInstance3D", true, false):
			for i in f.multimesh.instance_count: dry += int(floor(f.multimesh.get_instance_custom_data(i).r))
		print("RESULT ", JSON.stringify({"tufts": tufts, "uniforms": uniforms, "objects": objects, "dry": dry}))
		return true
	change(SHOTS[shot])
	return false
'''


@case('Godot draws the meadow from the script on the page as Blender has it: moved and turned, from far off, and under two suns', needs=('godot', 'pillow'))
def _():
    from PIL import Image
    m = exported(); proj = out('godot_drawn'); shutil.rmtree(proj, ignore_errors=True); os.makedirs(proj); skill = os.path.join(ROOT, 'skills', 'blender-nature')
    for f in (*m['result']['files'], os.path.join(skill, 'scripts', 'meadow.gd'), os.path.join(skill, 'scripts', 'meadow.gdshader')): shutil.copy(f, proj)
    page = open(os.path.join(skill, 'references', 'engine-shader.md'), encoding='utf-8').read(); expect('```gdscript\n' in page, 'the page gives no whole script')
    open(os.path.join(proj, 'main.gd'), 'w').write(page.split('```gdscript\n')[1].split('```')[0])
    open(os.path.join(proj, 'draw.gd'), 'w').write(DRAW); open(os.path.join(proj, 'project.godot'), 'w').write('config_version=5\n')
    exe = godot(); subprocess.run([exe, '--headless', '--import', '--path', proj], capture_output=True, text=True, timeout=300)
    screen = ['xvfb-run', '-a', '-s', '-screen 0 640x480x24'] if shutil.which('xvfb-run') else []
    env = {k: v for k, v in os.environ.items() if not (k in ('VK_DRIVER_FILES', 'VK_ICD_FILENAMES') and v == '/dev/null')}      # CI hides the Vulkan driver from Blender; Godot gets it
    r = subprocess.run([*screen, exe, '--audio-driver', 'Dummy', '--rendering-method', 'forward_plus', '--rendering-driver', 'vulkan', '--path', proj, '--script', 'draw.gd'], capture_output=True, text=True, timeout=600, env=env)
    said = r.stdout + r.stderr; expect('SHADER ERROR' not in said and 'SCRIPT ERROR' not in said, f'Godot reports: {said[-1200:]}')
    line = next((l for l in r.stdout.splitlines() if l.startswith('RESULT ')), None); expect(line and os.path.exists(os.path.join(proj, 'bare.png')), f'Godot drew nothing (on Linux without a screen it needs xvfb and a Vulkan driver, mesa-vulkan-drivers): {said[-1200:]}')
    got = json.loads(line[7:]); pics = {n: np.array(Image.open(os.path.join(proj, n + '.png')).convert('RGB'), float) for n in ('as_written', 'low_sun', 'moved', 'second_sun', 'far', 'far_bare', 'bare', 'night')}
    def apart(a, b): d = np.abs(pics[a] - pics[b]); return float(d.mean()), float((d.max(2) > 30).mean())
    rows = game.places(m['path'][:-4] + '.places.json'); mine = rows[rows[:, 12] == 0][:, :12]; have = np.array(got['tufts']); expect(len(have) >= 20, f'{len(have)} tufts read back')
    near(float(max(np.abs(mine - h).max(1).min() for h in have)), 0, 1e-4, 'the tufts of the MultiMesh against the places of the file: turned, sized and placed')
    near(got['dry'], float(rows[:, 13].sum()), 0, 'dry tufts in the MultiMeshes')
    data = json.load(open(m['path'][:-4] + '.meadow.json'))
    for name, (sun_, shade, far_) in got['uniforms'].items():
        for have_, want in ((sun_, data['sun']), (shade, data['shade'])): near(float(np.abs(np.array(have_) - [int(want[i:i + 2], 16) / 255 for i in (1, 3, 5)]).max()), 0, .01, f'the tint {want} of {name}')
        expect((far_ is not None) == name.startswith('ground'), f'only the ground darkens where the grass is gone: {name} has {far_}')
    metric('Godot against Blender, mean difference of 255', round(float(np.abs(pics['as_written'] - m['original']).mean()), 2), better='lower')
    between(float(np.abs(pics['as_written'] - m['original']).mean()), 0, 8.0, 'Godot against the paint in Blender, mean difference of 255')
    between(float((np.abs(pics['as_written'] - m['original']).max(2) > 40).mean()), 0, .08, 'share of the picture that differs by more than 40')
    crown = np.zeros(m['original'].shape[:2], bool); crown[:110, 120:260] = True
    crown &= (m['original'][..., 1] > m['original'][..., 2] + 30) & (pics['as_written'][..., 1] > pics['as_written'][..., 2] + 30)
    between(float(np.abs(pics['as_written'] - m['original'])[crown].mean()), 0, 12.0, 'the leaves of the crown against Blender: both sides of a card lit alike')
    between(apart('as_written', 'bare')[1], .05, 1, 'share of the picture that is grass')
    blades = np.abs(pics['as_written'] - pics['bare']).max(2) > 40; blades &= pics['as_written'][..., 1] > pics['as_written'][..., 2] + 30
    between(float(pics['low_sun'][blades][:, 1].mean() / pics['as_written'][blades][:, 1].mean()), .4, .97, 'blades under a sun 8 degrees high against the same blades: they shade each other')
    between(apart('as_written', 'moved')[1], 0, .02, 'moved, turned and twice as large: share of the picture that changed')
    between(apart('as_written', 'second_sun')[0], 0, .5, 'a second sun a tenth as strong changes nothing')
    between(apart('far', 'far_bare')[0], 0, .6, 'sixty metres off there is no blade to draw')
    near(got['objects']['far'], got['objects']['far_bare'], 0, 'things drawn sixty metres off: the squares of grass are left out, not folded away one tuft at a time')
    expect(got['objects']['as_written'] > got['objects']['bare'], f"no square of grass is drawn near by: {got['objects']}")
    lit = np.abs(pics['as_written'] - (137, 179, 220)).max(2) > 30; between(float(pics['night'][lit].mean()), 0, 12.0, 'the meadow under a sun below the ground, of 255')
    def turf(name): c = pics[name][105:, :125]; return float(c[(c[..., 1] > c[..., 2] + 30) & (c[..., 1] >= c[..., 0])][:, 1].mean())      # the green ground left of the tree
    between(turf('far') / turf('as_written'), .88, 1.12, 'where the grass thinned away the ground has its tone: green far against near')
    metric('green of the far ground against the grass', round(turf('far') / turf('as_written'), 2))


if __name__ == '__main__': main()
