"""blender-architecture, the modular kit, the town: roofs that turn a corner and reach four cells deep, add-ons that are never twice the
same side by side, a door on its hinge, ink that stays off the seams, shade colours, a .glb with one mesh a piece and Godot's GridMap.
"""
SECONDS = 60
import json, math, os, shutil, struct, subprocess, sys
from harness import case, expect, main, use, out, godot, Skip
use('blender-architecture', 'blender-textures', 'blender-cel-shading')
import bpy, bmesh
import numpy as np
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
    two = plan.replace('  roof', 'level 1\n  ###\n  ###\n  south WWW\n  roof').replace('at 1 ridge', 'at 2 ridge')
    for text_, signs in ((plan, 0), (two, 1)):                          # under the eave of one storey there is no room for a sign
        names = [c[0] for c in kit.cells(text_)]; expect(names.count('shopfront') == 1 and names.count('sign') == signs, names)
        fresh(); found = kc.check(kit.place(text_), quiet=True); expect(not found, text(found))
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


@case('beside an arched window the pen stops where the arch springs and inks the jamb below at full width')
def _():
    fresh(); made = kit.place([('wall_arch', 0, 0, 0, 0), ('corner_out-aa', 3, 0, 0, 0)]); kit.lines(cel, made)
    spring = 1.5; face = -kit.HALF + kit.PROUD
    for o in [c for c in bpy.context.scene.objects if c.type == 'CURVE']:
        turns = 2 if o.name.startswith('corner') else 1; over, under = [], []
        for sp in o.data.splines:
            for a, b in zip(sp.points, sp.points[1:]):
                mid = (a.co.xyz + b.co.xyz) / 2
                for x, y in ((mid.x, mid.y), (-mid.y, mid.x))[:turns]:              # the south side, and a corner's west side turned to it
                    if abs(abs(x) - kit.OPEN / 2) < .008 and abs(y - face) < .008 and abs(a.co.z - b.co.z) > .05:
                        (over if mid.z > spring + .01 else under).append((round(mid.z, 2), min(a.radius, b.radius)))
        expect(not over, f'{o.name}: ink runs up the wall beside the arch: {over}')
        expect(len(under) >= 2 * turns and min(r for _, r in under) > .99, f'{o.name}: the jambs under the arch are not inked at full width: {under}')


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


@case('where two houses touch there is one column of corner stones and no slit, and the checker shoots rays to see it')
def _():
    row = town._house('a', 0, 0, 3, 2, ['WDW', 'WWW'], deco=None) + town._house('b', 3, 0, 3, 2, ['WDW', 'WWW'], deco=None)
    fresh(); made = kit.place(row); names = [c[0] for c in made.list]
    expect(sum('_pw' in n for n in names) == 2 * 2 and sum('_ps' in n for n in names) == 2 * 2, [n for n in names if n.startswith('corner')])      # front and back, both storeys
    found = kc.check(made, quiet=True); expect(not found, text(found))
    # a wall of b put back to a plain corner: the neighbour's face is there, but the slit between them is open again
    o = next(o for o in made.values() if o['kit piece'].startswith('corner_out') and '_p' in o['kit piece'] and o['kit at'][0] == 3 and o['kit at'][2] == 0 and o['kit at'][1] == 0)
    plain = o['kit piece'].replace('_pw', '').replace('_ps', ''); src = kit.make(plain); bpy.context.collection.objects.unlink(src)
    o.data = src.data; del o['kit party']; o['kit seams'] = src['kit seams']; o['kit piece'] = plain; bpy.context.view_layer.update()
    found = kc.party_joints(made); expect(len(found) == 1 and 'slit' in str(found[0]), text(found))
    # the house beside taken away: its other half is a stump
    fresh(); made = kit.place(row)
    for n, o in list(made.items()):
        if o['kit at'][0] >= 3: bpy.data.objects.remove(o); del made[n]
    expect(any('neighbour that is not there' in str(f) for f in kc.duties(made)), 'a party corner with nobody beside it is not said')


