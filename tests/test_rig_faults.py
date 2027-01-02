"""blender-character-animation: rig_check.check reports the faults a first rig has, each on a rig that has it, and is silent on rigs that are right."""
SECONDS = 105
import math, os, sys, tempfile
from harness import case, expect, flagged, main, use, reset, Skip
use('blender-modeling', 'blender-character-modeling', 'blender-character-animation')
import bpy
from mathutils import Vector, Quaternion
import build as b, figure as f, motion as m, rig_check as rc, rig_faults


KEPT = {}


def built(change=None, **kw):
    """A kit figure and its rig, the bones first changed by change(bones). Unchanged ones are built once and opened from a file after that."""
    key = tuple(sorted(kw.items()))
    if not change and key in KEPT:
        bpy.ops.wm.open_mainfile(filepath=KEPT[key][0]); body = KEPT[key][1]; body.mesh = bpy.data.objects[body.name]; return body, bpy.data.objects['rig']
    reset(); body = f.body(**(kw or dict(heads=6))); bones = dict(body.bones)
    if change: change(bones)
    rig = m.rig('rig', bones); m.bind_auto(body.mesh, rig)
    if not change:
        body.name = body.mesh.name; KEPT[key] = (os.path.join(tempfile.mkdtemp(), 'kit.blend'), body); bpy.ops.wm.save_as_mainfile(filepath=KEPT[key][0], copy=True)
    return body, rig


def only(got, *words): return [x for x in got if all(w in x for w in words)]


def put(rig, upper, lower, bend, way):
    """Move the joint between two bones so that the limb is bent by `bend` degrees, the joint standing off the straight line toward `way`."""
    def change(B):
        a, c = B[upper].head.copy(), B[lower].tail.copy(); d = (c - a).normalized(); w = Vector(way); w = (w - d * w.dot(d)).normalized()
        s = B[upper].length / (B[upper].length + B[lower].length); L = (c - a).length; lo, hi = 0.0, L
        for _ in range(50):
            h = (lo + hi) / 2; got = math.degrees(math.atan2(h, s * L) + math.atan2(h, (1 - s) * L)); lo, hi = (h, hi) if got < bend else (lo, h)
        k = a.lerp(c, s) + w * h; B[upper].tail = k; B[lower].head = k
    edit(rig, change)


def copy_roll(rig, named, against):
    """The cure of a roll line, word for word: select the named bones, then the other last, Armature, Bone Roll, Recalculate Roll, Active Bone."""
    bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.armature.select_all(action='DESELECT'); B = rig.data.edit_bones
    for n in (named, against): B[n].select = B[n].select_head = B[n].select_tail = True
    B.active = B[against]; bpy.ops.armature.calculate_roll(type='ACTIVE'); bpy.ops.object.mode_set(mode='OBJECT')


def move(bones, name, head=(0, 0, 0), tail=(0, 0, 0)):
    h, t, p = bones[name]; bones[name] = (h + Vector(head), t + Vector(tail), p)


def joint(bones, upper, lower, by):
    move(bones, upper, tail=by); move(bones, lower, head=by)


def edit(rig, change):
    bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT'); change(rig.data.edit_bones); bpy.ops.object.mode_set(mode='OBJECT')


def notes(rig, **kw): return rc.check(rig, quiet=True, **kw)


def said(rig, *words, **kw):
    got = notes(rig, **kw); expect(flagged(got, *words), f'no finding with {words}: {got}')
    return got


def silent(rig, what):
    got = notes(rig); expect(not got, f'{what}: {got}')


# ------------------------------------------------------------------ the four faults of the issue
@case('fault: a forearm rolled a quarter turn against its upper arm is reported, with the angle')
def _():
    body, rig = built()
    def turn(B): B['forearm.L'].roll += math.radians(90)
    edit(rig, turn); said(rig, 'bone roll', 'forearm.L is turned 90 degrees')


