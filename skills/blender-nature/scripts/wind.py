"""Wind that loops without a seam: the trunk bends, limbs swing out of step with each other, leaves flutter. Wood and leaves read the same
formula from the same attributes, so a leaf stays on its twig.

    import wind
    wind.blow(t, strength=.5, loop=96)                                     # a Tree from tree.py; loop in frames, starting at frame 1
    wind.blow([grass, poppy], strength=.5, loop=96, toward=(1, .3))        # objects from flora.py, or any object

Every layer makes a whole number of swings in the loop. A tall thin tree is slow and a small one quick, as in nature: the natural rhythm goes
with trunk / height^2. There are no keyframes: the modifier reads the frame, so render frames 1 to loop."""
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'wind.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import tree
from tree import set_input

SETTINGS = (('Loop', 'INT', 96), ('Height', 'FLOAT', 10.0), ('Trunk swings', 'INT', 1), ('Limb swings', 'INT', 2), ('Leaf swings', 'INT', 6), ('Lean', 'FLOAT', .01), ('Trunk', 'FLOAT', .01), ('Limb', 'FLOAT', .03), ('Leaf', 'FLOAT', .2), ('Toward', 'VECTOR', (1, 0, 0)), ('Stands', 'VECTOR', (0, 1, 0)))


def _group():
    """Moves points by: trunk (grows with height squared) + limb (grows with the way out along it) and, for sprays, turns each a little."""
    ng = bpy.data.node_groups.get('nature_wind')
    if ng: return ng
    ng = bpy.data.node_groups.new('nature_wind', 'GeometryNodeTree'); ng.is_modifier = True; ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    for n, k, d in SETTINGS: ng.interface.new_socket(n, in_out='INPUT', socket_type={'INT': 'NodeSocketInt', 'FLOAT': 'NodeSocketFloat', 'VECTOR': 'NodeSocketVector'}[k]).default_value = d
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry'); N, L = ng.nodes, ng.links; a, b = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
    def put(s, v): L.new(v, s) if isinstance(v, bpy.types.NodeSocket) else setattr(s, 'default_value', v)
    def m(op, x, y=0.0):
        n = N.new('ShaderNodeMath'); n.operation = op; put(n.inputs[0], x); put(n.inputs[1], y); return n.outputs[0]
    def v(op, x, y=None, scale=None):
        n = N.new('ShaderNodeVectorMath'); n.operation = op; put(n.inputs[0], x)
        if y is not None: put(n.inputs[1], y)
        if scale is not None: put(n.inputs['Scale'], scale)
        return n.outputs['Value'] if op == 'LENGTH' else n.outputs[0]
    def attr(name, kind='FLOAT'): n = N.new('GeometryNodeInputNamedAttribute'); n.data_type = kind; n.inputs['Name'].default_value = name; return n
    turn = m('MULTIPLY', m('DIVIDE', m('SUBTRACT', N.new('GeometryNodeInputSceneTime').outputs['Frame'], 1.0), a.outputs['Loop']), 2 * math.pi); swing = lambda k, ph: m('SINE', m('ADD', m('MULTIPLY', turn, a.outputs[k]), ph))
    pos = N.new('GeometryNodeInputPosition').outputs[0]; sep = N.new('ShaderNodeSeparateXYZ'); L.new(pos, sep.inputs[0]); h = m('MAXIMUM', m('DIVIDE', sep.outputs[2], a.outputs['Height']), 0.0); bend = m('MULTIPLY', m('MULTIPLY', h, h), a.outputs['Height'])
    me = N.new('GeometryNodeObjectInfo'); L.new(N.new('GeometryNodeSelfObject').outputs[0], me.inputs['Object']); back = N.new('FunctionNodeInvertMatrix'); L.new(me.outputs['Transform'], back.inputs[0]); own = N.new('FunctionNodeTransformDirection'); L.new(a.outputs['Toward'], own.inputs['Direction']); L.new(back.outputs[0], own.inputs['Transform'])
    along = v('NORMALIZE', own.outputs[0]);                                                      # one direction in the world, however the object is turned or mirrored
    cross = N.new('ShaderNodeVectorMath'); cross.operation = 'CROSS_PRODUCT'; L.new(along, cross.inputs[0]); cross.inputs[1].default_value = (0, 0, 1); cross = cross.outputs[0]
    push = m('ADD', a.outputs['Lean'], m('MULTIPLY', a.outputs['Trunk'], m('ADD', swing('Trunk swings', 0.0), m('MULTIPLY', swing('Limb swings', 1.3), .25)))); drift = m('MULTIPLY', m('MULTIPLY', a.outputs['Trunk'], .4), swing('Trunk swings', 1.571))
    move = v('ADD', v('SCALE', along, scale=m('MULTIPLY', bend, push)), v('SCALE', cross, scale=m('MULTIPLY', bend, drift))); drop = N.new('ShaderNodeCombineXYZ'); L.new(m('MULTIPLY', m('MULTIPLY', bend, h), m('MULTIPLY', m('MULTIPLY', push, push), -.67)), drop.inputs[2]); move = v('ADD', move, drop.outputs[0])
    limb = m('MULTIPLY', attr('limb').outputs['Attribute'], 2 * math.pi); reach = attr('reach').outputs['Attribute']; much = m('MULTIPLY', a.outputs['Limb'], m('DIVIDE', m('MULTIPLY', reach, reach), m('ADD', reach, 1.0))); late = m('SUBTRACT', limb, m('MULTIPLY', reach, .35))
    side = N.new('ShaderNodeCombineXYZ'); L.new(m('MULTIPLY', m('MULTIPLY', much, .45), swing('Limb swings', m('ADD', late, 1.1))), side.inputs[2]); move = v('ADD', move, v('ADD', v('SCALE', along, scale=m('MULTIPLY', much, swing('Limb swings', late))), side.outputs[0]))
    flap = m('MULTIPLY', a.outputs['Leaf'], m('ADD', m('MULTIPLY', swing('Leaf swings', limb), .5), .5)); move = v('ADD', move, v('SCALE', attr('give', 'FLOAT_VECTOR').outputs['Attribute'], scale=flap))      # leaves of a climber: only outward, away from the wall
    sp = N.new('GeometryNodeSetPosition'); L.new(a.outputs['Geometry'], sp.inputs['Geometry']); L.new(move, sp.inputs['Offset'])
    # sprays: each is turned a little further toward the wind, from the way it points now (Stands: +Y for a twig, +Z for a tuft). Only where the points carry a turn
    own = N.new('FunctionNodeRandomValue'); own.data_type = 'FLOAT'; ph = m('MULTIPLY', next(o for o in own.outputs if o.enabled and o.type == 'VALUE'), 2 * math.pi); q = attr('turn', 'QUATERNION'); way = N.new('FunctionNodeRotateVector'); L.new(a.outputs['Stands'], way.inputs['Vector']); L.new(q.outputs['Attribute'], way.inputs['Rotation']); over = N.new('ShaderNodeVectorMath'); over.operation = 'CROSS_PRODUCT'; L.new(way.outputs[0], over.inputs[0]); L.new(along, over.inputs[1])
    ax = N.new('FunctionNodeAxisAngleToRotation'); L.new(v('ADD', over.outputs[0], v('SCALE', along, scale=m('MULTIPLY', m('SINE', ph), .6))), ax.inputs['Axis']); L.new(m('MULTIPLY', a.outputs['Leaf'], m('ADD', m('ADD', m('MULTIPLY', swing('Leaf swings', ph), .6), m('MULTIPLY', swing('Limb swings', m('MULTIPLY', ph, 3.0)), .4)), .35)), ax.inputs['Angle'])
    rot = N.new('FunctionNodeRotateRotation'); rot.rotation_space = 'GLOBAL'; L.new(q.outputs['Attribute'], rot.inputs['Rotation']); L.new(ax.outputs[0], rot.inputs['Rotate By'])
    keep = N.new('GeometryNodeStoreNamedAttribute'); keep.data_type = 'QUATERNION'; keep.domain = 'POINT'; keep.inputs['Name'].default_value = 'turn'; L.new(sp.outputs[0], keep.inputs['Geometry']); L.new(q.outputs['Exists'], keep.inputs['Selection']); L.new(rot.outputs[0], keep.inputs['Value']); L.new(keep.outputs[0], b.inputs[0]); return ng


