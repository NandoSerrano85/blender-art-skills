"""How far a person's joints go, whether a pose stays inside that, and the movements that several joints share.

    import motion as m, joints
    m.pose(rig, 'shin.L', {1: (0,0,0), 12: (70,0,0)})       # pose asks joints.py by itself: past the measured mean it says so, past the largest angle
                                                            # ever measured it refuses. meant=True: this pose is meant, key it all the same
    joints.raise_arm(rig, 'L', {1: 0, 14: 150})             # degrees from hanging; the collarbone takes its measured share, late
    joints.bend(rig, {1: 0, 20: 80})                        # a bow: back and hips share it, the feet stay and the seat goes back so that it does not fall
    joints.look(rig, {1: (0,0,0), 10: (10,50,0)})           # nod, turn, tilt: spread over neck and head
    notes = joints.check(rig, 1, 24)                        # every joint on every frame as posed, constraints and IK included
    joints.angles(rig)                                      # {('knee', '.L'): {'bend': 12.0, 'sideways': 0.3}, ...} of the pose that stands now

Angles are the ones a clinic measures: 0 is standing upright with the arms hanging, whatever pose the rig was built in. Every number in
LIMITS comes from a source that was opened and read; references/joints.md names each, and says which movements have no number here.
"""
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'joints.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Matrix, Quaternion
import finding, rig_check
from finding import must, note, should

# (mean, the most) in degrees. Mean: adults of 20 to 44, women and men averaged (CDC); the most: the largest of all 674 people of 2 to 69 measured
# there, or, where a source gives no largest value, mean + 3 standard deviations, which one person in some hundreds passes ("derived").
LIMITS = {
    'elbow': {'bend': (147, 166), 'bend backward': (3, 22)},
    'forearm': {'turn palm down': (79, 108), 'turn palm up': (88, 131)},
    'knee': {'bend': (140, 164), 'bend backward': (1, 19)},
    'hip': {'lift forward': (132, 159), 'go back': (18, 42)},
    'ankle': {'bend up': (13, 48), 'point': (58, 90)},
    'shoulder': {'raise': (170, 192)},
    'neck': {'bow': (40, 69), 'tip back': (60, 91), 'turn': (80, 111), 'tilt': (51, 82)},      # the most: derived
    'trunk': {'turn': (30, 50)},                            # the rib cage part, by MRI; the small of the back adds a little. The most: derived
}
DERIVED = ('neck', 'trunk')
HINGE = 12                                                  # degrees a knee or an elbow may stand sideways: a hinge has one axis. A house value, for how a rig is drawn, not a measurement
BASE = {'elbow': ('arm', 'low'), 'forearm': ('arm', 'hand'), 'knee': ('leg', 'shin'), 'hip': ('hips', 'leg'), 'ankle': ('shin', 'foot'), 'shoulder': ('chest', 'arm'), 'neck': ('chest', 'head'), 'trunk': ('hips', 'chest')}
SIDED = ('elbow', 'forearm', 'knee', 'hip', 'ankle', 'shoulder')
PARTS = {'hips': ('hips', 'pelvis', 'hip'), 'spine': ('spine', 'waist', 'abdomen'), 'chest': ('chest', 'ribs', 'thorax'), 'neck': ('neck',), 'head': ('head',), 'clavicle': ('clavicle', 'collar', 'shoulder'),
         'arm': rig_check.ARM, 'low': rig_check.LOW, 'hand': ('hand', 'wrist'), 'leg': rig_check.LEG, 'shin': rig_check.SHIN, 'foot': ('foot', 'ankle'), 'toe': ('toe', 'ball')}
MIDDLE = ('hips', 'spine', 'chest', 'neck', 'head')


