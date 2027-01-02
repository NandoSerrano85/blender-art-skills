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
import json, math, re
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'joints.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector, Matrix, Quaternion
import finding, rig_check
from finding import must, note, should

# (mean, the most) in degrees. Mean: adults of 20 to 44, women and men averaged (CDC); the most: the largest of all 674 people of 2 to 69 measured
# there, or, where a source gives no largest value, mean + 3 standard deviations, which one person in some hundreds passes ("derived"). So a third
# of the way between the two is about one standard deviation, which one person in six passes: from there on a pose gets a note.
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
# Four legs, for the skeletons of fourlegs.fit and no other: the means (most folded, most open) of the angle between the two bones, 180 straight,
# and SPREAD_FOUR their standard deviations. Goniometry of 20 French Bulldogs lying down (references/four-legs.md). About half of sound dogs go
# past a mean, so past it is a note, and a must fix only two deviations further. No usable table was found for the horse or any other animal.
LIMITS_FOUR = {'shoulder': (51, 160), 'elbow': (50, 174), 'wrist': (32, 204), 'hip': (58, 180), 'knee': (58, 173), 'hock': (40, 188)}
SPREAD_FOUR = {'shoulder': (8, 19), 'elbow': (13, 11), 'wrist': (7, 8), 'hip': (10, 7), 'knee': (9, 8), 'hock': (6, 7)}
HINGE = 15                                                  # degrees a knee or an elbow may stand sideways: a hinge has one axis. A house value, for how a rig is drawn, not a measurement
BASE = {'elbow': ('arm', 'low'), 'forearm': ('arm', 'hand'), 'knee': ('leg', 'shin'), 'hip': ('hips', 'leg'), 'ankle': ('shin', 'foot'), 'shoulder': ('chest', 'arm'), 'neck': ('chest', 'head'), 'trunk': ('hips', 'chest')}
SIDED = ('elbow', 'forearm', 'knee', 'hip', 'ankle', 'shoulder')
PARTS = {'hips': ('hips', 'pelvis', 'hip'), 'spine': ('spine', 'waist', 'abdomen'), 'chest': ('chest', 'ribs', 'thorax'), 'neck': ('neck',), 'head': ('head',), 'clavicle': ('clavicle', 'collar', 'collarbone', 'shoulder'),
         'arm': rig_check.ARM, 'low': rig_check.LOW, 'hand': ('hand', 'wrist'), 'leg': rig_check.LEG, 'shin': rig_check.SHIN, 'foot': ('foot', 'ankle'), 'toe': ('toe', 'toebase', 'ball')}
ORDER = ('arm', 'low', 'hand', 'leg', 'shin', 'foot', 'toe', 'clavicle', 'hips', 'spine', 'chest', 'neck', 'head')
UNDER = {'low': 'arm', 'hand': 'low', 'shin': 'leg', 'foot': 'shin', 'toe': 'foot'}      # what each part of a limb hangs from
MIDDLE = ('hips', 'spine', 'chest', 'neck', 'head')
SHORT = {'arm': 'arm', 'shin': 'leg'}                       # LeftArm and LeftLeg, as Mixamo names them: the upper arm and the shin
UNJUDGED = 'the trunk bowed or bent sideways, the collarbone, the arm drawn back, across the body or turned about its length, the thigh spread or turned, the shin turned about its length, the foot turned or rolled, wrist, fingers and toes'


def _side(name):
    """'.L', '.R' or '': rig_check's reader, so that both read one name the same way."""
    return rig_check._side(name)


def _plain(name): return name.split(':')[-1].lower().replace(' ', '').replace('_', '').replace('-', '').replace('.', '')


def _words(name):
    """The words of a bone's name: LeftToeBase, left_toe_base and toe.base.L all hold toe; an eyeball holds no ball."""
    out = []
    for w in re.findall(r'[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+', name.split(':')[-1]):
        w = w.lower(); side = next((x for x in ('left', 'right') if w.startswith(x) and len(w) > len(x)), ''); out += [side, w[len(side):]] if side else [w]
    return out


def _holds(name, words):
    """Does a name hold one of these as a whole word, or as words that stand together (upper_arm)? Long ones that mean nothing else count inside a word too."""
    T = _words(name); whole = {''.join(T[i:j]) for i in range(len(T)) for j in range(i + 1, min(i + 3, len(T)) + 1)}; plain = _plain(name)
    return any(w in whole or w + 's' in whole or len(w) > 6 and w in plain for w in words)


