import sys; sys.path.insert(0, __import__('os').path.dirname(__file__))
from body2 import *
import numpy as np
# ANSUR II, mean of the men's and women's values as a share of stature (see medical_anthropometry_and_joints.md); (men, women)
# A record of the trial, kept as it was run. The ranges the kit checks against are ADULT and GIRTH in
# skills/blender-character-modeling/scripts/figure_check.py: change them there. GIRTH is the mean of each pair below.
# 'shoulder joints apart' is derived (a tenth of the bony shoulder breadth in from each tip), not a survey measure.
REF = [('shoulder joint height (acromion less ~0.02)', .800, .800), ('hip joint height (about the top of the trochanter)', .513, .519), ('crotch height', .482, .480), ('knee height', .280, .286), ('ankle height', .042, .039),
       ('upper arm (shoulder joint to elbow)', .172, .172), ('forearm', .153, .148), ('hand', .110, .111), ('shoulder to fingertip', .435, .431), ('thigh (hip joint to knee)', .233, .233), ('shin', .238, .248), ('foot length', .154, .151),
       ('shoulder joints apart', .216, .193), ('widest at the shoulders', .291, .277), ('chest depth', .145, .152), ('waist breadth', .186, .184), ('waist depth', .135, .131), ('hip joints apart', .099, .106), ('hip breadth', .197, .217), ('buttock depth', .140, .143),
       ('thigh thickness (from girth)', .113, .120), ('calf thickness (from girth)', .071, .073), ('ankle breadth', .043, .041)]
def measure(B, H):
    J = B.joints; P = np.array([B.mesh.matrix_world @ v.co for v in B.mesh.data.vertices]) / H; L = lambda a, c: (J[a] - J[c]).length / H
    lvl = lambda z, dz=.008: P[np.abs(P[:, 2] - z) < dz]
    core = lambda s: s[np.abs(s[:, 0]) < .135]; leg = lambda s: s[(s[:, 0] > .004) & (s[:, 0] < .16)]
    hipz = J['hip.L'].z / H; mid = P[(np.abs(P[:, 0]) < .003) & (P[:, 2] < hipz + .02) & (P[:, 2] > .2)]
    waist = min(((np.ptp(core(lvl(z))[:, 0]), z) for z in np.arange(.57, .67, .01)), key=lambda t: t[0]); calf = max(np.ptp(leg(lvl(z))[:, 1]) for z in np.arange(.17, .26, .01))
    sh = P[(P[:, 2] > J['shoulder.L'].z / H - .03) & (P[:, 2] < J['shoulder.L'].z / H + .04) & (np.abs(P[:, 0]) < J['shoulder.L'].x / H + .05)]
    return [J['shoulder.L'].z / H, hipz, float(mid[:, 2].min()) if len(mid) else float('nan'), J['knee.L'].z / H, J['ankle.L'].z / H, L('shoulder.L', 'elbow.L'), L('elbow.L', 'wrist.L'), L('wrist.L', 'hand.L'),
            L('shoulder.L', 'elbow.L') + L('elbow.L', 'wrist.L') + L('wrist.L', 'hand.L'), L('hip.L', 'knee.L'), L('knee.L', 'ankle.L'), float(np.ptp(leg(P[P[:, 2] < .05])[:, 1])), 2 * J['shoulder.L'].x / H, float(np.ptp(sh[:, 0])),
            float(np.ptp(core(lvl(.727))[np.abs(core(lvl(.727))[:, 0]) < .05][:, 1])), waist[0], float(np.ptp(core(lvl(waist[1]))[:, 1])), 2 * J['hip.L'].x / H, max(float(np.ptp(lvl(z)[np.abs(lvl(z)[:, 0]) < .2][:, 0])) for z in np.arange(.49, .55, .01)),
            max(float(np.ptp(lvl(z)[np.abs(lvl(z)[:, 0]) < .2][:, 1])) for z in np.arange(.49, .55, .01)), float(np.ptp(leg(lvl(.43))[:, 0])), float(calf), float(np.ptp(leg(lvl(J['ankle.L'].z / H + .012))[:, 0]))]
H = 1.7; cols = [('kit, 7.5 heads', measure(f.body(H, 7.5, name='a'), H)), ('kit, 6 heads', measure(f.body(H, 6, name='b'), H)), ('trial', measure(body2(H, name='c'), H))]
print('AUDIT | Measure, as a share of height | Men | Women | ' + ' | '.join(c[0] for c in cols) + ' |'); print('AUDIT |---|---|---|' + '---|' * len(cols))
for i, (name, m, w) in enumerate(REF):
    print(f'AUDIT | {name} | {m:.3f} | {w:.3f} | ' + ' | '.join(f'{c[1][i]:.3f} ({(c[1][i] / ((m + w) / 2) - 1) * 100:+.0f} %)' for c in cols) + ' |')
