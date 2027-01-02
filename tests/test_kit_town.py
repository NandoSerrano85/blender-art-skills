"""blender-architecture, the modular kit, the town: roofs that turn a corner and reach four cells deep, add-ons that are never twice the
same side by side, a door on its hinge, ink that stays off the seams, shade colours, a .glb with one mesh a piece and Godot's GridMap.
"""
SECONDS = 40
import json, math, os, shutil, struct, subprocess, sys
from harness import case, expect, main, use, out, godot, Skip
use('blender-architecture', 'blender-textures', 'blender-cel-shading')
import bpy
from mathutils import Vector
import kit, kit_check as kc, house_check as hc, toon as cel
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'examples'))
import town

HERE = os.path.dirname(os.path.abspath(__file__))
ELL = '''
house a at 0,0 turn {}
level 0
  ##..
  ##..
  ####
  ####
  south .WW.  north D.W.  west W..W  east .W..
  roof 0..3 0..1 at 1 ridge x
  roof 0..1 0..3 at 1 ridge y
'''
DEEP = '''
house d at 0,0
level 0
  ###
  ###
  ###
  ###
  south .D.  north .W.  west WWWW  east W..W
  roof 0..2 0..3 at 1 ridge x
'''


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def text(found): return ' | '.join(str(f) for f in found)


def refused(plan, words):
    try: kit.cells(plan)
    except ValueError as e: expect(words in str(e), f'{words!r} not in: {e}')
    else: raise AssertionError(f'built, though it should say {words!r}')


@case('two roofs at a right angle turn the corner with a hip and a valley, in all four turns, with no seam found wanting')
def _():
    for turn in kit.TURNS:
        fresh(); made = kit.place(ELL.format(turn)); names = [c[0] for c in made.list]
        expect(names.count('roof_hip') == 1 and names.count('roof_valley') == 1 and sum('_cut' in n for n in names) == 2, [n for n in names if n.startswith('roof')])
        found = kc.check(made, quiet=True); expect(not found, f'turned {turn}: {text(found)}')
    # the two slopes beside the valley have no corner of eave left where they would lie in each other
    for name in ('roof_cut', 'roof_cut_m'):
        o = made.pieces.get(name) or kit.make(name); k = -1 if name.endswith('_m') else 1
        expect(all(v.co.y - k * v.co.x + kit.CELL > -1e-4 for v in o.data.vertices), f'{name} reaches over the mitre')
    refused(ELL.format(0).replace('roof 0..1 0..3 at 1 ridge y', 'roof 1..2 0..3 at 1 ridge y'), 'a T or a cross')
    refused(ELL.format(0).replace('roof 0..1 0..3 at 1 ridge y', 'roof 0 0..3 at 1 ridge y'), 'two or four cells deep')


@case('a house four cells deep has a middle slope, and its gables and ridge close')
def _():
    fresh(); made = kit.place(DEEP); names = [c[0] for c in made.list if c[0].startswith('roof')]
    expect(sum(n.startswith('roof_high') for n in names) == 6 and sum(n.startswith('roof_low') for n in names) == 6, names)
    found = kc.check(made, quiet=True); expect(not found, text(found))
    top = max((o.matrix_world @ v.co).z for o in made.values() if o['kit layer'] == 'roofs' for v in o.data.vertices)
    expect(top > kit.BASE + kit.STOREY + 2 * kit.CELL - .2, f'the ridge of four cells at 45 degrees is near 4 m over the wall head, not {top:.2f}')


@case('add-ons: no two windows side by side or over one another look the same, whatever the seed')
def _():
    plan = '''
    house a at 0,0 deco {}
    level 0
      ########
      ########
      south WWWWWWWW  north ........  west ..  east ..
    level 1
      ########
      ########
      south WWWWWWWW  north ........  west ..  east ..
    '''
    seen = set()
    for seed in range(12):
        looks = {}
        for name, x, y, lv, turn in kit.cells(plan.format(seed)):
            if name.startswith(('shutters', 'windowbox')): looks.setdefault((x, y, lv), set()).add(name)
        for x in range(1, 7):                                  # the corner cells take a box alone, and may be bare beside each other
            for lv in (0, 1):
                mine = looks.get((x, 0, lv), set()); seen.add(frozenset(mine))
                if x < 6: expect(mine != looks.get((x + 1, 0, lv), set()), f'seed {seed}: windows {x} and {x + 1} of level {lv} are the same: {mine}')
            expect(looks.get((x, 0, 0), set()) != looks.get((x, 0, 1), set()), f'seed {seed}: window {x} looks the same on both storeys')
    expect(len(seen) >= 4, f'only {len(seen)} looks in twelve seeds')
    expect(kit.cells(plan.format(3)) == kit.cells(plan.format(3)), 'one seed, one town')
    expect(not any(c[0].startswith(('shutters', 'windowbox', 'chimney')) for c in kit.cells(plan.replace(' deco {}', ''))), 'add-ons nobody asked for')


