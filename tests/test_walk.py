"""blender-architecture, walk.py: can a person get there? The four faults of issue 61, doors and ramps just inside and just outside a limit,
two floors in one place, the inside of a wall, and real things: a house with its door shut and open, its steps, a turned house, a meadow
with a rock and a tree, objects that are scaled, mirrored, hidden, instanced or changed by modifiers, floors without thickness.
"""
SECONDS = 111
import math, os
import numpy as np
from harness import case, expect, near, metric, main, use, out
use('blender-architecture', 'blender-nature')
import bpy
from mathutils import Matrix, Vector
import house, walk

BOX = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]


def mesh(name, points, faces, link=True):
    me = bpy.data.meshes.new(name); me.from_pydata(points, [], faces); o = bpy.data.objects.new(name, me)
    if link: bpy.context.scene.collection.objects.link(o)
    return o


def box(name, x0, x1, y0, y1, z0, z1, link=True):
    return mesh(name, [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)], BOX, link)


def floor(x0=-3, x1=3, y0=-3, y1=4): return box('floor', x0, x1, y0, y1, -.2, 0)


def door(wide=.9, high=2.1, thick=.3):
    """A wall across a floor with a doorway in the middle. The far side is y > thick."""
    floor(); box('left', -3, -wide / 2, 0, thick, 0, 2.6); box('right', wide / 2, 3, 0, thick, 0, 2.6); box('lintel', -wide / 2, wide / 2, 0, thick, high, 2.6)


def stairs(rise, going=.3, n=6):
    floor(y1=6)
    for i in range(n): box(f'step {i}', -.6, .6, i * going, (i + 1) * going, 0, (i + 1) * rise)
    box('landing', -.6, .6, n * going, n * going + 1.5, 0, n * rise)
    return {'top': (0, n * going + .8, n * rise)}


def ramp(degrees, high=1.5):
    floor(y1=0); run = high / math.tan(math.radians(degrees))
    mesh('ramp', [(-.7, 0, 0), (.7, 0, 0), (.7, run, 0), (-.7, run, 0), (-.7, run, high), (.7, run, high)], [(0, 3, 2, 1), (0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5)])
    box('top', -.7, .7, run, run + 1.5, 0, high)
    return {'top': (0, run + .8, high)}


def go(goals, start=(0, -2, 0), objs=None, **k):
    return walk.check(objs, start, goals, quiet=True, **k)


def one(goals={'behind': (0, 2, 0)}, **k):
    return next(iter(go(goals, **k).goals.values()))


def stopped(g, why, by=None):
    expect(not g.reached and not g.close and g.why == why, f'{g.name}: expected a refusal for {why}, got {g}')
    if by is not None: expect(by in g.by, f'{g.name}: stopped by {g.by!r}, expected {by!r}')


@case('the sound scene: the room behind the door and the top of the stairs are reached')
def _():
    door(); r = go({'behind': (0, 2, 0)}); expect(r.goals['behind'].reached and not r.findings, f'{r.goals} {r.findings}')
    bpy.ops.wm.read_factory_settings(use_empty=True); goals = stairs(.17); r = go(goals); expect(r.goals['top'].reached and not r.findings, f'{r.goals}')


@case('a rise of 45 cm: the top of the stairs is not reached, for the step, and it is a must fix')
def _():
    stopped(one(stairs(.33)), 'step')
    bpy.ops.wm.read_factory_settings(use_empty=True); r = go(stairs(.45)); g = r.goals['top']; stopped(g, 'step')
    expect([f.severity for f in r.findings] == ['must fix'] and r.findings[0].check == 'walk.check', f'{r.findings}')
    expect(g.near is not None and g.near[2] < .01 and g.away > 2, f'the nearest place reached is on the ground: {g.near}, {g.away}')


@case('a rise of exactly the limit is walked, one centimetre more is close to it, and no fault')
def _():
    expect(one(stairs(.30)).reached, 'a rise of 30 cm, limit 30 cm')
    bpy.ops.wm.read_factory_settings(use_empty=True); r = go(stairs(.31)); g = r.goals['top']
    expect(not g.reached and g.close and g.why == 'step' and [f.severity for f in r.findings] == ['note'], f'{g} {r.findings}')


@case('a door 55 cm wide: not reached, for the width, and the wall is named')
def _():
    door(.55); stopped(one(), 'width')


