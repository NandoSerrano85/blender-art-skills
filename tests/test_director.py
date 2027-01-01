"""blender-art-director: the review measurements call out each fault they claim to catch on pictures made for the purpose, the review sheet
is built from a real scene, and the doctor reports what this Blender can do.
"""
SECONDS = 440
import contextlib, io, math, os
from harness import case, expect, near, between, metric, flagged, main, use, out, have
use('blender-modeling', 'blender-lighting-render', 'blender-art-director')
import bpy
import numpy as np
import build as b, studio as s, finding, review

H, W = 120, 160


def picture(lo=.08, hi=.92, colour=(1, 1, 1)):
    """A soft ramp from dark to light: a picture with a real dark and a real light and nothing wrong with it."""
    g = np.linspace(lo, hi, W, dtype=np.float32)[None, :].repeat(H, 0)
    return np.dstack([g * colour[0], g * colour[1], g * colour[2], np.ones((H, W), np.float32)])


def disc(cx=.5, cy=.5, r=.3):
    y, x = np.mgrid[0:H, 0:W]; return (((x / W - cx) * W / H) ** 2 + (y / H - cy) ** 2 < r * r).astype(np.float32)


def faults(pic, mask=None): return [text for ok, text in review.measure(pic, mask) if not ok]


@case('a sound picture raises nothing')
def _():
    m = disc(); p = picture(); p[m > .5, :3] = (.15, .4, .7)
    expect(not faults(p, m), f'{faults(p, m)}')


@case('fault: burnt out, buried in black, flat, over-saturated')
def _():
    p = picture(); p[:20, :, :3] = 1.0; expect(flagged(review.measure(p), 'burnt out'), 'a burnt strip went unnoticed')
    p = picture(); p[:20, :, :3] = 0.0; expect(flagged(review.measure(p), 'pure black'), 'a black strip went unnoticed')
    expect(flagged(review.measure(picture(.4, .6)), 'flat'), 'a picture with tones from 0.4 to 0.6 went unnoticed')
    p = picture(); p[:60, :, :3] = (.9, .05, .05); expect(flagged(review.measure(p), 'saturated'), 'a picture half pure red went unnoticed')
    expect(not flagged(review.measure(picture()), 'burnt') and not flagged(review.measure(picture()), 'flat'), 'the sound ramp was faulted')


@case('a saturated colour is not called burnt out, and is said for what it is')
def _():
    p = picture(); p[:30, :, :3] = (1.0, .45, .2); got = review.measure(p)
    expect(not [t for ok, t in got if not ok and 'burnt' in t] and any('saturated' in t and 'maximum' in t for _, t in got), f'{got}')
    expect([t.severity for ok, t in got if not ok and 'maximum' in t] == ['note'], f'it is a note, not a line that says all is well: {got}')
    for white in ((1.0, 1.0, .98), (1.0, .9, .8), (1.0, 1.0, .6)):          # warm light: blue, and then green, never get there
        p = picture(); p[:30, :, :3] = white; p[:30, :, 2] = np.linspace(white[2] - .4, white[2], W)[None, :]; p[:30, :, 2] = np.minimum(p[:30, :, 2], 1)
        expect(flagged(review.measure(p), 'burnt out to white'), f'{white}, grown out of tones: white to the eye')
    p = picture(); p[:30, :, :3] = (1.0, .9, .8); expect(not flagged(review.measure(p), 'burnt'), 'one even cream is a colour that was chosen')


@case('a backdrop of one plain colour is not burnt, the same colour on an object is, and a transparent background is not black')
def _():
    p = picture(); p[:30, :, :3] = (1.0, .96, .85); nothing = np.zeros(p.shape[:2], np.float32); everything = nothing + 1
    got = review.measure(p, solid=nothing); expect(not flagged(got, 'burnt') and flagged(got, 'backdrop colour'), f'{got}')
    p[:30, :, 2] = np.linspace(.3, .85, p.shape[1])[None, :]; expect(flagged(review.measure(p, solid=everything), 'burnt out to white'), 'the same cream in tones on an object')
    expect(not flagged(review.measure(p, solid=nothing), 'burnt'), 'tones behind everything are a backdrop')
    p[:30, :, :3] = 1.0; expect(flagged(review.measure(p, solid=nothing), 'burnt out to white'), 'a plain white backdrop stays a should fix')
    p = np.dstack([picture(), np.ones((60, 100), np.float32)]) if picture().shape[-1] == 3 else picture(); p[:40] = 0
    expect(not flagged(review.measure(p), 'pure black'), f'what is transparent is not black: {review.measure(p)}')


@case('fault: the subject touches the frame, is tiny, or melts into the background')
def _():
    p = picture(.3, .7); m = disc(.12, .5, .3); p[m > .5, :3] = (.1, .3, .8)
    expect(flagged(review.measure(p, m), 'touches or leaves the frame'), 'a subject cut by the left edge went unnoticed')
    m = disc(.5, .5, .08); p = picture(.3, .7); p[m > .5, :3] = (.1, .3, .8)
    expect(flagged(review.measure(p, m), 'fills'), 'a subject filling 2 % of the frame went unnoticed')
    p = np.dstack([np.full((H, W, 3), .5, np.float32), np.ones((H, W), np.float32)]); m = disc(); p[m > .5, :3] = .53
    expect(flagged(review.measure(p, m), 'melts into the background'), 'a grey subject on the same grey went unnoticed')


@case('pictures are measured as saved, 8-bit and 16-bit alike', slow=True)
def _():
    sc = bpy.context.scene; sc.world.color = (.2, .2, .2); sc.render.engine = 'CYCLES'; sc.cycles.samples = 1; sc.view_settings.view_transform = 'Standard'
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    sc.render.resolution_x = sc.render.resolution_y = 16; sc.render.resolution_percentage = 100; sc.render.image_settings.file_format = 'PNG'; vals = {}
    for depth in ('8', '16'):
        sc.render.image_settings.color_depth = depth; sc.render.filepath = out(f'grey{depth}.png'); bpy.ops.render.render(write_still=True); vals[depth] = float(review.load(sc.render.filepath)[8, 8, 0])
    between(vals['8'], .15, .6, 'the grey of the world as it is saved for the screen'); near(vals['16'], vals['8'], .02, 'the same grey read from a 16-bit file')


@case('fit shrinks by averaging and keeps the mean')
def _():
    p = picture(); q = review.fit(p, 40, 30); expect(q.shape[:2] == (30, 40), f'shape {q.shape}'); near(float(q[..., 0].mean()), float(p[..., 0].mean()), .01, 'mean tone after shrinking')


@case('the review sheet is built from a real scene: eight panels, and the measurements', slow=True)
def _():
    o = b.box('crate', (1, 1, 1), round=.06); m = bpy.data.materials.new('wood'); m.use_nodes = True; o.data.materials.append(m)
    s.three_point([o]); s.sweep([o]); cam = s.camera([o], size=(320, 240)); s.settings('draft'); before = cam.matrix_world.copy()
    path = out('sheet.png'); notes = review.sheet(path, subject=[o], cell=96, samples=8)
    expect(os.path.exists(path), 'no sheet was written')
    a = review.load(path); foot = a.shape[0] - 2 * 72; expect(a.shape[1] == 4 * 96 and 16 <= foot <= 90, f'the sheet is {a.shape[1]} x {a.shape[0]}, expected 384 x 144 and a foot with the stamp')
    expect(finding.marked(path) and finding.marked(path)['engine'] == 'CYCLES', f'the sheet does not say what made it: {finding.marked(path)}'); expect(float(a[-foot:].max()) > .7 > .3 > float(np.median(a[-foot:])), 'the foot has no words on it')
    expect(isinstance(notes, list) and len(notes) >= 4 and all(isinstance(n, tuple) and len(n) == 2 for n in notes), f'notes: {notes}')
    expect((cam.matrix_world - before).to_3x3().col[0].length < 1e-5, 'the camera was left turned after the turnaround')
    expect(bpy.context.view_layer.material_override is None, 'the clay material was left on the scene')
    sil = 1 - a[10:62, 2 * 96 + 20:3 * 96 - 20, 0]; expect(sil.max() > .8, 'the shape panel shows no subject')
    expect(not flagged(notes, 'touches or leaves the frame'), f'a subject framed by the kit was faulted: {notes}')
    metric('review sheet: seconds at the smallest size', 0)


@case('every name the static rule calls gone is gone on this Blender, and the version probe can ask all its questions')
def _():
    import version_probe as vp
    expect(vp.still_there() == [], f'tests/version_probe.py lists these as gone, and this Blender ({bpy.app.version_string}) has them: {vp.still_there()}')
    here = [('use_raytracing', None, ('prop', 'SceneEEVEE'), ''), ('ShaderNodeTexNoise', None, ('type',), ''), ('BLENDER_EEVEE', None, ('engine',), ''), ('shade_smooth', None, ('op', 'object.shade_smooth'), '')]
    expect(vp.still_there(here) == [n for n, *_ in here], f'the check must find what is really there, or it proves nothing: {vp.still_there(here)}')
    got = vp.run(); bad = {k: v for k, v in got.items() if v.startswith('error:')}
    expect(len(got) > 60 and not bad, f'the probe could not ask {len(bad)} of its {len(got)} questions on this Blender: {bad}')
    expect(got['version: Blender'] == bpy.app.version_string and got['compositor: scene.compositing_node_group'] == 'yes' and got['materials: Principled: Emission Strength default'] == '0', f'answers that hold on every Blender 5: {got}')

@case('the version traps written on the skill pages hold on this Blender: every row that names an API is asked here')
def _():
    # The rows that issue 37 added to the "Version traps" tables of the pitfalls pages, as questions to the Blender this runs on.
    # "from 5.2" means 5.2 and every later release, so a row is wrong on a release exactly when this case fails there.
    import version_probe as vp
    a = vp.run(); V = bpy.app.version[:2]; here = bpy.app.version_string
    def says(q, want, row): expect(a[q] == want, f'{row}: on Blender {here} "{q}" answers {a[q]!r}; the page says {want!r}')
    def lists(q, word, there, row): expect((word in a[q].split(', ')) == there, f'{row}: on Blender {here} "{q}" answers {a[q]!r}; the page says {word} is {"there" if there else "not there"}')
    yes = lambda there: 'yes' if there else 'no'
    # blender-lighting-render
    says('render: eevee.use_soft_shadows', 'no', 'Soft Shadows are gone'); says('render: light.use_shadow', 'yes', 'shadows are switched per light')
    says('compositor: CompositorNodeComposite', 'no', 'no Composite node'); expect(a['compositor: Glare node: glare_type property; inputs'].startswith('no, ') and 'Type' in a['compositor: Glare node: glare_type property; inputs'].split(', '), f'the Glare node has an input named Type and no glare_type: {a["compositor: Glare node: glare_type property; inputs"]}')
    says('materials: Sky Texture kinds', 'SINGLE_SCATTERING, MULTIPLE_SCATTERING, PREETHAM, HOSEK_WILKIE', 'the four sky kinds'); says('materials: Sky Texture: default kind, and the old name', "default MULTIPLE_SCATTERING, 'NISHITA' refused", 'Nishita is refused')
    views = a['render: view transforms, and the default']; expect(views.endswith('default AgX') and all(v in views for v in ('Filmic', 'Standard', 'Khronos PBR Neutral', 'ACES')), f'AgX is the default view and the others can be chosen: {views}')
    says('render: eevee volumetric_samples, volumetric_tile_size', 'yes, yes', 'the volumetric settings that remain'); says('render: eevee.use_volumetric_shadows, and its default', 'yes, no', 'volumetric shadows are off by default')
    says("render: file_format = 'FFMPEG'", "refused at first, accepted once media_type is 'VIDEO'", 'video needs media_type first'); says('render: file formats with AVIF', yes(V >= (5, 1)), 'AVIF from 5.1')
    # blender-cel-shading
    lists('materials: shader nodes named Raycast or Lighting', 'ShaderNodeRaycast', V >= (5, 1), 'Raycast from 5.1'); lists('materials: shader nodes named Raycast or Lighting', 'ShaderNodeShadowRaycast', V >= (5, 3), 'Shadow Raycast from 5.3')
    says('materials: ShaderNodeShaderToRGB', 'yes', 'Shader to RGB on every Blender 5')
    # blender-textures
    says('files: image.import_as_mesh_planes', 'yes', 'Images as Planes is built in'); says('materials: mesh.vertex_colors beside color_attributes', 'yes, yes', 'vertex_colors still answers beside color_attributes')
    thin = a['materials: Principled: Thin Wall; a dispersion input']; expect(thin.startswith(yes(V >= (5, 2))) and ('Dispersion' in thin) == (V >= (5, 3)), f'Thin Wall from 5.2, dispersion from 5.3: on {here} the answer is {thin!r}')
    says('materials: Normal Map node: convention', yes(V >= (5, 1)), 'the Normal Map convention switch from 5.1')
    # blender-modeling
    for word in ('Density', 'Distribution Mask', 'Minimum Distance'): lists('hair and scatter: Scatter on Surface inputs', word, True, 'Scatter on Surface')
    for word in ('EMITTER', 'HAIR'): lists('hair and scatter: particle systems: kinds and what they draw', word, True, 'particle systems still exist')
    addons = a['add-ons: bundled: A.N.T. Landscape, Sapling, LoopTools, Images as Planes, 3D Print, Rigify']; expect('ant_landscape: no' in addons and 'add_curve_sapling: no' in addons and 'io_import_images_as_planes: no' in addons, f'A.N.T. Landscape, Sapling and the Images as Planes add-on are not in a stock Blender: {addons}')
    says('files: wm.collada_import; wm.collada_export', 'no, no', 'Collada is removed')
    says('hair and scatter: an input of a Geometry Nodes modifier is set at', 'modifier.properties.inputs.<identifier>.value' if V >= (5, 2) else 'modifier[identifier]', 'where a modifier input is set')
    lists('hair and scatter: Curve to Tube inputs', 'Miter Scale', V >= (5, 3), 'Curve to Tube gains Miter Scale in 5.3')
    # blender-character-modeling
    says('hair and scatter: object.quick_fur; curves.convert_from_particle_system', 'yes, yes', 'quick_fur')
    for word in ('Generate Hair Curves', 'Interpolate Hair Curves', 'Clump Hair Curves', 'Frizz Hair Curves', 'Trim Hair Curves'): lists('hair and scatter: hair node groups that ship', word, True, 'the bundled hair groups')
    hair = 'hair and scatter: Generate Hair Curves inputs'
    lists(hair, 'Surface Rest Position', V < (5, 2), 'the hair input names of 5.0 and 5.1')
    for word in ('Resting Surface', 'Hair Surface', 'Attach to Surface', 'Surface Source'): lists(hair, word, V >= (5, 2), 'the hair input names from 5.2')
    says('sculpt: brush.sculpt_tool; brush.sculpt_brush_type', 'no, yes', 'sculpt_tool is gone'); says('sculpt: brush.asset_activate', 'yes', 'brushes are assets')
    says('add-ons: bundled: MPFB (the successor of MakeHuman)', 'mpfb: no', 'MPFB is not part of Blender')
    # blender-character-animation
    says('files: wm.fbx_import; import_scene.fbx; export_scene.fbx', 'yes, yes, yes', 'FBX both ways'); says('compositor: sequence_editor.sequences; .strips', 'no, yes', 'sequences became strips')
    says('animation: anim.convert_legacy_action', yes(V == (5, 0)), 'convert_legacy_action is there on 5.0 only')
    lists('files: export_scene.gltf; its compression options', 'export_meshopt_compression_enable', V >= (5, 2), 'meshopt export from 5.2'); lists('files: export_scene.gltf; its compression options', 'export_draco_mesh_compression_enable', True, 'Draco export')



@case('the doctor reports the version, the engines and whether Eevee can draw', slow=True)
def _():
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        import doctor
    text = said.getvalue()
    expect(bpy.app.version_string in text and 'Engines:' in text and 'Eevee is called' in text and 'View transforms:' in text, f'the report lacks a line:\n{text}')
    expect(('Eevee can draw here' in text) == have('eevee') or 'Eevee' in text, text)
    expect(doctor.eevee_draws() == ('Eevee can draw here' in text), 'the probe and the report disagree')
    named = text.split('Eevee is called ')[1].split()[0]
    expect(named in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items], f'the doctor names {named}, which this Blender does not have')


# ------------------------------------------------------------------ hero.py: one asset, one mode, every check
@case('hero.check gathers the checks of the companion skills for the marked mode, the worst first')
def _():
    import hero
    o = b.box('crate', (1, 1, 1), round=.05); o.data.materials.append(bpy.data.materials.new('wood')); hero.mark([o], 'pbr_ultra'); r = hero.check(quiet=True)
    expect({'mesh_check.hero', 'material_check.hero'} <= {x.check for x in r}, f'{[(x.check, str(x)) for x in r]}'); expect([x.severity for x in r] == sorted((x.severity for x in r), key=finding.ORDER.index), 'not the worst first')
    hero.mark([o], 'stylized_toon'); expect('cel_check.hero' in {x.check for x in hero.check(quiet=True)}, 'the toon mode does not ask cel_check'); hero.mark([o], None); expect('hero' not in o, 'the mark stayed')
    for bad in (lambda: hero.check(quiet=True), lambda: hero.mark([o], 'shiny'), lambda: hero.check([o], quiet=True)):
        try: bad(); expect(False, 'accepted without a mode')
        except ValueError: pass


@case('fault: a skill that is not installed is named as not checked')
def _():
    import hero
    o = b.box('crate', (1, 1, 1)); real = hero._skill; hero._skill = lambda n: None if n == 'material_check' else real(n)
    try: expect(flagged(hero.check([o], 'pbr_ultra', quiet=True), 'not checked', 'blender-textures'), 'a missing skill was passed over in silence')
    finally: hero._skill = real