class Person:
    """The bones of a person's rig by what they are: .bone['leg.L'] and so on, and the rest pose's own directions .up, .ahead and .left (armature
    space). Everything is measured in the armature's own space, so the rig may stand anywhere, turned or scaled."""
    def __init__(self, rig, names=None):
        B = rig.data.bones; self.rig = rig; self.bone = {}; names = names or {}
        for part, words in PARTS.items():
            for s in ('',) if part in MIDDLE else ('.L', '.R'):
                n = names.get(part + s) or rig_check._find(rig, words, s)
                if n and n in B: self.bone[part + s] = n
        if 'chest' not in self.bone and 'spine' in self.bone: self.bone['chest'] = self.bone['spine']
        self.up = Vector((0, 0, 1)); d = Vector()
        for s in ('.L', '.R'):                              # the feet say which way the figure faces; without them it is -Y, as everywhere in these skills
            f = self.bone.get('foot' + s)
            if f: v = B[self.bone['toe' + s]].tail_local - B[f].head_local if 'toe' + s in self.bone else B[f].tail_local - B[f].head_local; d += Vector((v.x, v.y, 0))
        self.ahead = Vector((0, -1, 0)) if d.length < 1e-6 or d.normalized().y < -.94 else d.normalized(); self.left = self.up.cross(self.ahead)

    def rest(self, part):
        """Which way a limb points at rest: from its own joint to the next one, which is the limb even where the bone is drawn short."""
        B = self.rig.data.bones; b = B[self.bone[part]]; part, s = part[:-2], part[-2:]
        after = {'arm': 'low', 'low': 'hand', 'leg': 'shin', 'shin': 'foot'}.get(part); c = B[self.bone[after + s]] if after and after + s in self.bone else None
        v = (c.head_local if c else b.tail_local) - b.head_local
        return (v if v.length > 1e-9 else b.tail_local - b.head_local).normalized()

    def path(self, joint, s=''):
        """The bones that move this joint: from the one that bends down to, and without, the one it bends against. None where the rig lacks it."""
        a, c = (self.bone.get(p + (s if p not in MIDDLE else '')) for p in BASE[joint])
        if not a or not c or a == c: return None
        b = self.rig.data.bones[c]; out = []
        while b and b.name != a: out.append(b.name); b = b.parent
        return out if b else None


def person(rig, names=None):
    """The rig as a Person, or None when it is not one: it needs upper arm, forearm, thigh and shin on both sides, by their names (the words
    rig_check.poses reads), thighs that hang and hands above the knees: a horse's "forearm" ends at the ground. names={'leg.L': 'L_UpLeg'} gives the ones
    that are called something else; the parts are those in PARTS."""
    p = Person(rig, names); B = rig.data.bones
    if any(k + s not in p.bone for k in ('arm', 'low', 'leg', 'shin') for s in ('.L', '.R')): return None
    for s in ('.L', '.R'):
        if p.rest('leg' + s).z > -.5 or B[p.bone['low' + s]].tail_local.z < B[p.bone['shin' + s]].head_local.z: return None
    return p


def _deg(a): return math.degrees(a)


def _flat(v, axis): return (v - axis * v.dot(axis)).normalized()


def _split(R, axis):
    """A turn taken apart into (degrees about this axis, what is left of it, done before that turn: a nod of a head that is turned is still a nod)."""
    q = R.to_quaternion() if hasattr(R, 'to_quaternion') else R.copy()
    v = Vector((q.x, q.y, q.z)).dot(axis); a = 2 * math.atan2(v, q.w); a = (a + math.pi) % (2 * math.pi) - math.pi
    return _deg(a), Quaternion(axis, a).inverted() @ q


def _measure(p, joint, s, R, palm=None):
    """{movement: degrees} of one joint, when what it carries is turned by R against what it hangs from (both about the axes at rest). The
    movements are those of LIMITS, and 'sideways' for a hinge; the two ways of one axis are two movements, and only one of them is over 0."""
    both = lambda a, x, y: {x: max(a, 0.0), y: max(-a, 0.0)}; up, ahead, left = p.up, p.ahead, p.left
    if joint in ('knee', 'elbow'):
        t, c = (p.rest(k + s) for k in BASE[joint]); way = _flat(ahead if joint == 'elbow' else -ahead, t); axis = t.cross(way); d = R @ c
        side = lambda v: _deg(math.asin(max(-1, min(1, v.dot(axis))))); a = _deg(math.atan2(d.dot(way), d.dot(t)))
        return {**both(a if a > -120 else a + 360, 'bend', 'bend backward'), 'sideways': abs(side(d) - side(c))}
    if joint == 'forearm':
        u = p.rest('low' + s); d = R @ u; turn, _ = _split(u.rotation_difference(d).inverted() @ R.to_quaternion(), u); turn *= 1 if s == '.L' else -1
        return both(turn, 'turn palm down', 'turn palm up')
    if joint in ('hip', 'shoulder'):
        d = R @ p.rest(BASE[joint][1] + s); a = _deg(math.acos(max(-1, min(1, -d.dot(up))))); f, w = d.dot(ahead), d.dot(left); h = math.hypot(f, w); f = f / h if h > 1e-6 else 0.0
        if joint == 'hip':                                  # seen from the side; a leg lifted out to the side counts by how much of it goes ahead
            v = math.hypot(d.dot(ahead), d.dot(up)); k = max(0.0, min(1.0, (v - .7) / .2)); return both(k * _deg(math.atan2(d.dot(ahead), -d.dot(up))) + (1 - k) * a * f, 'lift forward', 'go back')
        return {'raise': a + 2 * (180 - a) * -f if f < 0 and a > 90 else a if f > -.5 else 0.0}      # past upright, or held up behind the back. An arm that only swings back has no number here
    if joint == 'ankle':
        t, c = p.rest('shin' + s), p.rest('foot' + s); d = R @ c; tip = lambda v: math.atan2(v.dot(up), v.dot(ahead)); a = _deg(tip(d) - tip(c)); a = (a + 180) % 360 - 180
        return both(a + _deg(math.atan2(-t.dot(ahead), -t.dot(up))), 'bend up', 'point')
    turn, swing = _split(R, up); v = swing @ up
    if joint == 'trunk': return {'turn': abs(turn)}
    return {**both(_deg(math.atan2(v.dot(ahead), v.dot(up))), 'bow', 'tip back'), 'turn': abs(turn), 'tilt': abs(_deg(math.atan2(v.dot(left), v.dot(up))))}


