"""The picture of issue 61: a house with its porch, a level with four faults, a path over a meadow.   python research_notes/Walkability/sheet.py"""
import math, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
for s in ('blender-architecture', 'blender-nature'): sys.path.insert(0, os.path.join(ROOT, 'skills', s, 'scripts'))
import bpy
import numpy as np
import house, walk, finding

TMP = tempfile.mkdtemp()


def new(): bpy.ops.wm.read_factory_settings(use_empty=True)


def mesh(name, points, faces):
    me = bpy.data.meshes.new(name); me.from_pydata(points, [], faces); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def box(name, x0, x1, y0, y1, z0, z1):
    return mesh(name, [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])


def a_house():
    new(); p = house.Plan([(0, 0), (8, 0), (8, 6), (0, 6)]); p.door(0, at=2); p.window(0, at=6.5); p.window(2, at=5.5)
    p.partition((5, 0), (5, 6)); p.door('p0', at=3); p.roof('gable'); p.steps(); p.porch(); made = house.build(p); box('ground', -2.5, 10.5, -4, 8, -.2, 0)
    front = made['leaf'][0]; front.rotation_euler.z = front['house opens'] * 1.6
    r = walk.check(None, (2, -2.8, 0), {'hall': (2.2, 3.5, .3), 'room': (6.5, 3, .3)}, quiet=True)
    return walk.picture(r, os.path.join(TMP, 'house.png'), title='1. A house with porch and steps: the front door open, the inner door shut.')


def a_level():
    new(); box('floor', 0, 18, 0, 10, -.2, 0)
    for x0, x1 in ((0, 1.6), (2.15, 5.7), (6.6, 10), (11, 18)): box('wall', x0, x1, 5, 5.25, 0, 2.6)
    for x0, x1, high in ((1.6, 2.15, 2.1), (5.7, 6.6, 1.6), (10, 11, 2.1)): box('low lintel' if high < 2 else 'lintel', x0, x1, 5, 5.25, high, 2.6)
    for x in (4, 8, 12): box('wall', x, x + .2, 5.25, 10, 0, 2.6)
    for i in range(6): box('high step', 12.6, 13.8, 1.4 + i * .3, 1.7 + i * .3, 0, (i + 1) * .45)
    box('high landing', 12.6, 13.8, 3.2, 4.4, 0, 2.7)
    for i in range(16): box('stair', 14.6 + 0, 15.8, .4 + i * .25, .65 + i * .25, 0, (i + 1) * .17)
    box('upper floor', 14.6, 18, 4.4, 5, 2.52, 2.72); box('upper floor', 12.2, 18, 5.25, 10, 2.52, 2.72); box('upper floor', 14.6, 18, 5, 5.25, 2.52, 2.72)
    r = walk.check(None, (6, 1.5, 0), {'narrow door (55 cm)': (2, 8, 0), 'low door (1.6 m)': (6, 8, 0), 'sound door': (10.5, 8, 0),
                                       'steps of 45 cm': (13.2, 3.8, 2.7), 'upstairs': (16.5, 7.5, 2.72)}, quiet=True)
    return walk.picture(r, os.path.join(TMP, 'level.png'), title='2. A level: a narrow door, a low door, steps too high; a sound door and sound stairs. Two floors.')


def a_meadow():
    import land, flora, tree
    new(); line = [(-12, -2), (-3, 1), (4, -1), (12, 2)]
    g = land.ground((26, 16), path=line, relief=.5, seed=3); land.rock((2.0, 1.6, 1.3), at=(1, -.2, 0), moss=.4, on=g)
    land.verge(g); flora.cover(g, [land.tuft(seed=i) for i in range(3)], per_m2=30, contrast=.3, avoid=land.keep_off(g))
    tree.grow('oak', detail=.15, height=7, at=(7, 3, float(land.height(g, 7, 3))))
    at = lambda x, y: (x, y, float(land.height(g, x, y)))
    r = walk.check(None, at(-11, -1.7), {'end of the path': at(11, 1.7), 'past the rock': at(4, -1), 'under the oak': at(7, 2), 'on the rock': (1, -.2, at(1, -.2)[2] + 1.2)}, quiet=True)
    return walk.picture(r, os.path.join(TMP, 'meadow.png'), lines=[line], title='3. A meadow with grass: the worn path (dashed), a rock lying on it, an oak.')


def read(path):
    im = bpy.data.images.load(path); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1, :, :3]


if __name__ == '__main__':
    paths = [a_house(), a_level(), a_meadow()]; parts = [read(p) for p in paths]
    wide = max(p.shape[1] for p in parts)
    sheet = np.vstack([np.pad(p, ((0, 24), (0, wide - p.shape[1]), (0, 0)), constant_values=.5) for p in parts] + [finding.caption([f'Blender {bpy.app.version_string}', 'made by research_notes/Walkability/sheet.py'], wide, 14)])
    h, w = sheet.shape[:2]; im = bpy.data.images.new('sheet', w, h); rgba = np.ones((h, w, 4), np.float32); rgba[:, :, :3] = sheet[::-1]
    im.pixels.foreach_set(rgba.ravel()); im.filepath_raw = os.path.join(HERE, 'walk_sheet.png'); im.file_format = 'PNG'; im.save()
    print(im.filepath_raw, w, h)