@case('hero.build stylized_toon: from detailed parts to toon materials that read the baked colour, with lines')
def _():
    import hero
    h_ = b.blob('head', [((0, 0, 0), .3)]); h_.data.materials.append(bpy.data.materials.new('skin')); h_.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.8, .4, .2, 1)
    k = b.box('band', (.62, .62, .1), round=.02); k.data.materials.append(bpy.data.materials.new('cloth')); r = hero.build([h_, k], out('herotoon/a'), 'stylized_toon', faces=2000, size=256, ao_samples=2, quiet=True)
    n = [x for x in hero.check(r['parts'], quiet=True) if not flagged([x], 'under the')]; expect(not n, f'{n}'); base = r['parts'][0].data.materials[0]['cel']['base']; want = (.8, .4, .2); got = [int(base[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    near(max(abs(((g + .055) / 1.055) ** 2.4 - w) for g, w in zip(got, want)), 0, .03, 'the colour the shadow is worked out from')


@case('the comparison tool measures models from files: triangles, parts, maps, doubled UVs, a hole, and one that cannot be read does not stop the rest', slow=True)
def _():
    import sys, os, bpy
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools')); import compare
    at = os.path.dirname(out('compare/ours/a.glb'))
    for name, holes in (('whole', 0), ('hole', 6)):
        bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=7); o = bpy.context.object; img = bpy.data.images.new('paint', 64, 64); m = bpy.data.materials.new('m'); o.data.materials.append(m)
        t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img; m.node_tree.links.new(t.outputs[0], m.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
        if holes:
            for l in o.data.uv_layers[0].data: l.uv = (l.uv.x % .5 * .9, l.uv.y)
            import bmesh; bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=bm.faces[60:60 + holes], context='FACES'); bm.to_mesh(o.data); bm.free()
        bpy.ops.export_scene.gltf(filepath=os.path.join(at, name + '.glb'))
    open(os.path.join(at, 'zz.glb'), 'w').write('not a model'); rows = {r['model'].split('/')[-1]: r for r in compare.compare(out('compare/result'), [at])}
    a, h = rows['whole'], rows['hole']; expect(a['faces'] == 24 * 10 * 2 + 48 and a['parts'] == a['shells'] == 1 and a['maps'] == 'color' and a['size'] == '64 x 64', str(a)); expect(a['open'] == 0 < h['open'], f"{a['open']} {h['open']}")
    expect(a['quads'] > .8, f"only {a['quads']:.0%} paired up again"); expect(a['overlap'] < .02 < .3 < h['overlap'], f"{a['overlap']} {h['overlap']}"); expect('error' in rows['zz'], str(rows['zz']))
    expect(os.path.getsize(out('compare/result/sheet.png')) > 5000 and 'whole' in open(out('compare/result/table.md')).read(), 'no sheet or table')


@case('the documented order works: mark, build, check; the mark goes over to the light parts, and two heroes are counted apart')
def _():
    use('blender-modeling', 'blender-textures', 'blender-cel-shading'); import build as b
    import hero
    def pair(name, x):
        out = []
        for part, z, colour in (('body', 0, (.6, .3, .2, 1)), ('lid', .55, (.2, .3, .6, 1))):
            o = b.box(f'{name} {part}', (.5, .5, .4 if part == 'body' else .1), round=.03, at=(x, 0, z)); m = bpy.data.materials.new(f'{name} {part} stuff'); m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = colour; o.data.materials.append(m); out.append(o)
        return out
    parts = pair('jar', 0); hero.mark(parts, 'pbr_ultra'); r = hero.build(parts, out('order/a'), faces=2000, size=128, ao_samples=2, quiet=True)
    small = lambda fs: [f for f in fs if 'under the' not in f]
    for what in (r['parts'], parts, None): n = small(hero.check(what, quiet=True)); expect(not n, f'after the documented order: {n}')
    expect(not any('hero' in p for p in parts) and all(l['hero'] == 'pbr_ultra' for l in r['parts']), 'the mark did not go over')
    q = hero.build(pair('urn', 2), out('order/b'), faces=2000, size=128, ao_samples=2, quiet=True); import mesh_check
    names = [row[0] for row in mesh_check.check(quiet=True)[0] if row[0].startswith('hero asset')]; expect(len(names) == 2, f'two heroes in a scene were counted as {names}'); n = small(hero.check(quiet=True)); expect(not n, f'{n}')


@case('hero.build: a faint sheen on the detailed part is as faint in the exported glTF, and the detailed material stays as it was')
def _():
    use('blender-modeling', 'blender-textures'); import build as b, json, struct
    import hero
    o = b.box('cushion', (.5, .5, .3), round=.05); m = bpy.data.materials.new('velvet'); n = m.node_tree.nodes['Principled BSDF']; n.inputs['Sheen Weight'].default_value = .05; o.data.materials.append(m)
    r = hero.build([o], out('sheen/a'), faces=500, size=32, ao_samples=2, quiet=True); f = out('sheen.glb'); bpy.ops.object.select_all(action='DESELECT')
    for l in r['parts']: l.hide_set(False); l.select_set(True)
    bpy.ops.export_scene.gltf(filepath=f, use_selection=True)
    with open(f, 'rb') as h: d = h.read()
    got = json.loads(d[20:20 + struct.unpack('<I', d[12:16])[0]])['materials'][0].get('extensions', {}).get('KHR_materials_sheen', {}).get('sheenColorFactor')
    expect(got and max(abs(c - .05) for c in got) < 1e-3, f'the file says {got}'); expect(abs(n.inputs['Sheen Weight'].default_value - .05) < 1e-6, 'the material of the detailed part was changed')


@case('fault: hero.check sees turned faces, a skin that crosses itself and a normal map read as colour; least= and faces= reach the checks')
def _():
    use('blender-modeling', 'blender-textures'); import build as b, bmesh
    import hero
    o = b.box('pot', (1, 1, 1), round=.1); o.data.materials.append(bpy.data.materials.new('clay')); nt = o.data.materials[0].node_tree; t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.new('pot_normal', 8, 8); t.image.pack(); n = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(t.outputs[0], n.inputs['Color']); nt.links.new(n.outputs[0], nt.nodes['Principled BSDF'].inputs['Normal'])
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); bmesh.ops.reverse_faces(bm, faces=bm.faces[:3]); bm.to_mesh(o.data); bm.free()
    k = b.box('knot', (1, 1, 1), round=0, at=(3, 0, 0)); b.subdivide(k, 3, 3); b.bake(k)
    for v in k.data.vertices: v.co.z -= 1.6 * (v.co.z > .3)
    got = hero.check([o, k], 'pbr_ultra', quiet=True); expect(flagged(got, 'point opposite ways') and flagged(got, 'pass through the same skin') and flagged(got, 'normal map', 'read as sRGB'), f'{got}')
    expect(flagged(hero.check([o], 'pbr_ultra', quiet=True), 'single skin') and not flagged(hero.check([o], 'pbr_ultra', least=1, quiet=True), 'single skin'), 'least= does not reach the check'); expect(flagged(hero.check([o], 'pbr_ultra', faces=(1, 5), quiet=True), 'hero budget of 5'), 'faces= does not reach the check')


@case('building the toon look twice keeps its colours; a colour for no material is an error; a work surface is not a face')
def _():
    use('blender-modeling', 'blender-textures', 'blender-cel-shading'); import build as b
    import hero
    o = b.box('work surface', (.6, .6, .6), round=.05); o.data.materials.append(bpy.data.materials.new('skin')); k = b.box('headlight', (.3, .3, .3), round=.05, at=(1, 0, 0)); k.data.materials.append(bpy.data.materials.new('glass'))
    for turn in 'ab':
        r = hero.build([o, k], out('twice/' + turn), 'stylized_toon', colors={'skin': '#112233'}, faces=1000, size=32, ao_samples=2, quiet=True); expect(r['parts'][0].data.materials[0]['cel']['base'].lower() == '#112233', f'round {turn}: {r["parts"][0].data.materials[0]["cel"]["base"]}')
    expect(not hero._faces([o, k]) and not hero._faces(r['parts']), 'a work surface or a headlight was taken for a face'); o.name = 'Head.L'; expect(hero._faces([o]), 'a head was not')
    try: hero.build([o, k], out('twice/c'), 'stylized_toon', colors={'skim': '#112233'}, quiet=True); expect(False, 'a colour for no material was accepted')
    except ValueError as e: expect('skim' in str(e), str(e))
@case('fault: a toon asset can be built from a set of parts; a part that is switched off is checked like the others; built twice it is still one asset')
def _():
    use('blender-modeling', 'blender-textures', 'blender-cel-shading'); import build as b, bmesh
    import hero
    parts = [b.box('pot', (1, 1, 1), round=.1), b.box('lid', (1, 1, .2), round=.05, at=(0, 0, .7))]
    for o, c in zip(parts, ((.6, .3, .2, 1), (.2, .3, .6, 1))): m = bpy.data.materials.new(o.name + ' stuff'); m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = c; o.data.materials.append(m)
    more = dict(faces=1000, size=128, ao_samples=2, quiet=True); r = hero.build(set(parts), out('set/a'), 'stylized_toon', **more); expect(len(r['parts']) == 2, str(r))
    hero.build(parts, out('set/b'), **more); hero.mark(r['parts'], None); r = hero.build(parts, out('set/b'), **more); n = [f for f in hero.check(quiet=True) if 'under the' not in f]; expect(not n, f'after building twice: {n}')
    lid = r['parts'][1]; bm = bmesh.new(); bm.from_mesh(lid.data); bm.faces.ensure_lookup_table(); bmesh.ops.reverse_faces(bm, faces=bm.faces[:1]); bm.to_mesh(lid.data); bm.free(); lid.hide_render = True; expect(flagged(hero.check(quiet=True), 'point opposite ways'), 'a part that is switched off was passed over in silence')


# ------------------------------------------------------------------ the narrow views (issue 32)
from mathutils import Matrix, Vector


def raises(kind, fn, words):
    try: fn()
    except kind as e: expect(words in str(e), f'the error does not say "{words}": {e}')
    else: expect(False, f'no {kind.__name__} was raised: {words}')


def stage(size=(160, 120), lit=True):
    "A scene with a camera that looks along +Y at the origin, and a sun."
    sc = bpy.context.scene; sc.world = bpy.data.worlds.new('w'); sc.render.engine = 'CYCLES'; sc.cycles.samples = 2
    sc.render.resolution_x, sc.render.resolution_y = size; sc.render.resolution_percentage = 100
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.location = (0, -10, 0); cam.rotation_euler = (math.pi / 2, 0, 0); cam.data.lens = 50
    if lit: sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun); sun.rotation_euler = (.8, 0, .4); sun.data.energy = 3
    return sc


def cube(name, at=(0, 0, 0), dims=(1, 1, 1), colour=None, mats=()):
    o = b.box(name, dims, at=at, round=0)
    if colour: m = bpy.data.materials.new(name + ' paint'); m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*colour, 1); o.data.materials.append(m)
    for m in mats: o.data.materials.append(m)
    return o


def state():
    "Everything a view could leave changed."
    sc, vl = bpy.context.scene, bpy.context.view_layer; vl.update(); r = sc.render
    data = {k: sorted(x.name for x in getattr(bpy.data, k) if x.name != 'Render Result') for k in ('objects', 'meshes', 'materials', 'cameras', 'lights', 'worlds', 'scenes', 'images', 'node_groups', 'collections')}
    objs = [(o.name, o.hide_render, o.hide_viewport, o.hide_get(), o.is_holdout, o.select_get(), o.instance_type, [(m.name, m.show_render, m.show_viewport, getattr(m, 'levels', 0)) for m in o.modifiers], [s.material and s.material.name for s in o.material_slots], [round(x, 5) for v in o.matrix_world for x in v]) for o in sc.objects]
    return (data, objs, sc.camera and sc.camera.name, vl.material_override, vl.objects.active and vl.objects.active.name, sc.world and sc.world.name, r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath, r.film_transparent, r.use_compositing, r.use_border, r.use_motion_blur,
            r.image_settings.file_format, sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure, sc.cycles.samples)


def untouched(fn):
    before = state(); got = fn(); after = state()
    expect(before == after, f'the scene was left changed: {[(a, b_) for a, b_ in zip(before, after) if a != b_]}'); return got


def sound(view, *words):
    "The findings of a view, as text; the picture is there and carries its stamp."
    expect(os.path.getsize(view) > 200 and finding.marked(view) and finding.marked(view)['blender'] == bpy.app.version_string, f'no stamped picture at {view}')
    return view.findings


def grid(name='land', size=4.0, n=8):
    me = bpy.data.meshes.new(name); V = [(size * (i / n - .5), size * (j / n - .5), 0) for j in range(n + 1) for i in range(n + 1)]
    me.from_pydata(V, [], [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)])
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def paint(o, name, values, kind='FLOAT', domain='POINT'):
    a = o.data.attributes.new(name, kind, domain)
    for d, v in zip(a.data, values): setattr(d, 'color' if 'COLOR' in kind else 'value', (v, v, v, 1) if 'COLOR' in kind else v)


@case('fault: a mask that is all black, all white, one grey or out of range is found, and a sound one is not', slow=True)
def _():
    stage(); o = grid(); P = len(o.data.vertices)
    paint(o, 'none', [0.0] * P); paint(o, 'all', [1.0] * P); paint(o, 'flat', [.5] * P); paint(o, 'wild', [v.co.x for v in o.data.vertices]); paint(o, 'half', [float(v.co.x > 0) for v in o.data.vertices]); paint(o, 'faint', [.01 * (v.co.x > 0) for v in o.data.vertices])
    def got(name): return sound(untouched(lambda: review.mask(o, name, out(f'mask_{name}.png'), cell=64)))
    for name, word, how in (('none', 'all black', 'must fix'), ('faint', 'all black', 'must fix'), ('all', 'all white', 'must fix'), ('flat', 'one even grey', 'should fix'), ('wild', 'outside 0 to 1', 'should fix')):
        f = got(name); expect([x.severity for x in f] == [how] and word in f[0] and name in f[0], f'{name}: {[(x.severity, str(x)) for x in f]}')
    expect(got('half') == [], 'a sound mask was faulted')


@case('the caption of a mask painted in three meanings gives the share of each', slow=True)
def _():
    stage(); o = grid()
    paint(o, 'shade', [0.0 if v.co.x < -.1 else .5 for v in o.data.vertices]); paint(o, 'ramp', [v.co.x / 4 + .5 for v in o.data.vertices]); paint(o, 'half', [float(v.co.x > 0) for v in o.data.vertices])
    real, said = finding.caption, []
    def words(text, *a, **k): said.append(text); return real(text, *a, **k)
    def got(name):
        said.clear(); finding.caption = words
        try: review.mask(o, name, out(f'mask_{name}_words.png'), names=('top',), cell=64)
        finally: finding.caption = real
        return next(w for w in said if isinstance(w, str) and w.startswith('Mask:'))
    three = got('shade'); expect('black on 44%' in three and 'mid grey on 56%' in three and 'white on 0%' in three, three)
    for name, share in (('ramp', '50%'), ('half', '44%')): w = got(name); expect(f'mean value {share}' in w and 'white on' not in w, f'{name}: {w}')
    paint(o, 'soft', [min(max(v.co.x, 0), .5) for v in o.data.vertices]); soft = got('soft'); expect('white on 0%' in soft and 'mid grey' in soft, f'a soft border from 0 to 0.5: {soft}')
    m = o.modifiers.new('s', 'SUBSURF'); m.subdivision_type = 'SIMPLE'; m.levels = m.render_levels = 2
    three = got('shade'); expect('black on' in three and 'mid grey on' in three and 'white on 0%' in three, f'subdivided: {three}')


@case('fault: every view that looks through the camera says the same when there is none', slow=True)
def _():
    sc = stage(); cube('floor', at=(0, 0, -1), dims=(20, 20, .1)); cube('thing'); sc.camera = None; bpy.data.objects.remove(bpy.data.objects['cam']); said = {}
    for name in ('sheet', 'clay', 'blackout', 'regions', 'top_with_camera'):
        try: getattr(review, name)(path=out(f'nocam_{name}.png'))
        except Exception as e: said[name] = f'{type(e).__name__}: {e}'
    expect(len(said) == 5 and len(set(said.values())) == 1 and said['blackout'].startswith('ValueError: the scene has no camera'), f'{said}')


@case('fault: a sheet of a scene with nothing to draw says so', slow=True)
def _():
    stage(); a = bpy.data.objects.new('rig', bpy.data.armatures.new('rig')); bpy.context.scene.collection.objects.link(a)
    raises(ValueError, lambda: untouched(lambda: review.sheet(out('nothing.png'), cell=64, samples=1)), 'nothing to draw')


@case('the clay view stays grey under lamps that burn it to white, and the exposure is put back', slow=True)
def _():
    sc = stage(); sc.view_settings.view_transform = 'Standard'; cube('a', dims=(2, 2, 2)).rotation_euler = (.4, 0, .7); bpy.data.objects['sun'].data.energy = 30
    real, said = finding.caption, []
    def words(text, *a, **k): said.append(text); return real(text, *a, **k)
    finding.caption = words
    try: a = review.load(untouched(lambda: review.clay(path=out('clay_hot.png'), width=160)))[:120, :, :3]
    finally: finding.caption = real
    expect(float((a.min(-1) > .99).mean()) < .01 and any('stops for this picture' in str(t) for t in said), f'{float((a.min(-1) > .99).mean()):.2f} white; {said[:2]}')


@case('the shape panel leaves the set out, and the sheet says why it has no blackout', slow=True)
def _():
    stage(); cube('floor', at=(0, 0, -1), dims=(30, 30, .1)); cube('wall', at=(0, 3, 0), dims=(30, .1, 30)); cube('thing')
    v = out('set_out.png'); notes = review.sheet(v, cell=160, samples=1, turns=False)
    shape = review.load(v)[:120, 320:480, 0]; dark_ = float((shape[40:] < .3).mean())
    expect(0 < dark_ < .25, f'the set is in the shape panel: {dark_:.0%} is black'); expect((True, 'no blackout or top view: one thing only') in notes, f'{notes}')
    cube('touching', at=(1, 0, 0)); bpy.context.view_layer.update()
    notes = review.sheet(v, cell=64, samples=1, turns=False); expect((True, 'no blackout or top view: one group only') in notes, f'two things side by side: the reason is not said: {notes}')


@case('fault: a picture file that a material asks for and that is not there is a must fix', slow=True)
def _():
    stage(); o = cube('c', colour=(.5, .5, .5)); tree = o.data.materials[0].node_tree
    image = bpy.data.images.new('gone.png', 4, 4); image.source = 'FILE'; image.filepath = os.path.join(out('not_there'), 'gone.png')
    n = tree.nodes.new('ShaderNodeTexImage'); n.image = image
    def lost(): return [t for ok, t in review.sheet(out('lost.png'), cell=64, samples=1, turns=False) if not ok and 'picture file' in t]
    expect(lost() == [], 'a node that nothing is wired to was faulted')
    tree.links.new(n.outputs['Color'], tree.nodes['Principled BSDF'].inputs['Base Color']); f = lost()
    expect(len(f) == 1 and f[0].severity == 'must fix' and 'gone.png' in f[0], f'{f}')


@case('the turned views do not cut a long subject that the shot holds whole', slow=True)
def _():
    sc = stage(); cube('long', dims=(.6, 7, .6), colour=(.8, .02, .02)); v = out('long.png'); review.sheet(v, cell=160, samples=4, ground=[])
    side = review.load(v)[120:240, 160:320, :3]; red = (side[..., 0] > side[..., 1] * 1.6) & (side[..., 0] > .15)
    expect(red.sum() > 100 and not red[:, 0].any() and not red[:, -1].any(), f'the side view cuts the subject: {red.sum()} red, {red[:, 0].sum()} and {red[:, -1].sum()} at the edges')
    expect(tuple(round(x, 4) for x in sc.camera.location) == (0, -10, 0), f'the camera was left moved: {tuple(sc.camera.location)}')


@case('the sheet draws every eval scene with a clay and a shape panel that show it, and refuses the one with only a rig', slow=True)
def _():
    import glob, importlib, math as m
    names = sorted(os.path.basename(f)[:-3] for f in glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'eval_kits', '*.py')))
    for name in (n for n in names if n not in ('__init__', 'kit')):
        bpy.ops.wm.read_factory_settings(use_empty=True); k = importlib.import_module('eval_kits.' + name); k.solution(out('sheet_' + name)); sc = bpy.context.scene; bpy.context.view_layer.update()
        P = [o.matrix_world @ Vector(c) for o in sc.objects if o.type == 'MESH' and not o.hide_render for c in o.bound_box] or [Vector()]
        lo, hi = Vector(map(min, zip(*P))), Vector(map(max, zip(*P))); size = max((hi - lo).length, .1)
        cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_end = size * 20
        cam.rotation_euler = (m.radians(75), 0, 0); cam.location = (lo + hi) / 2 + Vector((0, -m.sin(m.radians(75)), m.cos(m.radians(75)))) * size * 1.8
        sc.render.engine = 'CYCLES'; sc.cycles.samples = 1; sc.render.resolution_x, sc.render.resolution_y = 320, 240; bpy.context.view_layer.update()
        v = out(name + '.png')
        if name == 'feet_stay_planted': raises(ValueError, lambda: review.sheet(v, cell=64, samples=1), 'nothing to draw'); continue
        review.sheet(v, cell=64, samples=1); a = review.load(v); clay, shape = a[:48, 192:256, :3], a[:48, 128:192, 0]
        expect(clay.max() > .3, f'{name}: the clay panel is black ({clay.max():.2f})'); expect(.02 < float((shape < .3).mean()) < .9, f'{name}: the shape panel shows nothing or only black ({float((shape < .3).mean()):.3f})')


def fresh(**k):
    "An empty file, then the usual stage: for a second scene inside one case."
    bpy.ops.wm.read_factory_settings(use_empty=True); return stage(**k)


def captions(fn):
    "(what fn returns, the words it wrote on pictures)."
    real, said = finding.caption, []
    def words(text, *a, **k): said.append(str(text)); return real(text, *a, **k)
    finding.caption = words
    try: return fn(), said
    finally: finding.caption = real


def shots(fn, cam):
    "(what fn returns, (distance from the middle, ortho scale, focus distance, exposure) at every render)."
    real, seen = review.shoot, []
    def shoot(*a, **k):
        sc = bpy.context.scene; seen.append((round(cam.matrix_world.translation.length, 3), round(cam.data.ortho_scale, 3), round(cam.data.dof.focus_distance, 3), round(sc.view_settings.exposure, 3))); return real(*a, **k)
    review.shoot = shoot
    try: return fn(), seen
    finally: review.shoot = real