def _turned(rig, name):
    """How a bone stands now against its rest, as a turn about the armature's axes."""
    pb = rig.pose.bones[name]; return (pb.matrix.to_quaternion() @ pb.bone.matrix_local.to_quaternion().inverted()).normalized()


def angles(rig, names=None, who=None):
    """{(joint, side): {movement: degrees}} of the pose the rig stands in now: constraints, IK and drivers included. {} when the rig is not a person's."""
    p = who or person(rig, names); out = {}
    if not p: return out
    for joint in BASE:
        for s in ('.L', '.R') if joint in SIDED else ('',):
            if p.path(joint, s) is None: continue
            a, c = (p.bone[k + (s if k not in MIDDLE else '')] for k in BASE[joint])
            out[joint, s] = _measure(p, joint, s, (_turned(rig, a).inverted() @ _turned(rig, c)).to_matrix())
    return out


def _say(joint, s, move, a, frame=None):
    """The finding for one angle, or None while it is inside what people do."""
    who = f'the {joint} {"" if not s else "on the left " if s == ".L" else "on the right "}'.rstrip(); when = '' if frame is None else f' at frame {frame:g}'
    if move == 'sideways':
        if a <= HINGE: return None
        if joint == 'elbow': return should(f'{who} bends {a:.0f} degrees sideways{when}: an elbow is a hinge', 'Turn the upper arm about its own length first (joints.raise_arm(elbow=, turn=) does), and bend the forearm forward from there')
        return must(f'{who} bends {a:.0f} degrees sideways{when}: a knee is a hinge and only folds back', 'Turn or spread the thigh, and keep the shin on its one axis')
    mean, most = LIMITS[joint][move]; does = {'bend': 'bends', 'bend backward': 'bends backward', 'turn palm down': 'turns the palm down', 'turn palm up': 'turns the palm up', 'lift forward': 'lifts the thigh forward', 'go back': 'takes the thigh back',
                                              'bend up': 'bends the foot up', 'point': 'points the foot', 'raise': 'raises the arm', 'bow': 'bows', 'tip back': 'tips back', 'turn': 'turns', 'tilt': 'tilts'}[move]
    if a > most + .5: return must(f'{who} {does} {a:.0f} degrees{when}; {"nearly nobody goes past" if joint in DERIVED else "the most that was measured on anyone is"} {most}', f'Stay under {mean}, which is what people reach on average, and let the next joint do the rest. If it is meant, key it with meant=True')
    if a > mean + 2.5: return note(f'{who} {does} {a:.0f} degrees{when}: more than the {mean} that people reach on average (the most is {most})', 'Right for a supple person or a full effort, too much for a pose held at ease')
    return None


def allow(rig, bone, turns, names=None):
    """What motion.pose asks before it keys this one bone: the findings for {frame: turn about the world's axes at rest}, the other bones of each joint
    taken at rest. Worst of each movement only. [] for a rig that is not a person's."""
    p = person(rig, names); worst = {}
    for joint in BASE if p else ():
        for s in ('.L', '.R') if joint in SIDED else ('',):
            if bone not in (p.path(joint, s) or ()): continue
            for f, R in turns.items():
                for move, a in _measure(p, joint, s, R).items():
                    if a > worst.get((joint, s, move), (0, 0))[0]: worst[joint, s, move] = a, f
    return finding.about([x for (j, s, k), (a, f) in worst.items() if (x := _say(j, s, k, a, f))], rig.name, 'motion.pose')