@case('fault: a knee drawn straight and an elbow drawn the wrong way are reported with the angle')
def _():
    def straight(B):
        a, c = B['thigh.L'][0], B['shin.L'][1]; k = B['shin.L'][0]; joint(B, 'thigh.L', 'shin.L', a.lerp(c, (k - a).length / (c - a).length) - k)
    def backward(B): joint(B, 'upper arm.L', 'forearm.L', (0, -.07, 0))
    _, rig = built(straight); said(rig, 'knee at shin.L is straight', 'degrees')
    _, rig = built(backward); got = said(rig, 'elbow at forearm.L is bent the wrong way')
    expect(not flagged(got, 'forearm.R'), f'the sound arm is named: {got}')


@case('fault: a bone beside its part, and a knee against the front of its leg, are reported')
def _():
    def beside(B): move(B, 'shin.L', head=(.1, 0, 0), tail=(.1, 0, 0))
    _, rig = built(beside); got = said(rig, 'outside the skin', 'shin.L'); expect(not any(x.severity == 'must fix' for x in only(got, 'outside the skin')), f'a bone outside is a must fix: {got}')
    _, rig = built(); rig.pose.bones['upper arm.L'].rotation_mode = 'XYZ'; rig.pose.bones['upper arm.L'].rotation_euler = (1.4, 0, 0); bpy.context.view_layer.update(); silent(rig, 'a sound rig in a pose: the skin is read at rest')
    def front(B): joint(B, 'thigh.L', 'shin.L', (0, -.045, 0))
    _, rig = built(front); said(rig, 'knee at shin.L sits', 'under its front')


@case('fault: names that do not mirror are reported in Mixamo\'s way of naming too, and a left name on the right side')
def _():
    _, rig = built()
    for bone in list(rig.data.bones):
        base, _, s = bone.name.partition('.')
        bone.name = 'mixamorig:' + {'L': 'Left', 'R': 'Right', '': ''}[s] + {'upper arm': 'Arm', 'forearm': 'ForeArm', 'thigh': 'UpLeg', 'shin': 'Leg'}.get(base, base.title())
    got = notes(rig); expect(not flagged(got, 'named as a pair') and not flagged(got, 'partner'), f'a sound Mixamo layout: {got}')
    roll_by(rig, ['mixamorig:LeftUpLeg'], 40); said(rig, 'differs between the sides', 'UpLeg', hand=True); roll_by(rig, ['mixamorig:LeftUpLeg'], -40)
    rig.data.bones['mixamorig:RightHand'].name = 'mixamorig:Hand2'
    said(rig, 'without a partner', 'mixamorig:LeftHand')
    _, rig = built()
    for a, c in (('upper arm.L', 'x'), ('upper arm.R', 'upper arm.L'), ('x', 'upper arm.R')): rig.data.bones[a].name = c
    said(rig, 'sitting on the other', 'upper arm.L')


# ------------------------------------------------------------------ one fault for each other check
@case('fault: a knee whose hinge lies between the side axes of the shin is reported, an elbow only for hand work')
def _():
    _, rig = built()
    def turn(B):
        for n in ('thigh.L', 'shin.L'): B[n].roll += math.radians(45)
    edit(rig, turn); said(rig, 'knee of shin.L folds')
    got = notes(rig); expect(not flagged(got, 'elbow'), f'an elbow is named without hand=True: {got}')
    said(rig, 'elbow of forearm.L folds', hand=True)


@case('fault: an elbow drawn bent out to the side is reported')
def _():
    def side(B):
        a, c = B['upper arm.L'][0], B['forearm.L'][1]; d = (c - a).normalized(); out = d.cross(Vector((0, -1, 0))).normalized()
        k = B['forearm.L'][0]; joint(B, 'upper arm.L', 'forearm.L', a.lerp(c, .5) + out * .05 - k)
    _, rig = built(side); said(rig, 'elbow at forearm.L', 'sideways at rest')