def picture_on(o, path, source='FILE', name='gone', wired=True):
    tree = o.data.materials[0].node_tree if hasattr(o, 'data') else o
    image = bpy.data.images.new(name, 4, 4); image.source = source; image.filepath = path
    n = tree.nodes.new('ShaderNodeTexImage'); n.image = image
    if wired: tree.links.new(n.outputs['Color'], next(x for x in tree.nodes if x.type == 'BSDF_PRINCIPLED').inputs['Base Color'])
    return n


def png(path):
    os.makedirs(os.path.dirname(path), exist_ok=True); i = bpy.data.images.new('w', 4, 4); i.filepath_raw = path; i.file_format = 'PNG'; i.save(); bpy.data.images.remove(i)


def lost(sc=None, **k): return [str(f) for f in review._lost_files(sc or bpy.context.scene, **k)]


@case('a picture is missing only where the render reads it: not on what is off, on a dead end, muted or on another output', slow=True)
def _():
    sc = stage(); gone = os.path.join(out('not_there'), 'gone.png')
    old = cube('old', at=(3, 0, 0), colour=(.5, .5, .5)); picture_on(old, gone); old.hide_render = True; bpy.context.view_layer.update()
    expect(lost() == [], f'an object that is off for the render: {lost()}')
    o = cube('hero', colour=(.5, .5, .5)); tree = o.data.materials[0].node_tree; n = picture_on(o, gone, wired=False); base = tree.nodes['Principled BSDF'].inputs['Base Color']
    mix = tree.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; tree.links.new(n.outputs['Color'], mix.inputs[6]); expect(lost() == [], f'a mix that leads nowhere: {lost()}')
    tree.links.new(mix.outputs[2], base); mix.inputs[0].default_value = .5; expect(len(lost()) == 1, 'through a mix that reaches the output')
    mix.mute = True; n.mute = True; expect(lost() == [], f'a muted picture node: {lost()}')
    mix.mute = False; n.mute = False; other = tree.nodes.new('ShaderNodeOutputMaterial'); tree.links.remove(base.links[0])
    second = tree.nodes.new('ShaderNodeBsdfDiffuse'); tree.links.new(n.outputs['Color'], second.inputs['Color']); tree.links.new(second.outputs[0], other.inputs['Surface'])
    tree.nodes['Material Output'].is_active_output = True; expect(lost() == [], f'an output that is not the active one: {lost()}')
    tree.links.new(n.outputs['Color'], base); o.hide_viewport = True; bpy.context.view_layer.update()
    expect(len(lost()) == 1 and o.hide_viewport, f'off in the viewport, but it renders: {lost()}')


@case('fault: missing pictures are found in the world, a lamp, a group, the compositor and a film; packed ones are not missing', slow=True)
def _():
    sc = stage(); gone = os.path.join(out('not_there'), 'gone.png'); o = cube('c', colour=(.5, .5, .5))
    def image(name, source='FILE', path=gone): i = bpy.data.images.new(name, 4, 4); i.source = source; i.filepath = path; return i
    w = sc.world.node_tree; n = w.nodes.new('ShaderNodeTexEnvironment'); n.image = image('sky'); w.links.new(n.outputs['Color'], w.nodes['Background'].inputs['Color'])
    d = bpy.data.objects['sun'].data; d.use_nodes = True; t = d.node_tree; n = t.nodes.new('ShaderNodeTexImage'); n.image = image('gobo'); t.links.new(n.outputs['Color'], next(x for x in t.nodes if x.type == 'EMISSION').inputs['Color'])
    g = bpy.data.node_groups.new('g', 'ShaderNodeTree'); g.interface.new_socket('Color', in_out='OUTPUT', socket_type='NodeSocketColor')
    n = g.nodes.new('ShaderNodeTexImage'); n.image = image('grouped'); g.links.new(n.outputs['Color'], g.nodes.new('NodeGroupOutput').inputs[0])
    tree = o.data.materials[0].node_tree; use_ = tree.nodes.new('ShaderNodeGroup'); use_.node_tree = g; tree.links.new(use_.outputs[0], tree.nodes['Principled BSDF'].inputs['Base Color'])
    film = cube('film', at=(2, 0, 0), colour=(.5, .5, .5)); picture_on(film, gone + '.mp4', 'MOVIE', 'clip')
    comp = bpy.data.node_groups.new('comp', 'CompositorNodeTree'); comp.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor'); sc.compositing_node_group = comp
    n = comp.nodes.new('CompositorNodeImage'); n.image = image('overlay'); comp.links.new(n.outputs[0], comp.nodes.new('NodeGroupOutput').inputs[0])
    kept = cube('kept', at=(-2, 0, 0), colour=(.5, .5, .5)); png(out('was_there.png')); packed = bpy.data.images.load(out('was_there.png')); packed.pack(); packed.filepath = gone
    k = kept.data.materials[0].node_tree; n = k.nodes.new('ShaderNodeTexImage'); n.image = packed; k.links.new(n.outputs['Color'], k.nodes['Principled BSDF'].inputs['Base Color'])
    bpy.context.view_layer.update(); f = lost(); names = sorted(x.split('"')[1] for x in f)
    expect(names == ['clip', 'gobo', 'grouped', 'overlay', 'sky'], f'{f}')
    expect(len(lost(composited=False)) == 4, f'with a finished picture the compositor is not run: {lost(composited=False)}')


@case('tiles and the frames of a sequence are looked up as the render names them', slow=True)
def _():
    sc = stage(); o = cube('c', colour=(.5, .5, .5)); folder = out('tiles')
    for name in ('uv_u1_v1.png', 'uv_u2_v1.png', 'ud.1001.png', 'seq_0001.png'): png(os.path.join(folder, name))
    a = picture_on(o, os.path.join(folder, 'uv_<UVTILE>.png'), 'TILED', 'uv').image; a.filepath = os.path.join(folder, 'uv_<UVTILE>.png'); a.tiles.new(1002); expect(lost() == [], f'both tiles are there: {lost()}')
    a.filepath = os.path.join(folder, 'uv_<UVTILE>.png'); a.tiles.new(1002); a.tiles.new(1011); expect(len(lost()) == 1 and 'u1_v2' in lost()[0], f'{lost()}'); a.tiles.remove(a.tiles.get(1011))
    a.filepath = os.path.join(folder, 'ud.<UDIM>.png'); a.tiles.new(1002); expect(len(lost()) == 1 and '1002' in lost()[0], f'the second UDIM tile is not there: {lost()}')
    a.source = 'FILE'; a.filepath = os.path.join(folder, 'seq_0000.png'); a.source = 'SEQUENCE'
    n = next(x for x in o.data.materials[0].node_tree.nodes if x.type == 'TEX_IMAGE'); n.image_user.frame_duration = 3; n.image_user.frame_start = 1
    sc.frame_set(1); expect(lost() == [], f'the frame that is drawn is there: {lost()}')
    sc.frame_set(2); expect(len(lost()) == 1 and 'seq_0002' in lost()[0], f'{lost()}')


@case('a linked picture is read from the folder of its file, and a linked file that is gone is said', slow=True)
def _():
    sc = stage(); folder = out('linked'); lib = os.path.join(folder, 'part.blend'); png(os.path.join(folder, 'tex.png'))
    o = cube('part', colour=(.5, .5, .5)); picture_on(o, '//tex.png', name='tex'); bpy.data.libraries.write(lib, {o}, path_remap='NONE')
    bpy.data.images.remove(bpy.data.images['tex']); bpy.data.objects.remove(o)
    with bpy.data.libraries.load(lib, link=True) as (have_, get): get.objects = ['part']
    sc.collection.objects.link(get.objects[0]); bpy.context.view_layer.update(); expect(lost() == [], f'{lost()}')
    os.remove(lib); f = review._lost_files(sc); expect([x.severity for x in f] == ['should fix'] and 'part.blend' in f[0], f'{f}')


@case('the clay view is not black without a lamp where the exposure has to come down, and a small hot subject is darkened too', slow=True)
def _():
    sc = stage(lit=False); sc.view_settings.view_transform = 'Standard'; sc.view_settings.exposure = 4; sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (0, 0, 0, 1)
    glow = mat('glow', (.5, .5, .5), **{'Emission Strength': 2.0}); ball('g', r=1.5, mats=[glow]); bpy.context.view_layer.update()
    a, found, words = untouched(lambda: review._clay(sc, 160, 4)); expect(a[..., :3].max() > .5 and not [f for f in found if 'black' in f] and any('stops' in w for w in words), f'{a[..., :3].max():.2f} {found} {words}')
    sc = fresh(); sc.view_settings.view_transform = 'Standard'; ball('small', r=.45); bpy.data.objects['sun'].data.energy = 40; bpy.context.view_layer.update()
    a, found, words = untouched(lambda: review._clay(sc, 160, 4)); on = a[..., :3][np.abs(a[..., :3] - a[2, 2, :3]).max(-1) > .05]
    expect(on.size and on.size < a[..., :3].size * .05 and float((on.min(-1) > .99).mean()) < .1, f'{on.size / a[..., :3].size:.3f} of the frame, {float((on.min(-1) > .99).mean()):.2f} of it white; {words}')


@case('the darker clay is the same clay: no outline shell, seen through from behind, not too dark, and the stops it says', slow=True)
def _():
    use('blender-cel-shading'); import toon
    sc = stage(); sc.view_settings.view_transform = 'Standard'; o = ball('inked', r=1.2, mats=[mat('skin', (.8, .6, .5))]); bpy.data.objects['sun'].data.energy = 30; bpy.context.view_layer.update()
    def clay():
        (got, seen) = shots(lambda: review._clay(sc, 160, 8), sc.camera); a = got[0][..., :3]; on = np.abs(a - a[2, 2]).max(-1) > .05
        return a, on, got[2], min(x[3] for x in seen)
    bare, on, words, stops = clay()
    expect(words and f'exposure {stops:g} stops' in words[-1], f'rendered at {stops}, said {words}'); expect(.4 < float(np.median(bare[on])) < .92, f'median {float(np.median(bare[on])):.2f}')
    toon.ink(o, .2); bpy.context.view_layer.update(); expect(review._outlines(sc.objects, sc.render.engine), 'no outline to test with')
    shelled, on2, _w, _s = clay(); expect(abs(float(on2.mean()) - float(on.mean())) < .006, f'the shell shows in the darker clay: {on2.mean():.3f} against {on.mean():.3f}')
    toon.ink(o, 0); toon.ink_mesh(o, .2); bpy.context.view_layer.update()
    meshed, on3, _w, _s = clay(); centre = (slice(45, 75), slice(65, 95))
    expect(float(np.abs(meshed[centre] - bare[centre]).mean()) < .15, f'with the outline in the mesh, the inside is {float(meshed[centre].mean()):.2f} against {float(bare[centre].mean()):.2f}')
    toon.ink_mesh(o, 0); _b, alone, _w, _s = clay(); quad = bpy.data.meshes.new('card'); quad.from_pydata([(.9, -5, -.3), (1.5, -5, -.3), (1.5, -5, .3), (.9, -5, .3)], [], [(0, 3, 2, 1)])
    card = bpy.data.objects.new('card', quad); sc.collection.objects.link(card); quad.update(); expect(quad.polygons[0].normal.y > .9, f'the card faces the camera: {tuple(quad.polygons[0].normal)}')
    quad.attributes.new('ink_shell', 'FLOAT', 'FACE').data.foreach_set('value', [1.0]); bpy.context.view_layer.update()
    _a, beside, _w, _s = clay()
    expect(abs(float(beside.mean()) - float(alone.mean())) < .006, f'faces of an outline seen from behind are solid in the darker clay: {beside.mean():.3f} of the frame against {alone.mean():.3f}')


@case('a Grease Pencil drawing is drawn, what renders nothing is refused, and a rig stands for its meshes', slow=True)
def _():
    sc = stage(); bpy.ops.object.grease_pencil_add(type='MONKEY', radius=2); bpy.context.view_layer.update()
    review.sheet(out('gp.png'), cell=64, samples=1, turns=False); review.sheet(out('gp.png'), cell=64, samples=1)
    refused = lambda: raises(ValueError, lambda: review.sheet(out('none.png'), cell=64, samples=1), 'nothing to draw')
    sc = fresh(); me = bpy.data.meshes.new('empty'); sc.collection.objects.link(bpy.data.objects.new('empty', me)); refused()
    line = bpy.data.curves.new('line', 'CURVE'); line.dimensions = '3D'; sp = line.splines.new('POLY'); sp.points.add(1); sp.points[1].co = (1, 0, 0, 1)
    l = bpy.data.objects.new('line', line); sc.collection.objects.link(l); refused()
    unseen = cube('unseen'); unseen.visible_camera = False; bpy.context.view_layer.update(); refused()
    col = bpy.data.collections.new('off'); sc.collection.children.link(col); x = cube('away'); sc.collection.objects.unlink(x); col.objects.link(x); bpy.context.view_layer.layer_collection.children['off'].exclude = True; refused()
    line.bevel_depth = .1; bpy.context.view_layer.update(); review.sheet(out('curve.png'), cell=64, samples=1, turns=False)
    sc = fresh(); rig = bpy.data.objects.new('rig', bpy.data.armatures.new('rig')); sc.collection.objects.link(rig); body = cube('body'); body.parent = rig; bpy.context.view_layer.update()
    review.sheet(out('rigged.png'), cell=64, samples=1, turns=False, subject=[rig])


def long_box(sc, length=7.0, extra=()):
    o = cube('long', dims=(.6, length, .6), colour=(.8, .02, .02))
    for i, at in enumerate(extra): cube(f'extra{i}', at=at, dims=(.3, .3, .3))
    bpy.context.view_layer.update(); return o


def red_edges(a): red = (a[..., 0] > a[..., 1] * 1.6) & (a[..., 0] > .15); return int(red.sum()), int(red[:, 0].sum() + red[:, -1].sum())


def turned(sc, subject, walls=(), things=None):
    return review._turned(subject, sc.camera, 160, 120, walls, subject if things is None else things)


@case('the turned views step back by one factor for all three, take the focus along, and say how far', slow=True)
def _():
    sc = stage(); o = long_box(sc, 12); cam = sc.camera; cam.data.dof.use_dof = True; cam.data.dof.focus_distance = 10
    ((views, words), seen) = shots(lambda: untouched(lambda: turned(sc, [o])), cam)
    k = seen[0][0] / 10; expect(len({x[0] for x in seen}) == 1 and k > 1.15 and words == f'camera {k:.1f} times as far', f'{seen} {words!r}')
    expect(abs(seen[0][2] - 10 * k) < .02 and round(cam.data.dof.focus_distance, 3) == 10, f'focus {seen[0][2]} for a camera {k:.2f} times as far')
    for v in views: n, cut = red_edges(v); expect(n > 30 and not cut, f'{n} red, {cut} at the edges')
    notes, said = captions(lambda: review.sheet(out('far.png'), cell=160, samples=1, ground=[]))
    expect((True, f'turned views: {words}') in notes and words in said, f'{notes} {said}')


@case('what the shot cuts on purpose, and the set, do not move the turned camera; other things behind the camera do not stop it', slow=True)
def _():
    sc = stage(); big = cube('big', dims=(12, 1, 1), colour=(.8, .02, .02)); bpy.context.view_layer.update()
    words = turned(sc, [big])[1]; expect(words == 'cut in the shot', f'the shot crops it: {words!r}')
    sc = fresh(); small = cube('small', dims=(.5, .5, .5)); back = cube('back', at=(0, 14, 0), dims=(1, 1, 1)); bpy.context.view_layer.update()
    expect(turned(sc, [small, back], [back], [small])[1] == '', 'a piece of the set does not count')
    sc = fresh(); o = long_box(sc, 8, extra=((0, 0, 9), (0, 0, -9)))
    views, words = turned(sc, [o, bpy.data.objects['extra0'], bpy.data.objects['extra1']]); n, cut = red_edges(views[0])
    expect(words and n > 30 and not cut, f'{words!r} {n} {cut}')


@case('an orthographic camera widens for the turned views, and a camera with a key on its place still turns', slow=True)
def _():
    sc = stage(); o = long_box(sc); cam = sc.camera; cam.data.type = 'ORTHO'; cam.data.ortho_scale = 5
    ((views, words), seen) = shots(lambda: untouched(lambda: turned(sc, [o])), cam)
    expect('times as wide' in words and seen[0][1] > 5 and cam.data.ortho_scale == 5, f'{words!r} {seen}'); n, cut = red_edges(views[0]); expect(n > 30 and not cut, f'{n} {cut}')
    sc = fresh(); o = long_box(sc, 2); cam = sc.camera; cam.keyframe_insert('location', frame=1)
    views, words = untouched(lambda: turned(sc, [o])); expect(all(red_edges(v)[0] > 30 for v in views), f'the key took the camera back: {[red_edges(v) for v in views]}')


def shape_of(sc, name, **k):
    v = out(name + '.png'); notes, said = captions(lambda: review.sheet(v, cell=160, samples=1, turns=False, **k))
    head = len(finding.caption('x', 160)); black = review.load(v)[:120, 320:480, 0] < .3
    return notes, [s for s in said if s.startswith('shape')], black


@case('the numbers beside the shape panel are of the same shape, and the words stand above the picture', slow=True)
def _():
    sc = stage(); cube('floor', at=(0, 0, -1), dims=(30, 30, .1)); cube('car', dims=(3, 1, 1)); bpy.context.view_layer.update()
    notes, said, black = shape_of(sc, 'car'); expect(said == ['shape, left out as the set: floor'], f'{said}')
    expect(not [t for ok, t in notes if not ok and ('touches or leaves' in t)], f'the floor is counted with the car: {notes}')
    sc = fresh(); cube('floor', at=(0, 0, -1), dims=(30, 30, .1)); cube('high', at=(0, 0, 2.45), dims=(1, .2, .35)); bpy.context.view_layer.update()
    notes, said, black = shape_of(sc, 'high'); head = len(finding.caption(said[0], 160)); rows = int((black[head:, 72:88].sum(1) > 8).sum())
    expect(rows >= 4, f'the words lie on the picture: {rows} rows of the piece at the top show under them')


@case('the shape panel says what it left out or why nothing was, the set still hides, and a subject is never the set', slow=True)
def _():
    sc = stage(); cube('floor', at=(0, 0, -1), dims=(30, 30, .1)); cube('thing'); low = cube('low wall', at=(0, -2, -.3), dims=(8, .1, .7)); bpy.context.view_layer.update()
    _n, said, hidden = shape_of(sc, 'hides', ground=[low, bpy.data.objects['floor']])
    _n, _s, free = shape_of(sc, 'free', ground=[bpy.data.objects['floor']], subject=[bpy.data.objects['thing']])
    inner = lambda a: int(a[40:, 40:120].sum()); expect(inner(hidden) < inner(free) * .85, f'the set no longer hides what is behind it: {inner(hidden)} against {inner(free)}')
    _n, said, black = shape_of(sc, 'all_set', ground=list(sc.objects)); expect(said == ['shape, with the set: nothing else stands there'] and black.sum() > 100, f'{said} {black.sum()}')
    _n, said, _b = shape_of(sc, 'kept', subject=[bpy.data.objects['floor'], bpy.data.objects['thing']]); expect('floor' not in ' '.join(said), f'the subject was taken as the set: {said}')
    real = review.HEAVY; review.HEAVY = 2
    try:
        _n, said, _b = shape_of(sc, 'heavy'); expect(said == ['shape, with the set: too many things to look for it'], f'{said}')
        _n, said, _b = shape_of(sc, 'heavy2', ground=[bpy.data.objects['floor']]); expect(said == ['shape, left out as the set: floor'], f'{said}')
    finally: review.HEAVY = real


def redness(a): return (a[..., 0] > a[..., 1] * 1.6) & (a[..., 0] > .08)


