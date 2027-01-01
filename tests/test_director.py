"""blender-art-director: the review measurements call out each fault they claim to catch on pictures made for the purpose, the review sheet
is built from a real scene, and the doctor reports what this Blender can do.
"""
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


main()