def _clip(rig): return rig.animation_data.action if rig.animation_data else None


def _mean_it(rig, bone):
    """Remember in the clip that the poses of this bone are meant, so that check() does not call them faults."""
    act = _clip(rig); own = list(act.get('meant', [])) if act else []
    if act and bone not in own: act['meant'] = own + [bone]


def check(rig, start=None, end=None, step=1, names=None, meant=(), quiet=False):
    """Every joint against LIMITS, as the skeleton really stands on each frame from start to end (left out: the length of the clip, or the pose that stands
    now when there is none). Past the mean is a note, past the most or a knee sideways a must fix, an elbow sideways a should fix. What was
    keyed with pose(meant=True), or is named in meant=('shin.L', ...), is a note. It looks at the whole joint, so it also finds what no single
    key shows: neck and head that each turn a little too far, a collarbone and an arm, a foot that IK has bent."""
    p = person(rig, names); act = _clip(rig); notes = []
    if not p: return finding.done([note(f'{rig.name} does not carry the bones of a person (upper arm, forearm, thigh, shin on both sides), so no joint was measured', 'Right for an animal or a prop. Otherwise name them: names={"leg.L": "L_UpLeg", ...}')], rig.name, 'joints.check', quiet)
    if start is None and act and (rig.animation_data.nla_tracks or len(act.layers)): start, end = (round(x) for x in act.frame_range)
    sc = bpy.context.scene; now = sc.frame_current, sc.frame_subframe; worst = {}; known = {*meant, *(act.get('meant', []) if act else [])}
    try:
        for f in [None] if start is None else range(start, (start if end is None else end) + 1, step):
            if f is None: bpy.context.view_layer.update()
            else: sc.frame_set(f)
            for (joint, s), row in angles(rig, who=p).items():
                for move, a in row.items():
                    if a > worst.get((joint, s, move), (0, 0))[0]: worst[joint, s, move] = a, f
    finally:
        if start is not None: sc.frame_set(now[0], subframe=now[1])
    for (joint, s, move), (a, f) in worst.items():
        x = _say(joint, s, move, a, f)
        if x and x.severity != 'note' and known & set(p.path(joint, s)): x = note(x.seen, 'It was keyed as meant')
        if x: notes.append(x)
    return finding.done(notes, rig.name, 'joints.check', quiet, f'{rig.name}: every joint stays inside what people do ({len({k[:2] for k in worst})} joints)')


# ------------------------------------------------------------------ movements that several joints share
def _curve(frames, most=45):
    """{frame: value} with enough keys in between that no step is over `most`: slow out of a key and into the next. Values are numbers or tuples."""
    F = sorted(frames); one = lambda v: v if isinstance(v, (tuple, list)) else (v,); out = {}
    for a, b in zip(F, F[1:]):
        x, y = one(frames[a]), one(frames[b]); n = min(max(1, math.ceil(max(abs(j - i) for i, j in zip(x, y)) / most)), b - a)
        for k in range(n): f = a + round((b - a) * k / n); t = (f - a) / (b - a); t = t * t * (3 - 2 * t); out[f] = tuple(i + (j - i) * t for i, j in zip(x, y))
    out[F[-1]] = tuple(one(frames[F[-1]])); return out


def _put(rig, bone, turns, moves=None, meant=False):
    """Key turns given as matrices or quaternions about the rest axes, with the limits asked as motion.pose does."""
    import motion
    motion.pose(rig, bone, {f: tuple(_deg(a) for a in (R.to_matrix() if isinstance(R, Quaternion) else R).to_euler('XYZ')) for f, R in turns.items()}, moves, meant=meant)


def _need(rig, names, *parts):
    p = person(rig, names)
    if not p: raise ValueError(f'{rig.name} does not carry the bones of a person (upper arm, forearm, thigh, shin on both sides). Name them: names={{"leg.L": "L_UpLeg", ...}}')
    gone = [x for x in parts if x not in p.bone]
    if gone: raise ValueError(f'{rig.name} has no bone for {", ".join(gone)}. Name it: names={{"{gone[0]}": "..."}}')
    return p


def collarbone(raised):
    """How far the collarbone lifts when the arm stands at this many degrees from hanging. Measured: about 10 of 117 degrees (upper arm, shoulder blade and
    collarbone 9 : 2 : 1), and nearly nothing in the first 30 degrees, where the shoulder blade too hardly moves. Straight between and beyond."""
    return max(0.0, raised - 30) * 10 / 87