class Person:
    """The bones of a person's rig by what they are: .bone['leg.L'] and so on, and the rest pose's own directions .up, .ahead and .left. Everything is
    measured standing: .frame turns the armature's axes so that the trunk at rest points up Z. In most rigs that changes nothing; an FBX file, Mixamo's among them,
    often has its bones drawn with Y up and the object turned. So the rig may also stand, lie or hang anywhere, turned or scaled."""
    def __init__(self, rig, names=None):
        B = rig.data.bones; self.rig = rig; self.bone = {}; self.names = names = names or {}; known = [part + s for part in PARTS for s in (('',) if part in MIDDLE else ('.L', '.R'))]
        for k, n in names.items():
            if k not in known: raise ValueError(f'names= knows no part {k!r}. The parts are {", ".join(dict.fromkeys(x[:-2] + ".L/.R" if x[-2:] in (".L", ".R") else x for x in known))}')
            if n not in B: raise ValueError(f'names={{{k!r}: {n!r}}}: {rig.name} has no bone called {n}')
        for part in ORDER:
            for s in ('',) if part in MIDDLE else ('.L', '.R'):
                n = names.get(part + s) or self._named(part, s)
                if n: self.bone[part + s] = n
        self._trunk()
        top, low = self.bone.get('head') or self.bone.get('chest'), self.bone.get('hips'); d = B[top].head_local - B[low].head_local if top and low and top != low else Vector(); self.frame = Matrix.Identity(3)
        if d.length > 1e-9 and d.normalized().z < .7:       # not up the armature's own Z: then up the one of its axes that the trunk follows
            i = max(range(3), key=lambda j: abs(d[j])); a = Vector(); a[i] = math.copysign(1, d[i])
            if d.normalized().dot(a) > .94: self.frame = (Quaternion((1, 0, 0), math.pi) if a.z < 0 else a.rotation_difference(Vector((0, 0, 1)))).to_matrix()
        self.up = Vector((0, 0, 1)); d = self._front()
        if self.frame != Matrix.Identity(3) and d.length > 1e-6:      # turned upright, it also faces -Y, as near as a quarter turn brings it: x nods and y tilts for motion.pose
            a = round(math.atan2(-d.x, -d.y) / (math.pi / 2)) % 4; self.frame = Matrix([[round(x) for x in r] for r in Quaternion(self.up, a * math.pi / 2).to_matrix() @ self.frame]); d = self._front()
        self.ahead = Vector((0, -1, 0)) if d.length < 1e-6 or d.normalized().y < -.94 else d.normalized(); self.left = self.up.cross(self.ahead)

    def _front(self):
        """Which way the figure faces: the feet say it; without them its left and right do."""
        ways = [w for s in ('.L', '.R') if (w := self.toward(s))]
        d = sum(ways, Vector())
        if len(ways) == 2 and ways[0].dot(ways[1]) < .5: d = Vector()      # two feet over 60 degrees apart: one is drawn wrong, so left and right say it
        if d.length < 1e-6 and all('leg' + s in self.bone for s in ('.L', '.R')): d = (self.head(self.bone['leg.L']) - self.head(self.bone['leg.R'])).cross(self.up); d.z = 0
        return d

    def head(self, name): return self.frame @ self.rig.data.bones[name].head_local

    def tail(self, name): return self.frame @ self.rig.data.bones[name].tail_local

    def room(self):
        """From the figure standing upright, as everything here is measured, to where the rig is in the scene."""
        return self.rig.matrix_world @ self.frame.transposed().to_4x4()

    def _named(self, part, s):
        """The bone of this side that is this part by its name and hangs where such a part hangs, the shortest name first. Without a side only bones without one: a pelvis.L or a
        forehead.L is not the middle of anyone. LeftArm and LeftLeg are upper arm and shin (SHORT) when nothing else is."""
        own = [b.name for b in self.rig.data.bones if _side(b.name) == s]; fit = [n for n in own if _holds(n, PARTS[part])] if part in PARTS else [n for n in own if _holds(n, (part,))]; short = SHORT.get(part)
        if not fit and short: fit = [n for n in own if _plain(n) in [x + short for x in ('left', 'right', 'l', 'r')] + [short + x for x in ('left', 'right', 'l', 'r')]]
        above = self.bone.get(UNDER.get(part, '') + s); arm = self.bone.get('arm' + s)
        if above: fit = [n for n in fit if above in self._over(n)[1:]] or ([] if part == 'toe' else fit)
        elif part == 'toe': fit = []
        if part == 'clavicle': fit = [n for n in fit if arm and n in self._over(arm)[1:]]      # a shirt's collar and a shoulder pad carry no arm
        return min(fit, key=len) if fit else None

    def _over(self, name):
        """This bone and all it hangs from, nearest first."""
        b = self.rig.data.bones[name]; out = []
        while b: out.append(b.name); b = b.parent
        return out

    def _shared(self, part):
        """The nearest bone that both limbs hang from."""
        if any(part + s not in self.bone for s in ('.L', '.R')): return None
        other = self._over(self.bone[part + '.R'])[1:]; return next((n for n in self._over(self.bone[part + '.L'])[1:] if n in other), None)

    def _trunk(self):
        """Hips, chest, spine, neck and head by where they stand in the skeleton when their names do not say it: the hips carry both thighs, the chest both arms."""
        B, own, said = self.rig.data.bones, self.bone, self.names; holds = lambda n, part: all(n in self._over(own[part + s])[1:] for s in ('.L', '.R') if part + s in own)
        def put(part, n):
            if part in said: return
            if n: own[part] = n
            else: own.pop(part, None)
        if 'hips' not in own or not holds(own['hips'], 'leg'): put('hips', self._shared('leg'))
        hips = own.get('hips')
        if 'chest' not in own or own['chest'] == hips or not holds(own['chest'], 'arm'): n = self._shared('arm'); put('chest', n if n and n != hips and (not hips or hips in self._over(n)) else None)
        chest = own.get('chest')
        if not chest: put('spine', None); return
        between = self._over(chest)[:self._over(chest).index(hips)] if hips in self._over(chest) else [chest]      # chest first, the bone on the hips last
        if own.get('spine') not in between: put('spine', between[-1])
        chain = []; b = B[chest]                            # up from the chest, bone on bone, as long as they stand on each other and have no side
        while b: b = next((c for c in b.children if not _side(c.name) and (c.head_local - b.tail_local).length < .25 * b.length), None); chain += [b.name] if b else []
        if 'head' not in own or chest not in self._over(own['head'])[1:]: put('head', chain[-1] if chain else None)
        if 'head' in own and (own.get('neck') not in self._over(own['head']) or own.get('neck') == chest):
            way = self._over(own['head']); way = way[:way.index(chest)] if chest in way else []; put('neck', way[-1] if len(way) > 1 else None)

    def toward(self, s):
        """Which way this foot points, flat on the ground; None without one."""
        f = self.bone.get('foot' + s)
        if not f: return None
        v = self.tail(self.bone.get('toe' + s, f)) - self.head(f); v.z = 0
        return v.normalized() if v.length > .15 * self.rig.data.bones[f].length else None

    def folds(self, joint, s):
        """The directions, square to the upper bone at rest, in which a hinge may fold. An elbow: ahead. A knee: back, away from where the figure
        faces, or from where its own foot points; anything between the two is the same knee, since a foot may stand turned out from it."""
        t = self.rest(BASE[joint][0] + s)
        if joint == 'elbow': return [_elbow_way(t, self.ahead, self.up)]
        own = self.toward(s); return [_flat(-self.ahead, t)] + ([_flat(-own, t)] if own and own.dot(self.ahead) < .9999 else [])

    def fold(self, joint, s):
        """The one of them that the helpers use: a knee points where the figure faces, and turns with a foot that stands out by more than 10 degrees (house)."""
        ways = self.folds(joint, s)
        if len(ways) < 2: return ways[0]
        t = self.rest(BASE[joint][0] + s); a = _about(t, ways[0], ways[1]); return Quaternion(t, math.copysign(max(0.0, abs(a) - math.radians(10)), a)) @ ways[0]

    def palm(self, s):
        """Degrees the palm is turned down at rest from thumb ahead, read off the thumb; None where there is no thumb to read."""
        t = self._named('thumb', s)
        if not t or 'hand' + s not in self.bone: return None
        u = self.rest('low' + s); v = self.tail(t) - self.head(self.bone['hand' + s]); v -= u * v.dot(u); way = self.ahead - u * self.ahead.dot(u)
        return _deg(_about(u, way, v)) * (1 if s == '.L' else -1) if min(v.length, way.length) > 1e-6 else None

    def rest(self, part):
        """Which way a limb points at rest: from its own joint to the next one, which is the limb even where the bone is drawn short."""
        n = self.bone[part]; part, s = part[:-2], part[-2:]
        after = {'arm': 'low', 'low': 'hand', 'leg': 'shin', 'shin': 'foot'}.get(part); c = self.bone.get(after + s) if after else None
        v = (self.head(c) if c else self.tail(n)) - self.head(n)
        return (v if v.length > 1e-9 else self.tail(n) - self.head(n)).normalized()

    def path(self, joint, s=''):
        """The bones that move this joint: from the one that bends down to, and without, the one it bends against. None where the rig lacks it."""
        a, c = (self.bone.get(p + (s if p not in MIDDLE else '')) for p in BASE[joint])
        if not a or not c or a == c: return None
        b = self.rig.data.bones[c]; out = []
        while b and b.name != a: out.append(b.name); b = b.parent
        return out if b else None


def _who(rig, names=None):
    """(Person or None, why not)."""
    if 'fourlegs' in rig: return None, 'is a four-legged skeleton (fourlegs.fit): people\'s joints are not its measure'      # said by the rig itself, never guessed from its names
    p = Person(rig, names); gone = [k + s for k in ('arm', 'low', 'leg', 'shin') for s in ('.L', '.R') if k + s not in p.bone]
    if gone: return None, f'has no bone that reads as {", ".join(gone[:4])}: a person\'s rig needs upper arm, forearm, thigh and shin on both sides. Name them: names={{"{gone[0]}": "..."}}'
    top = p.bone.get('head') or p.bone.get('chest'); low = p.bone.get('hips')
    if top and low and top != low and (p.head(top) - p.head(low)).normalized().z < .7: return None, 'has a trunk that does not stand upright at rest, nor along another axis of its armature, so it is not measured as a person'
    for s in ('.L', '.R'):
        if p.rest('leg' + s).z > -.7 or p.tail(p.bone['low' + s]).z < p.head(p.bone['shin' + s]).z: return None, 'does not stand upright at rest with its thighs down and its hands above its knees, so it is not measured as a person'
    return p, ''