@case('nothing opens onto a neighbour or into a roof: a window turns plain with a note, a door is refused with its line')
def _():
    notes = []; listed = kit.cells(town.SMALL.replace('south W..', 'south WW.'), notes)
    expect(len(notes) == 1 and 'faced a roof' in notes[0] and 'line' in notes[0] and 'south' in notes[0], notes)
    expect(listed == kit.cells(town.SMALL), 'the covered window is plain wall')
    two = 'house a at 0,0\nlevel 0\n  ##\n  ##\n  south D.  east {}\nhouse b at 2,0\nlevel 0\n  ##\n  ##\n  south .D\n'
    refused(two.format('D.'), 'line 5 of the plan, house a, level 0, east: the door opens onto a building')
    notes = []; listed = kit.cells(two.format('W.'), notes)
    expect(len(notes) == 1 and 'faced a building' in notes[0] and not any(c[0] == 'wall_window' for c in listed), (notes, listed))
    notes = []; kit.cells(town.street(), notes); expect(not notes and not kit.cells(town.SMALL, notes) == [] and not notes, f'the examples ask for what cannot be: {notes[:3]}')


@case('the town is asked its duties: floor, door, step, add-ons on something, a roof on a house, an abut on a wall, whole gables')
def _():
    plan = 'house a at 0,0 deco 3\nlevel 0\n  ###\n  ###\n  south WDW\n  roof 0..2 0..1 at 1 ridge x\n'
    def broken(do, words):
        fresh(); made = kit.place(plan); do(made); bpy.context.view_layer.update(); found = kc.duties(made)
        expect(any(words in str(f) for f in found), f'{words!r} not said: {text(found)}')
    def one(made, start): return next(o for o in made.values() if o['kit piece'].startswith(start))
    def drop(made, start): o = one(made, start); del made[o.name]; bpy.data.objects.remove(o)
    def spin(o, by): o.rotation_euler.z += math.radians(by); o['kit turn'] = (o['kit turn'] + by) % 360
    fresh(); expect(not kc.check(kit.place(plan), quiet=True), 'the house is sound to begin with')
    broken(lambda m: drop(m, 'floor'), 'no floor')
    broken(lambda m: drop(m, 'step'), 'no step')
    broken(lambda m: drop(m, 'door'), 'no door')
    broken(lambda m: spin(one(m, 'step'), 180), 'leads to no door')
    broken(lambda m: spin(next(o for o in m.values() if o['kit piece'].startswith(('shutters', 'windowbox'))), 90), 'hangs on no window')
    broken(lambda m: setattr(one(m, 'roof').location, 'x', 40.0), 'no house under it')
    def abut(made): one(made, 'roof')['kit abut'] = 1; o = one(made, 'roof_end'); o['kit abut'] = 1
    broken(abut, 'a wall that is not there')
    def open_gable(made):
        o = one(made, 'roof_end'); me = o.data = o.data.copy(); bm = bmesh.new(); bm.from_mesh(me)
        end = -1 if '_end_m' in o['kit piece'] else 1
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.x * end > .99 and abs(f.calc_center_median().x - end * (1 - kit.PROUD)) < 1e-3], context='FACES'); bm.to_mesh(me); bm.free()
    broken(open_gable, 'of its gable wall')


