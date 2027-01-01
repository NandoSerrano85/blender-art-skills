"""The ratios in the note that are calculated from published values. Standard Python only.

    python "research_notes/People of every age/ratios.py"

Each block names the page its values were copied from (addresses in the note). A ratio of two means is not the mean of the ratios
of single people; the difference is small for lengths but it is there, and no spread is given for a calculated ratio.
"""
from statistics import NormalDist

# PMC7452688, US children, NHANES III 1988-1994, non-Hispanic white and Mexican-American: mean sitting height and leg length, cm
# age: (sitting boys, sitting girls, leg boys, leg girls)
NHANES3 = {2: (51.02, 50.20, 36.65, 36.48), 3: (53.73, 53.03, 41.39, 41.21), 5: (59.20, 58.57, 50.02, 49.85), 7: (64.62, 64.09, 57.50, 57.31),
           9: (69.77, 69.87, 64.26, 64.13), 11: (74.91, 75.83, 70.45, 70.13), 13: (80.53, 80.95, 76.19, 74.10), 15: (86.05, 84.24, 80.74, 75.90), 18: (92.93, 87.00, 85.26, 76.86)}
# PMC10817081, Zhuzhou, China: mean height, sitting height, cm.  age: (height boys, sitting boys, height girls, sitting girls)
ZHUZHOU = {6: (120.4, 67.8, 119.3, 67.4), 7: (125.4, 69.9, 124.1, 69.4), 9: (136.4, 74.3, 136.6, 74.6), 11: (148.6, 79.1, 150.7, 81.1)}
# the same page, Table 1: sitting height / leg length, mean and SD at each age, boys then girls (about 2,500 to 4,100 in each cell but 12)
ZHUZHOU_SITLEG = {6: (1.30, .08, 1.29, .07), 7: (1.27, .08, 1.27, .10), 8: (1.24, .08, 1.24, .08), 9: (1.20, .06, 1.20, .07), 10: (1.17, .06, 1.18, .07), 11: (1.14, .06, 1.17, .07)}
# PMC3481697 and PMC4618330: (stature, sitting height, eye height sitting), mm, boys then girls. Keys: mean age (Yazd), age (the older group)
EYES = {'6.9 / 6.97': ((1187.02, 634.63, 513.60), (1173.90, 627.45, 518.43)), '7.8 / 8.00': ((1255.39, 659.85, 541.21), (1241.30, 659.71, 553.55)),
        '8.7 / 9.00': ((1311.24, 679.90, 558.38), (1297.60, 698.08, 591.59)), '9.8 / 10.05': ((1361.15, 702.57, 587.21), (1349.50, 723.87, 615.51)),
        '11.0 / 11.0': ((1420.83, 734.02, 619.68), (1421.27, 758.70, 652.28)), '12': ((1476.74, 759.22, 643.93), (1495.47, 775.88, 660.97)),
        '13': ((1548.67, 793.01, 677.98), (1534.53, 802.02, 685.96)), '14': ((1610.12, 824.39, 711.48), (1564.79, 821.03, 702.42))}
# PMC3481697 (Yazd, Iran, 2009, school grades 1, 3, 5: mean ages 6.9, 8.7 / 9.0, 11.0) and PMC4618330 (six Iranian groups, 2010, ages 12-14), mm
# age: (stature, sitting height, shoulder width, buttock width sitting, "arm length" = shoulder height less elbow height), boys then girls
IRAN = {'6.9': ((1187.02, 634.63, 271.67, 205.24, 230.26), (1173.90, 627.45, 276.76, 221.04, 241.00)),
        '8.7 / 9.0': ((1311.24, 679.90, 299.60, None, 260.20), (1297.60, 698.08, 300.91, 238.59, 267.95)),     # grade 3 boys' hip row is misprinted on the page: left out
        '11.0': ((1420.83, 734.02, 327.94, 252.49, 285.40), (1421.27, 758.70, 333.18, 264.28, 296.20)),
        '12': ((1476.74, 759.22, 334.52, 276.07, 300.22), (1495.47, 775.88, 339.01, 291.18, 311.69)),
        '14': ((1610.12, 824.39, 370.78, 304.88, 333.17), (1564.79, 821.03, 362.64, 318.17, 327.26))}