def person(rig, names=None):
    """The rig as a Person, or None when it is not one: it needs upper arm, forearm, thigh and shin on both sides, by their names (the words
    rig_check.poses reads, and Mixamo's), a trunk that stands, thighs that hang and hands above the knees: a horse's "forearm" ends at the
    ground, and a bird or a dinosaur leans. Which way the armature lies, and which of its axes is up, does not matter. names={'leg.L': 'L_UpLeg'} gives the ones that are called something else; the parts are those in PARTS."""
    return _who(rig, names)[0]


def upright(rig):
    """The turn from the armature's axes to those of the figure standing upright, as motion.pose takes its angles: none for most rigs, and for one that is no person's."""
    p = person(rig); return p.frame if p else Matrix.Identity(3)


def _deg(a): return math.degrees(a)


def _elbow_way(arm, ahead, up):
    """Which way an elbow folds from an upper arm that points along `arm` at rest: to the front, and up from an arm that is itself drawn to the
    front (within 26 degrees, a house value: there "to the front" tips over from up to down as the arm passes the level). runs.py asks here too."""
    return _flat(up if arm.dot(ahead) > .9 else ahead, arm)


def _flat(v, axis): return (v - axis * v.dot(axis)).normalized()


def _angle(a, b): return _deg(math.atan2(a.cross(b).length, a.dot(b)))


def _about(axis, a, b):
    """The turn about this axis, in radians, that brings a over b."""
    return math.atan2(axis.dot(a.cross(b)), a.dot(b) - a.dot(axis) * b.dot(axis))