@case('fault: a clip that bends the elbow off its hinge is reported, one on the hinge is not')
def _():
    _, rig = built(); m.clip(rig, 'wave'); m.pose(rig, 'forearm.L', {1: (0, 0, 0), 9: (0, -50, 0)}); bpy.context.scene.frame_set(1)
    said(rig, 'elbow on the left bends', 'sideways')
    rig.data.pose_position = 'REST'; got = notes(rig); expect(not flagged(got, 'elbow'), f'a rig shown at rest is checked for its shape, not its clip: {got}'); rig.data.pose_position = 'POSE'
    _, rig = built(); m.clip(rig, 'kick'); shin = rig.pose.bones['shin.L']; shin.rotation_mode = 'XYZ'      # keyed by hand: motion.pose refuses such a knee
    for f_, a in ((1, 0), (9, .9)): shin.rotation_euler = (0, 0, a); shin.keyframe_insert('rotation_euler', frame=f_)
    bpy.context.scene.frame_set(1); said(rig, 'knee on the left')
    _, rig = built(); m.clip(rig, 'bend'); import joints; joints.bend_elbow(rig, 'L', {1: 10, 9: 90}); silent(rig, 'an elbow bent on its hinge')


@case('fault: weight on a control bone is reported')
def _():
    body, rig = built(lambda B: B.update(handle=(Vector((.5, 0, .5)), Vector((.5, 0, .7)), 'root')))
    rig.data.bones['handle'].use_deform = False; (body.mesh.vertex_groups.get('handle') or body.mesh.vertex_groups.new(name='handle')).add(range(40), .3, 'REPLACE')
    said(rig, 'control bones (handle)', '40 points')


@case('fault: a headband shared between two bones, and teeth that follow the neck, are reported')
def _():
    def parts(head):
        _, rig = built(); band = b.box('headband', (.2, .2, .04), at=(0, 0, rig.data.bones['head'].head_local.z + .05)); b.bake(band); head(band, rig); return rig
    def shared(o, rig):
        m.bind(o, rig, 'head'); o.vertex_groups['head'].add(range(len(o.data.vertices)), .6, 'REPLACE'); o.vertex_groups.new(name='neck').add(range(len(o.data.vertices)), .4, 'REPLACE')
    said(parts(shared), 'headband', 'says it is hard')
    def neck(o, rig): o.name = 'teeth'; m.bind(o, rig, 'neck')
    said(parts(neck), 'teeth', 'follow the neck')


@case('fault: a jaw bone that hangs from the neck is reported, one that hangs from the head is not')
def _():
    def jaw(parent): return lambda B: B.update(jaw=(B['head'][0].copy(), B['head'][0] + Vector((0, -.08, -.02)), parent))
    _, rig = built(jaw('neck')); said(rig, 'jaw bone jaw does not hang from the head')
    _, rig = built(jaw('head')); got = notes(rig); expect(not flagged(got, 'jaw'), f'{got}')


# ------------------------------------------------------------------ just under and just over each line, and each cure done as it is worded
def roll_by(rig, names, degrees):
    def change(B):
        for n in names: B[n].roll += math.radians(degrees)
    edit(rig, change)


@case('the roll line: 24 degrees is silent and 36 is said, 140 is a twist and 170 a bend the other way, and Recalculate Roll cures them')
def _():
    _, rig = built(); roll_by(rig, ['forearm.L'], 24); expect(not only(notes(rig), 'bone roll'), 'a roll of 24 degrees is reported')
    for degrees, words in ((36, 'forearm.L is turned'), (140, 'forearm.L is turned'), (170, 'forearm.L bends the opposite way')):
        _, rig = built(); roll_by(rig, ['forearm.L'], degrees); said(rig, words)
        copy_roll(rig, 'forearm.L', 'upper arm.L'); silent(rig, f'after the cure, {degrees}')


def across(rig, joint, off):
    """Set the roll of both bones of a left limb so that their X axis stands `off` degrees from the line the joint folds about (0: the cure)."""
    import joints; p = joints.person(rig); upper, lower = joints.BASE[joint]
    way = joints._flat(p.fold(joint, '.L'), p.rest(upper + '.L')); hinge = p.frame.inverted() @ p.rest(upper + '.L').cross(way)
    def change(B):
        for n in (p.bone[upper + '.L'], p.bone[lower + '.L']):
            y = (B[n].tail - B[n].head).normalized(); x = (hinge - y * hinge.dot(y)).normalized(); x.rotate(Quaternion(y, math.radians(off))); B[n].align_roll(x.cross(y))
    edit(rig, change)