def rhythm(height, trunk, bare=False):
    """Swings per second of a tree: 150 x trunk / height^2 (metres), kept between .12 and 1. A bare tree swings 1.18 times as fast."""
    return min(1.0, max(.12, 150 * trunk / height ** 2)) * (1.18 if bare else 1)


def blow(what, strength=.5, loop=96, toward=(1, .25), height=None, swings=None):
    """Wind on a Tree, on objects, or on a list of both. strength: .2 a breath, .5 a breeze, 1 a strong wind. loop: frames to one round. toward: where it blows to, in the world.
    swings: (trunk, limb, leaf) in one round, else worked out from the size of the tree and the frame rate. A tree
    is taken whole when its wood is given, so this also works in a file that was opened again. -> the swings used (a list of them for a list)"""
    if strength < 0 or loop < 8: raise ValueError('strength must be 0 or more, and a loop at least 8 frames long')
    if int(loop) != loop: raise ValueError(f'loop={loop}: a whole number of frames')
    if math.hypot(*toward[:2]) < 1e-6: raise ValueError('toward=(0, 0) is no direction')
    r = bpy.context.scene.render; sec = loop / (r.fps / r.fps_base); many = isinstance(what, (list, tuple, set)); used = []; todo = []
    for x in what if many else [what]:                                                        # the wood of a tree stands for the whole tree; its leaves alone too
        if not hasattr(x, 'wood') and (x.get('nature') == 'wood' or x.parent and x.parent.get('nature') == 'wood'): x = tree.of(x if x.get('nature') == 'wood' else x.parent)
        if hasattr(x, 'wood') and any(hasattr(y, 'wood') and y.wood == x.wood for y in todo): continue
        todo.append(x)
    for x, o in [(x, o) for x in todo for o in (x.objects if hasattr(x, 'wood') else [x])]:
        is_tree = hasattr(x, 'wood')
        kind = o.get('nature'); own = o.data.attributes.get('turn') is not None
        if is_tree: H = x.spec['height']; f = rhythm(H, x.spec['trunk'], not x.leaves or x.leaves.get('nature') == 'twigs')
        else: H = height or max(.02, max((c[2] for c in o.bound_box), default=1)); f = .8 if H < 3 else rhythm(H, H * .03)
        n = swings or (max(1, round(f * sec)), max(1, round(f * 1.9 * sec)), max(2, round(min(3.0, 1.6 + f) * sec))); n = tuple(int(x) for x in n); ground = kind == 'cover'; m = o.modifiers.get('wind') or o.modifiers.new('wind', 'NODES'); m.node_group = _group()
        a = strength * (.045 if is_tree else .22); values = dict(zip([s[0] for s in SETTINGS], (loop, H, *n, 0.0 if ground else a * .8, 0.0 if ground else a, 0.0 if ground else strength * .07, strength * (.45 if not ground else .38), (*toward[:2], 0.0), (0, 0, 1) if ground else (0, 1, 0))))
        if kind == 'ivy': values.update(dict.fromkeys(('Lean', 'Trunk', 'Limb'), 0.0))                      # it is held by its wall: only the leaves move
        for k, val in values.items(): set_input(m, k, val)
        if own and 'place' in o.modifiers: o.modifiers.move(o.modifiers.find('wind'), 0)                     # the points move first, then the sprays are put on them
        if o is x or o == x.objects[0]: used.append(n)
    return used if many else used[0]
