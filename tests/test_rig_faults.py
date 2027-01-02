"""blender-character-animation: rig_check.check reports the faults a first rig has, each on a rig that has it, and is silent on rigs that are right."""
SECONDS = 110
import math
from harness import case, expect, flagged, main, use, reset, Skip
use('blender-modeling', 'blender-character-modeling', 'blender-character-animation')
import bpy
from mathutils import Vector
import build as b, figure as f, motion as m, rig_check as rc, rig_faults


def built(change=None, names=None, **kw):
    """A kit figure and its rig, the bones first changed by change(bones)."""
    reset(); body = f.body(**(kw or dict(heads=6))); bones = dict(body.bones)
    if change: change(bones)
    rig = m.rig('rig', bones); m.bind_auto(body.mesh, rig)
    return body, rig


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
    _, rig = built(beside); said(rig, 'outside the skin', 'shin.L')
    def front(B): joint(B, 'thigh.L', 'shin.L', (0, -.045, 0))
    _, rig = built(front); said(rig, 'knee at shin.L sits', 'under its front')


@case('fault: names that do not mirror are reported in Mixamo\'s way of naming too, and a left name on the right side')
def _():
    _, rig = built()
    for bone in list(rig.data.bones):
        base, _, s = bone.name.partition('.')
        bone.name = 'mixamorig:' + {'L': 'Left', 'R': 'Right', '': ''}[s] + {'upper arm': 'Arm', 'forearm': 'ForeArm', 'thigh': 'UpLeg', 'shin': 'Leg'}.get(base, base.title())
    got = notes(rig); expect(not flagged(got, 'named as a pair') and not flagged(got, 'partner'), f'a sound Mixamo layout: {got}')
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


@case('a door and an animal on four legs are silent: a hard part may turn about a point beside it, and an animal has no knee of a person')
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
    silent(rig, 'four legs')


@case('Rigify\'s human metarig, where Blender has the add-on, is silent')
def _():
    import addon_utils
    reset(); addon_utils.enable('rigify', default_set=True)
    if 'armature_human_metarig_add' not in dir(bpy.ops.object): raise Skip('needs the Rigify add-on')
    bpy.ops.object.armature_human_metarig_add()
    got = rc.check(bpy.context.object, meshes=[], quiet=True); expect(not got, f'the metarig: {got}')


main()