@case('a door 1.6 m high: not reached, for the headroom, and the lintel is named')
def _():
    door(high=1.6); stopped(one(), 'headroom', 'lintel')


@case('the place marked is where the way is blocked, not the nearest place to the goal')
def _():
    def room():                                                          # the goal is just behind a side wall; the way in is round the front
        floor(-5, 5, -5, 5)
        box('back', -2, 2, 2, 2.2, 0, 2.4); box('west', -2.2, -2, -2, 2.2, 0, 2.4); box('east', 2, 2.2, -2, 2.2, 0, 2.4)
        box('front a', -2.2, -.25, -2.2, -2, 0, 2.4); box('front b', .25, 2.2, -2.2, -2, 0, 2.4)
    room(); g = one({'in': (-1.5, 0, 0)}, start=(-4, 0, 0)); stopped(g, 'width', 'front')
    expect(g.near[0] < -2.2, f'the nearest place reached is outside the side wall: {g.near}')
    expect(abs(g.blocked[0]) < .3 and abs(g.blocked[1] + 2.1) < .35, f'the way is blocked in the doorway, not {g.blocked}')
    bpy.ops.wm.read_factory_settings(use_empty=True); g = one(stairs(.45)); expect(g.blocked and g.blocked[2] < .1 and abs(g.blocked[1]) < .7, f'where the walker stands before the step: {g.blocked}')


def wide_level():
    floor(-40, 40, -40, 40)


@case('a level over 2500 m2 is judged again only round the blocked place, and answers the same')
def _():
    wide_level()
    for name, a in (('w', (-3, -2.8, -3, 3)), ('e', (2.8, 3, -3, 3)), ('n', (-3, 3, 2.8, 3)), ('s1', (-3, -.25, -3, -2.8)), ('s2', (.25, 3, -3, -2.8))): box(name, *a, 0, 2.4)
    r = go({'cage': (0, 0, 0)}, start=(-30, -30, 0)); g = r.goals['cage']; stopped(g, 'width', 's')
    w = g.window; expect(w and (w[1] - w[0]) * (w[3] - w[2]) * .15 ** 2 < 500, f'a window round the cage, not {w}')
    expect(abs(g.blocked[0]) < .3 and abs(g.blocked[1] + 2.9) < .4, f'{g.blocked}')
    r = go({'out': (-30, -30, 0)}, start=(0, 0, 0)); stopped(r.goals['out'], 'width', 's')               # shut in, looking out
    walk.picture(r, out('wide.png'))
    bpy.ops.wm.read_factory_settings(use_empty=True); wide_level()                                        # cut in two halves
    box('wall a', -40, 9.75, 0, .3, 0, 2.4); box('wall b', 10.25, 40, 0, .3, 0, 2.4)
    r = go({'north': (0, 30, 0)}, start=(0, -30, 0)); g = r.goals['north']; stopped(g, 'width', 'wall')
    w = g.window; expect(w and (w[1] - w[0]) * (w[3] - w[2]) * .15 ** 2 < 2600 and abs(g.blocked[0] - 10) < .3, f'the window holds the gap in the wall: {w}, {g.blocked}')
    try: walk.check(None, (0, -30, 0), {'x': (0, 30, 0)}, cell=.05, quiet=True)
    except ValueError as e: expect('limit' in str(e), f'{e}')
    else: raise AssertionError('a level over the limit is refused before the work')


@case('a door 70 cm wide and one 1.85 m high let an adult of 60 cm by 1.8 m through')
def _():
    door(.70); g = one(); expect(g.reached, f'0.70 m: {g}')
    for x in (.0, .011, .023, .034, .047, .06, .075, .09):             # 1 cm to spare, wherever the door lies on the grid of cells
        bpy.ops.wm.read_factory_settings(use_empty=True); door(.61)
        for o in bpy.context.scene.objects: o.location.x = x
        g = one({'behind': (x, 2, 0)}, start=(x, -2, 0)); expect(g.reached, f'0.61 m at {x}: {g}')
    bpy.ops.wm.read_factory_settings(use_empty=True); door(high=1.85); expect(one().reached, '1.85 m high')


@case('a door 2 cm narrower than the walker is close to the limit; 10 cm narrower is a fault')
def _():
    door(.58); g = one(); expect(not g.reached and g.close and g.why == 'width', f'{g}')
    bpy.ops.wm.read_factory_settings(use_empty=True); door(.50); stopped(one(), 'width')