@case('a chain that bends 20 degrees is held against itself too, and thumb bones, which are turned on purpose, are not')
def _():
    _, rig = built(); put(rig, 'upper arm.L', 'forearm.L', 20, (0, 1, 0)); roll_by(rig, ['forearm.L'], 90); said(rig, 'forearm.L is turned')
    def thumb(B):
        a = B['hand.L'].tail.copy(); d = (a - B['hand.L'].head).normalized(); last = B['hand.L']
        for k, n in enumerate(('thumb.01.L', 'thumb.02.L')):
            e = B.new(n); e.head = a + d * .03 * k; e.tail = a + d * .03 * (k + 1); e.parent = last; e.roll = math.radians(90 * k); last = e
    _, rig = built(); edit(rig, thumb); got = only(notes(rig), 'thumb.02.L', 'turned'); expect(not got, f'{got}')


@case('the hinge line: a knee 27 degrees off is silent and 33 is said, an elbow 32 and 38 with hand=True, and X across the joint cures both')
def _():
    _, rig = built()
    for joint, bone, under, over in (('knee', 'shin.L', 27, 33), ('elbow', 'forearm.L', 32, 38)):
        across(rig, joint, under); got = only(notes(rig, hand=True), f'{joint} of {bone}'); expect(not got, f'{under} degrees: {got}')
        across(rig, joint, over); said(rig, f'{joint} of {bone} folds', hand=True)
        across(rig, joint, 0); got = only(notes(rig, hand=True), f'of {bone} folds'); expect(not got, f'after the cure: {got}')
        across(rig, joint, 90); got = only(notes(rig, hand=True), f'of {bone} folds'); expect(not got, f'Z across the joint does as well as X: {got}')


@case('the bend lines: straight under 1 degree, backward over 2, sideways over 5, for both joints, and moving the joint as told cures them')
def _():
    _, rig = built()
    for upper, lower, joint, right in (('thigh.L', 'shin.L', 'knee', (0, -1, 0)), ('upper arm.L', 'forearm.L', 'elbow', (0, 1, 0))):
        wrong = tuple(-x for x in right); out = (1, 0, 0)
        def lines(): return only(notes(rig), f'the {joint} at {lower} is ')
        for bend, way, word in ((.6, right, 'straight'), (1.5, right, None), (1.6, wrong, None), (3, wrong, 'wrong way'), (3.5, out, None), (8, out, 'sideways')):
            put(rig, upper, lower, bend, way); got = lines()
            expect(only(got, word) if word else not got, f'{joint} bent {bend} toward {way}: {got}')
            if word:                                          # the cure as it is worded: which way the joint is to go is read from the line
                told = got[0][got[0].index(' Else ' if word == 'straight' else 'Move the joint'):]; y = -1 if 'forward' in told else 1
                put(rig, upper, lower, 6, (0, y, 0)); got = lines(); expect(not got, f'{joint} after the cure for {word}: {got}')


def boxes(*parts, weights=None):
    """A mesh of boxes (x from, x to, thickness across), every point weighted as `weights` says."""
    o = None
    for a, c, t in parts:
        x = b.box('part', (c - a, t, t), at=((a + c) / 2, 0, 0)); b.bake(x)
        if o: bpy.context.view_layer.objects.active = o; o.select_set(True); x.select_set(True); bpy.ops.object.join()
        else: o = x
    for n, w in (weights or {}).items(): (o.vertex_groups.get(n) or o.vertex_groups.new(name=n)).add(range(len(o.data.vertices)), w, 'REPLACE')
    return o