def room_scene(crumbs=0):
    sc = fresh(lit=False)
    for n, at, d in (('floor', (0, 0, -1.35), (6, 6, .1)), ('ceiling', (0, 0, 1.35), (6, 6, .1)), ('back', (0, 3.05, 0), (6, .1, 2.6)), ('front', (0, -3.05, 0), (6, .1, 2.6)), ('left', (-3.05, 0, 0), (.1, 6, 2.6)), ('right', (3.05, 0, 0), (.1, 6, 2.6))):
        cube(n, at=at, dims=d, colour=(.7, .7, .7))
    cube('sofa', at=(0, 1, -.9), dims=(2.2, .8, .7), colour=(.8, .02, .02)); cube('table', at=(0, .1, -1.05), dims=(.9, .9, .4), colour=(.8, .02, .02))
    for i in range(crumbs): cube(f'crumb{i}', at=(-2 + .01 * i, -1, -1.28), dims=(.005, .005, .005))
    l = bpy.data.objects.new('l', bpy.data.lights.new('l', 'POINT')); sc.collection.objects.link(l); l.location = (1, -1, .9); l.data.energy = 100
    sc.camera.location = (0, -2.6, 0); sc.camera.data.lens = 28; bpy.context.view_layer.update(); return sc


def turn_scenes():
    "(name, scene, the set): shots that a step back can spoil."
    yield 'room', room_scene(), [bpy.data.objects[n] for n in ('floor', 'ceiling', 'back')]
    yield 'crowded_room', room_scene(60), []
    sc = fresh(); sc.camera.data.type = 'ORTHO'; sc.camera.data.ortho_scale = 29; cube('row', dims=(24, 2, 2), colour=(.8, .02, .02)); yield 'ortho_row', sc, []
    sc = fresh(); o = ball('whale', r=1, mats=[mat('r', (.8, .02, .02))]); o.scale = (3.9, 12, 3.9); sc.camera.location = (0, -20, 0); yield 'whale', sc, []
    sc = fresh()
    for i in range(8): cube(f'part{i}', at=(-.7 + .2 * i, 0, 0), dims=(.18, .3, .3 + .05 * i), colour=(.8, .02, .02))
    ball('moon', at=(3, 200, 10), r=5); yield 'moon', sc, []
    sc = fresh(); long_box(sc, 16); sc.camera.location = (0, -20, 0); sc.camera.data.clip_end = 22; yield 'clip_end', sc, []
    sc = fresh(); long_box(sc, 7); hold = bpy.data.objects.new('hold', None); sc.collection.objects.link(hold); hold.location = (0, -10, 0); sc.camera.constraints.new('COPY_LOCATION').target = hold; yield 'constraint', sc, []


@case('no turned view shows less than a turn with no step does, in a room, a crowd, a long row, round and far things, a near clip end, a held camera', slow=True)
def _():
    for name, sc, walls in turn_scenes():
        bpy.context.view_layer.update(); things = [o for o in review._shown(sc) if o not in walls]
        plain, _w = review._turned(things, sc.camera, 160, 120, walls, things, step=False, given=False)
        views, words = untouched(lambda: review._turned(things, sc.camera, 160, 120, walls, things, given=False))
        for angle, before, after in zip((90, 180, 270), plain, views):
            had, has = int(redness(before).sum()), int(redness(after).sum())
            expect(not had or has > .15 * had, f'{name} at {angle}: {has} of the subject, {had} without a step ({words!r})')
            expect(float(after.std()) > .004 or float(before.std()) <= .004, f'{name} at {angle}: a blank panel ({words!r})')
        if name in ('whale', 'moon', 'clip_end', 'constraint', 'ortho_row'):
            for angle, v in zip((90, 180, 270), views): n, cut = red_edges(v); expect(n > 8 and not cut, f'{name} at {angle}: {n} red, {cut} at the edges ({words!r})')
        if name == 'moon': expect('still cut' not in words and 'subject=' not in words, f'{words!r}')


@case('fault: a turned view that stays cut is a should fix, and the set given to the sheet does not move the camera', slow=True)
def _():
    sc = stage(); long_box(sc, 12); cube('block', at=(9, 0, 0), dims=(1, 14, 8)); bpy.context.view_layer.update()
    notes = review.sheet(out('blocked.png'), cell=96, samples=1, ground=[])
    cut = [t for ok, t in notes if not ok and 'still cut' in t]; expect(len(cut) == 1 and cut[0].severity == 'should fix', f'{notes}')
    sc = fresh(); cube('small', dims=(.5, .5, .5)); back = cube('back', at=(0, 10, 0), dims=(3, 3, 3)); bpy.context.view_layer.update()
    notes = review.sheet(out('set_back.png'), cell=96, samples=1, ground=[back]); expect(not [t for _, t in notes if 'turned' in t], f'{notes}')
    sc = fresh(); cube('small', dims=(.5, .5, .5)); cube('behind', at=(0, -30, 0), dims=(8, 8, 8)); bpy.context.view_layer.update()
    notes = review.sheet(out('behind.png'), cell=96, samples=1, ground=[]); expect(not [t for _, t in notes if 'turned' in t], f'what is behind the camera is not in the shot: {notes}')
    sc = fresh(); cube('hero', dims=(.5, .5, .5), colour=(.8, .02, .02)); cube('table', at=(4, 0, -.5), dims=(14, .5, .2)); bpy.context.view_layer.update()
    views, words = review._turned(list(review._shown(sc)), sc.camera, 160, 120, [], list(review._shown(sc)))
    m = redness(views[1]); ys, xs = np.nonzero(m); expect(len(xs) and abs(float(xs.mean()) - 80) < 12, f'the turn goes round what the shot holds whole: hero at column {xs.mean() if len(xs) else None}')


@case('a focus object keeps the focus, and keys on the width or the focus do not take the step back', slow=True)
def _():
    sc = stage(); o = long_box(sc, 12); cam = sc.camera; dof = cam.data.dof; dof.use_dof = True; dof.focus_object = o; dof.focus_distance = 10
    _v, seen = shots(lambda: turned(sc, [o]), cam); expect({x[2] for x in seen} == {10.0}, f'{seen}')
    sc = fresh(); o = long_box(sc, 12); cam = sc.camera; cam.data.dof.use_dof = True; cam.data.dof.focus_distance = 10; cam.data.dof.keyframe_insert('focus_distance', frame=1)
    _v, seen = shots(lambda: turned(sc, [o]), cam); expect(seen[0][2] > 11, f'the key took the focus back: {seen}')
    sc = fresh(); o = long_box(sc, 7); cam = sc.camera; cam.data.type = 'ORTHO'; cam.data.ortho_scale = 5; cam.data.keyframe_insert('ortho_scale', frame=1)
    views, words = untouched(lambda: turned(sc, [o])); n, cut = red_edges(views[0]); expect(n > 30 and not cut, f'{words!r} {n} {cut}')


def clay_median(sc, ground='auto'):
    (a, found, words) = untouched(lambda: review._clay(sc, 160, 8)); hero = bpy.data.objects['hero']
    with review._through(sc) as (cam, paint): paint((0, 0, 0), True); on = review._alpha(sc, [hero], 160) > .5
    return float(np.median(a[..., :3][on])), words


@case('the clay is not made dark by a lit wall or a lamp at the ceiling, and comes down as far as it must', slow=True)
def _():
    sc = stage(); sc.view_settings.view_transform = 'Standard'; bpy.data.objects['sun'].data.energy = 1.5
    cube('hero', at=(0, 0, -.3), dims=(1.6, 1.6, 1.6)); cube('wall', at=(0, 4, 0), dims=(40, .1, 30)); cube('floor', at=(0, 0, -1.15), dims=(40, 40, .1))
    l = bpy.data.objects.new('spot', bpy.data.lights.new('spot', 'SPOT')); sc.collection.objects.link(l); l.data.energy = 4000; l.data.spot_size = 1.6; l.location = (0, 1.5, 5); l.rotation_euler = (math.radians(50), 0, 0)
    bpy.context.view_layer.update(); m, words = clay_median(sc); expect(m > .4, f'a lit wall: the box is {m:.2f} in the clay {words}')
    sc = room_scene(); sc.view_settings.view_transform = 'Standard'; bpy.data.objects['l'].data.energy = 150; bpy.data.objects['l'].location = (0, 0, 1.2); bpy.data.objects['sofa'].name = 'hero'
    m, words = clay_median(sc); expect(m > .33, f'a lamp at the ceiling: the sofa is {m:.2f} {words}')
    sc = fresh(); sc.view_settings.view_transform = 'Standard'; ball('hero', r=1.2); bpy.data.objects['sun'].data.energy = 300; bpy.context.view_layer.update()
    (a, found, words) = review._clay(sc, 160, 8); white = float((a[..., :3].min(-1) > .98).mean()); expect(white < .01, f'a very hot sun: {white:.2f} of the frame is white {words}')
    def patched(front):
        "A large box lit by a weak or a strong sun, and a small one beside it that a lamp of its own burns."
        sc = fresh(lit=False); sc.view_settings.view_transform = 'Standard'; cube('hero', dims=(2, 2, 2)); cube('patch', at=(1.9, 0, 0), dims=(.6, .6, .6))
        l = bpy.data.objects.new('front', bpy.data.lights.new('front', 'SUN')); sc.collection.objects.link(l); l.rotation_euler = (math.radians(90), 0, 0); l.data.energy = front
        h = bpy.data.objects.new('hot', bpy.data.lights.new('hot', 'SPOT')); sc.collection.objects.link(h); h.location = (1.9, -3, 0); h.rotation_euler = (math.radians(90), 0, 0); h.data.energy = 4000; h.data.spot_size = .25
        bpy.context.view_layer.update(); return sc
    sc = patched(4); cube('floor', at=(0, 0, -1.2), dims=(30, 30, .1)); bpy.context.view_layer.update()
    (seen_, _f, words) = untouched(lambda: review._clay(sc, 160, 8, left=[bpy.data.objects['floor']])); low_ = seen_[-12:, :, :3]
    expect(words and float(low_.mean()) > .08, f'the set is gone from the darker clay: {float(low_.mean()):.2f} {words}')
    m, words = clay_median(patched(1.2), ground=[]); expect(m > .4, f'the large box would go too dark: {m:.2f} {words}')
    sc = patched(4); notes, said = captions(lambda: review.sheet(out('burning_patch.png'), cell=96, samples=2, turns=False, ground=[]))
    expect(any('stops for this picture' in x for x in said), f'only a part burns, and the panel says what was done: {said}')


@case('a picture in an unused slot, on a part that is off in an instance, or in a lamp that is off, is not missed', slow=True)
def _():
    sc = stage(); gone = os.path.join(out('not_there'), 'gone.png')
    o = cube('hero', colour=(.5, .5, .5)); old = mat('old'); picture_on(old.node_tree, gone, name='old'); o.data.materials.append(old)
    col = bpy.data.collections.new('kit'); ref = cube('ref', colour=(.5, .5, .5)); picture_on(ref, gone, name='ref'); ref.hide_render = True
    sc.collection.objects.unlink(ref); col.objects.link(ref); e = bpy.data.objects.new('kit here', None); e.instance_type, e.instance_collection = 'COLLECTION', col; sc.collection.objects.link(e)
    off = bpy.data.collections.new('off'); sc.collection.children.link(off); l = bpy.data.objects.new('gobo', bpy.data.lights.new('gobo', 'SPOT')); off.objects.link(l); off.hide_render = True
    l.data.use_nodes = True; t = l.data.node_tree; n = t.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.new('g', 4, 4); n.image.source = 'FILE'; n.image.filepath = gone
    t.links.new(n.outputs['Color'], next(x for x in t.nodes if x.type == 'EMISSION').inputs['Color']); bpy.context.view_layer.update()
    expect(lost() == [], f'{lost()}')
    off.hide_render = False; ref.hide_render = False; bpy.context.view_layer.update(); o.data.polygons[0].material_index = 1
    expect(sorted(x.split('"')[1] for x in lost()) == ['g', 'old', 'ref'], f'{lost()}')


@case('fault: a picture node with no picture, and a lost picture on an instanced lamp or an unseen card, are must fixes', slow=True)
def _():
    sc = stage(); gone = os.path.join(out('not_there'), 'gone.png'); o = cube('hero', colour=(.5, .5, .5)); tree = o.data.materials[0].node_tree
    n = tree.nodes.new('ShaderNodeTexImage'); expect(lost() == [], 'one that nothing is wired to'); tree.links.new(n.outputs['Color'], tree.nodes['Principled BSDF'].inputs['Base Color'])
    f = review._lost_files(sc); expect([x.severity for x in f] == ['must fix'] and 'no picture chosen' in f[0], f'{f}'); tree.nodes.remove(n)
    card = cube('card', at=(3, 0, 0), colour=(.5, .5, .5)); picture_on(card, gone, name='card'); card.visible_camera = False
    col = bpy.data.collections.new('fitting'); l = bpy.data.objects.new('lamp', bpy.data.lights.new('lamp', 'SPOT')); col.objects.link(l)
    l.data.use_nodes = True; t = l.data.node_tree; m = t.nodes.new('ShaderNodeTexImage'); m.image = bpy.data.images.new('gobo', 4, 4); m.image.source = 'FILE'; m.image.filepath = gone
    t.links.new(m.outputs['Color'], next(x for x in t.nodes if x.type == 'EMISSION').inputs['Color'])
    e = bpy.data.objects.new('here', None); e.instance_type, e.instance_collection = 'COLLECTION', col; sc.collection.objects.link(e); bpy.context.view_layer.update()
    expect(sorted(x.split('"')[1] for x in lost()) == ['card', 'gobo'], f'{lost()}')


@case('pictures: a mix that takes all from the other side, muted links, group outputs and inputs, a long chain, and an unsaved // path', slow=True)
def _():
    sc = stage(); gone = os.path.join(out('not_there'), 'gone.png'); o = cube('hero', colour=(.5, .5, .5)); tree = o.data.materials[0].node_tree
    base = tree.nodes['Principled BSDF'].inputs['Base Color']; n = picture_on(o, gone, wired=False)
    mix = tree.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; tree.links.new(mix.outputs[2], base); link = tree.links.new(n.outputs['Color'], mix.inputs[7])
    mix.inputs[0].default_value = 0; expect(lost() == [], f'factor 0, the picture on the other side: {lost()}'); mix.inputs[0].default_value = .5; expect(len(lost()) == 1, 'half and half')
    link = next(l for l in tree.links if l.from_node == n); link.is_muted = True; expect(lost() == [], f'a muted link: {lost()}'); link.is_muted = False
    tree.links.remove(link); tree.links.new(n.outputs['Color'], mix.inputs[4]); expect(lost() == [], f'a socket that the data type hides: {lost()}'); tree.nodes.remove(mix)
    at = n.outputs['Color']
    for _i in range(1100): r = tree.nodes.new('NodeReroute'); tree.links.new(at, r.inputs[0]); at = r.outputs[0]
    tree.links.new(at, base); expect(len(lost()) == 1, f'through a long chain: {lost()}')
    g = bpy.data.node_groups.new('pass', 'ShaderNodeTree'); g.interface.new_socket('In', in_out='INPUT', socket_type='NodeSocketColor'); g.interface.new_socket('Out', in_out='OUTPUT', socket_type='NodeSocketColor')
    gi = g.nodes.new('NodeGroupInput'); live = g.nodes.new('NodeGroupOutput'); spare = g.nodes.new('NodeGroupOutput'); spare.is_active_output = False; live.is_active_output = True
    use_ = tree.nodes.new('ShaderNodeGroup'); use_.node_tree = g; tree.links.new(n.outputs['Color'], use_.inputs[0]); tree.links.new(use_.outputs[0], base)
    g.links.new(gi.outputs[0], spare.inputs[0]); expect(lost() == [], f'only the spare output of the group gets it: {lost()}')
    g.links.new(gi.outputs[0], live.inputs[0]); expect(len(lost()) == 1, f'wired into a group and out again: {lost()}')
    n.image.filepath = '//nowhere/gone.png'; expect('save the file first' in lost()[0], f'{lost()}')


@case('the frame of a sequence with a loop or an offset, and a compositor or a lamp that is off', slow=True)
def _():
    sc = stage(); o = cube('c', colour=(.5, .5, .5)); folder = out('seq2')
    for k in (1, 2, 12): png(os.path.join(folder, f's_{k:04d}.png'))
    n = picture_on(o, os.path.join(folder, 's_0001.png'), 'SEQUENCE', 'seq'); u = n.image_user; u.frame_duration = 3; u.frame_start = 1
    u.use_cyclic = True; sc.frame_set(5); expect(lost() == [], f'frame 5 of a loop of 3 is frame 2: {lost()}')
    u.use_cyclic = False; u.frame_offset = 9; sc.frame_set(3); expect(lost() == [], f'offset 9: {lost()}'); u.frame_offset = 20; expect(len(lost()) == 1 and 's_0023' in lost()[0], f'{lost()}')
    tree = o.data.materials[0].node_tree; tree.nodes.remove(n); gone = os.path.join(out('not_there'), 'gone.png')
    comp = bpy.data.node_groups.new('comp', 'CompositorNodeTree'); comp.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor'); sc.compositing_node_group = comp
    m = comp.nodes.new('CompositorNodeImage'); m.image = bpy.data.images.new('over', 4, 4); m.image.source = 'FILE'; m.image.filepath = gone; comp.links.new(m.outputs[0], comp.nodes.new('NodeGroupOutput').inputs[0])
    sc.render.use_compositing = False; expect(lost() == [], f'the compositor is off: {lost()}'); sc.render.use_compositing = True; expect(len(lost()) == 1, f'{lost()}')
    done = review.shoot(64, 1); review.save(done, out('done.png'))
    notes = review.sheet(out('with_done.png'), cell=64, samples=1, turns=False, picture=out('done.png')); expect(not [t for ok, t in notes if 'picture file' in t], f'a finished picture: {notes}')
    d = bpy.data.objects['sun']; d.data.use_nodes = True; t = d.data.node_tree; x = t.nodes.new('ShaderNodeTexImage'); x.image = m.image; t.links.new(x.outputs['Color'], next(y for y in t.nodes if y.type == 'EMISSION').inputs['Color'])
    sc.compositing_node_group = None; expect(len(lost()) == 1, 'the lamp'); d.hide_render = True; expect(lost() == [], f'a lamp that is off: {lost()}')


def fog(name, at=(0, 0, 0), r=2):
    m = bpy.data.materials.new(name); t = m.node_tree; t.nodes.clear(); v = t.nodes.new('ShaderNodeVolumePrincipled'); t.links.new(v.outputs[0], t.nodes.new('ShaderNodeOutputMaterial').inputs['Volume'])
    return ball(name, at, r, mats=[m])


@case('a scene or a subject that is only fog is drawn, and its shape panel says why it is empty', slow=True)
def _():
    sc = stage(); o = fog('cloud'); bpy.context.view_layer.update()
    _n, said = captions(lambda: review.sheet(out('fog.png'), cell=96, samples=1)); expect(any('only fog' in x for x in said), f'{said}')
    cube('ground', at=(0, 0, -3), dims=(30, 30, .1)); bpy.context.view_layer.update(); review.sheet(out('fog2.png'), cell=96, samples=1, turns=False, subject=[o])


def ball_of(name, colour, x, z):
    m = bpy.data.materials.new(name); t = m.node_tree; t.nodes.clear(); e = t.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = (*colour, 1); t.links.new(e.outputs[0], t.nodes.new('ShaderNodeOutputMaterial').inputs[0])
    return ball(name, (x, 0, z), .55, mats=[m])