def _soft(x, a, b): t = max(0.0, min(1.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)


def _split(R, axis):
    """A turn taken apart into (degrees about this axis, what is left of it, done before that turn: a nod of a head that is turned is still a nod)."""
    q = R.to_quaternion() if hasattr(R, 'to_quaternion') else R.copy()
    v = Vector((q.x, q.y, q.z)).dot(axis); a = 2 * math.atan2(v, q.w); a = (a + math.pi) % (2 * math.pi) - math.pi
    return _deg(a), Quaternion(axis, a).inverted() @ q


def _hinge_measure(p, joint, s, d):
    """A hinge whose lower bone points along d: how far it is folded, and how far off its axis. Forearm and shin turn about their own upper bone with the
    shoulder and the hip, and a key on the lower bone alone looks the same: so a fold is only backward, or across the knee, where no turn of
    the upper bone could have brought it (house: 45 degrees of turn at the hip, 135 at the shoulder)."""
    t, c = (p.rest(k + s) for k in BASE[joint]); ways = p.folds(joint, s); bend = _angle(t, d); off = [_about(t, w, d) for w in ways]; span = _about(t, ways[0], ways[-1])
    inside = len(ways) > 1 and min(0, span) <= off[0] <= max(0, span) and bend > 1; near = min(range(len(ways)), key=lambda i: abs(off[i])); dev = 0.0 if inside else abs(_deg(off[near]))
    lean = lambda v, w: _deg(math.asin(max(-1.0, min(1.0, v.dot(t.cross(w)))))); side = 0.0 if inside else abs(lean(d, ways[near]) - lean(c, ways[near]))
    back = dev > 135; across = joint == 'knee' and 45 < dev <= 135
    return {'bend': 0.0 if back else bend, 'bend backward': bend if back else 0.0, 'sideways': 0.0 if back or across else side, **({'across': side if across else 0.0} if joint == 'knee' else {})}


def _measure(p, joint, s, R):
    """{movement: degrees} of one joint, when what it carries is turned by R against what it hangs from (both about the axes at rest). The
    movements are those of LIMITS, and 'sideways' and 'across' for a hinge; the two ways of one axis are two movements, and only one of them is over 0.
    Each angle is the one between two bones, so none of them jumps where a limb passes the level."""
    both = lambda a, x, y: {x: max(a, 0.0), y: max(-a, 0.0)}; up, ahead, left = p.up, p.ahead, p.left
    if joint in ('knee', 'elbow'): return _hinge_measure(p, joint, s, R @ p.rest(BASE[joint][1] + s))
    if joint == 'forearm':
        u = p.rest('low' + s); d = R @ u; turn, _ = _split(u.rotation_difference(d).inverted() @ R.to_quaternion(), u); turn = turn * (1 if s == '.L' else -1) + (p.palm(s) or 0)
        return both((turn + 180) % 360 - 180, 'turn palm down', 'turn palm up')
    if joint in ('hip', 'shoulder'):
        d = R @ p.rest(BASE[joint][1] + s); a = _angle(-up, d); f = d.dot(ahead) / max(math.hypot(d.dot(ahead), d.dot(left)), 1e-9)      # a: how far from hanging; f: 1 ahead, 0 to the side, -1 behind
        if joint == 'shoulder': return {'raise': a + 2 * (180 - a) * _soft(-f, .85, .97) * _soft(a, 100, 125)}      # past upright is counted on only where the arm stands straight behind the head; drawn back beside the body it has no number
        level = d.dot(up) > 0; back = _deg(math.asin(max(0.0, min(1.0, -d.dot(ahead)))))      # behind the body's own plane, wherever else the leg goes
        if not level: return both(_deg(math.atan2(d.dot(ahead), -d.dot(up))) if d.dot(ahead) > 0 else -back, 'lift forward', 'go back')
        if f > .5: return {'lift forward': a, 'go back': 0.0}
        if f < -.85: return {'lift forward': 360 - a, 'go back': 0.0} if a > 135 else {'lift forward': 0.0, 'go back': a}      # a knee pulled past the head, a leg kicked up behind
        return {'lift forward': min(a, 90.0) if f > 0 else 0.0, 'go back': back}                # a leg spread high to the side has no number
    if joint == 'ankle':                                    # between foot and shin, so that toes turned out and a foot rolled over change nothing
        t, c = p.rest('shin' + s), p.rest('foot' + s); d = _split(R, t)[1] @ c; drawn = -t.dot(up) < .9; zero = _angle(t, c) if drawn else 90 - _deg(math.asin(max(-1, min(1, -c.dot(up)))))      # a flat sole under an upright shin; where the shin is drawn leaning, as on an animal's foot, the rest pose
        a = _angle(t, d); over = d.dot(_flat(c, t)) < 0
        return both((360 - a if a > 90 else -a) - zero if over else a - zero, 'bend up', 'point')
    turn, swing = _split(R, up); v = swing @ up
    if joint == 'trunk': return {'turn': abs(turn)}
    lean = _angle(up, v); w = math.hypot(v.dot(ahead), v.dot(left)) or 1; return {**both(lean * v.dot(ahead) / w, 'bow', 'tip back'), 'turn': abs(turn), 'tilt': abs(lean * v.dot(left) / w)}


def _turned(p, name):
    """How a bone stands now against its rest, as a turn about the axes of the standing figure."""
    pb = p.rig.pose.bones[name]; F = p.frame.to_quaternion(); return (F @ pb.matrix.to_quaternion() @ pb.bone.matrix_local.to_quaternion().inverted() @ F.inverted()).normalized()


def _shown(rig):
    """Every look at a pose asks this first: a rig that shows its rest position, or is in edit mode, would be found without a fault whatever its clip says."""
    import motion
    motion._posed(rig)


def angles(rig, names=None, who=None):
    """{(joint, side): {movement: degrees}} of the pose the rig stands in now: constraints, IK and drivers included. {} when the rig is not a person's."""
    _shown(rig); p = who or person(rig, names); out = {}
    if not p: return out
    for joint in BASE:
        for s in ('.L', '.R') if joint in SIDED else ('',):
            if p.path(joint, s) is None: continue
            a, c = (p.bone[k + (s if k not in MIDDLE else '')] for k in BASE[joint])
            out[joint, s] = _measure(p, joint, s, (_turned(p, a).inverted() @ _turned(p, c)).to_matrix())
    return out


DOES = {'bend': 'bends', 'bend backward': 'bends backward', 'turn palm down': 'turns the palm down', 'turn palm up': 'turns the palm up', 'lift forward': 'lifts the thigh forward', 'go back': 'takes the thigh back',
        'bend up': 'bends the foot up', 'point': 'points the foot', 'raise': 'raises the arm', 'bow': 'bows', 'tip back': 'tips back', 'turn': 'turns', 'tilt': 'tilts'}


def _say(p, joint, s, move, a, frame=None):
    """The finding for one angle, or None while it is inside what people do."""
    who = f'the {joint} {"" if not s else "on the left " if s == ".L" else "on the right "}'.rstrip(); when = '' if frame is None else f' at frame {frame:g}'
    if move in ('sideways', 'across'):
        if a <= HINGE: return None
        if move == 'across': return must(f'{who} bends {a:.0f} degrees sideways{when}: a knee is a hinge and only folds back', 'Turn or spread the thigh, and keep the shin on its one axis')
        if joint == 'elbow': return should(f'{who} bends {a:.0f} degrees sideways{when}: an elbow is a hinge', 'Turn the upper arm about its own length first and bend the forearm forward from there. joints.raise_arm(rig, "L", {...}, ahead=, elbow=, turn=) does both in one call, for a wave, a salute or a hand on the hip')
        return should(f'{who} folds {a:.0f} degrees off its axis{when}: a knee is a hinge', 'Turn the thigh about its own length first, and fold the shin straight back from there (joints.bend_knee)')
    mean, most = LIMITS[joint][move]; does = DOES[move]; past = f'{who} {does} {a:.0f} degrees{when}'
    if a > most + .5:
        if joint == 'trunk': return should(f'{past}; the rib cage gives nearly nobody more than {most}, and the small of the back adds only some degrees', 'Turn the hips and the feet too, so that the back does less')
        if joint == 'forearm' and p.palm(s) is None: return note(f'{past} from the pose the rig was built in; the most that was measured on anyone is {most}, from the thumb ahead', 'The rig has no thumb that says how its palm stands at rest, so look at the hand')
        return must(f'{past}; {"nearly nobody goes past" if joint in DERIVED else "the most that was measured on anyone is"} {most}', f'Stay under {mean}, which is what people reach on average, and let the next joint do the rest. If it is meant, key it with meant=True')
    if a > mean + (most - mean) / 3: return note(f'{past}: more than the {mean} that people reach on average (the most is {most})', 'Right for a supple person or a full effort, too much for a pose held at ease')
    return None


def _ask(p, turns):
    """{(joint, side, movement): {frame: degrees}} for {bone: {frame: turn about the axes of the standing figure}}: each joint those bones have a part in, its other bones taken
    at rest."""
    out = {}
    for joint in BASE:
        for s in ('.L', '.R') if joint in SIDED else ('',):
            path = p.path(joint, s) or ()
            if not any(b in turns for b in path): continue
            for f in sorted({f for b in path for f in turns.get(b, ())}):
                R = Matrix.Identity(3)
                for b in reversed(path):                    # from the trunk outward, each on top of the one it hangs from
                    q = turns.get(b, {}).get(f)
                    if q is not None: R = R @ (q.to_matrix() if isinstance(q, Quaternion) else q)
                for move, a in _measure(p, joint, s, R).items(): out.setdefault((joint, s, move), {})[f] = a
    return out


def _worst(p, rows):
    out = []
    for (joint, s, move), at in rows.items():
        f = max(at, key=at.get); x = _say(p, joint, s, move, at[f], f)
        if x: out.append(x)
    return out


_TOLD = set()


def allow(rig, bone, turns, names=None):
    """What motion.pose asks before it keys this one bone: the findings for {frame: turn about the axes of the standing figure}, the other bones of each joint
    taken at rest. Worst of each movement only. [] for a rig that is not a person's; where it has arms and legs all the same, the reason is said, once for each rig."""
    p, why = _who(rig, names); named = lambda words: any(w in b.name.lower() for b in rig.data.bones for w in words)
    if not p:
        if rig.session_uid in _TOLD or not (named(('arm', 'elbow')) and named(('leg', 'knee', 'thigh', 'calf', 'shin'))): return []
        _TOLD.add(rig.session_uid); return finding.about([note(f'the joints of {rig.name} are not held against what people do: it {why.split(":")[0]}', 'Right for an animal. For a person, name the bones as figure.body does (upper arm.L, forearm.L, thigh.L, shin.L) and draw it standing, or look with joints.check(rig, names={...})')], rig.name, 'motion.pose')
    return finding.about(_worst(p, _ask(p, {bone: turns})), rig.name, 'motion.pose')


def _clip(rig): return rig.animation_data.action if rig.animation_data else None


def _tracks(act, slot):
    """{(data path, index): curve} of what one slot of a clip moves."""
    return {(c.data_path, c.array_index): c for layer in act.layers for strip in layer.strips for bag in strip.channelbags if bag.slot == slot for c in bag.fcurves} if act and slot else {}


def _stood(p, C, bones, f):
    """{bone: its turn against its parent} at a frame, out of the curves of a clip: as keyed, or as the bone stands where it has no key."""
    out = {}; F = p.frame.to_quaternion()
    for b in bones:
        pb = p.rig.pose.bones[b]; path = f'pose.bones["{b}"].rotation_quaternion'; rest = F @ pb.bone.matrix_local.to_quaternion()
        q = Quaternion([C[path, i].evaluate(f) if (path, i) in C else pb.rotation_quaternion[i] for i in range(4)]) if pb.rotation_mode == 'QUATERNION' else pb.matrix_basis.to_quaternion(); out[b] = rest @ q.normalized() @ rest.inverted()
    return out


def _keys(C, bones): return sorted({round(k.co[0], 2) for b in bones for i in range(4) for k in (C[f'pose.bones["{b}"].rotation_quaternion', i].keyframe_points if (f'pose.bones["{b}"].rotation_quaternion', i) in C else ())})


def _noted(act):
    """What is meant in a clip: [joint and movement, the bones that were keyed as meant, the frame, the degrees of the whole joint there, the first key those bones had then]."""
    return json.loads(act['meant']) if act and isinstance(act.get('meant'), str) else []


def sound(p, what):
    """Stop where a bone the feet depend on is scaled or moved off its place: the helpers key turns, and would walk on a shin that is a third longer than they know."""
    off = [(n, 'scale' if any(abs(x - 1) > .005 for x in pb.scale) else 'location') for k, n in p.bone.items() if k[:-2] in ('leg', 'shin', 'foot', 'toe') or k == 'hips' for pb in (p.rig.pose.bones[n],)
           if any(abs(x - 1) > .005 for x in pb.scale) or k != 'hips' and pb.location.length > .005 * pb.bone.length]
    if off: n, x = off[0]; raise ValueError(f'{what}: {", ".join(dict.fromkeys(n for n, _ in off))} of {p.rig.name} {"is" if len(off) == 1 else "are"} scaled or moved by hand, so the feet would not stand where they should. Nothing was keyed. Set it back first: {p.rig.name}.pose.bones["{n}"].{x} = {(1, 1, 1) if x == "scale" else (0, 0, 0)}')


def _mean_it(rig, keyed, meant, names=None):
    """Remember in the clip which poses past a limit are meant: of the whole joint as it stands at that key, whatever bone was keyed. A bone keyed again at that frame without meant=True is no longer meant there."""
    act = _clip(rig); p = person(rig, names)
    if not act or not p or not (meant or 'meant' in act): return
    own = [x for x in _noted(act) if not any(abs(x[2] - f) < .01 for b in x[1] for f in keyed.get(b, ()))]; C = _tracks(act, rig.animation_data.action_slot)
    for joint in BASE if meant else ():
        for s in ('.L', '.R') if joint in SIDED else ('',):
            path = p.path(joint, s) or (); mine = [b for b in path if b in keyed]
            for f in sorted({f for b in mine for f in keyed[b]}):
                for move, a in _whole(p, joint, s, C, path, f).items():
                    x = _say(p, joint, s, move, a, f)
                    if x and x.severity != 'note': own.append([f'{joint}{s} {move}', mine, f, a, (_keys(C, mine) or [f])[0]])
    if own: act['meant'] = json.dumps(own)
    elif 'meant' in act: del act['meant']


def _whole(p, joint, s, C, path, f):
    """{movement: degrees} of one joint at a frame of a clip."""
    R = Quaternion(); T = _stood(p, C, path, f)
    for b in reversed(path): R = R @ T[b]
    return _measure(p, joint, s, R.to_matrix())


def _known(act, slot, when=lambda f: f):
    """[(joint and movement, is it meant at this frame of the scene?, up to how many degrees)]: from the key before the meant one to the key after it. when: the frame of the clip that the scene's frame shows."""
    out = []; C = _tracks(act, slot)
    for key, bones, f, most, first in _noted(act):
        K = _keys(C, bones)
        if K and not any(abs(k - f) < .01 for k in K): f += K[0] - first      # the whole clip was moved
        a, b = max((k for k in K if k < f - .01), default=-math.inf), min((k for k in K if k > f + .01), default=math.inf); out.append((key, lambda x, a=a, b=b: a - .01 <= when(x) <= b + .01, most))
    return out


def _shows(x):
    """The frame of its clip that a strip shows at a frame of the scene, repeats, scale and direction included."""
    long = (x.action_frame_end - x.action_frame_start) * x.scale or 1
    def when(f):
        t = f - x.frame_start; t = long if t >= x.frame_end - x.frame_start and abs(t / long - round(t / long)) < 1e-6 else t % long
        return x.action_frame_start + (long - t if x.use_reverse else t) / x.scale
    return when


def _played(rig):
    """(first frame, last frame, what is meant) of what moves this rig: its clip, or the strips of its tracks when it has none. (None, None, []) when it only stands."""
    ad = rig.animation_data; act = _clip(rig)
    if act and len(act.layers): return *(round(x) for x in act.frame_range), _known(act, ad.action_slot)
    strips = [x for t in ad.nla_tracks if not t.mute for x in t.strips if not x.mute and x.action] if ad and ad.use_nla else []
    if not strips: return None, None, []
    return math.floor(min(x.frame_start for x in strips)), math.ceil(max(x.frame_end for x in strips)), [k for x in strips for k in _known(x.action, x.action_slot, _shows(x))]


def check(rig, start=None, end=None, step=1, names=None, meant=(), quiet=False):
    """Every joint against LIMITS, as the skeleton really stands on each frame from start to end (left out: the length of the clip, or of the strips on
    its tracks, or the pose that stands now when there is neither). Past the mean is a note, past the most or a knee sideways a must fix, an elbow sideways a should fix. What was
    keyed with pose(meant=True), or is named in meant=('shin.L', ...), is a note, as far as it was meant. It looks at the whole joint, so it also finds what no single
    key shows: neck and head that each turn a little too far, a collarbone and an arm, a foot that IK has bent. Movements without a number (UNJUDGED) it cannot judge, and says so."""
    if 'fourlegs' in rig: return _check_four(rig, start, end, step, meant, quiet)
    (p, why), notes = _who(rig, names), []
    if not p: return finding.done([note(f'no joint of {rig.name} was measured: it {why}', 'Right for an animal or a prop. A person is drawn standing, with the trunk along an axis of the armature' if 'Name them' not in why else '')], rig.name, 'joints.check', quiet)
    a, b, known = _played(rig); start, end = (a, b) if start is None else (start, start if end is None else end)
    sc = bpy.context.scene; now = sc.frame_current, sc.frame_subframe; rows, fine, seen = {}, {}, set()
    kept = [(pb.name, pb.location.copy(), pb.rotation_quaternion.copy(), pb.rotation_euler.copy(), tuple(pb.rotation_axis_angle), pb.scale.copy()) for pb in rig.pose.bones] if start is not None else []      # a pose that is not keyed yet would be lost to the frames
    try:
        for f in [None] if start is None else range(start, end + 1, step):
            if f is None: bpy.context.view_layer.update()
            else: sc.frame_set(f)
            for (joint, s), row in angles(rig, who=p).items():
                seen.add((joint, s))
                for move, a in row.items():
                    ok = any(k == f'{joint}{s} {move}' and a <= most + 3 and (f is None or inside(f)) for k, inside, most in known) or any(b in meant for b in p.path(joint, s)); (fine if ok else rows).setdefault((joint, s, move), {})[f] = a
    finally:
        if start is not None: sc.frame_set(now[0], subframe=now[1])
        for name, at, quat, euler, axis, scale in kept:
            pb = rig.pose.bones[name]; pb.location, pb.rotation_quaternion, pb.rotation_euler, pb.rotation_axis_angle, pb.scale = at, quat, euler, axis, scale
        if kept: bpy.context.view_layer.update()
    notes = _worst(p, rows); notes += [note(x.seen, 'It was keyed as meant') for x in _worst(p, fine) if x.severity != 'note']
    return finding.done(notes, rig.name, 'joints.check', quiet, f'{rig.name}: {len(seen)} joints stay inside what people do. Not judged, for want of a measured number: {UNJUDGED}')


def _check_four(rig, start, end, step, meant, quiet):
    """check() for a skeleton of fourlegs.fit, with each leg's table as the rig holds it. A leg on toes has a dog's measured ranges: past a mean is a
    note, two standard deviations further a must fix. A hoof or a whole foot has none: a joint folding the wrong way is a should fix, and a dog's
    mean passed is a note. Every leg bone in its side plane."""
    import fourlegs
    try: info = fourlegs._info(rig, 'joints.check')
    except ValueError as e: return finding.done([should(str(e), 'Give the bones their names back, or fit again', check='joints.check')], rig.name, 'joints.check', quiet, '')
    a, b, _ = _played(rig); start, end = (a, b) if start is None else (start, start if end is None else end)
    sc = bpy.context.scene; now = sc.frame_current, sc.frame_subframe; worst, aside, seen = {}, {}, set()
    try:
        for f in [None] if start is None else range(start, end + 1, step):
            if f is None: bpy.context.view_layer.update()
            else: sc.frame_set(f)
            for (joint, s), x in fourlegs.angles(rig).items():
                seen.add((joint, s)); lo, hi = LIMITS_FOUR[joint]; past = max(lo - x, x - hi)
                if past > .5:
                    far = (past - 2 * SPREAD_FOUR[joint][x > hi], past, x, f); worst[joint, s] = max(far, worst.get((joint, s), far))
            for n, x in fourlegs.off_plane(rig).items():
                if x > max(HINGE, aside.get(n, (0,))[0]): aside[n] = (x, f)
    finally:
        if start is not None: sc.frame_set(now[0], subframe=now[1])
    notes = []; at = lambda f: '' if f is None else f' at frame {f:g}'
    for (joint, s), (over, _, x, f) in sorted(worst.items()):
        leg = fourlegs._leg(info, joint, s); names = [n for n in [*leg['bones'], leg['blade']] if n]; lo, hi = LIMITS_FOUR[joint]; sd = SPREAD_FOUR[joint]
        side = 'left' if s == '.L' else 'right'; wrong = x - 180 > fourlegs.WRONG.get(joint, 999)
        said = f'the animal\'s {joint} on the {side} stands at {x:.0f} degrees{at(f)}; a dog\'s goes from {lo}\u00b1{sd[0]} folded to {hi}\u00b1{sd[1]} open'
        if any(n in meant for n in names): notes.append(note(said, 'It is named in meant=', object=s))
        elif leg.get('table') == 'dog' and over > .5: notes.append(must(f'the animal\'s {joint} on the {side} stands at {x:.0f} degrees{at(f)}, more than two deviations past the mean of dogs ({lo} to {hi})', 'Shorten the step or lower the fold there. If it is meant, name a bone of that leg in meant=', object=s))
        elif leg.get('table') == 'dog': notes.append(note(said, 'Past the mean, which sound dogs do', object=s))
        elif wrong: notes.append(should(f'the animal\'s {joint} on the {side} bends {x - 180:.0f} degrees the wrong way{at(f)}', 'Fold it the other way: no leg goes there', object=s))
        else: notes.append(note(said + ' (measured on dogs: no table for this foot)', 'Look at the leg there', object=s))
    notes += [should(f'{n} leaves the side plane of its leg by {x:.0f} degrees{at(f)}: these joints are hinges', 'Turn the whole leg at the shoulder or hip, and fold the lower joints in one plane') for n, (x, f) in sorted(aside.items())]
    return finding.done(notes, rig.name, 'joints.check', quiet, f'{rig.name}: {len(seen)} joints stay inside what a dog\'s do. Not judged, for want of a number: paw, fetlock and toes, neck, back and tail')


# ------------------------------------------------------------------ movements that several joints share
def _steps(table, most=45):
    """{frame: value or tuple}: the frames that need a key so that no step is over `most`."""
    F = sorted(table); one = lambda v: v if isinstance(v, (tuple, list)) else (v,); out = set(F)
    for a, b in zip(F, F[1:]):
        n = min(max(1, math.ceil(max(abs(j - i) for i, j in zip(one(table[a]), one(table[b]))) / most)), b - a); out |= {a + round((b - a) * k / n) for k in range(n)}
    return out


def _value(table, f):
    """The value of {frame: number or tuple} at any frame: slow out of a key and into the next, held before the first and after the last."""
    F = sorted(table); one = lambda v: tuple(v) if isinstance(v, (tuple, list)) else (v,); a = max((x for x in F if x <= f), default=F[0]); b = min((x for x in F if x >= f), default=F[-1])
    if a >= b: return one(table[a] if f >= F[0] else table[F[0]])
    t = _soft(f, a, b); return tuple(i + (j - i) * t for i, j in zip(one(table[a]), one(table[b])))


def _curve(frames, most=45):
    """{frame: value} with enough keys in between that no step is over `most`. Values are numbers or tuples."""
    return {f: _value(frames, f) for f in sorted(_steps(frames, most))}


def ready(rig, bones, what=''):
    """Refuse to key bones that would not follow their keys: another rotation mode, a constraint or IK that overrides them, or controls that are not the bones that carry the skin."""
    P = rig.pose.bones; B = rig.data.bones; bones = [b for b in bones if b in P]; held = {}
    other = [b for b in bones if P[b].rotation_mode != 'QUATERNION']
    if other: raise ValueError(f'{what}{", ".join(other[:4])} {"is" if len(other) == 1 else "are"} set to another rotation mode than quaternion, so the keys would move nothing. Set it first: for b in {rig.name}.pose.bones: b.rotation_mode = "QUATERNION" (keys they have in the other mode are lost to them). Nothing was keyed')
    limbs = [b for b in bones if not B[b].use_deform and any(w in b.lower() for w in ('thigh', 'shin', 'arm', 'leg', 'calf'))]; skinned = {b.name.lower() for b in B if b.use_deform}
    if limbs and any(w in n for n in skinned for w in ('thigh', 'shin', 'arm', 'leg', 'calf')): raise ValueError(f'{what}{", ".join(limbs[:4])} only steer: other bones carry the skin, and follow them only as their constraints are set. Use the skeleton that carries the skin, without its controls, or name its bones: names={{"leg.L": "...", ...}}. Nothing was keyed')
    for pb in P:
        for c in pb.constraints:
            if c.mute or c.influence == 0: continue
            b = pb; n = (c.chain_count or 10 ** 6) if c.type == 'IK' else 1
            while b and n: held.setdefault(b.name, f'{c.type} on {pb.name}') if b.name in bones else None; b = b.parent; n -= 1
    for d in rig.animation_data.drivers if rig.animation_data else ():
        for b in bones:
            if d.data_path.startswith(f'pose.bones["{b}"]') and not d.mute: held.setdefault(b, 'a driver')
    if held: raise ValueError(f'{what}{", ".join(f"{b} ({why})" for b, why in list(held.items())[:4])} would not follow the keys: something else moves {"it" if len(held) == 1 else "them"}. Remove or mute that first (motion.ik adds an IK constraint). Nothing was keyed')


def _put(rig, turns, moves=None, meant=False, names=None, what='pose: '):
    """Key several bones as one pose: {bone: {frame: turn about the axes at rest}}. The limits are asked of whole joints, before the first key is set."""
    import motion
    p = person(rig, names); ready(rig, turns, what); rows = _ask(p, turns); past = finding.about(_worst(p, rows), rig.name, 'motion.pose') if not meant else []
    if any(x.severity == 'must fix' for x in past): raise ValueError(what + '; '.join(x for x in past if x.severity == 'must fix') + '. Nothing was keyed')
    if past: finding.show(past, '  ')
    for b, t in turns.items(): _key(rig, b, t, (moves or {}).get(b), p)
    _mean_it(rig, turns, meant, names)


def _key(rig, bone, turns, moves=None, p=None):
    """Plain keys for one bone: nothing is asked and nothing remembered. p: the turns and moves are those of this standing figure, and are given to the armature in its own axes."""
    import motion
    back = p.frame.transposed() if p else Matrix.Identity(3); turned = lambda R: back @ (R.to_matrix() if isinstance(R, Quaternion) else R) @ back.transposed()
    motion.pose(rig, bone, {f: tuple(_deg(a) for a in turned(R).to_euler('XYZ')) for f, R in turns.items()}, {f: tuple(back @ Vector(v)) for f, v in moves.items()} if moves else None, meant=None)


def _need(rig, names, *parts):
    p, why = _who(rig, names)
    if not p: raise ValueError(f'{rig.name} {why}')
    gone = [x for x in parts if x not in p.bone]
    if gone: raise ValueError(f'{rig.name} has no bone for {", ".join(gone)}. Name it: names={{"{gone[0]}": "..."}}')
    return p


def collarbone(raised):
    """How far the collarbone lifts when the arm stands at this many degrees from hanging. Measured: about 10 of 117 degrees (upper arm, shoulder blade and
    collarbone 9 : 2 : 1), and nearly nothing in the first 30 degrees, where the shoulder blade too hardly moves. Straight between and beyond."""
    return max(0.0, raised - 30) * 10 / 87


def raise_arm(rig, side, frames, ahead=0, elbow=None, turn=0, names=None, meant=False):
    """Raise an arm: {frame: degrees from hanging}, 90 level, 180 straight up. side: 'L' or 'R' (the character's own). ahead: 0 out to the side, 90 to the front, or between.
    The collarbone follows late and by its measured share; the upper arm, whose bone also stands for the shoulder blade that a rig of
    this kind has not, does the rest, so that the arm ends where it was asked. elbow: degrees of bend; turn: degrees the upper arm is
    turned about its own length, which is what lets a forearm stand up from an arm that is level to the side (90: a wave); to the front it stands up without. ahead, elbow and turn take {frame: degrees}
    too; a plain elbow or turn comes with the raise: none of it while the arm hangs, all of it where the arm is highest."""
    s = '.' + side[-1].upper(); p = _need(rig, names, 'arm' + s, 'low' + s); has = 'clavicle' + s in p.bone; top = max(frames.values())
    if top > 180 or min(frames.values()) < 0: raise ValueError(f'raise_arm: {max(frames.values(), key=abs):g} degrees; 0 hangs and 180 is straight up. An arm that goes behind the back is a pose of its own: motion.pose')
    grown = lambda v: v if isinstance(v, dict) else {f: v * (a / top if top else 1) for f, a in frames.items()}; way, turn = ahead if isinstance(ahead, dict) else {min(frames): ahead}, grown(turn)
    out = p.left if s == '.L' else -p.left; u = p.rest('arm' + s); w = 1 if s == '.L' else -1; C, A = {}, {}
    for f in sorted(_steps(frames) | _steps(way) | _steps(turn)):
        (a,), (h,), (r,) = (_value(x, f) for x in (frames, way, turn)); h = math.radians(h); d = -p.up * math.cos(math.radians(a)) + (out * math.cos(h) + p.ahead * math.sin(h)) * math.sin(math.radians(a))
        lift = Quaternion(p.ahead, math.radians(w * collarbone(a) if has else 0)); C[f] = lift
        hang = u.rotation_difference(-p.up); axis = (-p.up).cross(out * math.cos(h) + p.ahead * math.sin(h)); A[f] = lift.inverted() @ Quaternion(d, math.radians(-w * r)) @ Quaternion(axis, math.radians(a)) @ hang      # from hanging, straight up that way: the same for arms drawn level or hanging
    _put(rig, {**({p.bone['clavicle' + s]: C} if has else {}), p.bone['arm' + s]: A, **(_folded(p, 'elbow', s, grown(elbow)) if elbow is not None else {})}, meant=meant, names=names, what='raise_arm: ')
    return rig


def bend_elbow(rig, side, frames, names=None, meant=False):
    """Bend an elbow on its one axis: {frame: degrees}, 0 straight."""
    return _fold(rig, 'elbow', side, frames, names, meant)


def bend_knee(rig, side, frames, names=None, meant=False):
    """Bend a knee on its one axis: {frame: degrees}, 0 straight."""
    return _fold(rig, 'knee', side, frames, names, meant)


def _hinge(p, joint, s):
    """(the axis a hinge turns about, at rest; how far it is bent at rest)."""
    t, c = (p.rest(k + s) for k in BASE[joint]); way = p.fold(joint, s); return t.cross(way), _deg(math.atan2(c.dot(way), c.dot(t)))


def _folded(p, joint, s, frames): axis, has = _hinge(p, joint, s); return {p.bone[BASE[joint][1] + s]: {f: Quaternion(axis, math.radians(a - has)) for f, (a,) in _curve(frames).items()}}


def _fold(rig, joint, side, frames, names, meant):
    s = '.' + side[-1].upper(); p = _need(rig, names, BASE[joint][1] + s); _put(rig, _folded(p, joint, s, frames), meant=meant, names=names, what=f'bend_{joint}: '); return rig


NECK = {'bow': .22, 'tip back': .41, 'turn': .5, 'tilt': .5}      # the head bone's share: the top two joints of the neck. Nod: measured 8.7 of 39.9 and 24.7 of 60.5 degrees; turn: as much as the rest of the neck together; tilt: no number found, halves


def look(rig, frames, names=None, meant=False):
    """Turn the head: {frame: (nod, turn, tilt)} degrees against the chest. Nod forward is over 0, turn to the character's own left over 0, tilt to its
    left over 0. Neck and head share it as the joints of a neck do, so that the throat bends and not only the chin."""
    p = _need(rig, names, 'head'); N, H = {}, {}; split = 'neck' in p.bone and p.bone['neck'] != p.bone['head']
    def turn(n, t, l): return Quaternion(p.up, math.radians(t)) @ Quaternion(p.ahead, math.radians(-l)) @ Quaternion(p.left, math.radians(n))
    for f, (n, t, l) in _curve(frames).items():
        k = NECK['bow' if n > 0 else 'tip back'] if split else 1; q = turn(n, t, l); N[f] = turn(n * (1 - k), t * (1 - NECK['turn']), l * (1 - NECK['tilt'])) if split else q; H[f] = N[f].inverted() @ q if split else q
    _put(rig, {**({p.bone['neck']: N} if split else {}), p.bone['head']: H}, meant=meant, names=names, what='look: '); return rig


# ------------------------------------------------------------------ standing: the skeleton in numbers, its weight, and legs that reach the ground
class Body:
    """The rest skeleton of a person in plain numbers, to place it without the scene: where every joint goes for given turns, where its weight is, which
    turns of a leg put a foot where it is wanted, and where the soles are. Lengths are the armature's own, places those of the standing figure (Person.frame)."""
    def __init__(self, p):
        B = p.rig.data.bones; self.p = p; self.bones = list(B); self.head = {b.name: p.head(b.name) for b in B}; self.tail = {b.name: p.tail(b.name) for b in B}
        self.share = {}; self.sole = {s: self._sole(s) for s in ('.L', '.R')}; self.floor = min((q.z for s in self.sole.values() for _, q in s), default=0.0)
        g = p.bone.get; self.ankle = {s: self.head[g('foot' + s)] if g('foot' + s) else self.tail[g('shin' + s)] for s in ('.L', '.R')}
        self.hip = {s: self.head[g('leg' + s)] for s in ('.L', '.R')}; self.tall = sum(h.z for h in self.hip.values()) / 2 - self.floor      # hip joint to ground: the length everything is scaled by

    def _sole(self, s):
        """[(bone, point)] of the outline a foot stands on, from the skin where there is one, else from the bones."""
        p = self.p; rig = p.rig; foot, toe = p.bone.get('foot' + s), p.bone.get('toe' + s); own = {x for x in (foot, toe) if x}; pts = []
        if not foot: return []
        for o in rig_check.skins(rig):
            G = {g.index: g.name for g in o.vertex_groups if g.name in rig.data.bones}; M = p.room().inverted() @ o.matrix_world
            for v in o.data.vertices:
                W = {x: sum(g.weight for g in v.groups if G.get(g.group) == x) for x in own}; most = sum(W.values())
                if most > .5: pts.append((M @ v.co, W.get(toe, 0.0) / most))
        if pts:                                             # what lies ahead of the ball turns with the toes, the rest with the foot, however softly the two blend
            low = min(q.z for q, _ in pts); deep = max(self.head[foot].z - low, 1e-6); a = self.head[foot]; ball = self.head[toe] if toe else None; d = Vector(((ball - a).x, (ball - a).y, 0)) if toe else None
            pts = [(toe if toe and (q - ball).dot(d) > 0 else foot, q, k) for q, k in pts if q.z - low < .3 * deep]; self.share[s] = [k for _, _, k in pts]; pts = [x[:2] for x in pts]
        if len(pts) < 8:
            a = self.head[foot]; t = self.tail[toe or foot]; d = Vector((t.x - a.x, t.y - a.y, 0)); n = d.length; d = d.normalized() if n else p.ahead; w = p.up.cross(d) * .18 * n; z = min(a.z, t.z); ball = self.head[toe] if toe else None
            pts = [(toe if toe and ball and (a + d * k * n - ball).dot(d) > 0 else foot, Vector(((a + d * k * n + w * j).x, (a + d * k * n + w * j).y, z))) for k in (-.3, 0, .35, .7, 1) for j in (-1, 1)]; self.share[s] = [float(n == toe) for n, _ in pts]
        return pts

    def under(self, placed, s):
        """Where the points of a sole are, each carried by foot and toes by its share, as the skin is."""
        foot, toe = self.p.bone.get('foot' + s), self.p.bone.get('toe' + s); return [self.point(placed, foot, q).lerp(self.point(placed, toe, q), k) if toe else self.point(placed, foot, q) for (_, q), k in zip(self.sole[s], self.share[s])]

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
    return {b.name: (_turned(p, b.name), p.frame @ p.rig.pose.bones[b.name].head) for b in p.rig.data.bones}


def hanging(p, b, s, room=.035):
    """The turn that lets an arm hang from a chest that stands upright, far enough out that the hand clears the hips of this figure. room: between the two, for an adult of 1.7 m."""
    g = p.bone; k = b.tall / .87; out = p.left * (1 if s == '.L' else -1); sh = b.head[g['arm' + s]]; far = (b.head[g['low' + s]] - sh).length + (b.tail[g['low' + s]] - b.head[g['low' + s]]).length; wide = abs(b.hip[s].dot(out)) + .08 * k
    own = {g[x] for x in ('hips', 'leg' + s)}
    for o in rig_check.skins(p.rig):
        G = {x.index for x in o.vertex_groups if x.name in own}; M = p.room().inverted() @ o.matrix_world
        wide = max([wide] + [(M @ v.co).dot(out) for v in o.data.vertices if sum(x.weight for x in v.groups if x.group in G) > .8])
    a = math.asin(max(.09, min(.7, (wide + room * k - sh.dot(out)) / far))); return p.rest('arm' + s).rotation_difference(-p.up * math.cos(a) + out * math.sin(a))


def _rests_on(rig, p, b, now):
    """(every point of the figure that touches the lowest level, which feet are among them, whether the skin was asked), in the room. The skin that has the feet, or both hands, counts: a skirt that
    reaches the floor carries nobody. Without one only the soles are known."""
    import numpy as np
    M = p.room(); tall = b.tall * M.median_scale; own = {n for part, n in p.bone.items() if part[:4] in ('foot', 'hand')}; P = []; dg = bpy.context.evaluated_depsgraph_get()
    for o in rig_check.skins(rig):
        G = {g.index for g in o.vertex_groups if g.name in own}
        if sum(1 for v in o.data.vertices if any(g.group in G and g.weight > .5 for g in v.groups)) < 8: continue
        ev = o.evaluated_get(dg); me = ev.to_mesh(); co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); W = np.array(ev.matrix_world); P.append(co.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]); ev.to_mesh_clear()
    soles = {s: [M @ b.point(now, n, q) for n, q in b.sole[s]] for s in b.sole}; A = np.array([tuple(q) for x in soles.values() for q in x]); every = np.concatenate([*P, A]) if P else A; low = every[:, 2].min()
    if not P: ends = [(rig.matrix_world @ v).z for pb in rig.pose.bones if pb.bone.use_deform for v in (pb.head, pb.tail)]; low = min(low, min(ends) + .02 * tall)      # a skeleton alone: something lower than the soles says that it does not stand
    return every[every[:, 2] < low + .02 * tall], sorted(s for s, x in soles.items() if min(q.z for q in x) < low + .02 * tall), bool(P)