@case('a piece turned inside out, a roof, floor or storey that does not meet, an open wall top or foot, and a scene in centimetres are said')
def _():
    plan = 'house a at 0,0\nlevel 0\n  ###\n  ###\n  south .D.\nlevel 1\n  ###\n  ###\n  roof 0..2 0..1 at 2 ridge x\n'
    def broken(do, words, fn=kc.check):
        fresh(); made = kit.place(plan); do(made); bpy.context.view_layer.update()
        found = kc.check(made, quiet=True); expect(any(words in str(f) for f in found), f'{words!r} not said: {text(found)}')
    def at(made, start, x=1, level=None):
        return next(o for o in made.values() if o['kit piece'].startswith(start) and o['kit at'][0] == x and (level is None or o['kit at'][2] == level))
    def move(o, pick, by):
        me = o.data = o.data.copy()
        for v in me.vertices:
            if pick(v.co): v.co += Vector(by)
        me.update()
    def flipped(made):
        o = at(made, 'wall', level=0); me = o.data = o.data.copy(); me.flip_normals()
    broken(flipped, 'inside out')
    def unfit(do, start, level=None):                                   # said by the fit of that piece with its neighbour, not by another check
        fresh(); made = kit.place(plan); o = at(made, start, level=level); do(o); bpy.context.view_layer.update()
        found = kc.joints(made); expect(any(f.check == 'kit_check.fit' and o.name in str(f) and 'meet nothing' in str(f) for f in found), f'{start} out of line is not said: {text(found)}')
    unfit(lambda o: move(o, lambda co: co.x > .99 and co.z > .5, (0, 0, .02)), 'roof')
    unfit(lambda o: move(o, lambda co: co.x > .99, (0, 0, .02)), 'floor', 1)
    def storeys(made): move(at(made, 'wall', level=1), lambda co: co.z < 1e-3, (0, .02, 0))
    fresh(); made = kit.place(plan); storeys(made); bpy.context.view_layer.update(); found = kc.joints(made); low = at(made, 'wall', level=0).name
    expect(any(low in str(f) and at(made, 'wall', level=1).name in str(f) and 'gap or a step' in str(f) for f in found), f'a storey out of line is not said: {text(found)}')
    def no_roof(made):
        o = next(o for o in made.values() if o['kit piece'] == 'roof'); del made[o.name]; bpy.data.objects.remove(o)
    broken(no_roof, 'side +z meet nothing')
    def no_ground(made):
        for o in [o for o in made.values() if list(o['kit at']) == [1, 0, 0]]: del made[o.name]; bpy.data.objects.remove(o)
    broken(no_ground, 'side -z meet nothing')
    fresh(); made = kit.place(plan); bpy.context.scene.unit_settings.scale_length = .01
    expect(any('metres' in str(f) for f in kc.check(made, quiet=True)), 'a scene in centimetres passes')
    bpy.context.scene.unit_settings.scale_length = 1.0
    made.root.location = (.5, .25, 0); made.root.rotation_euler.z = .4; bpy.context.view_layer.update()
    found = kc.check(made, quiet=True); expect(not found, 'a town moved as a whole is as sound as before: ' + text(found))


@case('the pieces have the sizes of a house: openings, ridge, gutter, chimney, door step, tiles, dirt, valley, glass and shade')
def _():
    fresh(); made = kit.place('house a at 0,0 tiles b deco 3\nlevel 0\n  ####\n  ####\n  south WWDW\n  roof 0..3 0..1 at 1 ridge x\n')
    def mesh(start): return next(o for o in made.values() if o['kit piece'].startswith(start)).data
    def strips(me):
        names = list(next(o for o in made.values() if o.data == me)['kit strips']); got = {}
        for f, a in zip(me.polygons, me.attributes['strip'].data): got.setdefault(names[a.value], []).extend(tuple(me.vertices[i].co) for i in f.vertices)
        return got
    wall = mesh('wall_window'); jamb = [v.co for v in wall.vertices if abs(abs(v.co.x) - kit.OPEN / 2) < 1e-4 and v.co.y > -1 + kit.PROUD - 1e-4]
    zs = sorted({round(c.z, 3) for c in jamb}); expect(.9 in zs and 2.1 in zs and kit.SILL == .9 and kit.HEAD == 2.1, zs)
    door = mesh('door'); expect(2.0 < max(v.co.z for v in door.vertices) < 2.11, 'a figure of 1.7 m walks through')
    glass = strips(wall).get('glass'); expect(glass and max(p[2] for p in glass) - min(p[2] for p in glass) > .9, 'a window has glass')
    roof = strips(mesh('roof')); expect('metal' in roof and 'tile_b' in roof and 'tile' not in roof, sorted(roof))
    ridge = max(v.co.z for v in mesh('roof').vertices); expect(abs(ridge - (1.94 + kit.SLAB + .07)) < .02, f'the ridge cap lies on the ridge: {ridge:.2f}')
    chimney = mesh('chimney'); low = min(v.co.z for v in chimney.vertices); expect(low < kit._under(min(v.co.y for v in chimney.vertices)) + kit.SLAB + .3, f'the chimney stands on the slope, not over it: its foot at {low:.2f}')
    step = mesh('step'); expect(-1.01 < max(v.co.y for v in step.vertices) < -.99, 'the step reaches the wall')
    foot = wall.color_attributes['dirt']; values = {round(min(v.co.z for v in wall.vertices if v.index == l.vertex_index), 2): foot.data[i].color[0] for i, l in enumerate(wall.loops)}
    expect(values[min(values)] < values[max(values)] - .2, 'dirt darkens the foot')
    v = kit.make('roof_valley'); made[v.name] = v; expect('metal' in strips(v.data), 'no lead in the valley')
    three = kit.cells(''.join(f'house {n} at {4 * i},0 deco 3\nlevel 0\n  ##\n  ##\n  roof 0..1 0..1 at 1 ridge x\n' for i, n in enumerate('abc')))
    expect(sum(c[0] == 'chimney' for c in three) == 3, 'one chimney a house, also on one two cells long')
    import numpy as np
    plain = [s[:4] for s in kit.STRIPS]; fresh(); kit.trim(plain)
    def middle(name, strip):
        img = bpy.data.images[name]; px = np.empty(len(img.pixels), np.float32); img.pixels.foreach_get(px); px = px.reshape(img.size[1], img.size[0], 4)[..., :3]
        v0, metres = kit.sheet()['strips'][strip]; a = round(v0 * img.size[1]); return np.median(px[a:a + round(metres * kit.PIXELS)].reshape(-1, 3), axis=0)
    share = middle('kit trim shade', 'trim') / middle('kit trim', 'trim'); expect(np.abs(share - np.array(kit.SHADE)).max() < .02, f'a strip that names no shade: {share}')