@case('the inside line: a bone with 6 tenths of it in the skin is silent and with half is said; a hair outside a face is outside; an open box holds no point')
def _():
    def probe(gap_from, gap_to, y=0.0):
        reset(); rig = m.rig('thing', {'a': ((0, y, 0), (1, y, 0), None)})
        o = boxes((0, gap_from, .2), (gap_to, 1, .2), weights={'a': .8}); o.modifiers.new('Armature', 'ARMATURE').object = rig
        return only(rc.check(rig, [o], quiet=True), 'outside the skin')
    expect(not probe(.3, .7), 'six tenths inside is reported'); expect(probe(.2, .7), 'half inside is silent')
    expect(not probe(.5, .5, .1025), 'a bone a quarter of a hundredth of the size off a face is reported'); expect(probe(.5, .5, .115), 'a bone 1.5 hundredths off a face is silent')
    o = boxes((0, 1, 1)); import bmesh
    tree = lambda: rig_faults.BVHTree.FromPolygons([v.co.copy() for v in o.data.vertices], [list(p.vertices) for p in o.data.polygons])
    at = o.data.vertices[0].co * 0 + sum((v.co for v in o.data.vertices), Vector()) / len(o.data.vertices)
    expect(rig_faults._in(tree(), at, 0), 'the middle of a closed box is not in it')
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[max(bm.faces, key=lambda f_: f_.calc_center_median().z)], context='FACES'); bm.to_mesh(o.data); bm.free()
    expect(not rig_faults._in(tree(), at + Vector((0, 0, .4)), 0), 'a point just under the mouth of a box with no lid is taken as inside')


@case('the part line: a bone that holds a few stray points of a mesh has no part there, one that holds a fifth of those it moves has')
def _():
    def probe(held):
        reset(); rig = m.rig('thing', {'a': ((0, 0, 0), (1, 0, 0), None), 'spur': ((0, .5, 0), (1, .5, 0), 'a')})
        o = b.tube('t', [(0, 0, 0), (1, 0, 0)], [.1, .1], 20); b.bake(o); n = len(o.data.vertices)
        for name, w in (('a', .8), ('spur', .2)): o.vertex_groups.new(name=name).add(range(n), w, 'REPLACE')
        o.vertex_groups['spur'].add(range(int(n * held)), .6, 'REPLACE'); o.modifiers.new('Armature', 'ARMATURE').object = rig
        return only(rc.check(rig, [o], quiet=True), 'spur (')
    expect(not probe(.08), 'a bone with stray points is reported'); expect(probe(.3), 'a bone outside what it holds is silent')


@case('the depth line: a knee at an eighth of the limb from its front is silent, at a ninth it is said, and moving it to the middle cures it')
def _():
    _, rig = built(); p = rc.skins(rig)[0]; tree = rig_faults._skin(rig, [p])[0]; at = rig.data.bones['shin.L'].head_local.copy()
    front = tree.ray_cast(at, Vector((0, -1, 0)))[3]; back = tree.ray_cast(at, Vector((0, 1, 0)))[3]
    def to(share):
        def change(B): k = at + Vector((0, share * (front + back) - front, 0)); B['thigh.L'].tail = k; B['shin.L'].head = k
        edit(rig, change)
    to(.135); expect(not only(notes(rig), 'sits'), 'an eighth and more is reported'); to(.112); said(rig, 'knee at shin.L sits', 'under its front')
    to(-.15); said(rig, 'knee at shin.L lies outside the leg, in front of it'); expect(only(notes(rig), 'lies outside the leg') and not any(x.severity == 'must fix' for x in only(notes(rig), 'lies outside')), 'a joint outside is a must fix')
    to(.5); silent(rig, 'after the cure')


@case('the side line: 2 hundredths of the height over the middle is silent, 4 is said; swapping the two names cures it; one line says it')
def _():
    _, rig = built()
    def tuft(x):
        def change(B):
            for n, at in (('tuft.L', x), ('tuft.R', -.2)):
                e = B.get(n) or B.new(n); e.head = (at, 0, 1.45); e.tail = (at, 0, 1.55); e.parent = B['head']
        edit(rig, change)
    tuft(-.032); expect(not only(notes(rig), 'sitting on the other'), 'a tuft 2 hundredths over is reported'); tuft(-.064); said(rig, 'sitting on the other', 'tuft.L')
    tuft(.1); _, rig = built()
    for a, c in (('forearm.L', 'x'), ('forearm.R', 'forearm.L'), ('x', 'forearm.R')): rig.data.bones[a].name = c
    got = said(rig, 'sitting on the other'); expect(len(got) == 1, f'more than the names is said: {got}')
    for a, c in (('forearm.L', 'x'), ('forearm.R', 'forearm.L'), ('x', 'forearm.R')): rig.data.bones[a].name = c
    silent(rig, 'after the names are swapped back')