def raise_arm(rig, side, frames, ahead=0, elbow=None, turn=0, names=None, meant=False):
    """Raise an arm: {frame: degrees from hanging}, 90 level, 180 straight up. side: 'L' or 'R' (the character's own). ahead: 0 out to the side, 90 to the front, or between;
    {frame: degrees} when it changes. The collarbone follows late and by its measured share; the upper arm, whose bone also stands for the shoulder blade that a rig of
    this kind has not, does the rest, so that the arm ends where it was asked. elbow={frame: degrees of bend}; turn: degrees the upper arm is
    turned about its own length, which is what lets a forearm stand up from a level arm (90: a wave)."""
    s = '.' + side[-1].upper(); p = _need(rig, names, 'arm' + s, 'low' + s); has = 'clavicle' + s in p.bone
    if max(frames.values()) > 180 or min(frames.values()) < 0: raise ValueError(f'raise_arm: {max(frames.values(), key=abs):g} degrees; 0 hangs and 180 is straight up. An arm that goes behind the back is a pose of its own: motion.pose')
    out = p.left if s == '.L' else -p.left; u = p.rest('arm' + s); w = 1 if s == '.L' else -1
    way = ahead if isinstance(ahead, dict) else {min(frames): ahead}; at = lambda table, f: next((v for k, v in sorted(table.items(), reverse=True) if k <= f), table[min(table)])
    C, A = {}, {}; full = _curve(frames)
    for f, (a,) in full.items():
        h = math.radians(at(way, f)); d = -p.up * math.cos(math.radians(a)) + (out * math.cos(h) + p.ahead * math.sin(h)) * math.sin(math.radians(a))
        lift = Quaternion(p.ahead, math.radians(w * collarbone(a) if has else 0)); C[f] = lift
        A[f] = lift.inverted() @ Quaternion(d, math.radians(-w * turn)) @ u.rotation_difference(d)
    if has: _put(rig, p.bone['clavicle' + s], C, meant=meant)
    _put(rig, p.bone['arm' + s], A, meant=meant)
    if elbow is not None: bend_elbow(rig, side, elbow if isinstance(elbow, dict) else {f: elbow for f in frames}, names, meant)
    return rig


def bend_elbow(rig, side, frames, names=None, meant=False):
    """Bend an elbow on its one axis: {frame: degrees}, 0 straight."""
    return _fold(rig, 'elbow', side, frames, names, meant)


def bend_knee(rig, side, frames, names=None, meant=False):
    """Bend a knee on its one axis: {frame: degrees}, 0 straight."""
    return _fold(rig, 'knee', side, frames, names, meant)


def _hinge(p, joint, s):
    """(the axis a hinge turns about, at rest; how far it is bent at rest)."""
    t, c = (p.rest(k + s) for k in BASE[joint]); way = _flat(p.ahead if joint == 'elbow' else -p.ahead, t); return t.cross(way), _deg(math.atan2(c.dot(way), c.dot(t)))


def _fold(rig, joint, side, frames, names, meant):
    s = '.' + side[-1].upper(); part = BASE[joint][1] + s; p = _need(rig, names, part); axis, has = _hinge(p, joint, s)
    _put(rig, p.bone[part], {f: Quaternion(axis, math.radians(a - has)) for f, (a,) in _curve(frames).items()}, meant=meant); return rig


NECK = {'bow': .22, 'tip back': .41, 'turn': .5, 'tilt': .5}      # the head bone's share: the top two joints of the neck. Nod: measured 8.7 of 39.9 and 24.7 of 60.5 degrees; turn: as much as the rest of the neck together; tilt: no number found, halves


def look(rig, frames, names=None, meant=False):
    """Turn the head: {frame: (nod, turn, tilt)} degrees against the chest. Nod forward is over 0, turn to the character's own left over 0, tilt to its
    left over 0. Neck and head share it as the joints of a neck do, so that the throat bends and not only the chin."""
    p = _need(rig, names, 'head'); N, H = {}, {}; split = 'neck' in p.bone and p.bone['neck'] != p.bone['head']
    def turn(n, t, l): return Quaternion(p.up, math.radians(t)) @ Quaternion(p.ahead, math.radians(-l)) @ Quaternion(p.left, math.radians(n))
    for f, (n, t, l) in _curve(frames).items():
        k = NECK['bow' if n > 0 else 'tip back'] if split else 1; q = turn(n, t, l); N[f] = turn(n * (1 - k), t * (1 - NECK['turn']), l * (1 - NECK['tilt'])) if split else q; H[f] = N[f].inverted() @ q if split else q
    if split: _put(rig, p.bone['neck'], N, meant=meant)
    _put(rig, p.bone['head'], H, meant=meant); return rig