@case('a piece of your own goes the whole way: piece, place, check, listing, lines')
def _():
    fresh(); a = kit.make('wall'); b = a.copy(); b.data = a.data.copy(); bpy.context.collection.objects.unlink(a)
    for k in ('kit piece', 'kit layer'): del b[k]
    bpy.context.collection.objects.link(b); kit.piece(b, name='my_wall', layer='walls', base=kit.BASE, meets=('-x', '+x', '-z', '+z'))
    expect(not b.users_collection and b['kit piece'] == 'my_wall', 'the source is kept out of the scene')
    made = kit.place([('wall', 0, 0, 0, 0), ('my_wall', 1, 0, 0, 0)], pieces={'my_wall': b})
    found = kc.joints(made); expect(not found, text(found))
    expect([e['piece'] for e in kit.listing(made)] == ['wall', 'my_wall'], kit.listing(made))
    expect(len(kit.lines(cel, made)) == 2, 'ink on both')
    try: kit.piece(b, name='wall')
    except ValueError as e: expect('of the kit itself' in str(e), e)
    else: raise AssertionError('a piece may take a name of the kit')


@case('a second place shares the meshes of the first, and the town can be read back from a saved file, in toon too')
def _():
    plan = 'house a at 0,0\nlevel 0\n  ###\n  ###\n  south WDW\n  roof 0..2 0..1 at 1 ridge x\n'
    fresh(); first = kit.place(plan); n = len(bpy.data.meshes); second = kit.place(plan.replace('at 0,0', 'at 6,0'))
    expect(len(bpy.data.meshes) == n, f'{len(bpy.data.meshes) - n} meshes copied')
    try: kit.trim()
    except ValueError as e: expect('laid on the sheet already' in str(e), e)
    else: raise AssertionError('the sheet was painted over under a town')
    path = out('kit_saved.blend'); bpy.ops.wm.save_as_mainfile(filepath=path); bpy.ops.wm.open_mainfile(filepath=path)
    mat = kit.toon(cel); expect(bpy.data.images['kit trim shade'].size[1] == kit.SHEET[1] and 'strips' in mat, 'the shade picture is lost in a save')
    try: kit.read(bpy.context.scene)
    except ValueError as e: expect('2 towns' in str(e), e)
    else: raise AssertionError('two towns were read as one')
    made = kit.read(bpy.data.objects['town']); other = kit.read(bpy.data.objects['town.001'])
    expect(len(made) == len(first) and len(other) == len(second) and len(made.list) == len(made), (len(made), len(first)))
    expect(sorted(map(tuple, made.list)) == sorted(map(tuple, first.list)) and sorted(map(tuple, other.list)) == sorted(map(tuple, second.list)), 'what stands is not what was placed')
    for o in made.values():
        for slot in o.material_slots: slot.material = mat
    found = kc.texture(made); expect(not found, text(found[:3]))


