"""blender-character-animation: what the second review of rig_check's rig faults found, each on a rig that has it, with the cure done as worded."""
SECONDS = 45
import math, sys
from harness import case, expect, main, use, reset
use('blender-modeling', 'blender-character-modeling', 'blender-character-animation')
import bpy
from mathutils import Vector
import build as b, motion as m, rig_check as rc
from rig_kit import built, only, put, copy_roll, joint, edit, notes, said, silent, roll_by, across, shift, swap_all, skirt


# ------------------------------------------------------------------ the second review
@case('a trunk bone out of the body and a chibi or a tall figure with an ankle behind its leg are reported: a person\'s bones are always asked')
def _():
    _, rig = built(); shift(rig, ['spine'], (0, .3, 0)); said(rig, 'outside the skin', 'spine')
    for heads in (2.5, 7.5):
        _, rig = built(heads=heads); edit(rig, lambda B: (setattr(B['shin.L'], 'tail', B['shin.L'].tail + Vector((0, .12, 0))), setattr(B['foot.L'], 'head', B['shin.L'].tail)))
        said(rig, 'ankle at foot.L')


@case('a rig with IK is not stepped through its clip: what was moved and not keyed stays, and a note says who looks at the clip')
def _():
    _, rig = built(); m.clip(rig, 'wave'); m.pose(rig, 'upper arm.L', {1: (0, 0, 0), 9: (0, -30, 0)}); sc = bpy.context.scene
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); target = bpy.data.objects.new('target', None)
    for o in (cam, target): sc.collection.objects.link(o); o.location = (0, 0, 1); o.keyframe_insert('location', frame=1)
    c = rig.pose.bones['forearm.R'].constraints.new('IK'); c.target = target; c.chain_count = 2; sc.frame_set(1)
    for o in (cam, target): o.location = (3, -4, 2)
    said(rig, 'clip was not looked at', 'joints.check')
    for o in (cam, target): expect((o.location - Vector((3, -4, 2))).length < 1e-5, f'the check put {o.name} back on its key')


@case('all left and right names swapped is one line, no weights line beside it, and swapping them all ends it')
def _():
    def wrong(B):
        for n in [n for n in B if n.endswith('.L')]:
            a, c = B.pop(n), B.pop(n[:-1] + 'R'); B[n] = (c[0], c[1], c[2] and c[2].replace('.R', '.L')); B[n[:-1] + 'R'] = (a[0], a[1], a[2] and a[2].replace('.L', '.R'))
    for how in ('renamed', 'typed wrong and then bound'):
        if how == 'renamed': _, rig = built(); swap_all(rig, [b_.name for b_ in rig.data.bones if b_.name[-2:] in ('.L', '.R')])
        else: _, rig = built(wrong)
        got = said(rig, 'all left and right names are swapped', 'every bone'); expect(not only(got, 'leaked') and not only(got, 'opposite side'), f'{how}: {got}')
        swap_all(rig, [b_.name for b_ in rig.data.bones if b_.name[-2:] in ('.L', '.R')]); silent(rig, f'{how}, after the cure')
    _, rig = built(); edit(rig, lambda B: [B.remove(B[n]) for n in ('toe.L', 'toe.R', 'foot.L', 'foot.R')])
    swap_all(rig, [b_.name for b_ in rig.data.bones if b_.name[-2:] in ('.L', '.R')]); got = said(rig, 'read as swapped', 'every bone'); expect(not only(got, 'opposite side'), f'no feet: {got}')
    swap_all(rig, [b_.name for b_ in rig.data.bones if b_.name[-2:] in ('.L', '.R')]); got = notes(rig); expect(not only(got, 'swapped'), f'no feet, after the cure: {got}')


@case('one joint typed on the wrong side is not cured by swapping names, and a control bone is not asked for its side')
def _():
    _, rig = built(); edit(rig, lambda B: setattr(B['thigh.R'], 'head', B['thigh.L'].head))
    got = said(rig, 'reaching across', 'thigh.R'); expect(not only(got, 'Swap'), f'{got}')
    _, rig = built()
    def handle(B):
        e = B.new('handle.L'); e.head = (-.5, 0, 1); e.tail = (-.5, 0, 1.1); e.parent = B['hips']; e.use_deform = False
    edit(rig, handle); expect(not only(notes(rig), 'sitting on the other'), 'a control bone is told its side is wrong')


@case('a figure built away from the middle of the world is silent')
def _():
    body, rig = built(); by = Vector((1.5, .4, 0)); shift(rig, [b_.name for b_ in rig.data.bones], by)
    for v in body.mesh.data.vertices: v.co += body.mesh.matrix_world.to_3x3().inverted() @ by
    got = [x for x in notes(rig, hand=True) if 'the elbow of' not in x]; expect(not got, f'{got}')


@case('a foot or a forearm that does not hang from the part above it is reported, and setting the parent cures it')
def _():
    for lower, upper, other in (('shin.L', 'thigh.L', None), ('forearm.R', 'upper arm.R', 'root'), ('hand.L', 'forearm.L', 'hips')):
        _, rig = built()
        def cut(B): B[lower].use_connect = False; B[lower].parent = B[other] if other else None
        edit(rig, cut); said(rig, f'{lower} does not hang from {upper}'); edit(rig, lambda B: setattr(B[lower], 'parent', B[upper])); silent(rig, 'after the cure')