@case('a wall thinner than a cell still stops a walker, wherever it lies on the grid')
def _():
    for y in (0.0, .037, .071, .11):
        bpy.ops.wm.read_factory_settings(use_empty=True); floor()
        mesh('sheet', [(-3, y, 0), (3, y, 0), (3, y, 2.5), (-3, y, 2.5)], [(0, 1, 2, 3)])
        stopped(one(), 'width', 'sheet')


@case('a ramp of 34 degrees is walked and one of 37 is not; a wheelchair takes 1 in 12 and not 8 degrees')
def _():
    expect(one(ramp(34)).reached, '34 degrees')
    bpy.ops.wm.read_factory_settings(use_empty=True); stopped(one(ramp(37)), 'slope')
    bpy.ops.wm.read_factory_settings(use_empty=True); g = one(ramp(4.76, high=.5), person='wheelchair'); expect(g.reached, f'1 in 12: {g}')
    bpy.ops.wm.read_factory_settings(use_empty=True); stopped(one(ramp(8, high=.5), person='wheelchair'), 'slope')


def bridge(clear):
    """A deck across the whole floor with its stairs in the west; the way north on the ground runs under it."""
    floor(-1.8, 3, -6, 6); box('south west', -7.5, -1.8, -6, -.7, -.2, 0); box('west', -7.5, -6, -.7, .7, -.2, 0)
    for i in range(14): box(f'step {i}', -6 + i * .3, -5.7 + i * .3, -.7, .7, 0, (i + 1) * (clear + .15) / 14)
    box('deck', -1.8, 3, -.7, .7, clear, clear + .15); box('pier', 3, 6, -.7, .7, 0, clear + .15)
    return {'under': (0, 3, 0), 'on': (1, 0, clear + .15)}


@case('a bridge with a path under it: two floors in one place, and a deck too low to pass under')
def _():
    r = go(bridge(2.4), start=(0, -3, 0)); expect(all(r.reached.values()), f'{r.goals}')
    bpy.ops.wm.read_factory_settings(use_empty=True); r = go(bridge(1.5), start=(0, -3, 0))
    stopped(r.goals['under'], 'headroom', 'deck'); expect(r.goals['on'].reached, f'up the stairs: {r.goals["on"]}')


@case('the inside of a solid block is no floor: a start there is named, and nothing is walked from it')
def _():
    floor(); box('block', -1, 1, 0, 2, 0, 2.5)
    r = go({'in it': (.3, 1.2, 0)}, start=(0, 1, 0))
    expect(not r.goals['in it'].reached and r.findings and 'inside something solid' in r.findings[0], f'{r.goals} {r.findings}')
    stopped(one({'in it': (0, 1, 0)}), 'width', 'block')


@case('a start in the air, and one inside a wall, are said')
def _():
    door(); r = go({'behind': (0, 2, 0)}, start=(0, -2, 5))
    expect(r.goals['behind'].why == 'start' and 'in the air' in r.findings[0] and r.findings[0].severity == 'must fix', f'{r.findings}')
    r = go({'behind': (0, 2, 0)}, start=(-2, .15, 0)); expect(r.goals['behind'].why == 'start' and 'inside something solid' in r.findings[0], f'{r.findings}')


def cottage(turn=0.0):
    p = house.Plan([(0, 0), (8, 0), (8, 6), (0, 6)] if not turn else [(x * math.cos(turn) - y * math.sin(turn), x * math.sin(turn) + y * math.cos(turn)) for x, y in ((0, 0), (8, 0), (8, 6), (0, 6))])
    p.door(0, at=2); p.window(0, at=6.5); p.partition(*[(x * math.cos(turn) - y * math.sin(turn), x * math.sin(turn) + y * math.cos(turn)) for x, y in ((5, 0), (5, 6))]); p.door('p0', at=3)
    p.roof('gable'); p.steps(); p.porch()
    made = house.build(p); box('ground', -9, 14, -9, 14, -.2, 0)
    at = lambda x, y, z: (x * math.cos(turn) - y * math.sin(turn), x * math.sin(turn) + y * math.cos(turn), z)
    return made, {'hall': at(2, 3, .3), 'room': at(6.5, 3, .3)}, at(2, -3, 0)


def swing(made, angle=1.6):
    for o in made['leaf']: o.rotation_euler.z = o['house opens'] * angle


