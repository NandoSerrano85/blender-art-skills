"""Faults of the hands that hold things (issue 137): the poses, the hold and its checks, the proportions, the curl and what a new clip starts with."""
HA = [A + 'hands.py']
RC = RIG
MO = [A + 'motion.py']
FIG = [C + 'figure.py']
FC = [C + 'figure_check.py']
HERO = ['skills/blender-art-director/scripts/hero.py']
GRIP_CASE = 'a sword off the palm or through the hand, and a fist or a flat hand on it'
SIZES = 'hands of wrong proportions are reported'

FIXES = [
    ('hands: a fist is folded shut', HA,
     "_FIST = [(1, 85, 102, 70, 0), (0, 90, 108, 65, 0),", "_FIST = [(1, 45, 60, 40, 0), (0, 45, 60, 40, 0),", 'test_hands', 'a fist and a pointing hand are closed'),
    ('hands: the fingertips of a fist reach the palm', HA,
     "_FIST = [(1, 85, 102, 70, 0),", "_FIST = [(1, 85, 80, 70, 0),", 'test_hands', 'a fist and a pointing hand are closed'),
    ('hands: the fingertips of a fist do not pass into the palm', HA,
     "(0, 90, 108, 65, 0), (-1, 89,", "(0, 90, 122, 92, 0), (-1, 89,", 'test_hands', 'a fist and a pointing hand are closed'),
    ('hands: the thumb of a fist lies on the fingers', HA,
     "_OVER = [(.83, .38, -.41), (.58, -.48, -.66), (-.50, -.86, -.09)]", "_OVER = [(.72, .58, -.38), (.86, .30, -.41), (.90, .14, -.41)]", 'test_hands', 'a fist and a pointing hand are closed'),
    ('hands: a finger that stands off the held thing is reported', RC,
     "if gap.get(f, 0) > near:", "if False:", 'test_hands', GRIP_CASE),
    ('hands: a part of the hand inside the held thing is reported', RC,
     "if deep.get(who, 0) < -(SOFT if who in ('hand', 'ball') else near):", "if False:", 'test_hands', GRIP_CASE),
    ('hands: a grip off the palm is reported', RC,
     "if palm > max(near, .005):", "if False:", 'test_hands', GRIP_CASE),
    ('hands: a thumb through the fingers is reported', RC,
     "if deep.get('thumb through', 0) < -near:", "if False:", 'test_hands', 'a thumb through the fingers is reported'),
    ('hands: the held thing goes with the hand bone', HA,
     "prop.parent, prop.parent_type, prop.parent_bone = rig, 'BONE', 'hand.' + side", "prop.parent = rig", 'test_hands', 'the fingers close on a sword'),
    ('hands: a character can override a pose', HA,
     "for k, v in table.items(): own[k] = {**own.get(k, {}), **v}", "pass", 'test_hands', 'a character overrides a hand pose'),
    ('hands: a curl outside 0 to 1 is refused', HA,
     "if not 0 <= curl <= 1: raise", "if False: raise", 'test_hands', 'a character overrides a hand pose'),
    ('hands: a new clip starts with the hands hanging', MO,
     "if not act: _hang(target)", "pass", 'test_hands', 'a new clip starts with the hands hanging'),
    ('hands: poses keyed before clip() are still taken over', MO,
     "len(curves(old)) == old.get('hand keys', 0)", "not curves(old)", 'test_hands', 'a new clip starts with the hands hanging'),
    ('hands: the forearm runs evenly into the wrist, with no cuff', FIG,
     "for k in range(far + 1, len(rings) - 1):", "for k in []:", 'test_hands', 'the fingers are bound in a relaxed curl'),
    ('hands: the fingers are bound curled', FIG,
     "if hands: _curl(mesh, names, more, ends, backs)", "pass", 'test_hands', 'the fingers are bound in a relaxed curl'),
    ('hands: a middle finger too long for its palm is reported', FC,
     "if not .8 <= v['middle'] <= 1.25:", "if False:", 'test_hands', SIZES),
    ('hands: the middle finger is the longest', FC,
     "if not (long['middle'] > max(long['index'], long['ring'])", "if False and (long['middle'] > max(long['index'], long['ring'])", 'test_hands', SIZES),
    ('hands: a little finger as long as the ring finger is reported', FC,
     "if not .6 <= v['little'] <= .85:", "if False:", 'test_hands', SIZES),
    ('hands: a short thumb is reported', FC,
     "if not .2 <= v['thumb'] <= 1.4:", "if False:", 'test_hands', SIZES),
    ('hands: the knuckles lie on an arc', FC,
     "if not (along['middle'] >= max(along.values()) - 1e-6", "if False and (along['middle'] >= max(along.values()) - 1e-6", 'test_hands', SIZES),
    ('hands: a hand far from the length of the face is reported', FC,
     "if heads and heads >= 6 and not", "if False and not", 'test_hands', SIZES),
    ('hands: mittens on a grown figure are reported by the build', HERO,
     "if p.get('kit figure') == 'body' and p.get('kit heads', 0) >= 3.5 and", "if False and", 'test_hands', 'mitten hands'),
    ('hands: a chibi keeps its mittens', HERO,
     "p.get('kit heads', 0) >= 3.5", "p.get('kit heads', 0) >= 0", 'test_hands', 'mitten hands'),
]