# ------------------------------------------------------------------ standing: the skeleton in numbers, its weight, and legs that reach the ground
class Body:
    """The rest skeleton of a person in plain numbers, to place it without the scene: where every joint goes for given turns, where its weight is, which
    turns of a leg put a foot where it is wanted, and where the soles are. Lengths and places are the armature's own."""
    def __init__(self, p):
        B = p.rig.data.bones; self.p = p; self.bones = list(B); self.head = {b.name: b.head_local.copy() for b in B}; self.tail = {b.name: b.tail_local.copy() for b in B}
        self.sole = {s: self._sole(s) for s in ('.L', '.R')}; self.floor = min((q.z for s in self.sole.values() for _, q in s), default=0.0)
        g = p.bone.get; self.ankle = {s: self.head[g('foot' + s)] if g('foot' + s) else self.tail[g('shin' + s)] for s in ('.L', '.R')}
        self.hip = {s: self.head[g('leg' + s)] for s in ('.L', '.R')}; self.tall = sum(h.z for h in self.hip.values()) / 2 - self.floor      # hip joint to ground: the length everything is scaled by

    def _sole(self, s):
        """[(bone, point)] of the outline a foot stands on, from the skin where there is one, else from the bones."""
        p = self.p; rig = p.rig; foot, toe = p.bone.get('foot' + s), p.bone.get('toe' + s); own = {x for x in (foot, toe) if x}; pts = []
        if not foot: return []
        for o in rig_check.skins(rig):
            G = {g.index: g.name for g in o.vertex_groups if g.name in rig.data.bones}; M = rig.matrix_world.inverted() @ o.matrix_world
            for v in o.data.vertices:
                if sum(g.weight for g in v.groups if G.get(g.group) in own) > .5: pts.append(M @ v.co)
        if pts:                                             # what lies ahead of the ball turns with the toes, the rest with the foot, however softly the two blend
            low = min(q.z for q in pts); deep = max(rig.data.bones[foot].head_local.z - low, 1e-6); a = rig.data.bones[foot].head_local; ball = rig.data.bones[toe].head_local if toe else None; d = Vector(((ball - a).x, (ball - a).y, 0)) if toe else None
            pts = [(toe if toe and (q - ball).dot(d) > 0 else foot, q) for q in pts if q.z - low < .3 * deep]
        if len(pts) < 8:
            a = rig.data.bones[foot].head_local; t = rig.data.bones[toe or foot].tail_local; d = Vector((t.x - a.x, t.y - a.y, 0)); n = d.length; d = d.normalized() if n else p.ahead; w = p.up.cross(d) * .18 * n; z = min(a.z, t.z); ball = rig.data.bones[toe].head_local if toe else None
            pts = [(toe if toe and ball and (a + d * k * n - ball).dot(d) > 0 else foot, Vector(((a + d * k * n + w * j).x, (a + d * k * n + w * j).y, z))) for k in (-.3, 0, .35, .7, 1) for j in (-1, 1)]
        return pts

    def place(self, turns, move=Vector()):
        """{bone: (turn against rest, place of its head)} for {bone: turn against its parent} about the rest axes and a move of the hips."""
        out = {}; hips = self.p.bone.get('hips')
        for b in self.bones:
            q, at = out[b.parent.name] if b.parent else (Quaternion(), None); h = self.head[b.name]; at = at + q @ (h - self.head[b.parent.name]) if b.parent else h.copy()
            if b.name == hips: at = at + q @ move
            out[b.name] = (q @ turns[b.name] if b.name in turns else q, at)
        return out

    def tip(self, placed, bone): q, at = placed[bone]; return at + q @ (self.tail[bone] - self.head[bone])

    def point(self, placed, bone, rest): q, at = placed[bone]; return at + q @ (rest - self.head[bone])

    def weight(self, placed):
        """The centre of mass: the share of each part of a body and where along it that share sits, as measured on adults (WEIGHTS). On a figure with a
        head a third of its height it is only near."""
        total, at = 0.0, Vector()
        for part, (share, along) in WEIGHTS.items():
            for s in ('',) if part in MIDDLE else ('.L', '.R'):
                n = self.p.bone.get(part + s)
                if not n or part == 'spine' and n == self.p.bone.get('chest'): continue
                after = {'arm': 'low', 'low': 'hand', 'leg': 'shin', 'shin': 'foot'}.get(part); c = self.p.bone.get(after + s) if after else None
                a, b = placed[n][1], placed[c][1] if c else self.tip(placed, n); at += a.lerp(b, along) * share; total += share
        return at / total

    def leg(self, s, hips, move, ankle, foot, way=None):
        """Turns of thigh, shin and foot (each against its parent) that put this ankle there, with the knee on its one axis and folding toward `way`
        (left out: ahead of the hips). hips, foot: how those two stand against rest. Also how far the knee is bent, and how much the leg fell short."""
        p = self.p; t0, c0 = p.rest('leg' + s), p.rest('shin' + s); axis, _ = _hinge(p, 'knee', s); b0 = self.head[p.bone['hips']]; h = b0 + move + hips @ (self.hip[s] - b0)
        knee0 = self.head[p.bone['shin' + s]]; l1, l2 = (knee0 - self.hip[s]).length, (self.ankle[s] - knee0).length; v = ankle - h; far = v.length; way0 = _flat(-p.ahead, t0)
        w0 = math.atan2(c0.dot(way0), c0.dot(t0)); flat = math.hypot(c0.dot(way0), c0.dot(t0)); bend = math.acos(max(-1, min(1, (far * far - l1 * l1 - l2 * l2) / (2 * l1 * l2 * flat))))      # flat: a shin drawn a little knock-kneed stays so
        fold = Quaternion(axis, bend - w0); whole = t0 * l1 + fold @ c0 * l2; d = v.normalized(); ahead = _flat(way if way is not None else hips @ p.ahead, d); side = ahead.cross(d)      # the knee stays in the plane of the leg and `ahead`
        frame = lambda u, x: Matrix((u, (x - u * x.dot(u)).normalized(), u.cross((x - u * x.dot(u)).normalized()))).transposed(); u = whole.normalized()
        thigh = (frame(d, side) @ frame(u, axis).inverted()).to_quaternion(); shin = thigh @ fold
        return {p.bone['leg' + s]: hips.inverted() @ thigh, p.bone['shin' + s]: fold, **({p.bone['foot' + s]: shin.inverted() @ foot} if 'foot' + s in p.bone else {})}, _deg(bend), far - whole.length


