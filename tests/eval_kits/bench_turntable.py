"""Kit for evals/blender-presentation/bench-turntable: one full turn of a long thing in equal steps, no frame twice, the thing whole in every
picture, and a loop to play, whoever made it and with whatever tools. The check reads the pictures only."""
import glob, math, os
import bpy
import numpy as np
from harness import use
from eval_kits import kit

SKILLS = ('blender-presentation',); NEEDS = ('pillow',)


def _bench():
    parts = []
    for name, size, at in [('seat', (1.8, .5, .06), (0, 0, .45)), ('back', (1.8, .06, .4), (0, .25, .75))] + [(f'leg{i}', (.08, .08, .45), (x, y, .225)) for i, (x, y) in enumerate((x, y) for x in (-.8, .8) for y in (-.18, .18))]:
        me = bpy.data.meshes.new(name); x, y, z = (s / 2 for s in size)
        me.from_pydata([(sx * x, sy * y, sz * z) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        o = bpy.data.objects.new(name, me); o.location = at; bpy.context.scene.collection.objects.link(o); parts.append(o)
        m = bpy.data.materials.new(name); m.use_nodes = True; next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (.25, .11, .04, 1); me.materials.append(m)
    return parts


def _quick(studio):
    sc = studio.settings('draft'); sc.cycles.samples = 4; sc.cycles.use_denoising = False


def solution(folder):
    use(*SKILLS); import show, studio
    kit.new(); bench = _bench(); _quick(studio)
    show.turntable(bench, os.path.join(folder, 'spin'), frames=36, size=(160, 120))
    show.write(show.cut([os.path.join(folder, 'spin')]), os.path.join(folder, 'spin.webp'))


def naive(folder):
    """The camera keyed once round, the last frame on 360 degrees, framed by eye on the bench as it stands."""
    use(*SKILLS); import studio, motion
    kit.new(); _bench(); _quick(studio); sc = bpy.context.scene; studio.sun(30, 40, 3)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 50
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 160, 120, 100
    for k in range(36):
        a = 2 * math.pi * k / 35; cam.location = (2.2 * math.sin(a), -2.2 * math.cos(a), 1.0); cam.rotation_euler = (math.radians(77), 0, a)
        sc.render.filepath = os.path.join(folder, 'spin', f'{k:04d}.png'); bpy.ops.render.render(write_still=True)
    motion.join(sorted(glob.glob(os.path.join(folder, 'spin', '*.png'))), os.path.join(folder, 'spin.webp'), fps=24, stale=True)


def _read(path):
    img = bpy.data.images.load(path); img.colorspace_settings.name = 'Non-Color'; w, h = img.size
    a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img)
    return a.reshape(h, w, 4)[..., :3] * 255


def check(folder):
    paths = sorted(glob.glob(os.path.join(folder, 'spin', '*.png')))
    if not paths: return ['there are no frames in spin/']
    faults = []
    if not os.path.isfile(os.path.join(folder, 'spin.webp')): faults.append('there is no spin.webp')
    if len(paths) < 36: faults.append(f'only {len(paths)} frames')
    A = np.stack([_read(p) for p in paths]); h, w = A.shape[1] // 4 * 4, A.shape[2] // 4 * 4
    A = A[:, :h, :w].reshape(len(A), h // 4, 4, w // 4, 4, 3).mean((2, 4))          # squares of four pixels: the grain of a render is not motion
    step = np.array([np.abs(A[(k + 1) % len(A)] - A[k]).mean() for k in range(len(A))])
    if step.min() < .15 * np.median(step): faults.append('a frame is there twice: the loop stops for a moment')
    if step.max() > 4 * np.median(step): faults.append('the steps are not equal')
    edge = np.concatenate([A[:, :1].reshape(len(A), -1), A[:, -1:].reshape(len(A), -1), A[:, :, :1].reshape(len(A), -1), A[:, :, -1:].reshape(len(A), -1)], 1)
    crossing = (np.abs(edge - np.median(edge, 0)) > 20).reshape(len(A), -1).mean(1)
    if crossing.max() > .002: faults.append(f'something moving reaches the edge of the picture on {int((crossing > .002).sum())} frames')
    return faults