@case('a side is read wherever a name writes it, and not out of a word')
def _():
    for name, side in (('arm.L', '.L'), ('arm_r', '.R'), ('L_arm', '.L'), ('Left arm', '.L'), ('arm Right', '.R'), ('arm-L', '.L'), ('J_Bip_L_UpperArm', '.L'), ('Bip01 R Thigh', '.R'),
                       ('mixamorig:LeftArm', '.L'), ('DEF-thigh.R.001', '.R'), ('leftover strap', ''), ('Lamp', ''), ('spine', ''), ('shin.L.ik', '.L'), ('r_hoof.L', '.L'), ('f_toe.R', '.R')):
        expect(rc._side(name) == side, f'{name!r} reads as {rc._side(name)!r}, not {side!r}')


@case('a mirrored object is asked too, and the parts parented to a bone')
def _():
    reset(); rig = m.rig('thing', {'root': ((0, 0, -1), (0, 0, -.5), None), 'arm.L': ((.5, 0, 0), (1.5, 0, 0), 'root'), 'arm.R': ((-.5, .6, 0), (-1.5, .6, 0), 'root')})
    o = boxes((.5, 1.5, .2), weights={'arm.L': .8}); o.vertex_groups.new(name='arm.R'); mod = o.modifiers.new('Mirror', 'MIRROR'); mod.use_mirror_merge = False
    o.data.transform(__import__('mathutils').Matrix.Translation(o.location)); o.location = (0, 0, 0); o.modifiers.new('Armature', 'ARMATURE').object = rig
    got = only(rc.check(rig, [o], quiet=True), 'outside the skin'); expect(got and 'arm.R' in got[0] and 'arm.L' not in got[0], f'the mirrored side: {got}')
    _, rig = built(); band = b.box('crown', (.2, .2, .04), at=(0, 0, 1.5)); b.bake(band); w = band.matrix_world.copy(); band.parent = rig; band.parent_type = 'BONE'; band.parent_bone = 'head'; bpy.context.view_layer.update(); band.matrix_world = w
    expect(band in rig_faults._meshes(rig, None), 'a part parented to a bone is not looked at')
    got = notes(rig); expect(not only(got, 'outside'), f'{got}')


@case('the size line: a part a third of the figure high is taken for hard by its name, a larger one is not, and binding it whole cures it')
def _():
    for size, want in ((.52, True), (.60, False)):
        _, rig = built(); o = b.box('helmet', (.2, .2, size), at=(0, 0, 1.3)); b.bake(o); m.bind(o, rig, 'head')
        o.vertex_groups['head'].add(range(len(o.data.vertices)), .6, 'REPLACE'); o.vertex_groups.new(name='neck').add(range(len(o.data.vertices)), .4, 'REPLACE')
        got = only(notes(rig), 'helmet:', 'hard'); expect(bool(got) == want, f'{size}: {got}')
        if want:
            o.vertex_groups.clear(); [o.modifiers.remove(x) for x in list(o.modifiers)]; m.bind(o, rig, 'head'); silent(rig, 'after the cure')


@case('the cures of the weight, jaw and neck lines, done as worded, end them')
def _():
    body, rig = built(lambda B: B.update(handle=(Vector((.5, 0, .5)), Vector((.5, 0, .7)), 'root'), jaw=(B['head'][0].copy(), B['head'][0] + Vector((0, -.08, -.02)), 'neck')))
    rig.data.bones['handle'].use_deform = False; g = body.mesh.vertex_groups.get('handle') or body.mesh.vertex_groups.new(name='handle'); g.add(range(40), .3, 'REPLACE')
    body.mesh.vertex_groups.get('jaw') and body.mesh.vertex_groups.remove(body.mesh.vertex_groups['jaw'])
    rig.pose.bones['jaw'].constraints.new('COPY_ROTATION'); expect(not only(notes(rig), 'jaw'), 'a jaw that a constraint moves is reported'); rig.pose.bones['jaw'].constraints.remove(rig.pose.bones['jaw'].constraints[0])
    said(rig, 'jaw does not hang'); said(rig, 'control bones')
    body.mesh.vertex_groups.remove(g); edit(rig, lambda B: setattr(B['jaw'], 'parent', B['head'])); got = notes(rig); expect(not only(got, 'jaw') and not only(got, 'control'), f'{got}')