# share of the body's weight, and where along the part from its upper joint: de Leva's men, as tabled in an open paper (references/joints.md)
WEIGHTS = {'head': (6.94, .5), 'chest': (15.96, .5), 'spine': (16.33, .45), 'hips': (11.17, .5), 'arm': (2.71, .577), 'low': (1.62, .457), 'hand': (.61, .5), 'leg': (14.16, .41), 'shin': (4.33, .44), 'foot': (1.37, .44)}


def _hull(pts):
    """The outline around points on the ground."""
    P = sorted({(round(x, 7), round(y, 7)) for x, y in pts}); cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    def half(Q):
        h = []
        for q in Q:
            while len(h) > 1 and cross(h[-2], h[-1], q) <= 0: h.pop()
            h.append(q)
        return h[:-1]
    return half(P) + half(P[::-1]) if len(P) > 2 else P


def _inside(q, H):
    """How far a point lies inside an outline (over 0) or outside it (under 0)."""
    if len(H) < 3: return -min((math.dist(q, h) for h in H), default=1e9)
    best = 1e9; ins = True
    for a, b in zip(H, H[1:] + H[:1]):
        n = math.dist(a, b) or 1e-9; d = ((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])) / n; t = max(0, min(1, ((q[0] - a[0]) * (b[0] - a[0]) + (q[1] - a[1]) * (b[1] - a[1])) / n ** 2)); ins &= d >= 0
        best = min(best, math.dist(q, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))))
    return best if ins else -best


def _stands(p):
    """{bone: (turn against rest, place of its head)} of the pose that stands now, as Body.place gives it for turns."""
    return {b.name: (_turned(p.rig, b.name), p.rig.pose.bones[b.name].head.copy()) for b in p.rig.data.bones}