# PMC7503358, Prishtina, Kosovo, 2020, mean age 5.6, cm: (height, biacromial, bicristal, arm span), boys then girls
KOSOVO = ((119.33, 27.25, 20.04, 118.29), (117.25, 26.39, 19.44, 115.59))
# PMC13021503, Minnesota twins (born 1972-84), cm: age: (height, shoulder breadth, hip breadth, "face height", head breadth), boys then girls
MINNESOTA = {'11.7': ((149, None, None, 20.7, 14.4), (151, None, None, 20.0, 14.3)), '14.8 / 18.3': ((170, 33.8, 30.4, 21.8, 14.9), (166, 34.2, 34.3, 20.8, 14.6))}
# PMC13796033, Riga, Latvia, 2005-2025: age: % of the 18-year value, boys: (height, head circumference, bizygomatic width), girls the same
LATVIA = {1: ((43.0, 82.4, 75.6), (45.4, 83.4, 77.3)), 2: ((49.3, 86.2, 77.8), (52.5, 87.7, 80.0)), 5: ((61.8, 90.1, 82.8), (66.2, 92.1, 85.6)),
          8: ((72.7, 92.8, 87.1), (77.5, 95.1, 89.7)), 10: ((78.8, 94.0, 89.8), (84.7, 96.9, 92.6)), 12: ((85.7, 94.8, 92.5), (92.9, 98.0, 95.5)), 15: ((98.0, 98.5, 98.6), (98.4, 99.6, 99.7))}
# same page: mean height and bizygomatic (face) width, cm.  age: (height boys, width boys, height girls, width girls)
LATVIA_CM = {1: (77.63, 10.51, 76.10, 10.19), 2: (89.03, 10.81, 88.04, 10.55), 5: (111.77, 11.51, 111.06, 11.29), 8: (131.33, 12.11, 129.97, 11.83), 12: (154.91, 12.86, 155.77, 12.60), 18: (180.74, 13.90, 167.74, 13.19)}
# PMC11429820, the same Latvian children: face length (nasion to gnathion), cm, boys then girls; head length and width (g-op, eu-eu), cm
FACE_LENGTH = {1: (7.52, 7.15), 2: (8.46, 8.13), 5: (9.46, 9.09), 8: (10.03, 9.66)}
HEAD_LW = {1: (16.38, 12.73, 15.59, 12.11), 2: (17.07, 13.07, 16.52, 12.66), 5: (18.10, 14.01, 17.43, 13.41), 8: (18.55, 14.42, 17.91, 13.87), 12: (19.07, 14.76, 18.28, 14.28)}
ADULT_FACE = ((11.3, 12.3), (10.7, 11.3))       # an assumption, boys and girls: adult nasion to gnathion, cm
# PMC13796033, Table 3: head girth gained from 1 to 18, cm and % of the 18-year girth; then the yearly gains 1-2, 2-3, 3-4, 4-5
GIRTH_GAIN = ((10.24, .215, (2.27, 1.10, .56, .54)), (9.48, .205, (2.39, 1.16, .68, .54)))
# PMC3400202: breadth between the iliac crests, inches (bone), at birth, 1, 5, 10 years
ILIAC = {0: 3, 1: 5, 5: 7, 10: 9}
# PMC4146506, Brisbane newborns 1982-83, mm, boys then girls: shoulders, hips, biparietal, upper arm, forearm, thigh, lower leg
NEWBORN = ((158.3, 133.7, 95.0, 84.7, 61.7, 90.2, 69.6), (156.5, 132.4, 93.7, 83.0, 60.2, 89.2, 68.1))
NEWBORN_LENGTH = 508        # "approximately 20 inches", PMC3400202: another source than the widths, so these shares are rough
# PMC4559758, Skane, Sweden, 2007-10: mean height, cm, by age group (cross-sectional)
SWEDEN = (('60-64', 177.5, 163.3), ('70-74', 175.1, 162.3), ('75-79', 174.1, 159.5), ('80-84', 173.0, 158.7), ('85+', 171.0, 155.9))
ADULT_HEADS = 7.5           # the assumption behind the head-count bracket: between the 1/7 and 1/8 of the two reviews