@case('a rig moved and turned as an object reads the same, and one wrong foot does not turn the figure round')
def _():
    _, rig = built(); rig.location = (3, 2, 0); rig.rotation_euler.z = math.radians(90); bpy.context.view_layer.update(); silent(rig, 'moved and turned')
    roll_by(rig, ['forearm.L'], 90); said(rig, 'forearm.L is turned'); roll_by(rig, ['forearm.L'], -90)
    def foot(B): B['foot.L'].tail = B['foot.L'].head + Vector((0, .12, -.05))
    edit(rig, foot); got = notes(rig); expect(not only(got, 'wrong way'), f'one foot drawn backward turns the knees: {got}')
    _, rig = built(); rig.rotation_euler.z = math.radians(90); bpy.context.view_layer.update(); edit(rig, lambda B: (setattr(B['thigh.L'], 'tail', B['thigh.L'].tail + Vector((0, -.045, 0))), setattr(B['shin.L'], 'head', B['thigh.L'].tail)))
    said(rig, 'knee at shin.L sits', 'under its front')


@case('the pose you set by hand is still there after the check, and a straight limb under IK is said once, by the IK line')
def _():
    _, rig = built(); m.clip(rig, 'wave'); m.pose(rig, 'upper arm.L', {1: (0, 0, 0), 9: (0, -30, 0)}); keyed = sorted({c.data_path.split('"')[1] for c in m.of(rig) if c.data_path.startswith('pose.bones') and 'rotation' in c.data_path})
    import joints; bpy.context.scene.frame_set(1); bone = rig.pose.bones[keyed[0]]; bpy.context.view_layer.update()
    def posed():
        if bone.rotation_mode == 'QUATERNION': bone.rotation_quaternion = (.9, .1, .3, 0); return lambda: bone.rotation_quaternion.copy()
        bone.rotation_euler = (.3, .2, .1); return lambda: Vector(bone.rotation_euler)
    for name, ask in (('rig_check', lambda: notes(rig)), ('joints.check', lambda: joints.check(rig, quiet=True))):
        now = posed(); was = Vector(now()); ask(); expect((Vector(now()) - was).length < 1e-5, f'{name} lost a pose set by hand and not keyed yet')
    _, rig = built(); put(rig, 'thigh.L', 'shin.L', .6, (0, -1, 0)); c = rig.pose.bones['shin.L'].constraints.new('IK'); c.chain_count = 2
    got = notes(rig); expect(len(only(got, 'straight')) == 1, f'{got}')


@case('where it did not look it says so: Edit Mode, a copy without the faults module, and a rig that is not read as a person')
def _():
    _, rig = built(); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT'); said(rig, 'Edit Mode', 'not checked'); bpy.ops.object.mode_set(mode='OBJECT')
    was = sys.modules['rig_faults']; sys.modules['rig_faults'] = None
    try: said(rig, 'was not checked here')
    finally: sys.modules['rig_faults'] = was
    for n in ('thigh.L', 'thigh.R'): rig.data.bones[n].name = 'Oberschenkel' + n[-2:]
    said(rig, 'not looked at', 'has no bone that reads as leg.L')