def balance(rig, names=None, quiet=False):
    """Would the pose that stands now fall over? {'inside': how far the centre of mass stands inside the outline of the feet on the ground, as a share of the leg's
    length (under 0: outside), 'centre', 'feet': which feet are on the ground, 'notes'}. For a pose that is held: a walk, a run and a jump are falls that are
    caught, and stand outside most of the time. The weights are those of an adult's parts; what the figure carries is not counted."""
    bpy.context.view_layer.update(); p = _need(rig, names, 'hips', 'foot.L', 'foot.R'); b = Body(p); now = _stands(p); c = b.weight(now); pts = {s: [b.point(now, n, q) for n, q in b.sole[s]] for s in b.sole}
    low = min(q.z for P in pts.values() for q in P); down = {s: [q for q in P if q.z - low < .02 * b.tall] for s, P in pts.items()}; down = {s: P for s, P in down.items() if P}
    d = _inside((c.x, c.y), _hull([(q.x, q.y) for P in down.values() for q in P])) / b.tall; notes = []
    if d < -.005: notes.append(should(f'the weight stands {-d * b.tall * 100 * rig.matrix_world.median_scale:.0f} cm outside the feet: a held pose like this falls over', 'Move the hips over the standing foot, or lean something the other way'))
    return {'inside': d, 'centre': c, 'feet': sorted(down), 'notes': finding.done(notes, rig.name, 'joints.balance', quiet, f'{rig.name}: the weight stands over the feet')}


DOWN, UP = (1.95, .95, .68, 1.09), (.49, 1.12, 1.95, 1.32)      # how many degrees the small of the back gives for each degree of the hips, quarter by quarter, bowing and rising


def _back(t, rising=False):
    """The back's part of a bow when this share of the movement is done (0 to 1): more than the hips at first going down, less at first coming up."""
    parts = [r / (1 + r) for r in (UP if rising else DOWN)]; k = min(int(t * 4), 3); return (sum(parts[:k]) + parts[k] * (t * 4 - k)) / sum(parts)


BACK = sum(r / (1 + r) for r in DOWN) / 4                   # over the whole bow: 0.52


def bend(rig, frames, names=None, meant=False):
    """Bow forward: {frame: degrees the chest leans from where it stood}, 0 to 110. The small of the back and the hip joints share it as measured, the back first on the way down and the
    hips first on the way up. The feet stay where they stand and the seat goes back as far as keeps the weight over them. Keys hips, spine, chest and legs
    on every frame; arms and head are left as they are."""
    p = _need(rig, names, 'hips', 'spine', 'chest', 'foot.L', 'foot.R'); b = Body(p); g = p.bone
    if max(frames.values()) > 110 or min(frames.values()) < 0: raise ValueError('bend: 0 stands upright and 110 is as far as this goes: with straight legs the hands are on the floor there')
    F = sorted(frames); rows = {}; home = {s: b.ankle[s] for s in ('.L', '.R')}; far = {s: (b.ankle[s] - b.hip[s]).length for s in home}; still = b.weight(b.place({})).dot(p.ahead); split = g['spine'] != g['chest']
    for i, f in enumerate(F):
        prev = F[i - 1] if i else f
        for k in range(prev + 1, f + 1) if i else [f]:
            t = (k - prev) / (f - prev) if f > prev else 1; t = t * t * (3 - 2 * t); x, y = frames[prev], frames[f]; a = x + (y - x) * t; back = BACK * (x + (y - x) * _back(t, y < x)); hip = a - back
            hips = Quaternion(p.left, math.radians(hip)); part = Quaternion(p.left, math.radians(back / 2 if split else back)); turns = {g['hips']: hips, g['spine']: part, g['chest']: part}; seat = 0.0
            for _ in range(12):
                mid = (b.hip['.L'] + b.hip['.R']) / 2; h0 = b.head[g['hips']]; move = mid - p.ahead * seat - h0 - hips @ (mid - h0)      # the hip joints go straight back, and down by as much as the legs are long
                drop = max(0, *((h0 + move + hips @ (b.hip[s] - h0)).z - home[s].z - math.sqrt(max(far[s] ** 2 - (Vector(((h0 + move + hips @ (b.hip[s] - h0)) - home[s])).xy.length) ** 2, 1e-9)) for s in home)); move.z -= drop
                for s in home: turns.update(b.leg(s, hips, move, home[s], Quaternion())[0])
                off = b.weight(b.place(turns, move)).dot(p.ahead) - still
                if abs(off) < 1e-4 * b.tall: break
                seat += off
            rows[k] = dict(turns), move.copy()
    for n in next(iter(rows.values()))[0]: _put(rig, n, {k: r[0][n] for k, r in rows.items()}, {k: tuple(r[1]) for k, r in rows.items()} if n == g['hips'] else None, meant=meant)
    return rig