@case('what a script or Godot is told places every piece where it stands, door and turned houses included')
def _():
    from mathutils import Matrix
    fresh(); made = kit.place(town.street())
    for e in kit.listing(made):
        o = made[e['name']]; x, y, lv = e['cell']; turn = math.radians(e['turn'])
        where = kit.position(x, y, lv) + Matrix.Rotation(turn, 3, 'Z') @ Vector(e['offset'])
        expect((where - o.matrix_world.translation).length < 1e-4 and abs(math.remainder(o.matrix_world.to_euler().z - turn, math.tau)) < 1e-4, e)


@case('two and four cells deep side by side keep their gables; words that mean nothing are refused')
def _():
    plan = 'house a at 0,0\nlevel 0\n  ##\n  ##\n  ##\n  ##\n  roof 0..1 0..3 at 1 ridge x\nhouse b at 2,0\nlevel 0\n  ##\n  ##\n  roof 0..1 0..1 at 1 ridge x\n'
    names = [(c[0], c[1]) for c in kit.cells(plan) if c[0].startswith('roof')]
    expect(all('_end' in n for n, x in names), f'every piece of these two short roofs is an end: {names}')
    for word, said in (('walls c', 'walls is a or b'), ('tiles z', 'tiles is a or b'), ('deco red', 'deco is a whole number')): refused(f'house a at 0,0 {word}\n', said)
    refused('house a at 0,0\nlevel 0\n  ##\n  ##\n  roof 0..1 0..1 at 1 ridge x abut up\n', 'south, east, north or west')
    was = kit.STOREY; kit.STOREY = 2.6
    try: kit.make('wall')
    except ValueError as e: expect('fixed' in str(e), e)
    else: raise AssertionError('another storey height is taken without a word')
    finally: kit.STOREY = was


@case("the export's own comparison passes a floor: a square seen askew is not turned between scene and file")
def _():
    sys.path.append(os.path.join(HERE, '..', 'skills', 'blender-export', 'scripts')); import export
    fresh(); made = kit.place('house a at 0,0\nlevel 0\n  ###\n  ###\n  south .D.\n  roof 0..2 0..1 at 1 ridge x\n')
    got = export.prop(made.root, out('kit_floor.glb'), target='godot'); expect(not got['notes'], ' | '.join(str(n) for n in got['notes']))


def strips_of(o, pick):
    """The strips under the faces of a piece that pick(face) takes."""
    table = kit.sheet()['strips'].to_dict(); layer = o.data.uv_layers['UVMap']; found = set()
    for f in o.data.polygons:
        if not pick(f): continue
        v = sum(layer.data[i].uv.y for i in f.loop_indices) / f.loop_total
        found.add(next(n for n, (v0, m) in table.items() if v0 - 1e-3 <= v <= v0 + m * kit.PIXELS / kit.SHEET[1] + 1e-3))
    return found


def of(made, start): return [o for o in made.values() if o.name.startswith(start)]


def house(name, at, cells=2, deep=2, storeys=1, extra='', south=None, ridge='x', more=''):
    rows = ''.join('  ' + '#' * cells + '\n' for _ in range(deep))
    levels = ''.join(f'level {k}\n{rows}' + (f'  south {south}\n' if south else '') for k in range(storeys))
    return f'house {name} at {at} {extra}\n{levels}{more}  roof 0..{cells - 1} 0..{deep - 1} at {storeys} ridge {ridge}\n'


@case('a gable, an arched window and a party wall wear the plaster of their house, whatever its tiles')
def _():
    wall = lambda o: strips_of(o, lambda f: f.material_index == 0 and abs(f.normal.y) > .9 and abs(f.center.y + kit.HALF - kit.PROUD) < 1e-3)
    gable = lambda o: strips_of(o, lambda f: abs(f.normal.x) > .9 and abs(abs(f.center.x) - (kit.HALF - kit.PROUD)) < 1e-3)
    for words, want in (('walls b', 'plaster_b'), ('tiles b', 'plaster')):
        fresh(); made = kit.place(house('a', '0,0', extra=words, south='AW') + house('b', '2,0', extra=words, south='WW'))
        ends = [o for o in made.values() if '_end' in o.name]; expect(ends, 'no gable')
        for o in ends: expect(gable(o) == {want}, f'{words}: {o.name} has a gable of {gable(o)}')
        for o in made.values():
            if o.name.startswith(('wall', 'corner_out')):
                got = {n for n in wall(o) if n.startswith('plaster')}; expect(got <= {want, want + '_2'} and got, f'{words}: {o.name} wears {got}')