@case('a house with its porch: the shut door is named, and with the doors open both rooms are reached')
def _():
    made, goals, start = cottage()
    r = go(goals, start=start)
    for g in r.goals.values(): stopped(g, 'door', 'door 1 leaf')
    expect(all('shut door (house door 1 leaf)' in f and "doors='open'" in f.fix for f in r.findings), f'{r.findings}')
    g = r.goals['hall']; expect(g.blocked and abs(g.blocked[0] - 2) < .6 and abs(g.blocked[1]) < .5, f'the place is the front door, not {g.blocked}')
    opened, got = go(goals, start=start).lifted('doors')                                  # judged again by the leaves only
    expect(all(walk._there(opened, got, p, .4) for p in goals.values()), 'the level with its leaves gone reaches both rooms')
    r = go(goals, start=start, doors='open'); expect(all(r.reached.values()) and not r.findings, f'doors left out: {r.goals}')
    for o in made['leaf']: o['kit turn'] = 90; o.rotation_euler.z = math.pi / 2          # as the kit places a turned door: shut
    leaves = {}; walk.triangles(None, leaves=leaves)
    expect(len(leaves) >= 2 and all(closed for _, closed in leaves.values()), f'turned with its piece and shut: {leaves}')
    for o in made['leaf']: del o['kit turn']; o.rotation_euler.z = 0
    for o in made['leaf']: o['house'] = 'slab'                                             # not marked: a thing like any other
    for g in go(goals, start=start).goals.values(): stopped(g, 'width', 'door 1 leaf')       # and still named, not the wall round it
    for o in made['leaf']: o['house'] = 'leaf'
    swing(made); r = go(goals, start=start); expect(all(r.reached.values()) and not r.findings, f'{r.goals}')
    metric('walk: area of the cottage and its ground', r.area, unit='m2')
    made['leaf'][1].rotation_euler.z = 0; r = go(goals, start=start)
    expect(r.goals['hall'].reached, f'{r.goals}'); stopped(r.goals['room'], 'door', 'door 3 leaf')     # the kit numbers a door by its opening


@case('the same house turned by 30 degrees')
def _():
    made, goals, start = cottage(math.radians(30)); swing(made); r = go(goals, start=start); expect(all(r.reached.values()), f'{r.goals}')


@case('the steps of a house carry a child to its door, who cannot get up without them')
def _():
    made, goals, start = cottage(); swing(made)
    expect(all(go(goals, start=start, person='child').reached.values()), 'with the steps')
    for o in made['stair']: o.hide_render = True
    r = go(goals, start=start, person='child'); stopped(r.goals['hall'], 'step')


@case('what is scaled, mirrored, moved by a parent or changed by a modifier counts as it renders')
def _():
    door(.5)
    for name, x in (('left', -1), ('right', 1)): bpy.data.objects[name].scale.x = .8; bpy.data.objects[name].location.x = x * .2 * .25
    bpy.data.objects['lintel'].scale.x = 1.8
    g = one(); expect(g.reached, f'walls scaled apart: {g}')
    bpy.ops.wm.read_factory_settings(use_empty=True); door(.9); o = bpy.data.objects['left']; o.scale.x = -1; o.location.x = 0      # mirrored to the right
    g = one(); expect(g.reached, f'a mirrored wall leaves its side open: {g}')
    o.location.x = 0; box('stop', -3, -2.0, 0, .3, 0, 2.6)
    bpy.ops.wm.read_factory_settings(use_empty=True); floor(); w = box('wall', -1, 1, 0, .3, 0, 2.6); w.scale.x = 3; stopped(one(), 'width', 'wall')
    bpy.ops.wm.read_factory_settings(use_empty=True); floor(); w = box('wall', -3, -.5, 0, .3, 0, 2.6); m = w.modifiers.new('m', 'MIRROR'); m.use_axis[0] = True
    g = one(); expect(g.reached, f'a mirror modifier, a metre open: {g}')
    w.modifiers.clear(); a = w.modifiers.new('a', 'ARRAY'); a.count = 3; a.use_relative_offset = False; a.use_constant_offset = True; a.constant_offset_displace = (2.5, 0, 0)
    stopped(one(), 'width', 'wall')