def row(*cells): print('| ' + ' | '.join(str(c) for c in cells) + ' |')
def r3(x): return '-' if x is None else f'{x:.3f}'
def pair(a, b, f=r3): return f'{f(a)} / {f(b)}'


if __name__ == '__main__':
    print('\nNHANES III: share of stature, boys / girls'); row('age', 'stature cm', 'sitting', 'leg'); row(*['---'] * 4)
    for a, (sm, sf, lm, lf) in NHANES3.items(): row(a, f'{sm + lm:.1f} / {sf + lf:.1f}', pair(sm / (sm + lm), sf / (sf + lf)), pair(lm / (sm + lm), lf / (sf + lf)))
    print('leg SD as a share of mean stature (boys, from the page\'s SDs): age 2 %.3f, 5 %.3f, 9 %.3f, 13 %.3f, 18 %.3f' % tuple(sd / (NHANES3[a][0] + NHANES3[a][2]) for a, sd in ((2, 2.07), (5, 2.81), (9, 3.69), (13, 4.52), (18, 5.21))))
    print('\nZhuzhou: sitting share, boys / girls'); row('age', 'sitting'); row('---', '---')
    for a, (hm, sm, hf, sf) in ZHUZHOU.items(): row(a, pair(sm / hm, sf / hf))
    print('\nIran: share of stature, boys / girls'); row('mean age or age', 'sitting', 'shoulder width', 'hip (seat) width', 'upper arm'); row(*['---'] * 5)
    for a, (m, f) in IRAN.items(): row(a, *(pair(*(None if p[i] is None else p[i] / p[0] for p in (m, f))) for i in (1, 2, 3, 4)))
    print('\nKosovo 5.6 years: share of stature, boys / girls'); row('biacromial', 'bicristal', 'arm span'); row(*['---'] * 3)
    row(*(pair(KOSOVO[0][i] / KOSOVO[0][0], KOSOVO[1][i] / KOSOVO[1][0]) for i in (1, 2, 3)))
    print('\nMinnesota twins, boys / girls'); row('age', 'shoulders/H', 'hips/H', '"face height"/H', 'heads tall by it', 'head breadth/H', 'shoulders/head breadth'); row(*['---'] * 7)
    for a, (m, f) in MINNESOTA.items():
        d = lambda i, j: pair(*(None if p[i] is None else p[i] / p[j] for p in (m, f)))
        row(a, d(1, 0), d(2, 0), d(3, 0), pair(m[0] / m[3], f[0] / f[3], lambda x: f'{x:.1f}'), d(4, 0), d(1, 4))
    print('\nMinnesota twins, trunk with neck = sitting share less "face height" share (sitting heights cm: 77.1/78.2 at 11.7, 86.8/87.1 later), boys / girls')
    for (a, (m, f)), (sm, sf) in zip(MINNESOTA.items(), ((77.1, 78.2), (86.8, 87.1))):
        print(f'  {a}: sitting {pair(sm / m[0], sf / f[0])}, trunk {pair((sm - m[3]) / m[0], (sf - f[3]) / f[0])}')
    print(f'\nHead count bracket (Latvia), assuming {ADULT_HEADS} heads at 18: head height grown like head girth (low) or like face width (high)')
    row('age', 'boys', 'girls'); row('---', '---', '---')
    for a, both in LATVIA.items(): row(a, *(f'{ADULT_HEADS * h / c:.1f} to {ADULT_HEADS * h / w:.1f}' for h, c, w in both))
    print('\nCheck of that page\'s percentage table against its own tables of means: table / calculated, boys then girls (head girth has no table of means to check it)')
    for a in (1, 2, 5, 8, 12):
        hm, wm, hf, wf = LATVIA_CM[a]; H = LATVIA_CM[18]; b, g = LATVIA[a]
        print(f'  age {a}: height {b[0]} / {100 * hm / H[0]:.1f}, {g[0]} / {100 * hf / H[2]:.1f};  face width {b[2]} / {100 * wm / H[1]:.1f}, {g[2]} / {100 * wf / H[3]:.1f}')
    print('\nFace width / stature (Latvia), boys / girls'); row('age', 'share'); row('---', '---')
    for a, (hm, wm, hf, wf) in LATVIA_CM.items(): row(a, pair(wm / hm, wf / hf))
    print('\nNewborn (widths and segments from one page, length from another), boys / girls'); names = ('shoulders', 'hips', 'biparietal', 'upper arm', 'forearm', 'thigh', 'lower leg')
    row(*names); row(*['---'] * 7); row(*(pair(NEWBORN[0][i] / NEWBORN_LENGTH, NEWBORN[1][i] / NEWBORN_LENGTH) for i in range(7)))
    print('newborn shoulders / biparietal', pair(*(n[0] / n[2] for n in NEWBORN)), ' hips / biparietal', pair(*(n[1] / n[2] for n in NEWBORN)))
    print('\nSweden: height lost from the 60-64 group, cm and % (cross-sectional: it includes that older cohorts grew shorter)'); row('group', 'men', 'women'); row('---', '---', '---')
    for g, m, f in SWEDEN[1:]: row(g, f'{SWEDEN[0][1] - m:.1f} ({(SWEDEN[0][1] - m) / SWEDEN[0][1]:.1%})', f'{SWEDEN[0][2] - f:.1f} ({(SWEDEN[0][2] - f) / SWEDEN[0][2]:.1%})')
    print('\nAdults (ANSUR II, values from the table in the anatomy research notes): eye below the crown 1 - 0.935 / 0.933 of stature')
    for heads in (7, 7.5, 8): print(f'  at {heads} heads the eye line is {0.065 * heads:.2f} (men) / {0.067 * heads:.2f} (women) of the head height down from the crown')
    print(f'  head breadth over head height at 7.5 heads: {154 / (1756 / 7.5):.2f} / {148 / (1628 / 7.5):.2f};  bideltoid / head breadth {510 / 154:.2f} / {450 / 148:.2f};  biacromial / head breadth {416 / 154:.2f} / {365 / 148:.2f}')

    print('\nLeg share (stature less sitting height) and its SD at one age, from Zhuzhou sitting/leg ratios r: 1/(1+r), SD of r/(1+r)^2, boys / girls')
    for a, (rm, sm, rf, sf) in ZHUZHOU_SITLEG.items(): print(f'  age {a}: leg {pair(1 / (1 + rm), 1 / (1 + rf))}, SD {pair(sm / (1 + rm) ** 2, sf / (1 + rf) ** 2, lambda x: f"{x:.3f}")}')

    SD, ADULT_LEG = .017, NHANES3[18][3] / (NHANES3[18][1] + NHANES3[18][3])
    print(f'\nCan an upper limit on the leg share refuse an adult\'s and keep real children? SD {SD} (6 to 11 years, BORROWED for younger ones); adult = the lower of the two at 18, {ADULT_LEG:.3f}')
    for a in (2, 3, 5, 7):
        sm, sf, lm, lf = NHANES3[a]; mean = max(lm / (sm + lm), lf / (sf + lf)); z = (ADULT_LEG - mean) / SD
        print(f'  age {a}: mean {mean:.3f}, adult is {z:.1f} SD above: a limit just under it keeps at most {100 * NormalDist().cdf(z):.0f} % of children')

    print('\nHips, seated, 6.9-year girls against an adult man: mean %.3f, SD %.3f of stature, adult man %.3f (%.1f SD above)' % (221.04 / 1173.90, 16.74 / 1173.90, .197, (.197 - 221.04 / 1173.90) / (16.74 / 1173.90)))

    print('\nCrown to eye (sitting height less eye height sitting), share of stature, boys / girls')
    for a, (m, f) in EYES.items(): print(f'  {a}: {pair((m[1] - m[2]) / m[0], (f[1] - f[2]) / f[0])}')
    def bracket(a, sex):                                     # straight line between the ages of LATVIA; returns (low, high) heads
        ks = sorted(LATVIA); lo = max(k for k in ks if k <= a); hi = min(k for k in ks if k >= a); t = 0 if hi == lo else (a - lo) / (hi - lo)
        get = lambda k, i: ADULT_HEADS * LATVIA[k][sex][0] / LATVIA[k][sex][i]
        return tuple(get(lo, i) * (1 - t) + get(hi, i) * t for i in (1, 2))
    print('Eye line down from the crown as a share of head height (times the head-count bracket at that age)')
    for key, ages in (('6.9 / 6.97', (6.9, 6.97)), ('11.0 / 11.0', (11.0, 11.0))):
        out = []
        for sex, person in enumerate(EYES[key]):
            share = (person[1] - person[2]) / person[0]; out.append('%.2f to %.2f' % tuple(share * n for n in bracket(ages[sex], sex)))
        print(f'  {key}: {out[0]} / {out[1]}')

    print('\nHead count bracket for 7, 7.5 and 8 heads at 18, boys then girls')
    for a, both in LATVIA.items():
        print(f'  age {a}: ' + ';  '.join(', '.join(f'{n}: {n * h / c:.1f}-{n * h / w:.1f}' for n in (7, 7.5, 8)) for h, c, w in both))

    print('\nHead count by parts: measured face length + the rest of the head (grown like girth), 7.5 heads at 18, boys then girls')
    for a, faces in FACE_LENGTH.items():
        out = []
        for sex, face in enumerate(faces):
            hm, hf = LATVIA_CM[a][0], LATVIA_CM[a][2]; tall, adult = (hm, hf)[sex], LATVIA_CM[18][(0, 2)[sex]] / ADULT_HEADS
            v = [tall / (face + (adult - big) * LATVIA[a][sex][1] / 100) for big in ADULT_FACE[sex]]; out.append(f'{min(v):.1f}-{max(v):.1f}')
        print(f'  age {a}: {out[0]} / {out[1]}')
    print('Head count at birth by the girth end (length 20 in, girth 13.5 in against the 18-year girth and height of boys): %.1f' % (
        ADULT_HEADS * (NEWBORN_LENGTH / 10 / LATVIA_CM[18][0]) / (13.5 * 2.54 / (GIRTH_GAIN[0][0] / GIRTH_GAIN[0][1] + GIRTH_GAIN[0][0]))))

    print('\nHead girth percentages from Table 3 (1, 2 and 5 years) against the percentage table, boys then girls')
    for sex, (gain, share, steps) in enumerate(GIRTH_GAIN):
        one = gain / share; adult = one + gain          # the page's % is of the 1-year girth
        for a, k in ((1, 0), (2, 1), (5, 4)): print(f'  age {a}: {100 * (one + sum(steps[:k])) / adult:.1f} / {LATVIA[a][sex][1]}')

    print('\nHead length / H, width / H, length / width, boys / girls')
    for a, (lm, wm, lf, wf) in HEAD_LW.items(): print(f'  age {a}: {pair(lm / LATVIA_CM[a][0], lf / LATVIA_CM[a][2])}, {pair(wm / LATVIA_CM[a][0], wf / LATVIA_CM[a][2])}, {lm / wm:.2f} / {lf / wf:.2f}')

    print('\nIliac crest breadth (bone) / H: height at birth 20 in, later the Latvian boys')
    for a, inch in ILIAC.items():
        tall = NEWBORN_LENGTH / 10 if a == 0 else LATVIA_CM[a][0] if a in LATVIA_CM else LATVIA[a][0][0] / 100 * LATVIA_CM[18][0]
        print(f'  age {a}: {inch * 2.54 / tall:.3f}')
    print('\nChild arm, joint to tip, from span %.2f H and the kit\'s shoulder joints %.3f H apart at 5.5 heads: %.2f' % (.99, .201, (.99 - .201) / 2))