def balance(rig, names=None, quiet=False):
    """Would the pose that stands now fall over? {'inside': how far the centre of mass stands inside the outline of what touches the ground (feet, and any knee, hand, seat or back of the skin that is as low), as a share of the leg's
    length (under 0: outside; None: a skeleton without a skin that is not on its feet), 'centre' (in the room), 'feet': which feet are on the ground, 'notes'}. For a pose that is held: a walk, a run and a jump are falls that are
    caught, and stand outside most of the time. The weights are those of an adult's parts; what the figure carries or leans on is not counted."""
    _shown(rig); bpy.context.view_layer.update(); p = _need(rig, names, 'hips', 'foot.L', 'foot.R'); b = Body(p); now = _stands(p); M = p.room(); c = M @ b.weight(now); pts, feet, skin = _rests_on(rig, p, b, now); notes = []
    if not skin and not feet: return {'inside': None, 'centre': c, 'feet': feet, 'notes': finding.done([note('it does not stand on its feet, and a skeleton without a skin does not say what it rests on', 'Bind the body first, and ask again')], rig.name, 'joints.balance', quiet)}
    tall = b.tall * M.median_scale; d = _inside((c.x, c.y), _hull([(q[0], q[1]) for q in pts])) / tall
    if d < -.005: notes.append(should(f'the weight stands {-d * tall * 100:.0f} cm outside what touches the ground: a held pose like this falls over', 'Move the hips over the standing foot, or lean something the other way. Right when it sits or leans on something: a chair or a wall that is not part of the figure is not seen'))
    return {'inside': d, 'centre': c, 'feet': feet, 'notes': finding.done(notes, rig.name, 'joints.balance', quiet, f'{rig.name}: the weight stands over what touches the ground')}


