"""Kit for evals/blender-character-animation/face-blink-loop: a drawn face that blinks and changes its mouth over a loop, on one mesh."""
import os
import bpy
from harness import use
from eval_kits import kit

SKILLS = ('blender-character-animation', 'blender-character-modeling', 'blender-cel-shading', 'blender-modeling'); NEEDS = ()
FACE = dict(white='#fffdf8', iris='#d9822b', iris_low='#ffc65c', pupil='#5a2a2e', glint='#ffffff', lash='#3b2338', brow='#22626f', line='#8c3b46', inside='#a8404e', tongue='#f2828a')
MOUTH = ('mouth', 'tongue', 'lip', 'crease')


def _head():
    import figure as f, toon as t
    sc = kit.new(); sc.render.fps = 24; sc.view_settings.view_transform = 'Standard'; t.light((-.55, -.62, .62))
    return f, t, f.Head(1.0, (0, 0, 0), nose=.35, material=t.toon('skin', '#ffe0cc', shadow='#f0a9a3'))


def _camera():
    sc = bpy.context.scene; cam = bpy.data.cameras.new('cam'); cam.type = 'ORTHO'; cam.ortho_scale = 1.2; eye = bpy.data.objects.new('cam', cam); sc.collection.objects.link(eye)
    eye.location = (0, -4, .5); eye.rotation_euler = (1.5707963, 0, 0); sc.camera = eye
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 4; sc.render.resolution_x = sc.render.resolution_y = 128


def _webp(folder, m):
    paths = m.frames(os.path.join(folder, 'frames'), 1, 24); m.join(paths, os.path.join(folder, 'face.webp'))


def solution(folder):
    use(*SKILLS); import motion as m, sheet
    f, t, h = _head(); mats = {k: t.flat(k, c) for k, c in FACE.items()}
    parts = f.expressions(h, mats); eyes = [o for o in parts if not o.name.startswith(MOUTH)]; lips = [o for o in parts if o not in eyes]
    strips = {'eyes': sheet.render(eyes, [{}, {'blink.L': 1, 'blink.R': 1}], os.path.join(folder, 'eyes.png'), size=384),
              'mouth': sheet.render(lips, [{}, {'open': 1}, {'round': 1}], os.path.join(folder, 'mouth.png'), size=160)}
    for o in parts: bpy.data.objects.remove(o)
    r = m.rig('rig', {'root': ((0, 0, -.3), (0, 0, 0), None), 'head': ((0, 0, 0), (0, 0, 1), 'root')})
    h.mesh.vertex_groups.new(name='head').add(range(len(h.mesh.data.vertices)), 1.0, 'REPLACE'); h.mesh.modifiers.new('rig', 'ARMATURE').object = r
    patches = [sheet.patch(h.mesh, s, name=n) for n, s in strips.items()]
    for p in patches: sheet.face_control(r, p)
    for o in bpy.context.view_layer.objects: o.select_set(o in [h.mesh, *patches])
    bpy.context.view_layer.objects.active = h.mesh; bpy.ops.object.join()
    m.clip(r, 'talk'); sheet.key(r, 'eyes', {1: 0, 11: 1, 15: 0}, loop=24); sheet.key(r, 'mouth', {1: 0, 5: 1, 9: 2, 13: 1, 19: 0}, loop=24)
    sc = bpy.context.scene; sc.frame_start, sc.frame_end = 1, 24; _camera(); _webp(folder, m); sc.frame_set(1); kit.save(folder, 'face.blend')


def naive(folder):
    """A second head with shut eyes, swapped in for a few frames: two meshes, and the mouth never moves."""
    use(*SKILLS); import motion as m
    f, t, h = _head(); mats = {k: t.flat(k, c) for k, c in FACE.items()}
    f.eyes(h, mats); f.mouth(h, mats); other = h.mesh.copy(); other.data = h.mesh.data.copy(); bpy.context.scene.collection.objects.link(other)
    for frame, shown in ((1, True), (11, False), (15, True)):
        for o, on in ((h.mesh, shown), (other, not shown)): o.hide_render = not on; o.keyframe_insert('hide_render', frame=frame)
    sc = bpy.context.scene; sc.frame_start, sc.frame_end = 1, 24; _camera(); _webp(folder, m); kit.save(folder, 'face.blend')


def check(folder):
    use(*SKILLS); import motion as m, sheet
    bad = kit.file_faults(folder, 'face.blend', 'face.webp')
    if bad: return bad
    from PIL import Image, ImageSequence
    with Image.open(os.path.join(folder, 'face.webp')) as im:
        shown = [(x.convert('RGB').tobytes(), x.info.get('duration', 0)) for x in ImageSequence.Iterator(im)]
    faults = []
    if len({a for a, _ in shown}) < 3: faults.append(f'face.webp shows {len({a for a, _ in shown})} different pictures: a blink and a moving mouth make three or more')
    if not 800 <= sum(d for _, d in shown) <= 1300: faults.append(f'face.webp runs {sum(d for _, d in shown)} ms; 24 frames at 24 a second is about 1000')
    fault = kit.opened(folder, 'face.blend')
    if fault: return faults + [fault]
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    if len(meshes) != 1: faults.append(f'{len(meshes)} meshes: the face was asked to be part of one mesh')
    if any(mat and sheet.SHEET in mat for o in meshes for mat in o.data.materials): faults += [str(n) for n in sheet.check(quiet=True) if n.severity != 'note']
    for o in bpy.context.scene.objects:
        if o.animation_data and o.animation_data.action: faults += [str(n) for n in m.loop_notes(o, 24) if n.severity != 'note']
    return faults