@case('a piece of your own is refused while its scale, turn or modifiers are loose, is not black on the sheet, and keeps its name to itself')
def _():
    def box(name):
        bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.object; o.name = name; return o
    fresh()
    for change in (lambda o: setattr(o, 'scale', (1.6, .8, 1)), lambda o: setattr(o, 'rotation_euler', (0, 0, .3)), lambda o: o.modifiers.new('b', 'BEVEL')):
        o = box('crate'); change(o)
        try: kit.piece(o, name='crate', base=.5)
        except ValueError as e: expect('Ctrl+A' in str(e), e)
        else: raise AssertionError('a loose scale, turn or modifier was dropped without a word')
        bpy.data.objects.remove(o)
    o = box('stall'); kit.on_trim(o, strip='plaster'); dirt = o.data.color_attributes.get('dirt')
    expect(dirt and all(abs(d.color[0] - 1) < 1e-3 for d in dirt.data), 'no white dirt layer: the material multiplies by it and the piece is black')
    kit.piece(o, name='stall', base=.5); second = box('second')
    try: kit.piece(second, name='stall', base=.5)
    except ValueError as e: expect('already' in str(e), e)
    else: raise AssertionError('two meshes under one name: the older one is placed')


@case('the eave of a roof that runs into a taller house is closed at that end')
def _():
    for low, high, way in (('0,0', '2,0', 1), ('2,0', '0,0', -1)):
        fresh(); made = kit.place(house('a', low) + house('b', high, storeys=2))
        ends = [o for o in made.values() if 'kit abut' in o]; expect(ends, 'no roof runs into the taller house')
        for o in ends:
            caps = [f for f in o.data.polygons if f.normal.x * o['kit abut'] > .99 and abs(f.center.x - o['kit abut'] * (kit.HALF + .1)) < 1e-3 and f.center.y < 0]
            expect(len(caps) >= 2 or '_high' in o.name, f'{o.name}: the eave and gutter are open toward the taller house ({len(caps)} caps)')


@case('a row that ends against the side of another house leaves no slit, and three houses round an inner corner are none')
def _():
    plan = house('a', '0,0', cells=3) + house('b', '3,-2', deep=5, ridge='y').replace('0..4 at', '0..3 at')
    plan = plan.replace('  roof 0..1 0..3 at 1 ridge y\n', '')
    fresh(); made = kit.place(plan); found = kc.party_joints(made); expect(not found, text(found[:3]))
    closed = [o for o in made.values() if '_t' in o['kit piece']]; expect(closed, 'no corner runs on to the side of the other house')
    o = closed[0]; plain = kit.make(o['kit piece'].replace('_tw', '').replace('_ts', '')); o.data = plain.data; bpy.context.view_layer.update()
    expect(kc.party_joints(made), 'a plain corner against the side of a house: the slit is not seen')
    fresh(); made = kit.place(house('a', '0,0') + house('b', '2,0') + house('c', '2,-2')); found = kc.party_joints(made); expect(not found, text(found[:3]))


@case('a yard one cell wide between two roof corners is refused in words')
def _():
    ring = 'house a at 0,0\nlevel 0\n  #####\n  #...#\n  #...#\n  #...#\n  #####\n'
    ring = 'house a at 0,0\nlevel 0\n' + '  #####\n' * 2 + '  ##.##\n' + '  #####\n' * 2
    ring += '  roof 0..4 0..1 at 1 ridge x\n  roof 0..4 3..4 at 1 ridge x\n  roof 0..1 0..4 at 1 ridge y\n  roof 3..4 0..4 at 1 ridge y\n'
    try: kit.cells(ring)
    except ValueError as e: expect('one cell wide' in str(e), e)
    else: raise AssertionError('a roof with one cut over the other was built')


@case('no window by seed looks into a deep roof, and no rain pipe starts in the air')
def _():
    deep = house('a', '0,0', deep=4, extra='deco 1') + house('b', '2,0', deep=4, storeys=3, extra='deco 1')
    upper = 'house c at 8,0 deco 1\nlevel 0\n  ###\n  ###\n  north .W.\nlevel 1\n  ###\n  ###\n'
    for seed in range(20):
        listed = kit.cells((deep + upper).replace('deco 1', f'deco {seed}'))
        high = {(x, y, lv + 1) for n, x, y, lv, _ in listed if n.startswith('roof_high')}
        for n, x, y, lv, turn in listed:
            dx, dy = kit._dir(turn)
            if n.startswith(('wall_window', 'wall_arch')): expect((x + dx, y + dy, lv) not in high, f'seed {seed}: {n} at {(x, y, lv)} looks into a roof')
        pipes = {(x, y, lv, t) for n, x, y, lv, t in listed if n.startswith('pipe')}
        for x, y, lv, t in pipes: expect(not lv or (x, y, lv - 1, t) in pipes, f'seed {seed}: a pipe at {(x, y, lv)} starts in the air')