# ------------------------------------------------------------------ rigs that are right
@case('the kit\'s infant, elder and chibi are silent, with twist bones and in a mirrored object too')
def _():
    for kw in (dict(age='infant'), dict(age='elder'), dict(heads=2.5)):      # the other ages were run by hand (pull request of #158): each build costs five seconds
        _, rig = built(**kw); silent(rig, kw)
    body, rig = built(); m.twist(rig, 'forearm.L'); m.twist(rig, 'forearm.R'); silent(rig, 'with twist bones')
    body.mesh.scale.x = -1; bpy.context.view_layer.update(); got = notes(rig); expect(not flagged(got, 'outside the skin') and not flagged(got, 'sits') and not flagged(got, 'hard'), f'a mirrored object: {got}')


@case('a cape, an open sheet, is silent, and a sheet mesh does not hide a bone that is beside the body')
def _():
    def cape(B):
        z = B['chest'][1].z; B['cape.1'] = (Vector((0, .16, z - .05)), Vector((0, .2, z - .45)), 'chest'); B['cape.2'] = (Vector((0, .2, z - .45)), Vector((0, .24, z - .9)), 'cape.1')
    reset(); body = f.body(heads=6); bones = dict(body.bones); cape(bones); rig = m.rig('rig', bones); m.bind_auto(body.mesh, rig, list(body.bones)[1:]); top = bones['cape.1'][0].z
    sheet = b.add('cape', [(x, .16 + .08 * t, top - .85 * t) for t in [i / 12 for i in range(13)] for x in (-.25, -.12, 0, .12, .25)],
                  [(i * 5 + j, i * 5 + j + 1, (i + 1) * 5 + j + 1, (i + 1) * 5 + j) for i in range(12) for j in range(4)])
    m.bind_chain(sheet, rig, ['cape.1', 'cape.2']); silent(rig, 'a body with a cape')


@case('a door and an animal on four legs, a small one, get no fault, and what was not looked at is printed: a hard part may turn about a point beside it, and an animal has no knee of a person')
def _():
    reset(); rig = m.rig('door', {'frame': ((-.6, 0, 0), (-.6, 0, .3), None), 'leaf': ((-.6, 0, 0), (-.6, 0, 1), 'frame')})
    for name, size, at, bone in (('post', (.08, .1, 2.1), (-.72, 0, 1.05), 'frame'), ('leaf', (.9, .05, 2), (-.08, 0, 1), 'leaf')):
        o = b.box(name, size, at=at); b.bake(o); m.bind(o, rig, bone)
    silent(rig, 'a door hinged 7 cm beside its leaf')
    reset(); bones = {'hips': ((0, .35, .7), (0, 0, .7), None), 'spine': ((0, 0, .7), (0, -.35, .72), 'hips')}
    for s, x in (('L', .14), ('R', -.14)):
        bones[f'forearm.{s}'] = ((x, -.3, .65), (x, -.35, .35), 'spine'); bones[f'shin.{s}'] = ((x, .3, .65), (x, .36, .35), 'hips')
    rig = m.rig('dog', bones); trunk = b.tube('trunk', [(0, .45, .7), (0, -.45, .72)], [.2, .2], 16); m.bind_chain(trunk, rig, ['hips', 'spine'])
    for n in [n for n in bones if '.' in n]: o = b.tube(n, [bones[n][0], bones[n][1]], [.06, .04], 12); m.bind(o, rig, n)
    import contextlib, io; out = io.StringIO()
    with contextlib.redirect_stdout(out): got = rc.check(rig)
    expect(not got and 'not looked at' in out.getvalue(), f'four legs: {got} {out.getvalue()}')


@case('Rigify\'s human metarig, where Blender has the add-on, is silent')
def _():
    import addon_utils
    reset(); addon_utils.enable('rigify', default_set=True)
    if 'armature_human_metarig_add' not in dir(bpy.ops.object): raise Skip('needs the Rigify add-on')
    bpy.ops.object.armature_human_metarig_add()
    got = rc.check(bpy.context.object, meshes=[], quiet=True); expect(not got, f'the metarig: {got}')
    for name in ('horse', 'cat'):
        reset(); addon_utils.enable('rigify', default_set=True); getattr(bpy.ops.object, f'armature_{name}_metarig_add')()
        got = rc.check(bpy.context.object, meshes=[], quiet=True); bad = [x for x in got if x.severity != 'note']; expect(not bad, f'the {name} metarig: {bad}')


main()