@case('what does not render does not stop a walker')
def _():
    floor(); w = box('wall', -3, 3, 0, .3, 0, 2.6); stopped(one(), 'width', 'wall')
    w.hide_render = True; expect(one().reached, 'hidden from the render'); expect(one(objs=list(bpy.context.scene.objects)).reached, 'hidden, and given by name')
    w.hide_render = False; w['nature'] = 'cover'; expect(one().reached, 'grass, however tall'); del w['nature']
    w.hide_render = False; w['walk through'] = True; expect(one().reached, 'marked as walked through')
    del w['walk through']; expect(one(through=('wall',)).reached, 'named as walked through')


@case('instances of a collection and of geometry nodes are walls too')
def _():
    part = bpy.data.collections.new('part'); part.objects.link(box('piece', -3, 3, 0, .3, 0, 2.6, link=False))
    floor(); e = bpy.data.objects.new('placed', None); bpy.context.scene.collection.objects.link(e); e.instance_type = 'COLLECTION'; e.instance_collection = part
    stopped(one(), 'width')
    e.location.z = -10; expect(one().reached, 'the instance is where its empty is')
    bpy.ops.wm.read_factory_settings(use_empty=True); floor(); piece = box('piece', -3, 3, 0, .3, 0, 2.6, link=False)
    host = mesh('host', [(0, 0, 0)], [])
    ng = bpy.data.node_groups.new('put', 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    i, o, on, info = (ng.nodes.new(k) for k in ('NodeGroupInput', 'NodeGroupOutput', 'GeometryNodeInstanceOnPoints', 'GeometryNodeObjectInfo'))
    info.inputs['Object'].default_value = piece
    ng.links.new(i.outputs[0], on.inputs['Points']); ng.links.new(info.outputs['Geometry'], on.inputs['Instance']); ng.links.new(on.outputs[0], o.inputs[0])
    host.modifiers.new('put', 'NODES').node_group = ng
    stopped(one(), 'width')


@case('floors without thickness, facing up or down, are floors')
def _():
    for i, faces in enumerate(([(0, 1, 2, 3)], [(3, 2, 1, 0)])):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mesh('sheet floor', [(-3, -3, 0), (3, -3, 0), (3, 4, 0), (-3, 4, 0)], faces)
        g = one(); expect(g.reached, f'normals {"up" if not i else "down"}: {g}')
        mesh('sheet roof', [(-3, -3, 3), (3, -3, 3), (3, 4, 3), (-3, 4, 3)], faces)
        g = one(); expect(g.reached, f'under a sheet roof: {g}')


@case('a walker strides over a crack of 5 cm and not over a gap of 40')
def _():
    for at in (0, .03, .06, .09, .12):
        bpy.ops.wm.read_factory_settings(use_empty=True); box('near', -3, 3, -3, at, -.2, 0); far = box('far', -3, 3, at + .05, 4, -.2, 0); g = one(); expect(g.reached, f'a crack at {at}: {g}')
    bpy.ops.wm.read_factory_settings(use_empty=True); box('near', -3, 3, -3, 0, -.2, 0); far = box('far', -3, 3, .04, 4, -.2, 0)
    for v in far.data.vertices:
        if v.co.y < 1: v.co.y = .4
    g = one(); stopped(g, 'gap')


@case('the top of a wall is no way to go, and a plank of 40 cm is')
def _():
    for wide, there in ((.25, False), (.4, True)):
        for x in (0, .017, .033):
            bpy.ops.wm.read_factory_settings(use_empty=True); box('near', -3, 3, -3, 0, -.2, 0); box('far', -3, 3, 3, 6, -.2, 0); box('beam', x - wide / 2, x + wide / 2, 0, 3, -.2, 0)
            g = one({'behind': (0, 4, 0)}); expect(g.reached == there, f'{wide} m at {x}: {g}')


@case('a point without a height takes any floor, and an object stands for its place')
def _():
    door(); e = bpy.data.objects.new('kitchen', None); bpy.context.scene.collection.objects.link(e); e.location = (1, 2, 0)
    r = go([(0, 2), e], start=(0, -2)); expect(r.reached == {'goal 1': True, 'kitchen': True}, f'{r.goals}')


@case('a child, a chibi and a wheelchair have their own measures, and a person can be given by hand')
def _():
    door(.52); expect(one(person='child').reached and not one().reached, 'the child fits')
    expect(one(person={'width': .45}).reached and one(person=walk.person('adult', width=.45)).reached, 'by hand')
    for bad in ('giant', {'legs': 2}, {'width': 0}):
        try: one(person=bad)
        except ValueError: continue
        raise AssertionError(f'{bad!r} was taken')
    bpy.ops.wm.read_factory_settings(use_empty=True); goals = stairs(.15)
    expect(one(goals, person='chibi').reached and one(goals, person='child').reached, 'the stairs of the house kit')
    stopped(one(goals, person='wheelchair'), 'step')


def meadow():
    import land, flora, tree
    g = land.ground((20, 14), path=[(-9, -2), (-2, 1), (3, -1), (9, 2)], relief=.4, seed=3)
    land.rock((2.0, 1.6, 1.3), at=(1, -.2, 0), moss=.4, on=g)
    flora.cover(g, [land.tuft(seed=i) for i in range(2)], per_m2=6, avoid=land.keep_off(g))
    tree.grow('oak', detail=.1, height=6, at=(5, 3.5, float(land.height(g, 5, 3.5))))
    return lambda x, y: (x, y, float(land.height(g, x, y)))


@case('over a meadow: the path round a rock is walked, grass too, the rock is no step and a low crown takes the head')
def _():
    at = meadow()
    r = go({'end of the path': at(8, 1.5), 'past the rock': at(3, -1), 'on the rock': (1, -.2, at(1, -.2)[2] + 1.2), 'under the oak': at(5, 2.6)}, start=at(-8, -1.6))
    expect(r.goals['end of the path'].reached and r.goals['past the rock'].reached, f'{r.goals}')
    stopped(r.goals['on the rock'], 'step'); stopped(r.goals['under the oak'], 'headroom', 'oak')


@case('the picture shows what is reached in green, why not in colour, and each floor by itself')
def _():
    goals = stairs(.45); r = go(goals); path = walk.picture(r, out('stairs.png'))
    img = bpy.data.images.load(path); w, h = img.size; a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); a = a.reshape(h, w, 4)[:, :, :3]
    has = lambda c: int((np.abs(a - np.array(walk.COLOURS[c])).max(2) < .01).sum())
    for c in ('reached', 'step', 'margin', 'solid'): expect(has(c) > 300, f'{c}: {has(c)} pixels')
    expect(len(walk._levels(r, r._look.nodes.z, r._got)) == 2, f'two floors: {walk._levels(r, r._look.nodes.z, r._got)}')
    bpy.ops.wm.read_factory_settings(use_empty=True); door(); box('leaf', -.45, .45, .1, .15, 0, 2.1)
    path = walk.picture(go({'behind': (0, 2, 0)}), out('shut door.png'))
    img = bpy.data.images.load(path); w, h = img.size; a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); a = a.reshape(h, w, 4)[:, :, :3]
    expect(has('width') > 2000, f'the room behind a slab in the doorway is coloured for it: {has("width")} pixels')
    bpy.data.objects['leaf']['house'] = 'leaf'; r = go({'behind': (0, 2, 0)}); stopped(r.goals['behind'], 'door', 'leaf')
    path = walk.picture(r, out('marked door.png'))
    img = bpy.data.images.load(path); w, h = img.size; a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); a = a.reshape(h, w, 4)[:, :, :3]
    expect(has('door') > 2000, f'and in the colour of a shut door when the slab is one: {has("door")} pixels')


@case('a way blocked a floor below its goal has its cross on the floor where the walker stands')
def _():
    r = go(stairs(.6)); g = r.goals['top']; stopped(g, 'step'); expect(g.blocked[2] < .9 < g.point[2], f'{g.blocked} under {g.point}')
    img = bpy.data.images.load(walk.picture(r, out('two floors.png'))); w, h = img.size; a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); a = a.reshape(h, w, 4)[:, :, :3]
    red = np.abs(a - np.array((.85, 0, 0))).max(2) < .01
    expect(red[:, :w // 2].sum() > 60 and not red[:, w // 2:].any(), f'on the left panel, the ground: {red[:, :w // 2].sum()} and {red[:, w // 2:].sum()}')


@case('the check changes nothing in the scene')
def _():
    made, goals, start = cottage()
    def state(): return [(o.name, [list(r) for r in o.matrix_world], o.hide_render) for o in bpy.context.scene.objects], len(bpy.data.meshes), len(bpy.data.objects)
    bpy.context.view_layer.update(); before = state(); walk.picture(go(goals, start=start), out('shut.png')); expect(state() == before, 'the scene is not as it was')


main()