@case('a changed wall colour reaches both sets of blotches, and the sheet is not repainted under the toon material')
def _():
    fresh(); strips = [(s[0], s[1], '#3a8a3a' if s[0] == 'plaster' else s[2], *s[3:]) for s in kit.STRIPS]; m = kit.trim(strips)
    img = bpy.data.images['kit trim']; px = np.array(img.pixels[:], np.float32).reshape(kit.SHEET[1], kit.SHEET[0], 4)
    for name in ('plaster', 'plaster_2'):
        v0, high = m['strips'][name]; mean = px[round(v0 * kit.SHEET[1]) + 20][:, :3].mean(0)
        expect(mean[1] > mean[0] * 1.5, f'{name} is not in the new colour: {mean}')
    made = kit.place(house('a', '0,0')); mat = kit.toon(cel)
    for src in made.pieces.values(): src.data.materials[0] = mat
    try: kit.trim()
    except ValueError as e: expect('orphans_purge' in str(e), e)
    else: raise AssertionError('the sheet was repainted under the toon material')
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    bpy.ops.outliner.orphans_purge(do_recursive=True); kit.trim()


@case('every slip in a plan is said with its line')
def _():
    good = 'house a at 0,0\nlevel 0\n  ###\n  ###\n  roof 0..2 0..1 at 1 ridge x\n'
    for a, b, line in (('at 0,0', 'at x,y', 1), ('at 0,0', 'at 0', 1), ('at 0,0', 'at 0,0 turn ninety', 1), ('level 0', 'level one', 2), ('at 1 ridge', 'at one ridge', 5), ('0..2 0..1', 'a..b 0..1', 5)):
        try: kit.read(good.replace(a, b, 1))
        except ValueError as e: expect(f'line {line} of the plan' in str(e), f'{b!r}: {e}')
        else: raise AssertionError(f'{b!r} was taken')


@case('two towns in one file are each held against themselves')
def _():
    plan = house('a', '0,0'); fresh(); kit.place(plan); second = kit.place(plan)
    second.root.location.x = 20
    for o in [o for o in second.values() if o.name.startswith('floor')][:2]: bpy.data.objects.remove(o)
    found = kc.duties(); expect(any('no floor' in str(f) for f in found), f'the other town\'s floors answer for this one: {text(found)}')


@case('the pen draws once, and does not thin a band at a seam')
def _():
    fresh(); made = kit.place([('wall', 0, 0, 0, 0), ('wall', 1, 0, 0, 0)]); kit.lines(cel, made); n = len(bpy.context.scene.objects); kit.lines(cel, made)
    expect(len(bpy.context.scene.objects) == n, f'{len(bpy.context.scene.objects) - n} lines drawn twice')
    thin = [tuple(round(v, 2) for v in p.co.xyz) for c in bpy.context.scene.objects if c.type == 'CURVE' for sp in c.data.splines for p in sp.points if abs(p.co.x) > kit.HALF - .02 and p.radius < .99]
    expect(not thin, f'the ink thins at a seam: {thin[:4]}')