@case('a free gable may get a small window, one to a gable, and a gable against a neighbour none')
def _():
    house = 'house a at 0,0{}\nlevel 0\n  ###\n  ###\n  south .D.\n  roof 0..2 0..1 at 1 ridge x\n'
    got = [sum(c[0] == 'vent' for c in kit.cells(house.format(f' deco {seed}'))) for seed in range(20)]
    expect(max(got) <= 2 and 0 < sum(got) < 40, f'{got}: two gables a house, some with a window and some without')
    expect(not any(c[0] == 'vent' for c in kit.cells(house.format(''))), 'nobody asked')
    deep = DEEP.replace('at 0,0', 'at 0,0 deco 1')
    expect(any(c[0] == 'vent_high' for seed in range(6) for c in kit.cells(deep.replace('deco 1', f'deco {seed}'))), 'no window in a deep gable')
    for seed in range(6):
        fresh(); made = kit.place(house.format(f' deco {seed}')); found = kc.check(made, quiet=True); expect(not found, text(found))
        for o in made.values():
            if o['kit piece'] != 'vent': continue
            co = [o.matrix_world @ v.co for v in o.data.vertices]
            expect(min(c.z for c in co) > kit.BASE + kit.STOREY + .4 and abs(sum(c.y for c in co) / len(co) - 2) < .1, 'in the middle of the gable, over the wall head')


@case('the door is a piece of its own, its origin at the hinge: it stands on the grid shut and open, and its doorway has no T join')
def _():
    fresh(); made = kit.place('house a at 0,0\nlevel 0\n  ###\n  ###\n  south .D.  north ...  west ..  east ..\n')
    door = next(o for o in made.values() if o['kit piece'] == 'door')
    co = [v.co for v in door.data.vertices]
    expect(min(c.x for c in co) > -.08 and max(c.x for c in co) > .7, f'the leaf runs from its hinge: {min(c.x for c in co):.2f} to {max(c.x for c in co):.2f}')
    expect(not kc.grid(made), text(kc.grid(made)))
    door.rotation_euler.z += 1.2 * door['kit opens']; bpy.context.view_layer.update()
    expect(not kc.grid(made), 'an open door is still on its hinge: ' + text(kc.grid(made)))
    middle = sum(((door.matrix_world @ c) for c in co), Vector()) / len(co)
    expect(middle.y > door.matrix_world.translation.y + .2, 'it opens into the house')
    door.location.x += .001; bpy.context.view_layer.update(); expect(any('off the grid' in f for f in kc.grid(made)), 'a millimetre off the hinge is not said')
    wall = made.pieces['wall_door']; bpy.context.collection.objects.link(wall)
    found = hc.joins([wall]); expect(not found, text(found))
    low = [v.co.z for v in door.data.vertices]; expect(-.001 < min(low) < .05, f'no sill a step check would refuse: the leaf begins {min(low):.3f} over the floor')


@case('a shop front and its sign stand before a plain wall, and are refused on a corner or upstairs')
def _():
    plan = 'house a at 0,0\nlevel 0\n  ###\n  ###\n  south .S.\n  roof 0..2 0..1 at 1 ridge x\n'
    names = [c[0] for c in kit.cells(plan)]; expect(names.count('shopfront') == 1 and names.count('sign') == 1, names)
    fresh(); found = kc.check(kit.place(plan), quiet=True); expect(not found, text(found))
    refused(plan.replace('.S.', 'S..'), 'a shop front (S)')


