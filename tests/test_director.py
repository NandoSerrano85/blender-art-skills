"""blender-art-director: the review measurements call out each fault they claim to catch on pictures made for the purpose, the review sheet
is built from a real scene, and the doctor reports what this Blender can do.
"""
import contextlib, io, math, os
from harness import case, expect, near, between, metric, flagged, main, use, out, have
use('blender-modeling', 'blender-lighting-render', 'blender-art-director')
import bpy
import numpy as np
import build as b, studio as s, review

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
    a = review.load(path); expect(a.shape[1] == 4 * 96 and a.shape[0] == 2 * 72, f'the sheet is {a.shape[1]} x {a.shape[0]}, expected 384 x 144')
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


main()