@case('bones a centimetre off a skirt are silent, and bones far from it get a note, not a fault')
def _():
    got = skirt(.01); expect(not only(got, 'outside') and not only(got, 'far from'), f'{got}')
    got = skirt(.25); expect(only(got, 'far from the open or thin mesh') and not only(got, 'outside the skin') and all(x.severity == 'note' for x in only(got, 'far from')), f'{got}')
    for off in (.015, .25):
        got = skirt(off, thick=.004); expect(not only(got, 'outside the skin') and bool(only(got, 'far from')) == (off > .1), f'with a thickness, {off}: {got}')


@case('IK gets a fault for a limb only under a third of a degree')
def _():
    _, rig = built(); c = rig.pose.bones['shin.L'].constraints.new('IK'); c.chain_count = 2
    put(rig, 'thigh.L', 'shin.L', .5, (0, -1, 0)); expect(not only(notes(rig), 'perfectly straight'), 'half a degree is called straight')
    put(rig, 'thigh.L', 'shin.L', .15, (0, -1, 0)); said(rig, 'perfectly straight')


@case('two rolled chains are two lines, and each cure done as worded ends its line; a bone below a rolled one is not named with it')
def _():
    _, rig = built(); roll_by(rig, ['forearm.L', 'shin.L'], 90); got = only(notes(rig), 'bone roll'); expect(len(got) == 2, f'{got}')
    expect(not only(got, 'hand.L'), f'the hand is named for the forearm\'s roll: {got}')
    for named, against in (('forearm.L', 'upper arm.L'), ('shin.L', 'thigh.L')): copy_roll(rig, named, against)
    silent(rig, 'after both cures')


@case('a part hard by its name is a note, a soft word wins, teeth go to the head, and a bone with Deform off is told to turn it on')
def _():
    _, rig = built()
    def part(name, weights):
        o = b.box(name, (.1, .1, .1), at=(0, 0, 1.45)); b.bake(o); o.modifiers.new('Armature', 'ARMATURE').object = rig
        for n, w in weights: o.vertex_groups.new(name=n).add(range(len(o.data.vertices)), w, 'REPLACE')
        return o
    part('crown braid', (('head', .6), ('neck', .4))); part('eye lid', (('head', .6), ('neck', .4))); part('teeth', (('neck', 1),))
    got = notes(rig); expect(only(got, 'crown braid') and not only(got, 'eye lid') and all(x.severity == 'note' for x in only(got, 'crown braid') + only(got, 'teeth:')), f'{got}')
    expect(only(got, 'teeth:', '"head"'), f'teeth are not sent to the head: {got}')
    _, rig = built(); rig.data.bones['forearm.L'].use_deform = False; said(rig, 'forearm.L', 'has Deform turned off')
    _, rig = built(lambda B: B.update(handle=(Vector((.5, 0, .5)), Vector((.5, 0, .7)), 'root'))); rig.data.bones['handle'].use_deform = False
    o = rc.skins(rig)[0]; (o.vertex_groups.get('handle') or o.vertex_groups.new(name='handle')).add(range(40), .005, 'REPLACE'); expect(not only(notes(rig), 'control bones'), 'a trace of weight is reported')


@case('a rig without feet that reads all backward is one note, and what was not looked at is printed beside other lines too')
def _():
    def backward(B):
        for s_ in ('.L', '.R'):
            joint(B, 'thigh' + s_, 'shin' + s_, (0, .09, 0)); joint(B, 'upper arm' + s_, 'forearm' + s_, (0, -.07, 0))
        for n in ('foot.L', 'foot.R', 'toe.L', 'toe.R'): B.pop(n, None)
    _, rig = built(backward); got = notes(rig); expect(only(got, 'no feet') and not only(got, 'is bent the wrong way at rest'), f'{got}')
    import contextlib, io
    reset(); rig = m.rig('small', {'root': ((0, 0, 0), (0, 0, .5), None), 'leg.L': ((.1, 0, .5), (.1, 0, 0), 'root')}); out = io.StringIO()
    with contextlib.redirect_stdout(out): got = rc.check(rig, meshes=[])
    expect(got and 'not looked at' in out.getvalue(), out.getvalue())
    reset(); rig = m.rig('fine', {'root': ((0, 0, 0), (0, 0, .5), None)}); out = io.StringIO()
    with contextlib.redirect_stdout(out): rc.check(rig, meshes=[])
    expect('no skin was looked at' in out.getvalue() and 'skin are sound' not in out.getvalue(), out.getvalue())


@case('a broken install is not hidden')
def _():
    _, rig = built(); was = sys.modules.pop('rig_faults'); broke = sys.modules['joints']; sys.modules['joints'] = None
    try:
        try: notes(rig)
        except ModuleNotFoundError: return
        expect(False, 'a rig_faults that cannot import its joints is passed over')
    finally: sys.modules['joints'] = broke; sys.modules['rig_faults'] = was


main()