@case('ink runs along the folds inside a piece and never along a seam')
def _():
    fresh(); made = kit.place(ELL.format(0)); drawn = kit.lines(cel, made)
    expect(len(drawn) > len(made) // 2, f'{len(drawn)} line objects for {len(made)} pieces')
    for line in drawn:
        o = line.parent; planes = kit._seam_planes(tuple(o['kit cell']), o.get('kit base', 0.0))
        for spline in line.data.splines:
            p = [Vector(q.co[:3]) for q in spline.points]
            for a, b in zip(p, p[1:]):
                for side in o['kit seams']:
                    axis, at = planes[side]
                    expect(not (abs(a[axis] - at) < 4e-3 and abs(b[axis] - at) < 4e-3 and (a - b).length > .06), f'{line.name} draws along the seam {side}')
    expect(len({l.data.name for l in drawn}) <= len(made.pieces), 'the lines are instances too')
    fold = -1 + kit.PROUD
    for line in drawn:
        if line.parent['kit piece'].startswith('corner_in'):
            short = [p for spline in line.data.splines for p in [[Vector(q.co[:3]) for q in spline.points]] for a, b in zip(p, p[1:])
                     if abs(a.z - b.z) > .1 and max(abs(a.x - fold), abs(a.y - fold), abs(b.x - fold), abs(b.y - fold)) < .02]
            expect(not short, 'a line runs down the inner corner and stops above the base')


@case('in toon each strip turns its own shade colour: plaster goes grey-lilac, glass blue-grey, and neither violet')
def _():
    fresh(); m = kit.toon(cel)
    names = {n.image.name for n in m.node_tree.nodes if n.type == 'TEX_IMAGE'}; expect(names == {'kit trim', 'kit trim shade'}, names)
    import numpy as np
    img = bpy.data.images['kit trim shade']; px = np.empty(len(img.pixels), np.float32); img.pixels.foreach_get(px); px = px.reshape(img.size[1], img.size[0], 4)[..., :3]
    table = kit.sheet()['strips']
    def middle(name):
        v0, metres = table[name]; a = round(v0 * img.size[1]); return np.median(px[a:a + round(metres * kit.PIXELS)].reshape(-1, 3), axis=0)
    for strip, want in (('plaster', '#bdb4c0'), ('glass', '#566a7f')):
        got = middle(strip); goal = kit._rgb(want)
        expect(np.abs(got - goal).max() < .09, f'{strip} in shade is {got.round(2)}, not near {want}')
    expect(any(n.type == 'VERTEX_COLOR' and n.layer_name == 'dirt' for n in m.node_tree.nodes), 'dirt is left out in toon')


def _gltf(path):
    raw = open(path, 'rb').read(); n = struct.unpack('<I', raw[12:16])[0]; return json.loads(raw[20:20 + n])


@case('the street of ten houses goes into a .glb as one mesh a piece and one material, and comes back where it was', slow=True)
def _():
    folder = out('town'); shutil.rmtree(folder, ignore_errors=True)
    made, got = town.glb(folder); doc = _gltf(os.path.join(folder, 'town.glb'))
    expect(len(doc['meshes']) == len(made.pieces) and len(doc['nodes']) == len(made) + 1, (len(doc['meshes']), len(made.pieces), len(doc['nodes']), len(made)))
    expect([m['name'] for m in doc['materials']] == ['kit trim'] and len(doc['images']) == 1, (doc['materials'], doc['images']))
    expect(got['triangles'] < 150_000 and got['megabytes'] < 4, (got['triangles'], got['megabytes']))
    listed = json.load(open(os.path.join(folder, 'town.json'))); expect(len(listed) == len(made) > 300, len(listed))
    want = {o.name: o.matrix_world.translation.copy() for o in made.values()}
    fresh(); bpy.ops.import_scene.gltf(filepath=os.path.join(folder, 'town.glb'))
    back = {o.name: o for o in bpy.context.scene.objects if o.type == 'MESH'}
    expect(set(back) == set(want), sorted(set(want) ^ set(back))[:5])
    far = max((back[n].matrix_world.translation - want[n]).length for n in want); expect(far < 1e-3, far)


@case("Godot's GridMap places every piece of the street again where Blender had it", needs='godot', slow=True)
def _():
    folder = out('town_godot'); shutil.rmtree(folder, ignore_errors=True); town.glb(folder)
    with open(os.path.join(folder, 'project.godot'), 'w') as f: f.write('config_version=5\n')
    shutil.copy(os.path.join(HERE, 'kit_godot.gd'), folder); exe = godot()
    subprocess.run([exe, '--headless', '--import', '--path', folder], capture_output=True, text=True, timeout=600)
    r = subprocess.run([exe, '--headless', '--path', folder, '--script', 'kit_godot.gd', '--', 'town.glb', 'town.json'], capture_output=True, text=True, timeout=300)
    line = next((l for l in r.stdout.splitlines() if l.startswith('RESULT ')), None); expect(line, r.stdout[-300:] + r.stderr[-600:])
    got = json.loads(line[7:])
    expect(got['placed'] == got['listed'] > 300 and got['missing'] == 0 and got['copied_meshes'] == 0 and got['worst_off'] < 1e-3, got)


if __name__ == '__main__': main()