DOWN, UP = (1.95, .95, .68, 1.09), (.49, 1.12, 1.95, 1.32)      # how many degrees the small of the back gives for each degree of the hips, quarter by quarter, bowing and rising


def _back(t, rising=False):
    """The back's part of a bow when this share of the movement is done (0 to 1): more than the hips at first going down, less at first coming up."""
    parts = [r / (1 + r) for r in (UP if rising else DOWN)]; k = min(int(t * 4), 3); return (sum(parts[:k]) + parts[k] * (t * 4 - k)) / sum(parts)


BACK = sum(r / (1 + r) for r in DOWN) / 4                   # over the whole bow: 0.52


def bend(rig, frames, names=None, meant=False, hang=False):
    """Bow forward: {frame: degrees the chest leans from where it stood}, 0 to 110. The small of the back and the hip joints share it as measured, the back first on the way down and the
    hips first on the way up. The feet stay where they stand and the seat goes back as far as keeps the weight over them. Keys hips, spine, chest and legs
    on every frame. Arms and head stay as they are against the chest; hang=True keys the upper arms too, so that they hang straight down from the first key to the last."""
    p = _need(rig, names, 'hips', 'spine', 'chest', 'foot.L', 'foot.R'); b = Body(p); g = p.bone; sound(p, 'bend')
    if max(frames.values()) > 110 or min(frames.values()) < 0: raise ValueError('bend: 0 stands upright and 110 is as far as this goes: with straight legs the hands are on the floor there')
    F = sorted(frames); rows = {}; home = {s: b.ankle[s] for s in ('.L', '.R')}; far = {s: (b.ankle[s] - b.hip[s]).length for s in home}; still = b.weight(b.place({})).dot(p.ahead); split = g['spine'] != g['chest']; plumb = {s: hanging(p, b, s) for s in home if 'arm' + s in g} if hang else {}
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
            for s, q in plumb.items(): turns[g['arm' + s]] = (hips @ part @ part if split else hips @ part).inverted() @ q
            rows[k] = dict(turns), move.copy()
    _put(rig, {n: {k: r[0][n] for k, r in rows.items()} for n in rows[F[0]][0]}, {g['hips']: {k: tuple(r[1]) for k, r in rows.items()}}, meant=meant, names=names, what='bend: ')
    return rig