@case('the arch is there, a second place keeps the door on its hinge, backs are not drawn and shade is calm')
def _():
    fresh(); made = kit.place([('wall_arch', 0, 0, 0, 0), ('door', 2, 0, 0, 90)]); again = kit.place([('door', 2, 0, 0, 90)])
    arch = of(made, 'wall_arch')[0].data
    crown = [v for v in arch.vertices if abs(v.co.x) < 1e-3 and abs(v.co.z - kit.HEAD) < 1e-3 and v.co.y < -kit.HALF + kit.PROUD + .01]
    expect(crown, 'the arched window has no arch')
    a, b = of(made, 'door')[0], list(again.values())[0]; expect((a.location - b.location).length < 1e-4, f'the second door is {(a.location - b.location).length:.2f} m from its hinge')
    expect(kit.sheet().use_backface_culling, 'the insides of closed pieces are drawn')
    v0, high = kit.sheet()['strips']['plaster']; rows = slice(round(v0 * kit.SHEET[1]) + 2, round(v0 * kit.SHEET[1]) + round(high * kit.PIXELS) - 2)
    spread = []
    for name in ('kit trim', 'kit trim shade'):
        px = np.array(bpy.data.images[name].pixels[:], np.float32).reshape(kit.SHEET[1], kit.SHEET[0], 4)[rows, :, 0]; spread.append(px.std() / px.mean())
    expect(spread[1] < .7 * spread[0], f'the blotches stand out in shade as in light: {spread}')


@case('a sign, a chimney and a gable window each ask for what they hang on')
def _():
    plan = house('a', '0,0', cells=3, storeys=2, south='.S.').replace('  south .S.\n', '', 2).replace('level 0\n  ###\n  ###\n', 'level 0\n  ###\n  ###\n  south .S.\n')
    def lose(start, words):
        fresh(); made = kit.place([*kit.cells(plan), ('chimney', 1, 0, 2, 0), ('vent', 2, 0, 2, 0)])
        expect(not kc.duties(made), text(kc.duties(made)))
        for o in of(made, start): bpy.data.objects.remove(o)
        found = kc.duties(bpy.context.scene.objects); expect(any(words in str(f) for f in found), f'without {start}: {text(found)}')
    lose('shopfront', 'no shop front'); lose('roof.1.0', 'stands on no roof'); lose('roof_end.2.0', 'in no gable')


@case("the export's picture comparison settles which end of a long thing is which")
def _():
    use('blender-export'); import compare
    right, up = Vector((1, 0, 0)), Vector((0, 0, 1)); rng = np.random.default_rng(1)
    for k in range(200):
        a = rng.random() * math.tau; along = np.linspace(-1, 1, 40); across = (rng.random(40) - .5) * .05
        u, v = along * math.cos(a) - across * math.sin(a), along * math.sin(a) + across * math.cos(a)
        got = compare._long_way(u, v, right, up)
        expect(got and (got.x > -1e-3 and (abs(got.x) > 1e-3 or got.z > 0)), f'a strip at {math.degrees(a):.0f} degrees: {got}')
    expect(compare._long_way(np.array([0., 1, 0, 1]), np.array([0., 0, 1, 1]), right, up) is None, 'a square has no long way')


@case('the street of ten houses goes into a .glb as one mesh a piece and one material, and comes back where it was', slow=True)
def _():
    folder = out('town'); shutil.rmtree(folder, ignore_errors=True)
    made, got = town.glb(folder); doc = _gltf(os.path.join(folder, 'town.glb'))
    expect(len(doc['meshes']) == len(made.pieces) and len(doc['nodes']) == len(made) + 1, (len(doc['meshes']), len(made.pieces), len(doc['nodes']), len(made)))
    expect([m['name'] for m in doc['materials']] == ['kit trim'] and len(doc['images']) == 1, (doc['materials'], doc['images']))
    expect(got['triangles'] < 150_000 and got['megabytes'] < 4, (got['triangles'], got['megabytes']))
    expect(not got['notes'], 'the exporter finds: ' + ' | '.join(got['notes']))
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
    shutil.copy(os.path.join(HERE, '..', 'skills', 'blender-architecture', 'scripts', 'kit_godot.gd'), folder); exe = godot()
    subprocess.run([exe, '--headless', '--import', '--path', folder], capture_output=True, text=True, timeout=600)
    r = subprocess.run([exe, '--headless', '--path', folder, '--script', 'kit_godot.gd', '--', 'town.glb', 'town.json'], capture_output=True, text=True, timeout=300)
    line = next((l for l in r.stdout.splitlines() if l.startswith('RESULT ')), None); expect(line, r.stdout[-300:] + r.stderr[-600:])
    got = json.loads(line[7:])
    expect(got['shaped'] == got['items'] - got['doors'] > 0, got)
    expect(got['placed'] == got['listed'] > 300 and got['missing'] == 0 and got['copied_meshes'] == 0 and got['worst_off'] < 1e-3, got)


if __name__ == '__main__': main()