@case('chosen light colours in flat toon are not burnt, and a white ball burnt by its lamp is', slow=True)
def _():
    def lin(c): return tuple((v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for v in c)
    colours = {'cream': (1, .953, .839), 'skin': (1, .86, .74), 'peach': (1, .8, .64), 'yellow': (1, .92, .35), 'cyan': (.45, 1, 1), 'lime': (.72, 1, .3), 'magenta': (1, .35, 1), 'red': (1, .2, .15)}
    sc = stage((320, 240), lit=False); sc.view_settings.view_transform = 'Standard'
    for i, (name, c) in enumerate(colours.items()): ball_of(name, lin(c), -2.1 + 1.4 * (i % 4), .7 - 1.4 * (i // 4))
    bpy.context.view_layer.update(); notes = review.sheet(out('toon.png'), cell=560, samples=4, turns=False)
    expect(not [t for ok, t in notes if not ok and 'burnt' in t], f'{[t for ok, t in notes if "burnt" in t or "maximum" in t]}')
    sc = fresh(size=(320, 240)); sc.view_settings.view_transform = 'Standard'; ball('hot', r=1.6, mats=[mat('w', (.85, .82, .7))]); bpy.data.objects['sun'].data.energy = 8; bpy.data.objects['sun'].data.color = (1, .7, .4)
    bpy.context.view_layer.update(); notes = review.sheet(out('hot_ball.png'), cell=560, samples=4, turns=False)
    expect([t.severity for ok, t in notes if not ok and 'burnt' in t] == ['should fix'], f'{notes}')


@case('tones: how near white is burnt, from how much of the picture, and what a backdrop is', slow=True)
def _():
    graded = np.linspace(.3, .85, W, dtype=np.float32)
    p = picture(); p[:30, :, 0] = 1; p[:30, :, 1] = .75; p[:30, :, 2] = graded; expect(flagged(review.measure(p), 'burnt out'), 'middle channel .75, in tones')
    p[:30, :, 1] = .65; p[:30, :, 2] = graded * .7; expect(not flagged(review.measure(p), 'burnt out') and flagged(review.measure(p), 'maximum'), 'middle channel .65 is a saturated colour')
    p = picture(); p[:6, :, :3] = (1.0, .4, .2); expect(flagged(review.measure(p), 'maximum'), f'5 % saturated is a note: {review.measure(p)}')
    p = picture(); p[:6, :, :3] = 1; expect(flagged(review.measure(p), 'burnt out'), f'5 % white is burnt: {review.measure(p)}')
    sc = stage(); sc.view_settings.view_transform = 'Standard'; nt = sc.world.node_tree
    ramp = nt.nodes.new('ShaderNodeMapRange'); ramp.inputs[1].default_value, ramp.inputs[2].default_value, ramp.inputs[3].default_value, ramp.inputs[4].default_value = -.3, .3, .1, .6
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Generated'], sep.inputs[0]); nt.links.new(sep.outputs['Z'], ramp.inputs[0])
    col = nt.nodes.new('ShaderNodeCombineColor'); col.inputs[0].default_value = 1.3; col.inputs[1].default_value = 1.2; nt.links.new(ramp.outputs[0], col.inputs[2]); nt.links.new(col.outputs[0], nt.nodes['Background'].inputs['Color'])
    hero = ball('hero', r=.5, mats=[mat('dark', (.05, .05, .05))]); cube('other', at=(1.5, 0, 0), dims=(.4, .4, .4), colour=(.02, .02, .08)); bpy.context.view_layer.update()
    notes = review.sheet(out('sky.png'), cell=96, samples=2, turns=False, subject=[hero]); expect(not [t for ok, t in notes if not ok and 'burnt' in t], f'a cream sky in tones behind everything: {notes}')
    sc = fresh(size=(320, 240)); sc.view_settings.view_transform = 'Standard'; ball('hot', at=(-1.2, 0, 0), r=1.4, mats=[mat('w', (.85, .82, .7))]); bpy.data.objects['sun'].data.energy = 8; bpy.data.objects['sun'].data.color = (1, .7, .4)
    hero = ball('hero', at=(2, 0, 0), r=.4, mats=[mat('dark', (.05, .05, .05))]); bpy.context.view_layer.update()
    notes = review.sheet(out('burnt_other.png'), cell=280, samples=4, turns=False, subject=[hero]); expect(flagged(notes, 'burnt out'), f'a burnt thing beside the subject is not a backdrop: {notes}')


@case('the shape panel says that no set was found, the clay keeps an inked character under a bright sky, and the words fit small cells', slow=True)
def _():
    use('blender-cel-shading'); import toon
    sc = stage(); cube('wide', dims=(7, 1, 5)); bpy.context.view_layer.update(); _n, said = captions(lambda: review.sheet(out('wide.png'), cell=96, samples=1, turns=False))
    expect(any('no set found' in x for x in said), f'{said}')
    sc = fresh(lit=False); sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.6, .6, .6, 1); o = ball('hero', r=1.2, mats=[mat('skin', (.8, .6, .5))]); bpy.context.view_layer.update()
    bare = review._clay(sc, 160, 8)[0][..., :3]; toon.ink_mesh(o, .2); bpy.context.view_layer.update(); inked = review._clay(sc, 160, 8)[0][..., :3]
    mid = (slice(45, 75), slice(65, 95)); expect(float(np.abs(inked[mid] - bare[mid]).mean()) < .1, f'{float(inked[mid].mean()):.2f} with the outline in the mesh, {float(bare[mid].mean()):.2f} without')
    sc = fresh(); long_box(sc, 12); cube('block', at=(9, 0, 0), dims=(1, 14, 8)); bpy.context.view_layer.update()
    v = out('small_words.png'); notes = review.sheet(v, cell=160, samples=1, ground=[]); word = next(t for _, t in notes if 'turned views' in t)
    head = finding.caption(word.split('turned views: ')[1].split('. Look')[0], 160); expect(len(head) <= 60, f'the words on a panel of 160 take {len(head)} of 120 rows: {word}')


@case('a mask is read from vertex groups, point, face, corner and colour attributes, at any size and turn, and a pixel shows the value', slow=True)
def _():
    stage(); o = grid(size=4); vg = o.vertex_groups.new(name='east'); vg.add([v.index for v in o.data.vertices if v.co.x > .1], 1.0, 'REPLACE')
    paint(o, 'faces', [float(p.center.x > 0) for p in o.data.polygons], domain='FACE'); paint(o, 'tint', [.25] * len(o.data.loops), 'FLOAT_COLOR', 'CORNER'); paint(o, 'flag', [v.co.y > 0 for v in o.data.vertices], 'BOOLEAN')
    v = untouched(lambda: review.mask(o, 'east', out('m_vg.png'), names=('top',), cell=96)); near(v.share, .4375, .01, 'the share of a vertex group: 3.5 of 8 columns of squares')
    near(review.mask(o, 'faces', out('m_f.png'), names=('top',), cell=64).share, .5, 1e-4, 'a face attribute'); near(review.mask(o, 'flag', out('m_b.png'), names=('top',), cell=64).share, .5, .07, 'a boolean')
    t = review.load(review.mask(o, 'tint', out('m_c.png'), names=('top',), cell=96)); head = len(finding.caption('top', 96)); near(float(t[head + 48, 48, 0]), .25, .02, 'a pixel of a mask of 0.25')
    for scale in (.001, 1000): o.scale = (scale,) * 3; o.rotation_euler = (.3, .2, 2.0); bpy.context.view_layer.update(); near(review.mask(o, 'faces', out('m_s.png'), cell=48).share, .5, 1e-3, f'the share at scale {scale}')
    raises(ValueError, lambda: review.mask(o, 'nope', out('x.png')), 'east'); raises(ValueError, lambda: review.mask(o, 'faces', out('x.png'), names=('under',)), 'no view is named under')


@case('a mask is seen on the mesh the modifiers make, in edit mode too, and the object stays as it was', slow=True)
def _():
    stage(); o = cube('c'); o.vertex_groups.new(name='top').add([v.index for v in o.data.vertices if v.co.z > 0], 1.0, 'REPLACE'); m = o.modifiers.new('s', 'SUBSURF'); m.subdivision_type = 'SIMPLE'; m.levels, m.render_levels = 0, 2
    o.hide_viewport = True; v = untouched(lambda: review.mask(o, 'top', out('m_mod.png'), cell=64)); near(v.share, .5, .02, 'the top half of a subdivided cube')
    o.hide_viewport = False; bpy.context.view_layer.objects.active = o; bpy.ops.object.mode_set(mode='EDIT')
    try: near(review.mask(o, 'top', out('m_edit.png'), names=('front',), cell=48).share, .5, .02, 'in edit mode'); expect(o.mode == 'EDIT', 'edit mode was left')
    finally: bpy.ops.object.mode_set(mode='OBJECT')
    before = state(); parts, _ = review._twin([o]); expect(len(parts[0][0].polygons) == 96, f'the render has two levels of subdivision: {len(parts[0][0].polygons)} faces'); bpy.data.meshes.remove(parts[0][0]); expect(state() == before, 'the modifier was left changed')
    only = o.modifiers.new('only the top', 'MASK'); only.vertex_group = 'top'; only.show_viewport = False; o.modifiers.remove(m); bpy.context.view_layer.update()
    v = untouched(lambda: review.mask(o, 'top', out('m_render.png'), names=('top',), cell=48)); expect(v.share > .99 and flagged(v.findings, 'all white'), f'the render shows only the top face, whatever the window shows: {v.share}')


@case('fault: a region the brief names that is missing or too small is a must fix; the colours and shares are those of the picture', slow=True)
def _():
    sc = stage((200, 150)); big = cube('big', at=(-1, 0, 0), dims=(1.5, 1, 1.5), colour=(.5, .1, .1)); small = cube('tiny', at=(2, 0, 0), dims=(.15, .15, .15), colour=(.1, .5, .1))
    two = cube('two', at=(1, 0, 0), colour=(.2, .2, .6)); two.data.materials.append(bpy.data.materials.new('second'))
    for p in two.data.polygons: p.material_index = int(p.normal.y < -.5)
    own = [[m.name for m in o.data.materials] for o in (big, small, two)]
    v = untouched(lambda: review.regions(path=out('reg.png'), named=['big paint', 'tiny paint', 'water'], min_share=.02, width=200)); f = sound(v)
    expect([x.severity for x in f] == ['must fix'] * 2 and flagged(f, '"tiny paint"', 'covers') and flagged(f, '"water"', 'not in the picture') and not flagged(f, '"big paint"'), f'{f}')
    expect(own == [[m.name for m in o.data.materials] for o in (big, small, two)], 'materials were changed'); expect(v.shares['second'] > .01 and v.shares['second'] > 8 * v.shares.get('two paint', 0), f'the face the camera sees has the second material: {v.shares}')
    a = review.load(v)[:150, 200:, :3]; colours = {tuple(np.round(c, 2)) for c in a.reshape(-1, 3)}; expect(len(colours) <= len(v.shares) + 1, f'the flat half has {len(colours)} colours for {len(v.shares)} regions')
    big_share = float((np.abs(a - a[75, 50]).max(-1) < .02).mean()); near(big_share, v.shares['big paint'], .005, 'the share against the pixels of that colour')
    by_obj = review.regions(path=out('reg_o.png'), by='object', named={'big': .05, 'tiny': .0005}, width=200); expect(by_obj.findings == [] and set(by_obj.shares) >= {'big', 'two'}, f'{by_obj.findings} {by_obj.shares}')
    raises(ValueError, lambda: review.regions(path=out('x.png'), by='colour'), 'material, object or collection')


@case('regions and blackout count what the render shows: collection and geometry-nodes instances, not what is off, left out or unseen by the camera', slow=True)
def _():
    sc = stage(); kit = bpy.data.collections.new('kit'); part = bpy.data.objects.new('part', cube('proto', colour=(.5, .5, .1)).data); kit.objects.link(part); bpy.data.objects.remove(bpy.data.objects['proto'])
    e = bpy.data.objects.new('placed', None); sc.collection.objects.link(e); e.instance_type, e.instance_collection = 'COLLECTION', kit; e.location.x = -1.5
    off = cube('off', at=(1.5, 0, 0), colour=(.1, .1, .9)); away = bpy.data.collections.new('away'); sc.collection.children.link(away); sc.collection.objects.unlink(off); away.objects.link(off); bpy.context.view_layer.layer_collection.children['away'].exclude = True
    card = cube('card', at=(0, -2, 0), dims=(3, .05, 3), colour=(1, 1, 1)); card.visible_camera = False
    v = untouched(lambda: review.regions(path=out('inst.png'), by='object', width=160)); expect(v.shares.get('part', 0) > .02 and 'off' not in v.shares and 'card' not in v.shares, f'{v.shares}')
    v = review.regions(path=out('inst_m.png'), width=160); expect(v.shares.get('proto paint', 0) > .02 and 'card paint' not in v.shares, f'{v.shares}')


@case('fault: a subject merged with what is around it in the blackout is found; a free one, and one on a sweep, are not', slow=True)
def _():
    sc = stage(); o = cube('hero', dims=(1, 1, 1)); rock = cube('rock', at=(0, 1.5, 0), dims=(2.4, .5, 2.4))
    f = sound(untouched(lambda: review.blackout(path=out('bk_merged.png'), subject=[o], ground=None, width=240))); expect(flagged(f, 'merges with') and f[0].severity == 'should fix', f'{f}')
    rock.location.x = 3.5; bpy.context.view_layer.update(); v = review.blackout(path=out('bk_free.png'), subject=o, ground=None, width=240); expect(v.findings == [], f'{v.findings}')
    a = review.load(v)[:120, :, 0]; expect(a.shape[1] == 160 and abs(float(a[60, 80])) < .02 and abs(float(a[5, 5]) - .5) < .02, f'black on grey: {a[60, 80]}, {a[5, 5]}')
    floor = cube('floor', at=(0, 0, -.55), dims=(40, 40, .1)); sc.camera.location = (0, -10, 3); sc.camera.rotation_euler = (math.pi / 2 - .29, 0, 0); bpy.context.view_layer.update()
    v = untouched(lambda: review.blackout(path=out('bk_floor.png'), subject=[o], width=240)); expect(v.findings == [] and float(review.load(v)[110, 5, 0]) > .45, f'the floor is the set and stays grey: {v.findings}')
    behind = cube('backdrop', at=(0, 8, 3), dims=(40, .1, 14)); bpy.context.view_layer.update()
    v = untouched(lambda: review.blackout(path=out('bk_two.png'), subject=[o], width=240)); a = review.load(v)[:120, :, 0]; expect(v.findings == [] and float(a[3, 3]) > .45 and float(a[115, 3]) > .45, f'floor and backdrop are both the set: {v.findings}, {a[3, 3]}, {a[115, 3]}')
    bpy.data.objects.remove(behind)
    v = review.blackout(path=out('bk_all.png'), subject=[o], ground=[], width=240); expect(flagged(v.findings, 'merges with'), f'with the floor blacked too the cube stands in it: {v.findings}')


@case('fault: blackout says when nothing of the subject shows, when black covers the frame, and when there is nothing to see', slow=True)
def _():
    stage(); o = cube('hero'); wall = cube('wall', at=(0, -2, 0), dims=(3, .2, 3))
    f = review.blackout(path=out('bk_hid.png'), subject=[o], ground=None).findings; expect(flagged(f, 'nothing of the subject'), f'{f}')
    wall.scale = (10, 1, 10); bpy.context.view_layer.update(); f = review.blackout(path=out('bk_full.png'), ground=None).findings; expect(flagged(f, 'black covers'), f'{f}')
    o.location.x = wall.location.x = 50; bpy.context.view_layer.update(); f = review.blackout(path=out('bk_empty.png'), ground=None).findings; expect(flagged(f, 'blackout view is empty'), f'{f}')


@case('fault: a clay view with no light says so; the scatter can be left out; the scene stays', slow=True)
def _():
    sc = stage(lit=False); next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND').inputs[1].default_value = 0; cube('a')
    v = untouched(lambda: review.clay(path=out('clay_nolamp.png'), width=160)); expect([x.severity for x in v.findings] == ['note'] and 'a sun added' in v.findings[0] and float(review.load(v)[:120, :, 0].max()) > .3, f'a scene without lamps gets a sun for the clay, and it is said: {v.findings}')
    dead = bpy.data.objects.new('dead', bpy.data.lights.new('dead', 'SUN')); sc.collection.objects.link(dead); dead.data.energy = 0; f = sound(untouched(lambda: review.clay(path=out('clay_dark.png'), width=160))); expect(flagged(f, 'clay view is black'), f'{f}')
    bpy.data.objects.remove(dead); sc.world = bpy.data.worlds.new('lit'); g = cube('ground', at=(0, 0, -1), dims=(6, 6, .2)); src = cube('pebble', at=(90, 0, 0), dims=(.5, .5, 1.2)); b.scatter('pebbles', [src], g, 20, seed=2, up=1); src.hide_render = True
    sc.camera.location = (0, -10, 4); sc.camera.rotation_euler = (math.pi / 2 - .38, 0, 0)
    on = review.load(untouched(lambda: review.clay(path=out('clay_on.png'), width=160))); none = review.load(untouched(lambda: review.clay(path=out('clay_off.png'), width=160, scatter=False)))
    changed = float((np.abs(on[:120] - none[:120]).max(-1) > .05).mean()); expect(changed > .01, f'the scatter was not left out: {changed:.3f} of the picture differs')


@case('the top view draws the camera and its wedge, and names what the camera does not see', slow=True)
def _():
    sc = stage(); cube('in'); cube('behind', at=(0, -30, 0)); cube('beside', at=(25, 0, 0))
    v = untouched(lambda: review.top_with_camera(path=out('top.png'), width=240, ground=None)); f = sound(v)
    expect(v.outside == ['behind', 'beside'] and len(f) == 1 and f[0].severity == 'note' and '2 of 3' in f[0], f'{v.outside} {f}')
    a = review.load(v)[:240]; orange = (a[..., 0] > .9) & (np.abs(a[..., 1] - .45) < .05) & (a[..., 2] < .05); expect(orange.sum() > 300, f'no wedge was drawn: {orange.sum()} pixels')
    sc.camera.data.type = 'ORTHO'; sc.camera.data.ortho_scale = 4; got = review.top_with_camera(path=out('top_o.png'), width=160, ground=None).outside; expect(got == ['behind', 'beside'], f'an orthographic camera: {got}')
    sc.camera.data.type = 'PERSP'; lid = cube('ceiling', at=(0, 0, 6), dims=(80, 80, .2)); bpy.context.view_layer.update()
    real, seen = review.shoot, []
    def shoot(*a, **k): seen.append(lid.hide_render); return real(*a, **k)
    review.shoot = shoot
    try: untouched(lambda: review.top_with_camera(path=out('top_lid.png'), width=240, ground=[lid]))
    finally: review.shoot = real
    expect(seen[0] is True, 'the ceiling is drawn over what stands in the room')
    sc.camera = None; raises(ValueError, lambda: review.top_with_camera(path=out('x.png')), 'no camera')


@case('stages are built, shown at one scale in one row, and removed again, also when the builder fails', slow=True)
def _():
    stage(); cube('mine')
    def build(n):
        k = {'blocks': .5, 'finished': 1.0}[n]; return [cube(n, dims=(k, k, k), colour=(.5, .5, .5))]
    v = untouched(lambda: review.stages(build, out('stages.png'), names=('blocks', 'finished'), cell=96)); sound(v); a = review.load(v); head = len(finding.caption('blocks', 96))
    def wide(k): p = a[head:head + 96, k * 96:(k + 1) * 96, :3]; return int((np.abs(p - p[2, 2]).max(-1) > .03).any(0).sum())
    expect(a.shape[1] == 192 and 1.7 < wide(1) / wide(0) < 2.3, f'one scale: the finished one is twice the blocks, {wide(0)} and {wide(1)} pixels')
    def broken(n):
        cube('half done')
        if n == 'b': raise RuntimeError('the builder failed')
    before = state(); raises(RuntimeError, lambda: review.stages(broken, out('x.png'), names=('a', 'b')), 'the builder failed'); expect(state() == before, 'a failed build left things behind')
    kept = [[cube('one')], [cube('two')]]; untouched(lambda: review.stages(kept, out('st_kept.png'), names=('one', 'two'), cell=48)); raises(ValueError, lambda: review.stages(kept, out('x.png')), 'one name to each')


@case('a line-up shows real relative size beside a person, with each height, and notes a model that is far off', slow=True)
def _():
    stage(); a = cube('crate', at=(5, 5, 7), dims=(.5, .5, .5)); c = cube('post', at=(-4, 0, -2), dims=(.2, .2, 1.0)); c.rotation_euler = (0, 0, .7); bpy.context.view_layer.update()
    v = untouched(lambda: review.lineup([a, c], out('line.png'), height=240)); expect(sound(v) == [], f'{v.findings}')
    strip = review.load(v); head = len(finding.caption('a', 130)); panels = strip[head:head + 240, :, :3]
    def tall(x0, x1):                                       # from the topmost pixel that is not background down to the ground line, in this panel
        p = panels[:, x0:x1]; floor = int(np.where(p[:, 1, 0] < .1)[0][0]); rows = np.where((np.abs(p[:floor - 1] - p[2, 2]).max(-1) > .06).any(1))[0]; return floor - int(rows[0])
    near(tall(strip.shape[1] - 130, strip.shape[1]) / tall(0, 130), 1.0 / 1.75, .03, 'a post of 1 m beside a person of 1.75 m')
    tiny = cube('speck', dims=(.01, .01, .01)); f = review.lineup({'speck': tiny, 'post': c}, out('line2.png'), figure=False, height=120).findings; expect(len(f) == 1 and f[0].severity == 'note' and '100 times' in f[0], f'{f}')
    raises(ValueError, lambda: review.lineup([], out('x.png')), 'nothing to line up')


@case('fault: a material that burns out or stays black under the three lights is found, and a sound one is not', slow=True)
def _():
    sc = stage(); sc.view_settings.view_transform = 'Standard'
    def mat(name, colour, glow=0):
        m = bpy.data.materials.new(name); n = m.node_tree.nodes['Principled BSDF']; n.inputs['Base Color'].default_value = (colour,) * 3 + (1,); n.inputs['Specular IOR Level'].default_value = 0
        n.inputs['Emission Color'].default_value = (1, 1, 1, 1); n.inputs['Emission Strength'].default_value = glow; return m
    good, hot, dark = mat('good', .18), mat('lamp', .5, 5), mat('soot', 0)
    o = cube('thing', mats=[good]); v = untouched(lambda: review.three_lights(o, out('l_good.png'), cell=64)); expect(sound(v) == [], f'{v.findings}')
    f = untouched(lambda: review.three_lights(hot, out('l_hot.png'), cell=64)).findings; expect(flagged(f, 'lamp', 'burns out') and {x.severity for x in f} == {'should fix'} and flagged(f, 'trunk') and flagged(f, 'ball'), f'{f}')
    f = review.three_lights(dark, out('l_dark.png'), cell=64).findings; expect(flagged(f, 'soot', 'is black under the soft light'), f'{f}')


@case('the sheet adds the views that apply, with what they find in its list, and none of them for one thing alone', slow=True)
def _():
    sc = stage((160, 120)); o = cube('hero', colour=(.4, .2, .1)); n = 80
    alone = untouched(lambda: review.sheet(out('sh_one.png'), [o], cell=n, turns=False, samples=1)); one = review.load(out('sh_one.png')).shape
    cube('post', at=(2, 0, 0), dims=(.3, .3, 1.5), colour=(.1, .4, .1)); cube('ball', at=(-2, 0, 0), colour=(.1, .1, .5)); o.vertex_groups.new(name='none')
    said = io.StringIO()
    with contextlib.redirect_stdout(said): notes = untouched(lambda: review.sheet(out('sh_many.png'), [o], cell=n, turns=False, samples=1, regions=['water'], masks=[(o, 'none')], json=out('sh.json')))
    many = review.load(out('sh_many.png')).shape; text = said.getvalue()
    expect(many[1] >= one[1] + 2 * n and many[0] <= one[0], f'the added views stand beside the eight, so the sheet stays wide: {one} {many}'); expect(all(w in text for w in ('blackout', 'colour regions', 'from above', 'mask "none"')), text)
    todo = text.split('Fix first:')[1]; expect(todo.index('"water"') < todo.index('SHOULD') if 'SHOULD' in todo else '"water"' in todo, todo); expect(flagged(notes, 'all black') and flagged(notes, '"water"'), f'{notes}')
    expect({f.check for f in finding.read(out('sh.json'))[1] if 'water' in f or 'all black' in f} <= {'review.sheet', 'review.regions', 'review.mask'}, 'the checks are named')


@case('the views work on a scene the window does not show', slow=True)
def _():
    stage(); other = bpy.data.scenes.new('other')
    with bpy.context.temp_override(scene=other, view_layer=other.view_layers[0]): sc = stage((80, 60)); cube('there')
    d = review.clay(other, width=80); expect(os.path.getsize(d) > 200 and d.endswith('.png'), f'with no path a view writes a file of its own and returns it: {d}'); os.remove(d)
    v = untouched(lambda: review.blackout(other, out('other.png'), ground=None, width=80)); expect(v.findings == [] and float(review.load(v)[30, 40, 0]) < .02, f'{v.findings}')
    v = review.regions(other, out('other_r.png'), named=['water'], width=80); expect(flagged(v.findings, '"water"'), f'{v.findings}')


@case('after a render that fails, every view leaves the scene as it was', slow=True)
def _():
    sc = stage((64, 48)); o = cube('a', colour=(.5, .5, .5)); cube('b', at=(2, 0, 0)); o.vertex_groups.new(name='g').add([0, 1, 2, 3], 1.0, 'REPLACE'); real, calls = review.load, []
    works = {'clay': lambda: review.clay(path=out('f.png'), width=64, scatter=False), 'blackout': lambda: review.blackout(path=out('f.png'), subject=[o], width=64), 'regions': lambda: review.regions(path=out('f.png'), width=64),
             'mask': lambda: review.mask(o, 'g', out('f.png'), cell=32), 'top': lambda: review.top_with_camera(path=out('f.png'), width=64), 'stages': lambda: review.stages([[o]], out('f.png'), names=('x',), cell=32),
             'lineup': lambda: review.lineup([o], out('f.png'), height=64), 'lights': lambda: review.three_lights(o, out('f.png'), cell=32)}
    try:
        for name, work in works.items():
            for k in (1, 2):
                calls.clear()
                def load(path):
                    calls.append(path)
                    if len(calls) >= k: raise RuntimeError('the render failed')
                    return real(path)
                review.load = load; before = state()
                try: work(); ran = True
                except RuntimeError as e: ran = False; expect('the render failed' in str(e), str(e))
                expect(state() == before, f'{name}, failing at load {k}: {[(a, b_) for a, b_ in zip(before, state()) if a != b_]}'); expect(not (ran and k == 1), f'{name} did not render at all')
    finally: review.load = real


# ---- what the first review of the views found
import bmesh

@contextlib.contextmanager
def written():
    "Every text that is put on a picture."
    real, got = finding.caption, []
    def caption(text, *a, **k): got.append(text if isinstance(text, str) else str(text)); return real(text, *a, **k)
    finding.caption = caption
    try: yield got
    finally: finding.caption = real


def mat(name, colour=(.5, .5, .5), **inputs):
    m = bpy.data.materials.new(name); n = m.node_tree.nodes['Principled BSDF']; n.inputs['Base Color'].default_value = (*colour, 1)
    for k, v in inputs.items(): n.inputs[k.replace('_', ' ')].default_value = v
    return m


def ball(name, at=(0, 0, 0), r=.5, mats=(), segments=32):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=segments // 2, radius=r); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.location = at; bpy.context.scene.collection.objects.link(o)
    for m in mats: me.materials.append(m)
    bpy.context.view_layer.update(); return o


def instancer(name, plate_mat, part_mat, dims=(4, 4, .1), part=(.2, .2, .8)):
    "A plate on which geometry nodes put a small box on each of its corners."
    o = cube(name, dims=dims, mats=[plate_mat]); g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    for way in ('INPUT', 'OUTPUT'): g.interface.new_socket('Geometry', in_out=way, socket_type='NodeSocketGeometry')
    N = g.nodes; i, out_, on, box_, paint_, join = (N.new(k) for k in ('NodeGroupInput', 'NodeGroupOutput', 'GeometryNodeInstanceOnPoints', 'GeometryNodeMeshCube', 'GeometryNodeSetMaterial', 'GeometryNodeJoinGeometry'))
    box_.inputs['Size'].default_value = part; paint_.inputs['Material'].default_value = part_mat; L = g.links.new
    L(box_.outputs['Mesh'], paint_.inputs['Geometry']); L(i.outputs[0], on.inputs['Points']); L(paint_.outputs[0], on.inputs['Instance']); L(i.outputs[0], join.inputs[0]); L(on.outputs[0], join.inputs[0]); L(join.outputs[0], out_.inputs[0])
    o.modifiers.new('on the corners', 'NODES').node_group = g; bpy.context.view_layer.update(); return o


def look_down(sc, at=(0, -10, 6)):
    sc.camera.location = at; sc.camera.rotation_euler = (math.pi / 2 - math.atan2(at[2], -at[1]), 0, 0); bpy.context.view_layer.update()


def dark(a): return float((a[..., :3].max(-1) < .02).mean())


@case('geometry-nodes instances are drawn as what they are, not as copies of what they stand on', slow=True)
def _():
    sc = stage(); o = instancer('plate', mat('platemat'), mat('partmat')); look_down(sc)
    v = untouched(lambda: review.regions(path=out('gn.png'), width=200)); expect(v.shares.get('platemat', 0) > .05 and .003 < v.shares.get('partmat', 0) < v.shares['platemat'], f'a plate with four posts: {v.shares}')
    parts, _ = review._twin([o]); sizes = sorted(tuple(round(max(p.co[a] for p in me.vertices) - min(p.co[a] for p in me.vertices), 2) for a in range(3)) for me, *_ in parts)
    expect(sizes == [(.2, .2, .8)] * 8 + [(4, 4, .1)] or sizes == [(.2, .2, .8)] * (len(sizes) - 1) + [(4, 4, .1)], f'{sizes}')
    for me in {me for me, *_ in parts}: bpy.data.meshes.remove(me)


def outlines(engine):
    use('blender-cel-shading'); import toon
    sc = stage(); sc.render.engine = engine; a = ball('head', (-.7, 0, 0), mats=[mat('skin', (.8, .5, .4))]); c = cube('coat', at=(.7, 0, 0), mats=[mat('cloth', (.2, .3, .6))])
    for o in (a, c): toon.ink(o, .04)
    bpy.context.view_layer.update()
    v = untouched(lambda: review.regions(path=out('ink.png'), named={'skin': .02, 'cloth': .02}, width=200)); expect(v.findings == [] and v.shares['skin'] > .02 and v.shares['cloth'] > .02 and 0 < sum(x for k, x in v.shares.items() if k.startswith('ink')) < .02, f'{engine}: {v.shares} {v.findings}')


@case('the outline of a toon character does not turn its colour regions into ink, and does not hide a mask', slow=True)
def _():
    outlines('CYCLES')
    import toon
    bpy.ops.wm.read_factory_settings(use_empty=True); stage()
    o = ball('pair', (-.8, 0, 0), mats=[mat('skin')]); other = ball('other', (.8, 0, 0)); bpy.context.view_layer.update()
    with bpy.context.temp_override(active_object=o, selected_editable_objects=[o, other]): bpy.ops.object.join()
    left = [v.index for v in o.data.vertices if (o.matrix_world @ v.co).x < 0]
    paint(o, 'lit', [1.0] * len(o.data.vertices)); g = o.vertex_groups.new(name='line'); g.add(left, 1.0, 'REPLACE'); toon.ink(o, .15, group='line'); bpy.context.view_layer.update()
    v = review.mask(o, 'lit', out('ink_m.png'), names=('front',), cell=192); a = review.load(v)[:, :, 0] > .95
    row = a[len(finding.caption('front', 192)) + 96]; wide = (int(row[:96].sum()), int(row[96:].sum()))
    expect(min(wide) > 30 and abs(wide[0] - wide[1]) <= 2, f'the shell was drawn round the inked ball: the two balls are {wide} pixels wide')


@case('the outline of a toon character stays ink at its rim only in Eevee too', needs='eevee', slow=True)
def _(): outlines('BLENDER_EEVEE')


@case('the sheet is never ended by one of its added views: too many materials or a mask that is not there are said in their place', slow=True)
def _():
    stage((160, 120))
    for i in range(90): cube(f'c{i:02d}', at=((i % 10 - 4.5) * .4, 0, (i // 10 - 4) * .35), dims=(.25, .25, .25), mats=[mat(f'm{i:02d}', ((i % 10) / 10, (i // 10) / 9, .5))])
    said = io.StringIO()
    with contextlib.redirect_stdout(said): notes = untouched(lambda: review.sheet(out('sh_90.png'), cell=64, turns=False, samples=1, masks=[(bpy.data.objects['c00'], 'no such')]))
    text = said.getvalue(); expect(flagged(notes, 'left out the colour regions', '90') and flagged(notes, 'left out the mask', 'no such') and os.path.exists(out('sh_90.png')), f'{notes}')
    expect('by="material"' not in text, 'advice to do what was done'); raises(ValueError, lambda: review.regions(path=out('x.png'), width=64), 'more than flat colours')


@case('with a cropped render border the sheet measures the pixels of the picture', slow=True)
def _():
    sc = stage((200, 160)); o = cube('hero', colour=(.8, .2, .1)); sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.3, .3, .3, 1)
    def fills(): return next(str(t) for _, t in review.sheet(out('sh_b.png'), [o], cell=100, turns=False, samples=1) if 'subject fills' in t)
    whole = fills(); r = sc.render; r.use_border = r.use_crop_to_border = True; r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = .3, .7, .25, .75
    cut = fills(); a, b_ = (int(t.split('fills ')[1].split('%')[0]) for t in (whole, cut)); expect(b_ > 3.5 * a, f'a quarter of the frame is left, so the subject fills about five times as much: {whole} / {cut}')
    v = review.regions(path=out('reg_b.png'), width=200); near(v.shares['hero paint'], b_ / 100, .04, 'the share of a cropped picture')


def room(shell=False):
    "A room 6 x 6 x 3 with a table in it, the camera inside it. shell: as one mesh with a roof, else six boxes."
    sc = stage((160, 120), lit=False); sc.camera.location = (0, -2.6, 1.6); sc.camera.rotation_euler = (math.pi / 2 - .18, 0, 0); sc.camera.data.lens = 22
    if shell:
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((0, 0, 1.5)) @ Matrix.Diagonal((6, 6, 3, 1))); bmesh.ops.reverse_faces(bm, faces=bm.faces[:]); me = bpy.data.meshes.new('shell'); bm.to_mesh(me); bm.free()
        walls = [bpy.data.objects.new('shell', me)]; sc.collection.objects.link(walls[0])
    else:
        walls = [cube('floor', at=(0, 0, -.05), dims=(6, 6, .1)), cube('ceiling', at=(0, 0, 3.05), dims=(6, 6, .1)), cube('back', at=(0, 3.05, 1.5), dims=(6, .1, 3)),
                 cube('left', at=(-3.05, 0, 1.5), dims=(.1, 6, 3)), cube('right', at=(3.05, 0, 1.5), dims=(.1, 6, 3)), cube('front', at=(0, -3.05, 1.5), dims=(6, .1, 3))]
    things = [cube('table', at=(0, .5, .4), dims=(1.2, .8, .8)), cube('stool', at=(1.5, .5, .25), dims=(.4, .4, .5))]
    bpy.context.view_layer.update(); return sc, walls, things


@case('in a room the walls and ceiling are the set: the blackout shows the furniture, the turned views see into it', slow=True)
def _():
    sc, walls, things = room(); sc.world.node_tree.nodes['Background'].inputs[1].default_value = 0; got = review._set_pieces(sc); expect({o.name for o in got} >= {'floor', 'ceiling', 'back', 'left', 'right'} and not set(got) & set(things), f'{[o.name for o in got]}')
    v = untouched(lambda: review.blackout(path=out('room.png'), width=160)); a = review.load(v)[:120]; expect(v.findings == [] and .02 < dark(a) < .35, f'black on grey, not black all over: {dark(a):.0%} {v.findings}')
    bulb = bpy.data.objects.new('bulb', bpy.data.lights.new('bulb', 'POINT')); sc.collection.objects.link(bulb); bulb.location = (0, -1, 2.5); bulb.data.energy = 150
    n = 96; sheet = untouched(lambda: review.sheet(out('room_sheet.png'), things, cell=n, samples=4)); a = review.load(out('room_sheet.png'))
    for k in (1, 2, 3): p = a[72:144, k * n:(k + 1) * n]; expect(dark(p) < .5 and float(p.mean()) > .15, f'turned panel {k} shows the outside of a wall: {dark(p):.0%} black, mean {p.mean():.2f}')


@case('from above, a room is seen from inside: its ceiling or roof is not in the way, and the light is the same in every scene', slow=True)
def _():
    for shell in (False, True):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc, walls, things = room(shell); d = bpy.data.lights.new('spot', 'SPOT'); d.energy = 5; lamp = bpy.data.objects.new('spot', d); sc.collection.objects.link(lamp); lamp.location = (2, 2, 2.5)
        orb = ball('orb', (0, .5, 1.15), .35, segments=48)
        with written() as words: v = untouched(lambda: review.top_with_camera(path=out(f'room_top{int(shell)}.png'), width=240))
        a = review.load(v)[:240, :, 0]
        expect(any(('cut open' if shell else 'cut away: ceiling') in w for w in words), f'the picture does not say what it took: {words}')
        on = untouched(lambda: review.top_with_camera(path=out('room_top_t.png'), width=240, ground=walls)); b_ = review.load(on)[:240, :, 0]
        bright = (b_ > .5) & (b_ < .95); expect(.01 < bright.mean() < .12, f'{"shell" if shell else "boxes"}: the table and the stool stand out on the darkened floor: {bright.mean():.3f}')
        top = b_[60:102, 94:146]; lit = top[top > .5]                  # where the table stands on the plan
        spread = float(np.std(lit)) if lit.size else 0.0
        expect(lit.size > 300 and spread > .05, f'{"shell" if shell else "boxes"}: the table and the ball on it are one flat tone, so something flat covers them: {lit.size} pixels, spread {spread:.3f}')
        floor = float(np.median(b_[(b_ > .05) & (b_ < .5)])); expect(.1 < floor < .3, f'the floor is the same grey whatever the lamp does: {floor:.2f}')


@case('the orange outline reaches past everything in the frame, and lies on the side the camera looks to', slow=True)
def _():
    sc = stage(); sc.camera.data.lens = 24; cube('near', at=(0, -6, 0)); cube('far', at=(0, 10, 0))
    def orange(v): a = review.load(v)[:320]; return (a[..., 0] > .9) & (np.abs(a[..., 1] - .45) < .05) & (a[..., 2] < .05), a
    v = untouched(lambda: review.top_with_camera(path=out('far.png'), width=320, ground=None)); o, a = orange(v); expect(v.outside == [], f'{v.outside}')
    clay = (a[..., 0] > .3) & ~o & (np.abs(a[..., 0] - a[..., 2]) < .05); bg = np.median(a[5:40, 5:40, 0]); cubes = (np.abs(a[..., 0] - bg) > .05) & ~o
    expect(np.where(o.any(1))[0][0] < np.where(cubes[:, 100:220].any(1))[0][0], f'the far cube stands beyond the outline: outline from row {np.where(o.any(1))[0][0]}, cube at {np.where(cubes[:, 100:220].any(1))[0][0]}')
    sc.camera.rotation_euler = (math.pi / 2, 0, -.5); bpy.context.view_layer.update(); o, a = orange(review.top_with_camera(path=out('side.png'), width=320, ground=None))
    ys, xs = np.nonzero(o); eye_x = float(np.median(xs[ys > ys.max() - 6])); expect(float(xs.mean()) > eye_x + 20, f'the camera looks toward +X, the right of the picture: outline at {xs.mean():.0f}, camera at {eye_x:.0f}')


@case('on a scene with very many things drawn the sheet leaves its added views out, and says so', slow=True)
def _():
    stage((160, 120)); me = cube('blade', at=(0, 0, -1), dims=(.02, .02, .1), colour=(.1, .5, .1)).data
    for i in range(review.HEAVY + 20):
        o = bpy.data.objects.new(f'blade.{i:04d}', me); bpy.context.scene.collection.objects.link(o); o.location = ((i % 40 - 20) * .1, 0, (i // 40 - 6) * .1)
    calls = []
    real = review._set_pieces, review._blackout, review._regions, review._top
    def no(*a, **k): calls.append(1); raise AssertionError('drawn')
    review._set_pieces = review._blackout = review._regions = review._top = no
    try: notes = untouched(lambda: review.sheet(out('sh_heavy.png'), cell=64, samples=1, turns=False, regions=['water']))
    finally: review._set_pieces, review._blackout, review._regions, review._top = real
    expect(not calls and flagged(notes, 'left out', '521') and flagged(notes, 'water') and review.load(out('sh_heavy.png')).shape[1] == 5 * 64, f'{calls} {notes}')


@case('clay without the scatter takes geometry-nodes and collection instances too, keeps a hero, and names what it took', slow=True)
def _():
    sc = stage(); g = instancer('bed', mat('a'), mat('b'), dims=(3, 3, .1), part=(.3, .3, 1.5)); g.modifiers[0].node_group.nodes['Group Output']
    sub_ = g.modifiers.new('more', 'SUBSURF'); sub_.subdivision_type = 'SIMPLE'; sub_.levels = sub_.render_levels = 1; g.modifiers.move(1, 0); look_down(sc)
    kit = bpy.data.collections.new('kit')
    for i in range(12):
        p = bpy.data.objects.new(f'bit{i}', cube(f'tmp{i}', dims=(.1, .1, .6)).data); p.location = (i * .12 - .7, 0, 1.2); kit.objects.link(p); bpy.data.objects.remove(bpy.data.objects[f'tmp{i}'])
    hero = bpy.data.objects.new('hero', None); sc.collection.objects.link(hero); hero.instance_type, hero.instance_collection = 'COLLECTION', kit
    posts = [cube('post', at=(-1.5, -1, .4), dims=(.15, .15, .8))]
    for i in range(1, 12): o = bpy.data.objects.new(f'post.{i:03d}', posts[0].data); sc.collection.objects.link(o); o.location = (-1.5 + i * .27, -1, .4); posts.append(o)
    bpy.context.view_layer.update()
    def dense(a, b_): return float((np.abs(a[:120] - b_[:120]).max(-1) > .05).mean())
    on = review.load(review.clay(path=out('c_on.png'), width=160))
    with written() as words: kept = review.load(untouched(lambda: review.clay(path=out('c_keep.png'), width=160, scatter=False, keep=posts)))
    said = ' '.join(words); expect('bed (' in said and 'hero' not in said and 'post' not in said, said); expect(.03 < dense(on, kept), f'the posts that nodes put on the bed stay: {dense(on, kept):.3f}')
    with written() as words: all_ = review.load(review.clay(path=out('c_off.png'), width=160, scatter=False))
    expect('post' in ' '.join(words) and dense(kept, all_) > .01, f'{words}')
    tuft = bpy.data.collections.new('tuft'); blade = bpy.data.objects.new('blade', cube('tmp', dims=(.08, .08, .5)).data); tuft.objects.link(blade); bpy.data.objects.remove(bpy.data.objects['tmp'])
    for i in range(12): e = bpy.data.objects.new(f'tuft.{i:03d}', None); sc.collection.objects.link(e); e.instance_type, e.instance_collection = 'COLLECTION', tuft; e.location = (i * .25 - 1.4, -2, .6)
    bpy.context.view_layer.update(); on = review.load(review.clay(path=out('c_t.png'), width=160))
    with written() as words: off_ = review.load(review.clay(path=out('c_to.png'), width=160, scatter=False, keep=posts))
    expect('tuft.000' in ' '.join(words) and dense(on, off_) > .005, f'twelve instances of one collection are a scatter: {words}')


@case('a portrait is not taken for its own set', slow=True)
def _():
    sc = stage((120, 160)); ball('head', (0, 0, .9), .5); ball('eye', (-.17, -.46, .95), .07); ball('eye2', (.17, -.46, .95), .07); cube('body', at=(0, 0, -.6), dims=(2.4, .7, 2.0)); sc.camera.location = (0, -6, .5); bpy.context.view_layer.update()
    got = review._set_pieces(sc); expect(got == [], f'{[o.name for o in got]}')


@case('a mask on the back is seen; a group is found by name after a join; one lost to a modifier, or of a single point, is said', slow=True)
def _():
    stage(); o = ball('b'); paint(o, 'back', [float(v.co.y > .35) for v in o.data.vertices])
    v = review.mask(o, 'back', out('mb.png'), cell=96); a = review.load(v); head = len(finding.caption('front', 96)); third = a[head:head + 96, 2 * 96:3 * 96, 0]; expect((third > .95).sum() > 500, f'white in the view from behind: {(third > .95).sum()}')
    f = review.mask(o, 'back', out('mb2.png'), names=('front', 'top'), cell=48).findings; expect(flagged(f, 'faces away from every view'), f'{f}')
    paint(o, 'dot', [float(v.index == 5) for v in o.data.vertices]); f = review.mask(o, 'dot', out('md.png'), cell=48).findings; expect([x.severity for x in f] == ['should fix'] and 'almost all black' in f[0], f'{f}')
    own = grid('own'); own.vertex_groups.new(name='paint').add([v.index for v in own.data.vertices if v.co.x > .1], 1, 'REPLACE'); other = grid('other'); other.location.z = 5
    other.vertex_groups.new(name='theirs').add(list(range(81)), 1, 'REPLACE')
    g = bpy.data.node_groups.new('join', 'GeometryNodeTree')
    for way in ('INPUT', 'OUTPUT'): g.interface.new_socket('Geometry', in_out=way, socket_type='NodeSocketGeometry')
    i, o_, info, join = (g.nodes.new(k) for k in ('NodeGroupInput', 'NodeGroupOutput', 'GeometryNodeObjectInfo', 'GeometryNodeJoinGeometry')); info.inputs[0].default_value = other
    g.links.new(i.outputs[0], join.inputs[0]); g.links.new(info.outputs['Geometry'], join.inputs[0]); g.links.new(join.outputs[0], o_.inputs[0]); own.modifiers.new('j', 'NODES').node_group = g; bpy.context.view_layer.update()
    expect([x.name for x in own.evaluated_get(bpy.context.evaluated_depsgraph_get()).vertex_groups] == ['theirs', 'paint'], 'the join no longer moves the numbers: this case tests nothing'); near(review.mask(own, 'paint', out('mj.png'), names=('top',), cell=48).share, .22, .03, 'half of one of the two grids, and a row')
    re_ = cube('remeshed'); re_.vertex_groups.new(name='top').add([v.index for v in re_.data.vertices if v.co.z > 0], 1, 'REPLACE'); m = re_.modifiers.new('r', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = .2; bpy.context.view_layer.update()
    f = review.mask(re_, 'top', out('mr.png'), cell=48).findings; expect(len(f) == 1 and f[0].severity == 'should fix' and 'a modifier removed' in f[0], f'{f}')
    c = grid('col'); a_ = c.data.attributes.new('two', 'FLOAT_COLOR', 'POINT')
    for d in a_.data: d.color = (1, .25, 0, 1)
    near(review.mask(c, 'two', out('mg.png'), names=('top',), cell=48, channel='g').share, .25, .01, 'the green channel')


@case('a named region behind glass, or of hair that has no mesh, is no must fix', slow=True)
def _():
    sc = stage(); cube('glass', dims=(1.5, .5, 1.5), mats=[mat('glass', Transmission_Weight=1.0)]); cube('wine', at=(0, .6, 0), mats=[mat('wine', (.3, 0, 0))])
    v = review.regions(path=out('glass.png'), named=['wine'], width=160); expect([x.severity for x in v.findings] == ['should fix'] and 'seen through' in v.findings[0], f'{v.findings}')
    v = review.regions(path=out('glass2.png'), named=['beer'], width=160); expect([x.severity for x in v.findings] == ['must fix'], f'a name that no object uses is still missing: {v.findings}')
    h = bpy.data.hair_curves.new('locks'); h.add_curves([4]); h.materials.append(mat('locks')); o = bpy.data.objects.new('locks', h); sc.collection.objects.link(o); o.parent = bpy.data.objects['wine']; bpy.context.view_layer.update()
    f = review.regions(path=out('hair.png'), named=['locks'], width=160).findings; expect(flagged(f, '"locks"', 'may be wrong') and not [x for x in f if x.severity == 'must fix'], f'{f}')
    g = bpy.data.objects.new('lines', bpy.data.grease_pencils.new('lines')); sc.collection.objects.link(g)
    wine = bpy.data.objects['wine']; wine.modifiers.new('fur', 'PARTICLE_SYSTEM').particle_system.settings.type = 'HAIR'; bpy.context.view_layer.update()
    f = review.regions(path=out('fur.png'), width=160).findings; expect(flagged(f, 'wine (particle hair)', 'lines (drawn lines)'), f'{f}')
    for name, work in (('lineup', lambda: review.lineup([bpy.data.objects['wine']], out('hl.png'), height=64)), ('stages', lambda: review.stages([[bpy.data.objects['wine'], o]], out('hs.png'), names=('x',), cell=48)), ('lights', lambda: review.three_lights(bpy.data.objects['wine'], out('ht.png'), cell=48))):
        with written() as words: v = work()
        expect(flagged(v.findings, 'not drawn', 'locks') and any('not drawn' in w for w in words), f'{name} shows the model bald without a word: {v.findings}')


@case('blackout takes a rig or a parent as its subject, and an animated object that is hidden stays hidden', slow=True)
def _():
    sc = stage(); rig = bpy.data.objects.new('rig', None); sc.collection.objects.link(rig); o = cube('hero'); o.parent = rig; rock = cube('rock', at=(0, 1.5, 0), dims=(2.4, .5, 2.4))
    f = review.blackout(path=out('rig.png'), subject=rig, ground=None, width=160).findings; expect(flagged(f, 'merges with'), f'{f}')
    raises(ValueError, lambda: review.blackout(path=out('x.png'), subject=bpy.data.objects.new('bare', None)), 'nothing that shows')
    rock.hide_render = False; rock.keyframe_insert('hide_render', frame=1); bpy.context.view_layer.update()
    def shape():
        with review._through(sc): return review._alpha(sc, [o], 160)
    a = untouched(shape); expect(.01 < float(a.mean()) < .08, f'the rock was drawn though hidden for this picture: {a.mean():.3f}')


@case('a line-up takes any name, prints heights as heights, and stages take whatever a builder returns', slow=True)
def _():
    stage(); o = cube('person_a', dims=(.4, .4, 1.5)); tall = cube('mast', at=(3, 0, 0), dims=(5, 5, 1200))
    with written() as words: v = review.lineup([o], out('p.png'), height=96)
    expect(any('person_a, 1.5 m' in w for w in words), f'{words}')
    with written() as words: v = review.lineup([tall, o], out('p2.png'), height=96, figure=False)
    expect(any('mast, 1,200 m' in w for w in words) and flagged(v.findings, '800 times'), f'{words} {v.findings}')
    for made in (lambda n: cube(n), lambda n: {'body': cube(n)}, lambda n: (cube(n), {'x': 1}['x'])):
        review.stages(made, out('s1.png'), names=('only',), cell=48)
    with written() as words: review.sheet(out('x.png'), cell=64, turns=False, samples=1, subject=[o], regions=['nothing'])
    sc = bpy.context.scene
    for i in range(20): cube(f'k{i}', at=((i % 5 - 2) * .5, 0, (i // 5 - 2) * .4), dims=(.3, .3, .3), mats=[mat(f'km{i}', (i / 20, .5, .2))])
    with written() as words: review.sheet(out('key.png'), cell=64, turns=False, samples=1)
    expect(any('and ' in w and 'more: call review.regions' in w for w in words), f'{[w for w in words if "more" in w]}')


@case('the sheet does not add a blackout for one character made of parts', slow=True)
def _():
    stage((160, 120)); body = ball('body'); 
    for x in (-.2, .2): e = ball(f'eye{x}', (x, -.48, .1), .08); e.parent = body
    hat = cube('hat', at=(0, 0, .55), dims=(.5, .5, .2))
    said = io.StringIO()
    with contextlib.redirect_stdout(said): review.sheet(out('sh_char.png'), cell=64, turns=False, samples=1)
    panels = [l for l in said.getvalue().splitlines() if 'on the right' in l]
    expect(not any('blackout' in l for l in panels) and 'no blackout or top view: one group only' in said.getvalue(), said.getvalue())


@case('white paint and snow are not burnt out under the three lights, which differ and use the view of the scene', slow=True)
def _():
    sc = stage(); sc.view_settings.view_transform = 'Standard'; o = ball('snow', mats=[mat('snow', (.95, .95, .95), Roughness=.6)])
    v = review.three_lights(o, out('snow.png'), cell=96); expect(v.findings == [], f'{v.findings}')
    a = review.load(v); head = len(finding.caption('x: soft light', 96)); soft, hard, back = (float(a[head:head + 96, k * 96:(k + 1) * 96, 0].mean()) for k in range(3))
    expect(min(abs(soft - hard), abs(soft - back), abs(hard - back)) > .01, f'three lights, not one: {soft:.3f} {hard:.3f} {back:.3f}')
    glow = ball('glow', (4, 0, 0), mats=[mat('one', (0, 0, 0), Emission_Strength=1.0)]); glow.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value = (1, 1, 1, 1); sc.view_settings.view_transform = 'AgX'
    t = review.load(review.three_lights(glow, out('agx.png'), cell=96)); expect(float(t[head + 48, 48, 0]) < .9, f'AgX of the scene was not used: {t[head + 48, 48, 0]:.2f}')


@case('each panel the sheet adds shows what it says, and the shapes have hard edges', slow=True)
def _():
    sc = stage((160, 120)); sc.camera.data.dof.use_dof = True; sc.camera.data.dof.focus_distance = 2; sc.camera.data.dof.aperture_fstop = .2
    for i, c in enumerate(((.8, .1, .1), (.1, .6, .1), (.1, .2, .8))): cube(f't{i}', at=((i - 1) * 2, 0, 0), dims=(1, 1, 1), colour=c)
    n = 160; review.sheet(out('sh_px.png'), cell=n, turns=False, samples=1); a = review.load(out('sh_px.png')); H = 120
    panel = lambda col, row: a[row * H + 24:(row + 1) * H, col * n:(col + 1) * n, :3]
    b_ = panel(4, 0); expect(.03 < dark(b_) < .4, f'blackout panel: {dark(b_):.0%} black')
    soft = float(((b_[..., 0] > .05) & (b_[..., 0] < .4)).mean()); expect(soft < .04, f'the shapes are blurred: {soft:.0%} of the panel is neither black nor grey')
    for col, row, what in ((5, 0, 'regions'), (5, 1, 'key')):
        p = panel(col, row); loud = p[(p.max(-1) - p.min(-1)) > .5]; kinds = {tuple(np.round(x, 1)) for x in loud}; expect(len(kinds) >= 3, f'{what} panel shows {len(kinds)} colours')
    t = panel(4, 1); expect(((t[..., 0] > .8) & (t[..., 2] < .2) & (t[..., 1] > .2) & (t[..., 1] < .7)).sum() > 20, 'the view from above has no orange outline')


# ---- review round 2
def notes(views): return ' | '.join(str(f) for f in views)
def musts(found): return [str(f) for f in found if getattr(f, 'severity', '') == 'must fix']
def grey_at(a, x, y): return float(a[y, x, 0])


def still(things=()):
    "A floor, and the camera a little above, looking at the origin."
    sc = stage((160, 120)); look_down(sc, (0, -6, 2.5)); floor = cube('floor', at=(0, 0, -.05), dims=(8, 8, .1))
    bpy.context.view_layer.update(); return sc, floor


@case('the set still hides what stands behind it in the blackout')
def _():
    sc, floor = still(); sc.camera.location = (0, -8, 1); sc.camera.rotation_euler = (math.pi / 2, 0, 0)
    wall = cube('wall', at=(0, 2, 1.5), dims=(8, .1, 3)); hero = cube('hero', at=(0, 0, .3), dims=(.4, .4, .6)); cube('crate', at=(1.5, 4, 1), dims=(2, 1, 2))
    bpy.context.view_layer.update(); a = review.load(review.blackout(path=out('behind.png'), subject=hero, width=200, ground=[floor, wall]))[:150]
    alone = review.load(review.blackout(path=out('behind_alone.png'), width=200, ground=[floor, wall, bpy.data.objects['crate']]))[:150]
    expect(abs(dark(a) - dark(alone)) < .003 and dark(a) > .005, f'the crate behind the wall is drawn: {dark(a):.3f} black, {dark(alone):.3f} without it')


@case('a table top is not cut out of the view from above, and a roof over the camera is')
def _():
    sc, floor = still(); top = cube('desk top', at=(0, 0, .75), dims=(1.6, .8, .06))
    for x in (-.7, .7):
        for y in (-.3, .3): cube(f'leg {x} {y}', at=(x, y, .36), dims=(.08, .08, .72))
    cube('monitor', at=(0, .2, 1.05), dims=(.6, .1, .5)); cube('cup', at=(.5, -.1, .84), dims=(.1, .1, .12)); bpy.context.view_layer.update()
    with written() as words: review.top_with_camera(path=out('desk.png'), width=200)
    expect(not any('cut' in w for w in words), f'the desk top was taken away: {words}')
    for o in list(sc.objects):
        if o.type == 'MESH' and o is not floor: bpy.data.objects.remove(o)
    cube('roof', at=(0, 0, 3), dims=(4, 4, .1)); cube('thing', at=(0, 0, .25), dims=(.5, .5, .5))
    for x in (-1.9, 1.9): cube(f'post {x}', at=(x, 1.9, 1.5), dims=(.1, .1, 2.9))
    bpy.context.view_layer.update()
    with written() as words: review.top_with_camera(path=out('roof.png'), width=200)
    expect(any('cut away: roof' in w for w in words), f'a roof above the camera hides the plan: {words}')


@case('the view from above is lighter for higher, draws a line round a rug, and does not report the wall behind the camera')
def _():
    sc, floor = still(); cube('rug', at=(-1, 0, .008), dims=(1.6, 1.2, .016)); cube('low', at=(.6, 0, .2), dims=(.5, .5, .4)); cube('high', at=(1.6, 0, .6), dims=(.5, .5, 1.2))
    cube('behind', at=(0, -9, 1.5), dims=(8, .1, 3)); bpy.context.view_layer.update()
    with written() as words: v = review.top_with_camera(path=out('heights.png'), width=400, ground=[floor])
    a = review.load(v)[:400, :, 0]
    expect(v.outside == [] and any('behind' in w for w in words), f'the wall behind the camera: outside {v.outside}, {words}')
    v = review.top_with_camera(path=out('rug.png'), width=400, ground=[]); a = review.load(v)[:400, :, 0]
    base = float(np.median(a[a > .05])); line = (a > .02) & (a < base * .6); cols = np.where(line.sum(0) > 8)[0]
    expect(len(cols) >= 4, f'no line round the rug and the boxes: {len(cols)} columns with an upright line')
    high = float(a[a > .02].max()); expect(high > base + .3, f'higher is not lighter: floor {base:.2f}, highest {high:.2f}')


@case('fault: regions raises no must fix for a fog box, glass inside a group, a drawn line or a viewport switch')
def _():
    sc = stage(); hero = cube('hero', mats=[mat('paint', (.8, .1, .1))])
    v = review.regions(path=out('typo0.png'), named={'piant': .01}, width=160); expect(any(f.severity == 'must fix' and 'paint' in f.fix for f in v.findings if hasattr(f, 'fix')), f'a misspelt name is not helped: {[f.fix for f in v.findings]}')
    m = bpy.data.materials.new('mist'); nt = m.node_tree; nt.nodes.remove(nt.nodes['Principled BSDF']); vol = nt.nodes.new('ShaderNodeVolumePrincipled'); vol.inputs['Density'].default_value = .02
    nt.links.new(vol.outputs[0], nt.nodes['Material Output'].inputs['Volume']); cube('fog', dims=(6, 6, 6), mats=[m]); bpy.context.view_layer.update()
    v = review.regions(path=out('fog.png'), named={'paint': .01}, width=160); expect(not musts(v.findings) and v.shares['paint'] > .01, f'{v.shares} {notes(v.findings)}')
    with written() as words: c = review.clay(path=out('fog_clay.png'), width=160, samples=2)
    a = review.load(c)[:120]; expect(a.max() > .3 and not flagged(c.findings, 'black'), f'the fog box turns clay black: brightest {a.max():.2f} {notes(c.findings)}')
    black = review.load(review.blackout(path=out('fog_black.png'), width=160, ground=[]))[:120]; fog = bpy.data.objects['fog']; fog.hide_render = True
    bare = review.load(review.clay(path=out('fog_clay0.png'), width=160, samples=2))[:120]; bare_black = review.load(review.blackout(path=out('fog_black0.png'), width=160, ground=[]))[:120]; fog.hide_render = False
    expect(np.abs(a - bare).mean() < .01 and np.abs(black - bare_black).mean() < .01, f'the fog box is painted: clay differs by {np.abs(a - bare).mean():.3f}, the blackout by {np.abs(black - bare_black).mean():.3f}')
    extra = [cube(f'pebble{i}', at=(-1.5 + 3 * i, 0, 0), dims=(.5, .5, .5)) for i in range(2)]; bpy.context.view_layer.update()
    with written() as words: review.blackout(path=out('fog_set.png'), width=96)
    expect(not any('fog' in w for w in words), f'the fog box is taken for a thing of the scene: {words}')
    for x in extra: bpy.data.objects.remove(x)
    v = review.regions(path=out('fog2.png'), named={'mist': .01}, width=160); expect(not musts(v.findings) and flagged(v.findings, 'fog (volume only)'), notes(v.findings))
    bpy.data.objects.remove(bpy.data.objects['fog'])
    g = bpy.data.node_groups.new('glass group', 'ShaderNodeTree'); g.interface.new_socket('Shader', in_out='OUTPUT', socket_type='NodeSocketShader')
    o_ = g.nodes.new('NodeGroupOutput'); gl = g.nodes.new('ShaderNodeBsdfGlass'); g.links.new(gl.outputs[0], o_.inputs[0])
    glass = bpy.data.materials.new('grouped glass'); n = glass.node_tree.nodes.new('ShaderNodeGroup'); n.node_tree = g; glass.node_tree.links.new(n.outputs[0], glass.node_tree.nodes['Material Output'].inputs['Surface'])
    wine = cube('wine', at=(2, 0, 0), dims=(.5, .5, .5), mats=[mat('wine', (.4, 0, 0))]); cube('glass', at=(2, 0, 0), dims=(.8, .8, .8), mats=[glass]); bpy.context.view_layer.update()
    v = review.regions(path=out('group.png'), named={'wine': .001}, width=160); expect(not musts(v.findings) and flagged(v.findings, 'grouped glass'), notes(v.findings))
    gp = bpy.data.grease_pencils.new('lines'); gp.materials.append(bpy.data.materials.new('pen')); line = bpy.data.objects.new('line', gp); sc.collection.objects.link(line); bpy.context.view_layer.update()
    v = review.regions(path=out('pen.png'), named={'pen': .001}, width=160); expect(not musts(v.findings) and flagged(v.findings, 'pen', 'drawn lines'), f'{notes(v.findings)} {v.shares}')
    o = cube('switched', at=(-2, 0, 0), mats=[mat('switched', (0, .5, 0))]); ng = bpy.data.node_groups.new('switch', 'GeometryNodeTree')
    for way in ('INPUT', 'OUTPUT'): ng.interface.new_socket('Geometry', in_out=way, socket_type='NodeSocketGeometry')
    N = ng.nodes; i, o2, sw, view = (N.new(k) for k in ('NodeGroupInput', 'NodeGroupOutput', 'GeometryNodeSwitch', 'GeometryNodeIsViewport'))
    sw.input_type = 'GEOMETRY'; ng.links.new(view.outputs[0], sw.inputs['Switch']); ng.links.new(i.outputs[0], sw.inputs['False']); ng.links.new(sw.outputs[0], o2.inputs[0]); o.modifiers.new('switch', 'NODES').node_group = ng; bpy.context.view_layer.update()
    v = review.regions(path=out('switch.png'), named={'switched': .01}, width=160); expect(not musts(v.findings) and flagged(v.findings, 'switched (no faces'), notes(v.findings))
    v = review.regions(path=out('typo.png'), named={'piant': .01}, width=160); expect(any('Those seen are' in f.fix and 'paint' in f.fix for f in v.findings if hasattr(f, 'fix')), f'a misspelt name is not helped: {[f"{f} {f.fix}" for f in v.findings]}')


@case('drawn lines that belong to a model are said by the stages, the line-up and the three lights; a builder may return a root; one thing may be given as a list')
def _():
    sc = stage(); body = cube('body'); gp = bpy.data.objects.new('lines', bpy.data.grease_pencils.new('lines')); sc.collection.objects.link(gp); gp.parent = body; bpy.context.view_layer.update()
    for name, work in (('lineup', lambda: review.lineup([body], path=out('gp_l.png'), height=120)), ('stages', lambda: review.stages([[body, gp]], path=out('gp_s.png'), names=('done',), cell=96)),
                       ('lights', lambda: review.three_lights([body], path=out('gp_t.png'), cell=96))):
        with written() as words: v = work()
        expect(flagged(v.findings, 'lines (drawn lines)') and any('lines (drawn lines)' in w for w in words), f'{name}: {notes(v.findings)}')
    def build(n):
        root = bpy.data.objects.new('root', None); sc.collection.objects.link(root); part = cube(f'part {n}'); part.parent = root; return root
    review.stages(build, path=out('root.png'), names=('one', 'two'), cell=96)
    review.blackout(path=out('one_g.png'), ground=body, width=96); review.top_with_camera(path=out('one_t.png'), ground=body, width=96)
    review.sheet(out('one_s.png'), cell=96, samples=1, turns=False, ground=body)


@case('clay adds no sun to a lit scene with a small thing on a clear film, and lights a closed room without one')
def _():
    sc = stage(lit=False); sc.render.film_transparent = True; sc.world.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1); ball('marble', r=.35)
    with written() as words: v = review.clay(path=out('small.png'), width=160, samples=8)
    a = review.load(v)[:120]; expect(v.findings == [] and not any('sun' in w for w in words) and np.percentile(a[50:70, 70:90, 0], 50) < .85, f'{notes(v.findings)} {words}')
    bpy.ops.wm.read_factory_settings(use_empty=True); sc, walls, things = room(shell=True)
    glow = mat('panel'); n = glow.node_tree.nodes['Principled BSDF']; n.inputs['Emission Color'].default_value = (1, 1, 1, 1); n.inputs['Emission Strength'].default_value = 5
    cube('panel', at=(0, 1, 2.9), dims=(1, 1, .05), mats=[glow]); sc.world.node_tree.nodes['Background'].inputs[1].default_value = 0; bpy.context.view_layer.update()
    with written() as words: v = review.clay(path=out('closed.png'), width=160, samples=8)
    a = review.load(v)[:120]; expect(any('casts no shadow' in w for w in words) and np.median(a) > .15, f'no sun gets into a closed room: {words} median {np.median(a):.2f}')
    expect(flagged(v.findings, 'glowing meshes give no light'), f'the glowing panel is not named: {notes(v.findings)}')


@case('on a scene with very many faces the sheet leaves its added views out, and a region view copies no more than it needs')
def _():
    stage(); ball('a', (-1, 0, 0), segments=64, mats=[mat('one')]); ball('b', (1, 0, 0), segments=64, mats=[mat('two')]); was = review.HEAVY_FACES; review.HEAVY_FACES = 1000
    try:
        with written() as words: review.sheet(out('faces.png'), cell=96, samples=1, turns=False)
    finally: review.HEAVY_FACES = was
    expect(any('faces, more than 1,000' in w for w in words) and not any(w == 'blackout' for w in words), f'{words}')
    review.HEAVY_FACES = 1000
    try: got = review.sheet(out('faces_named.png'), cell=96, samples=1, turns=False, regions='water')
    finally: review.HEAVY_FACES = was
    expect(any("regions=['water'] was not checked" in str(x) for _, x in got), f'{got}')
    o = bpy.data.objects['a']; o.data.color_attributes.new('paint', 'FLOAT_COLOR', 'CORNER'); o.data.uv_layers.new(); before = review._ids()
    parts, _ = review._twin([o], bare=True); me = parts[0][0]
    expect(len(me.polygons) == len(o.data.polygons) and 'paint' not in me.attributes and not me.uv_layers, f'the copy carries {[a.name for a in me.attributes]}')
    review._discard(before)


@case('the sheet is not ended by a mask pair without its brackets, a lone object, or a sliver of a border')
def _():
    sc = stage(); o = grid(); paint(o, 'g', [float(v.co.x > 0) for v in o.data.vertices]); cube('box'); bpy.context.view_layer.update()
    with written() as words: review.sheet(out('pair.png'), cell=96, samples=1, turns=False, masks=(o, 'g'))
    expect(any(w == 'mask "g"' for w in words), f'{words}')
    with written() as words: review.sheet(out('lone.png'), cell=96, samples=1, turns=False, masks=[o])
    expect(any('masks= takes (object, name) pairs' in w for w in words), f'{words}')
    r = sc.render; r.use_border = r.use_crop_to_border = True; r.border_min_x, r.border_max_x = 0, 1
    for high in (.02, .01):
        r.border_min_y, r.border_max_y = 0, high; review.sheet(out(f'sliver{int(high * 1000)}.png'), cell=560, samples=1, turns=False); expect(os.path.exists(out(f'sliver{int(high * 1000)}.png')), f'{high}')
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = stage((1920, 1080), lit=False); cube('box'); r = sc.render; r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = 0, 1, 0, .005; review.sheet(out('thin.png'), samples=1); expect(os.path.exists(out('thin.png')), 'a border of half a percent, with no lamp')


@case('planks, a room corner seen from outside and a rug are the set, and a sheet with no set says so when the subject merges')
def _():
    sc = stage((160, 120)); look_down(sc, (0, -7, 4)); wood = mat('wood', (.3, .2, .1))
    planks = [cube(f'plank{i}', at=(-2.25 + .5 * i, 0, -.02), dims=(.49, 6, .04), mats=[wood]) for i in range(10)]; hero = cube('hero', at=(0, 0, .4), dims=(.6, .6, .8)); bpy.context.view_layer.update()
    got = review._set_pieces(sc, [hero]); expect(set(planks) <= set(got) and hero not in got, f'the planks: {[o.name for o in got]}')
    rug = cube('rug', at=(0, 0, .008), dims=(2, 1.6, .016)); bpy.context.view_layer.update(); expect(rug in review._set_pieces(sc, [hero]), 'the rug is drawn as a shape')
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = stage((160, 120)); sc.camera.location = (7, -7, 6); sc.camera.rotation_euler = (math.radians(58), 0, math.radians(45)); sc.camera.data.lens = 45
    corner = [cube('floor', at=(0, 0, -.05), dims=(4, 4, .1)), cube('back', at=(0, 2.05, 1.25), dims=(4, .1, 2.5)), cube('side', at=(-2.05, 0, 1.25), dims=(.1, 4, 2.5))]
    hero = cube('chair', at=(0, 0, .4), dims=(.7, .7, .8)); bpy.context.view_layer.update()
    got = review._set_pieces(sc, [hero]); expect(set(corner) <= set(got), f'the corner: {[o.name for o in got]}')
    v = review.blackout(path=out('no_set.png'), subject=hero, width=200, ground=[]); expect(flagged(v.findings, 'merges', 'no set was found'), notes(v.findings))
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = stage((160, 120)); sc.camera.location = (0, -4, 1); sc.camera.data.lens = 24
    side = cube('left wall', at=(-2, 0, 1), dims=(.1, 8, 3)); hero = cube('hero', at=(0, 0, .4), dims=(.6, .6, .8)); cube('next door', at=(-4, 1, .5), dims=(.5, .5, 1)); bpy.context.view_layer.update()
    got = review._set_pieces(sc, [hero]); expect(side in got, f'a wall down one side, with something beyond it: {[o.name for o in got]}')


@case('a multires sculpt is copied as the render has it')
def _():
    stage(); o = cube('clay'); m = o.modifiers.new('multi', 'MULTIRES')
    with bpy.context.temp_override(object=o, active_object=o):
        for _i in range(3): bpy.ops.object.multires_subdivide(modifier='multi')
    m.levels, m.render_levels = 0, 3; bpy.context.view_layer.update(); before = review._ids()
    parts, _ = review._twin([o]); n = len(parts[0][0].polygons); review._discard(before)
    expect(n == 6 * 4 ** 3 and m.levels == 0, f'{n} faces read at window level 0, render level 3; the level is now {m.levels}')


@case('the sheet names the set it took and checks its subject for merging')
def _():
    sc, floor = still(); a = cube('hero', at=(0, 0, .4), dims=(.8, .8, .8)); cube('wall of boxes', at=(0, .8, 1.0), dims=(1.6, .5, 2.0)); bpy.context.view_layer.update()
    got = review.sheet(out('named.png'), [a], cell=96, samples=1, turns=False); text = ' | '.join(str(t) for _, t in got)
    expect('taken as the set' in text and 'floor' in text, text)
    expect('the subject merges' in text, f'the subject before a wide box: {text}')


@case('regions by object keep a scatter as one region, and take the shape of the pixels')
def _():
    sc = stage(); me = cube('tuft', at=(-3, 0, 0), dims=(.2, .2, .2), mats=[mat('green', (0, .5, 0))]).data; bpy.data.objects.remove(bpy.data.objects['tuft'])
    for i in range(12): o = bpy.data.objects.new(f'tuft.{i:03}', me); sc.collection.objects.link(o); o.location = (-2.5 + .45 * i, 0, 0)
    bpy.context.view_layer.update(); v = review.regions(path=out('split.png'), by='object', width=160)
    expect(len(v.shares) == 1 and list(v.shares)[0].startswith('tuft'), f'{v.shares}')
    flat_, (w, h), *_ = review._regions(sc, 160, None, 'material', .005); sc.render.pixel_aspect_x = 2
    flat2, (w2, h2), *_ = review._regions(sc, 160, None, 'material', .005); expect((w, h) == (160, 120) and (w2, h2) == (160, 60), f'{(w, h)} then {(w2, h2)} with pixels twice as wide')


@case('the boxes of things include what they instance; a line-up in clay is grey and not mirrored; stages take the view asked for')
def _():
    stage(); o = instancer('posts', mat('plate'), mat('post'))
    hi = review._bounds([o])[1].z; expect(hi > .3, f'the posts on the plate are not in its box: top at {hi:.2f}')
    bpy.data.objects.remove(o); red = mat('red', (.8, .02, .02))
    base = cube('base', at=(0, 0, .25), dims=(2, .4, .5), mats=[red]); mast = cube('mast', at=(-.8, 0, 1), dims=(.3, .3, 1), mats=[red]); bpy.context.view_layer.update()
    def reds(a): return (a[..., 0] > a[..., 1] + .2)
    plain = review.load(review.lineup([[base, mast]], path=out('plain.png'), height=160, figure=False)); clay_ = review.load(review.lineup([[base, mast]], path=out('clay_l.png'), height=160, figure=False, clay=True))
    expect(reds(plain).sum() > 200 and reds(clay_).sum() == 0, f'{int(reds(plain).sum())} red pixels, and {int(reds(clay_).sum())} in clay')
    ys, xs = np.where(reds(plain)); upper = xs[ys < ys.min() + (ys.max() - ys.min()) // 3]; expect(upper.mean() < (xs.min() + xs.max()) / 2 - 10, f'the mast is on the left: at {upper.mean():.0f} of {xs.min()} to {xs.max()}')
    def wide(view):
        a = review.load(review.stages([[base]], path=out(f'view_{view}.png'), names=('x',), view=view, cell=160, clay=False)); xs = np.where(reds(a).any(0))[0]; return int(xs.max() - xs.min())
    expect(wide('front') > 2 * wide('side'), f'front {wide("front")} and side {wide("side")} pixels wide')


@case('alpha counts as see-through, the camera of a marker is the one used, and keys or strips do not show what a view has hidden')
def _():
    sc = stage(); first = sc.camera; expect(review._see_through(mat('a', Alpha=.5)) and not review._see_through(mat('b')), 'alpha')
    other = bpy.data.objects.new('second', bpy.data.cameras.new('second')); sc.collection.objects.link(other); sc.timeline_markers.new('cut', frame=1).camera = other; sc.frame_set(1); sc.camera = first
    expect(review._camera(sc) is other, f'{review._camera(sc).name}')
    sc.timeline_markers.clear(); sc.camera = first
    o = cube('driven'); o.driver_add('hide_render').driver.expression = '0'
    k = cube('stripped', at=(2, 0, 0)); k.hide_render = False; k.keyframe_insert('hide_render', frame=1); act = k.animation_data.action; k.animation_data.action = None; k.animation_data.nla_tracks.new().strips.new('shown', 1, act)
    sc.frame_set(1); bpy.context.view_layer.update()
    for thing in (o, k):
        with review._through(sc) as (cam, paint):
            paint((0, 0, 0), True); a = review._alpha(sc, [bpy.data.objects['driven'] if thing is k else k], 160)
        x = 80 if thing is o else 124; expect(a[60, x] < .5, f'{thing.name} is drawn although the view had hidden it: {a[60, x]:.2f}')


@case('clay keeps no outline shell, a mask share is weighed by area, and a hidden part of an instanced collection is not drawn')
def _():
    sc = stage(); o = ball('inked', mats=[mat('skin', (.8, .8, .8))]); ink = mat('ink', (0, 0, 0)); ink.use_backface_culling = True; nt = ink.node_tree
    mix = nt.nodes.new('ShaderNodeMixShader'); nt.links.new(nt.nodes.new('ShaderNodeNewGeometry').outputs['Backfacing'], mix.inputs[0]); nt.links.new(nt.nodes['Principled BSDF'].outputs[0], mix.inputs[1]); nt.links.new(nt.nodes.new('ShaderNodeBsdfTransparent').outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    o.data.materials.append(ink); m = o.modifiers.new('line', 'SOLIDIFY'); m.thickness, m.offset, m.use_flip_normals, m.use_rim, m.material_offset = .2, 1, True, False, 1; bpy.context.view_layer.update()
    def wide(): a = review._clay(sc, 160, 4)[0]; return float((np.abs(a - a[2, 2]).max(-1) > .05).mean())
    inked = wide(); o.modifiers.remove(m); bpy.context.view_layer.update(); bare = wide(); expect(abs(inked - bare) < .004, f'the shell shows in clay: {inked:.3f} of the frame with it, {bare:.3f} without')
    me = bpy.data.meshes.new('sizes'); V = [(0, 0, 0), (4, 0, 0), (4, 0, 4), (0, 0, 4)]; F = [(0, 1, 2, 3)]
    for i in range(20): x = 5 + .2 * i; F.append(tuple(range(len(V), len(V) + 4))); V += [(x, 0, 0), (x + .1, 0, 0), (x + .1, 0, .1), (x, 0, .1)]
    me.from_pydata(V, [], F); big = bpy.data.objects.new('sizes', me); sc.collection.objects.link(big); paint(big, 'g', [1.0] * 4 + [0.0] * 80)
    v = review.mask(big, 'g', out('area.png'), names=('front',), cell=96); expect(v.share > .95, f'white on {v.share:.0%}: the one large face is nearly all of the surface')
    col = bpy.data.collections.new('kit'); shown = cube('shown'); off = cube('off', at=(2, 0, 0))
    for x in (shown, off): sc.collection.objects.unlink(x); col.objects.link(x)
    off.hide_render = True; e = bpy.data.objects.new('kit here', None); e.instance_type, e.instance_collection = 'COLLECTION', col; sc.collection.objects.link(e); bpy.context.view_layer.update()
    before = review._ids(); parts, _ = review._twin([e]); names = sorted(p[2] for p in parts); review._discard(before); expect(names == ['shown'], f'{names}')


@case('with more regions than flat colours can be told apart the region view says so')
def _():
    stage()
    for i in range(32): cube(f'part{i}', at=(-3.1 + .2 * i, 0, 0), dims=(.15, .15, .15), mats=[mat(f'paint{i}')])
    bpy.context.view_layer.update(); v = review.regions(path=out('many.png'), width=200); expect(flagged(v.findings, '32 regions', 'look alike'), notes(v.findings))


main()
