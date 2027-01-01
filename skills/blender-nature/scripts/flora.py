"""Flowers, grass, clover, moss, ivy and fallen leaves, in metres, and cover(), which spreads them over ground in patches.

    import flora
    f = flora.flower('poppy', at=(0, 0, 0), seed=2)                                  # daisy, oxeye, sunflower, tulip, poppy
    grass = [flora.clump('meadow', seed=i) for i in range(4)]; flora.cover(ground, grass, per_m2=60, patch=1.5)
    flora.ivy(wall, start=(0, 0, 0), reach=2.5)

Petals stand in rings (3 + 3 in a tulip, 4 in a poppy); only the florets of a flat head and leaves up a stem follow the golden angle."""
import math
import bpy
import numpy as np
from mathutils import Vector, noise
if bpy.app.version < (5, 0): raise RuntimeError(f'flora.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import green, parts, tree
from parts import GOLDEN, Kit, blade, frame, turned, unit

FLOWERS = {'daisy': dict(height=.07, head=.025, color='#f7f5f0', centre='#eab51c', leaf='#4c7a2c'), 'oxeye': dict(height=.50, head=.055, color='#f7f5f0', centre='#e8b01c', leaf='#46702a'), 'sunflower': dict(height=2.2, head=.24, color='#f2b01a', centre='#4a2c14', leaf='#4d7a2c'),
           'tulip': dict(height=.38, head=.065, color='#cf2338', centre='#1f1a1c', leaf='#5f8a63'), 'poppy': dict(height=.50, head=.08, color='#d8261c', centre='#1d1a20', leaf='#55803a')}
CLUMPS = {'lawn': dict(height=.055, spread=.035, blades=22, color='#4f8a2c'), 'meadow': dict(height=.32, spread=.05, blades=26, color='#6b8f35'), 'clover': dict(height=.07, spread=.06, blades=12, color='#3f7a34'),
          'moss': dict(height=.045, spread=.03, blades=20, color='#5d7a25'), 'litter': dict(height=.02, spread=.16, blades=7, color='#a9672c')}

FALLEN = {'oak': '#85592c', 'beech': '#97592a', 'maple': '#bf8325', 'cherry': '#9c4a2a', 'birch': '#b8952f', 'poplar': '#b0912f', 'willow': '#998a3a'}      # on the ground: browner than on the tree


def _mats(name, *colors):
    """One material for each (part, colour, more), by name, made once in a file."""
    out = []
    for part, color, more in colors: out.append(green.leaf(f'{name} {part} {color}', color, **more))
    return out


def _cup(k, height, rad, width, at, turn, mat, stations=11, across=10, ruffle=0.0, rng=None, point=0.0):
    """A petal bent round the flower's middle: rad(u) is its distance from the middle line at u, width(u) its half width in metres."""
    V, F, tag = [], [], []; p1, p2 = (rng.uniform(0, 6.28, 2) if rng is not None else (0, 0))
    for i in range(stations + 1):
        u = i / stations; r = max(rad(u), 1e-4); w = width(u)
        for j in range(across + 1):
            s = j / across * 2 - 1; a = min(1.45, w / max(r, w * .55)) * s; wave = ruffle * height * u * u * (math.sin(s * 7 + p1) * .6 + math.sin(s * 13 + p2) * .4); edge = height * u * (1 - point * abs(s) ** 2.2 * u) + wave * .4; V.append(((r + wave) * math.cos(a), (r + wave) * math.sin(a), edge)); tag.append(u)
    n = across + 1; F = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(stations) for j in range(across)]
    c, s = math.cos(turn), math.sin(turn); R = np.eye(4); R[:2, :2] = [[c, -s], [s, c]]; k.add(V, F, mat=mat, at=at @ R, tag=tag)


def _stem(k, height, radius, rng, lean=.06, mat=0, n=7, toward=None):
    """A stalk that is not quite straight. -> its points"""
    a = rng.uniform(0, 6.28) if toward is None else toward; b = rng.uniform(-1, 1); u = np.linspace(0, 1, n); x = lean * height * (u ** 1.8 + .25 * b * np.sin(u * math.pi)); P = np.stack([x * math.cos(a), x * math.sin(a), height * u], 1); k.tube(P, np.linspace(radius * 1.2, radius * .8, n), 6, mat=mat); return P


def _on(P, t):
    u = np.linspace(0, 1, len(P)); p = np.array([np.interp(t, u, P[:, i]) for i in range(3)]); q = np.array([np.interp(min(1, t + .03), u, P[:, i]) - np.interp(max(0, t - .03), u, P[:, i]) for i in range(3)]); return p, unit(q)


def _head(k, M, disc, dome, florets, rays, ray, rows, rng, lift=.12):
    """The head of a daisy or a sunflower: rays in rings, florets packed by the golden angle on a low dome."""
    c = disc / math.sqrt(florets); size = c * 1.05; at = parts.spiral(florets, c); V = [(0, 0, -dome * .4)]; ring = 20; V = [(math.cos(a) * disc * r, math.sin(a) * disc * r, dome * (1 - r * r) - (.0 if r < 1 else dome * .5)) for r in (.35, .75, 1.0) for a in np.arange(ring) * 2 * math.pi / ring] + [(0, 0, dome)]
    F = [(i * ring + j, (i + 1) * ring + j, (i + 1) * ring + (j + 1) % ring, i * ring + (j + 1) % ring) for i in range(2) for j in range(ring)] + [(j, (j + 1) % ring, 3 * ring) for j in range(ring)]; k.add(V, F, mat=3, at=M)
    for i, (x, y) in enumerate(at):
        r = math.hypot(x, y) / disc; z = dome * (1 - r * r); nrm = unit((x * dome * 2 / disc ** 2, y * dome * 2 / disc ** 2, 1.0)); h = size * (1.5 if r > .55 else .9) * rng.uniform(.85, 1.15); s = size * .5; b = np.array([x, y, z]); e = unit(np.cross(nrm, (1, 0, .1))); g = np.cross(nrm, e)
        k.add([b + e * s, b + g * s, b - e * s, b - g * s, b + nrm * h], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], mat=3, at=M, tag=1 - r)
    for row in range(rows):
        n = rays // rows
        for i in range(n):
            a = 2 * math.pi * (i + .5 * row) / n + rng.normal() * .05; d = np.array([math.cos(a), math.sin(a), lift - .10 * row + rng.normal() * .05]); L = ray[0] * rng.uniform(.88, 1.06)
            v, f = blade(L, ray[1], 'ray', stations=4, fold=.18, droop=rng.uniform(.0, .22), notch=0); k.add(v, f, mat=2, at=M @ frame((math.cos(a) * disc * .88, math.sin(a) * disc * .88, dome * (.05 - .12 * row)), d))
    for i in range(13): a = 2 * math.pi * i / 13; k.add(*blade(disc * .75, disc * .42, 'lance', stations=3, droop=-.1), mat=0, at=M @ frame((math.cos(a) * disc * .62, math.sin(a) * disc * .62, -dome * .55), (math.cos(a), math.sin(a), .18)))
    k.tube((np.array([[0, 0, -dome * 1.3], [0, 0, -dome * .7], [0, 0, -dome * .25], [0, 0, -dome * .2]]) @ M[:3, :3].T + M[:3, 3]), [disc * .2, disc * .72, disc * .9, disc * .02], 10)


def flower(kind='daisy', height=None, seed=1, open=1.0, color=None, at=(0, 0, 0), name=None, collection=None, link=True, materials=None):
    """One plant in flower. open: 0 a bud, 1 wide open (tulip, poppy). materials: (stem, leaf, petal, centre) to use your own. -> object"""
    if kind not in FLOWERS: raise ValueError(f'no flower {kind!r}; there are {", ".join(sorted(FLOWERS))}')
    if height is not None and not height > 0: raise ValueError(f'height={height}: metres, more than 0')
    s = FLOWERS[kind]; g = (height or s['height']) / s['height']; H = s['height'] * g; hd = s['head'] * g ** .6; rng = np.random.default_rng(seed * 101 + len(kind)); k = Kit(); col = color or s['color']
    mats = materials or _mats(kind, ('stem', '#6f9440' if kind != 'tulip' else '#7d9c66', dict(through=.05)), ('leaf', s['leaf'], {}), ('petal', col, dict(back=col, vary=.15, through=.34, gloss=.55, spot='#17101a' if kind == 'poppy' else None)), ('centre', s['centre'], dict(back=s['centre'], vary=.15, through=0, gloss=.7)))
    if kind == 'daisy':
        P = _stem(k, H, .0009 * g, rng, .12)
        for i in range(10): a = math.radians(GOLDEN) * i; L = .036 * g * rng.uniform(.7, 1.1); k.add(*blade(L, L * .42, 'spoon', stations=7, droop=.10), mat=1, at=frame((0, 0, .001), (math.cos(a), math.sin(a), .22 + .02 * i)))
        _head(k, frame(P[-1], (0, 1, 0), unit((P[-1] - P[-2]) + rng.normal(size=3) * .002 * g)), hd * .17, hd * .07, 90, 48, (hd * .36, hd * .075), 2, rng)
    elif kind == 'oxeye':
        P = _stem(k, H, .0016 * g, rng, .10)
        for i in range(9): a = math.radians(GOLDEN) * i; L = .07 * g * rng.uniform(.7, 1.1); k.add(*blade(L, L * .30, 'spoon', stations=8, lobes=3, depth=.3, droop=.2), mat=1, at=frame((0, 0, .003), (math.cos(a), math.sin(a), .5)))
        for i in range(8): t = .08 + .075 * i; p, d = _on(P, t); a = math.radians(GOLDEN) * i; L = .05 * g * (1 - t); k.add(*blade(L, L * .26, 'lance', stations=8, lobes=3, depth=.35, droop=.1), mat=1, at=frame(p, np.array([math.cos(a), math.sin(a), .8])))
        _head(k, frame(P[-1], (0, 1, 0), unit(P[-1] - P[-2] + rng.normal(size=3) * .015 * g)), hd * .17, hd * .06, 140, 24, (hd * .34, hd * .12), 1, rng)
    elif kind == 'sunflower':
        face = rng.uniform(0, 6.28); f = np.array([math.cos(face), math.sin(face), 0]); P = _stem(Kit(), H - hd * .55, .01, rng, .03, n=9, toward=face); neck = np.stack([P[-1] + f * hd * .42 * (1 - math.cos(a)) + np.array([0, 0, hd * .55 * math.sin(a)]) for a in np.linspace(.18, 1.5, 7)]); line = np.concatenate([P, neck]); k.tube(line, np.linspace(.0145, .0085, len(line)) * g ** .7, 8)
        for i in range(13): t = .16 + .78 * i / 12; p, d = _on(P, t); a = math.radians(GOLDEN) * i; L = .31 * g * (1.05 - .66 * t); k.add(*blade(L, L * .82, 'heart', stations=7, fold=.12, droop=rng.uniform(.35, .6), stalk=L * .45), mat=1, at=frame(p, (math.cos(a), math.sin(a), .55)))
        _head(k, frame(neck[-1], (0, 0, 1.0), unit(f + np.array([0, 0, .15]))), hd * .27, hd * .05, 480, 42, (hd * .27, hd * .075), 2, rng, lift=.2)
    elif kind == 'tulip':
        P = _stem(k, H - hd, .0032 * g, rng, .05); M = frame(P[-1], (0, 1, 0), unit(P[-1] - P[-2])); R = hd * .42; turn = rng.uniform(0, 6.28)
        for ring in (1, 0):                                                              # three outside, three inside, between them
            for i in range(3):
                out = 1.0 + .10 * (1 - ring) ; o = open * rng.uniform(.85, 1.1); _cup(k, hd * rng.uniform(.95, 1.05), lambda u: R * out * (math.sin(min(1, u * 1.75) * math.pi / 2) ** .7) * (1 - (.38 - .62 * o) * max(0, u - .45) / .55), lambda u: hd * .44 * (math.sin(math.pi * min(.97, .12 + .80 * u)) ** .8), M, turn + 2 * math.pi * (i / 3 + ring / 6), 2, rng=rng, ruffle=.012, point=.10)
        k.tube([P[-1], P[-1] + M[:3, 2] * hd * .42], [.004 * g, .0032 * g], 6, mat=0)
        for i in range(6): a = i * math.pi / 3; q = M[:3, 0] * math.cos(a) + M[:3, 1] * math.sin(a); b = P[-1] + q * .003 * g + M[:3, 2] * hd * .07; k.tube([b, b + (M[:3, 2] + q * .25) * hd * .22, b + (M[:3, 2] + q * .3) * hd * .40], [.0006 * g, .0013 * g, .0012 * g], 4, mat=3)
        for i in range(3): a = turn + math.pi * i + rng.normal() * .3; L = H * (.62 - .11 * i); k.add(*blade(L, L * .20, 'strap', stations=9, fold=.42, droop=rng.uniform(.16, .42)), mat=1, at=frame((0, 0, .004 * i), (math.cos(a) * .42, math.sin(a) * .42, 1.0), (-math.cos(a), -math.sin(a), .4)))
    else:
        P = _stem(k, H, .0013 * g, rng, .10); M = frame(P[-1], (0, 1, 0), unit(P[-1] - P[-2] + rng.normal(size=3) * .02 * g)); R = hd * .5; turn = rng.uniform(0, 6.28); wide = .35 + .65 * open
        for i in range(4):                                                               # two outer and two inner petals, each wider than a quarter
            inner = i % 2; _cup(k, R * (1.12 - .62 * wide) * (1.12 if inner else 1), lambda u: R * wide * (u ** .75) * (.95 if inner else 1.05) + .0015 * g, lambda u: R * (.12 + 1.02 * math.sin(min(1, u * 1.12) * math.pi / 2)) * (1 if u < .9 else .93), M, turn + i * math.pi / 2, 2, stations=8, across=10, ruffle=.06, rng=rng, point=.18)
        k.tube([P[-1], P[-1] + M[:3, 2] * R * .10, P[-1] + M[:3, 2] * R * .26, P[-1] + M[:3, 2] * R * .30], [.001 * g, R * .10, R * .13, R * .12], 9, mat=1)
        for i in range(44): a = math.radians(GOLDEN) * i; q = M[:3, 0] * math.cos(a) + M[:3, 1] * math.sin(a); L = R * rng.uniform(.26, .42); e = P[-1] + q * L * .9 + M[:3, 2] * L * .75; k.tube([P[-1] + q * R * .08, e, e + M[:3, 2] * R * .05], [.00025 * g, .0003 * g, .0009 * g], 3, mat=3)
        for i in range(60): t = .1 + .86 * i / 59; p, d = _on(P, t); q = turned(unit(np.cross(d, (1, .2, 0))), d, i * GOLDEN); k.tube([p, p + q * .0035 * g], [.00012 * g, .00006 * g], 3)       # hairs that stand straight out
        for i in range(9): a = math.radians(GOLDEN) * i; low = i < 6; p, d = _on(P, 0 if low else .12 + .10 * (i - 6)); L = (.12 if low else .07) * g * rng.uniform(.75, 1.1); k.add(*blade(L, L * .42, 'lance', stations=16, lobes=5, depth=.72, droop=.35), mat=1, at=frame(p, (math.cos(a), math.sin(a), .7)))
    o = k.object(name or kind, mats, collection, link); o.location = at; o['nature'] = kind; return o


def clump(kind='lawn', height=None, seed=1, color=None, name=None, collection=None, link=True, materials=None, **more):
    """One tuft for cover(): lawn, meadow, clover, moss or litter (fallen leaves; species='oak' and so on). more: blades, spread. Not meant to be
    looked at alone. Make four or more with different seeds: with one, the eye finds the repeat. -> object"""
    if kind not in CLUMPS: raise ValueError(f'no clump {kind!r}; there are {", ".join(sorted(CLUMPS))}')
    if height is not None and not height > 0: raise ValueError(f'height={height}: metres, more than 0')
    if kind != 'litter' and 'species' in more: raise ValueError(f'species= is for litter; {kind} has none')
    species = more.pop('species', 'oak'); bad = set(more) - {'blades', 'spread'}
    if bad: raise ValueError(f'a clump has no setting {", ".join(sorted(bad))}; it has blades, spread and, for litter, species')
    if kind == 'litter' and species not in FALLEN: raise ValueError(f'no fallen leaves of {species!r}; there are {", ".join(sorted(FALLEN))}')
    s = {**CLUMPS[kind], **more}; g = (height or s['height']) / s['height']; H = s['height'] * g; R = s['spread'] * g ** .5; n = s['blades']; rng = np.random.default_rng(seed * 103 + len(kind)); k = Kit(); col = color or (FALLEN[species] if kind == 'litter' else s['color'])
    if kind in ('lawn', 'meadow'):
        mats = materials or _mats(kind, ('blade', col, dict(through=.30, vary=.9, back='#8fae62')), ('dry', '#b9a35e', dict(through=.25, vary=.6))); shoots = max(3, n // 4); wide = .0027 if kind == 'lawn' else .0045
        for t in range(shoots):                                                            # a shoot (tiller) has its blades left and right, in one plane
            a = rng.uniform(0, 6.28); r = R * math.sqrt(rng.random()); at = np.array([r * math.cos(a), r * math.sin(a), 0]); plane = rng.uniform(0, 6.28); lean = unit((at[0] * 8, at[1] * 8, 1.0)) if r else np.array([0, 0, 1.0])
            for b in range(n // shoots + (t < n % shoots)):
                sd = 1 if b % 2 else -1; q = plane + (0 if sd > 0 else math.pi) + rng.normal() * .3; L = H * rng.uniform(.55, 1.15) * (1 - .06 * b); out = np.array([math.cos(q), math.sin(q), 0]); d = unit(lean + out * rng.uniform(.10, .55)); dry = kind == 'meadow' and rng.random() < .10
                k.add(*blade(L, wide * rng.uniform(.75, 1.1), 'grass', stations=4 if kind == 'lawn' else 6, fold=.45, droop=rng.uniform(.12, .55)), mat=int(dry), at=frame(at + out * .001 * b, d, -out + np.array([0, 0, .2])))
        if kind == 'meadow':
            for i in range(2):                                                             # two flowering stalks with loose heads
                a = rng.uniform(0, 6.28); d = unit((math.cos(a) * .18, math.sin(a) * .18, 1)); L = H * rng.uniform(1.15, 1.45); P = np.stack([d * L * u + np.array([math.cos(a), math.sin(a), -.6]) * .09 * L * u ** 3 for u in np.linspace(0, 1, 7)]); k.tube(P, np.linspace(.0009, .0004, 7), 3, mat=1)
                for j in range(26): t = .70 + .30 * j / 25; p, h = _on(P, t); q = turned(unit(np.cross(h, (1, .3, 0))), h, j * GOLDEN); e = p + (q + h * .9) * .020 * g * (1.05 - t) * 3.2; k.tube([p, e], [.0002, .0002], 3, mat=1); k.add(*blade(.0052 * g, .0021 * g, 'ovate', stations=2), mat=1, at=frame(e, q + h * .6))
    elif kind == 'clover':
        mats = materials or _mats(kind, ('leaf', col, dict(back='#8fb27c')), ('stalk', '#7fa04c', dict(through=.1)), ('flower', '#f2ebe4', dict(back='#e9d7d3', vary=.2)))
        for i in range(n):
            a = math.radians(GOLDEN) * i; r = R * math.sqrt((i + .5) / n); foot = np.array([r * math.cos(a) * .6, r * math.sin(a) * .6, 0]); top = foot + np.array([math.cos(a) * R * .5, math.sin(a) * R * .5, H * rng.uniform(.6, 1.05)]); k.tube([foot, (foot + top) / 2 + np.array([0, 0, H * .12]), top], [.0006 * g] * 3, 3, mat=1); b0 = rng.uniform(0, 6.28); L = .016 * g ** .5 * rng.uniform(.8, 1.15); up = unit((math.cos(a) * .3, math.sin(a) * .3, 1))
            for j in range(3): q = b0 + j * 2 * math.pi / 3; k.add(*blade(L, L * .85, 'heart', stations=5, fold=.22, droop=.12, notch=-.05), mat=0, at=frame(top, (math.cos(q), math.sin(q), .12), up))
        for i in range(1 if rng.random() < .7 else 2):
            a = rng.uniform(0, 6.28); top = np.array([math.cos(a) * R * .3, math.sin(a) * R * .3, H * 1.25]); k.tube([np.zeros(3), top * (.5, .5, .55), top], [.0008 * g] * 3, 4, mat=1); r = .0085 * g ** .5
            for j in range(46): z = 1 - 1.75 * (j + .5) / 46; q = math.radians(GOLDEN) * j; w = math.sqrt(max(0, 1 - z * z)); d = np.array([w * math.cos(q), w * math.sin(q), z]); k.add(*blade(r * .85, r * .34, 'petal', stations=2, fold=.6, droop=.1), mat=2, at=frame(top + d * r * .35, unit(d + (0, 0, .35))))
    elif kind == 'moss':
        mats = materials or _mats(kind, ('leaf', col, dict(back='#8ea348', vary=.8, through=.35)))
        for i in range(n):
            a = math.radians(GOLDEN) * i; r = R * math.sqrt((i + .5) / n); foot = np.array([r * math.cos(a), r * math.sin(a), 0]); L = H * rng.uniform(.7, 1.1) * (1 - .35 * r / R); d = unit((foot[0] * 5, foot[1] * 5, 1)); m = int(16 + 14 * L / .045); k.tube([foot, foot + d * L], [.0005, .0003], 3)
            for j in range(m): t = .15 + .85 * j / (m - 1); q = turned(unit(np.cross(d, (1, .2, 0))), d, j * GOLDEN); l = .0068 * g ** .5; p = foot + d * L * t; w = q * (1 - .75 * t ** 3) + d * (.35 + .9 * t ** 3); e = unit(np.cross(w, d)) * l * .11; k.add([p - e, p + e, p + unit(w) * l], [(0, 1, 2)])
    else:
        leaf = tree.SPECIES[species]['leaf']; mats = materials or _mats(kind, (f'{species} leaf', col, dict(vary=.35, through=.06, gloss=.7, back='#8d6a45', veins=True))); flat = []
        for i in range(n):
            a = rng.uniform(0, 6.28); r = R * math.sqrt(rng.random()); v, f = tree._one_leaf(leaf, g * rng.uniform(.75, 1.1), rng); own = v / np.ptp(v[:, 1]); v[:, 2] = abs(v[:, 0]) * rng.uniform(.1, .65) + (v[:, 1] - v[:, 1].mean()) ** 2 / (np.ptp(v[:, 1]) or 1) * rng.uniform(.2, 1.5); v[:, 2] -= v[:, 2].min(); v[:, 2] = v[:, 2] if rng.random() < .5 else v[:, 2].max() - v[:, 2]; q = rng.uniform(0, 6.28); k.add(v, f, at=frame((r * math.cos(a), r * math.sin(a), .001 + .003 * i * rng.random()), (math.cos(q), math.sin(q), 0))); flat.append(own)
    o = k.object(name or f'{kind} {seed}', mats, collection, link)
    if kind == 'litter': parts.vectors(o.data, 'blade', np.concatenate(flat))
    o['nature'] = kind; return o


def _surface(o):
    """World-space triangles of an object as it renders, their areas and normals."""
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me = e.to_mesh(); me.calc_loop_triangles(); n = len(me.vertices); co = np.empty(n * 3); me.vertices.foreach_get('co', co); W = np.array(o.matrix_world); co = co.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]
    t = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get('vertices', t); T = co[t.reshape(-1, 3)]; e.to_mesh_clear(); c = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]) * (-1 if np.linalg.det(W[:3, :3]) < 0 else 1); a = np.linalg.norm(c, axis=1) / 2; return T, a, unit(c)


def cover(on, sources, per_m2=40, patch=1.5, contrast=.6, bare=.0, slope=50, avoid=(), upright=.8, size=(.7, 1.25), seed=1, name='cover', collection=None, limit=200000):
    """Spreads plants over an object, in patches as they grow. on: the ground. sources: objects from clump() or flower(). per_m2: how many on a full
    square metre. patch: metres from one thick place to the next; contrast: 0 even, 1 thick places and nothing between them. bare: share of the
    ground left empty. slope: nothing on ground steeper than this, in degrees. avoid: (x, y, radius) where nothing grows, such as trunks and
    paths. A source that still lies where it was made, at the origin, is taken out of the scene; one that was given a place stays. upright: 1 grows straight up, 0 square to the ground. -> object; o['count'] says how many."""
    sources = [sources] if isinstance(sources, bpy.types.Object) else list(sources); bpy.context.view_layer.update()
    if not sources: raise ValueError('cover needs at least one plant to spread: flora.clump(...) or flora.flower(...)')
    if patch <= 0 or per_m2 <= 0: raise ValueError(f'patch={patch} and per_m2={per_m2} must both be more than 0')
    T, A, N = _surface(on); ok = N[:, 2] > math.cos(math.radians(slope)); T, A, N = T[ok], A[ok], N[ok]
    if not len(A): raise ValueError(f'{on.name} has no face that looks up within {slope} degrees: nothing can grow on it')
    rng = np.random.default_rng(seed); n = max(1, round(A.sum() * per_m2))
    if n > limit: raise ValueError(f'{n:,} plants on {A.sum():.0f} m2 is more than the limit of {limit:,}: lower per_m2, or cover only what the camera sees')
    f = rng.choice(len(A), n, p=A / A.sum()); r1, r2 = np.sqrt(rng.random(n)), rng.random(n); P = T[f, 0] * (1 - r1)[:, None] + T[f, 1] * (r1 * (1 - r2))[:, None] + T[f, 2] * (r1 * r2)[:, None]; N = N[f]
    if contrast or bare:
        off = Vector((seed * 7.3, seed * 3.1, 0)); d = np.array([noise.noise(Vector(p) / patch + off) + .45 * noise.noise(Vector(p) / patch * 2.7 - off) for p in P]); rank = np.argsort(np.argsort(d)) / max(1, n - 1); chance = np.clip((rank - bare) / max(1e-6, 1 - bare), 0, 1); keep = (rank >= bare) & (rng.random(n) < (1 - contrast) + contrast * chance ** 1.5); P, N, thick = P[keep], N[keep], chance[keep]
    else: thick = np.ones(n)
    for x, y, r in avoid: far = np.hypot(P[:, 0] - x, P[:, 1] - y) > r; P, N, thick = P[far], N[far], thick[far]
    m = len(P)
    if not m: raise ValueError('nothing is left to grow: avoid= and bare= take the whole ground')
    up = unit(np.array([0, 0, 1.0]) * upright + N * (1 - upright) + rng.normal(size=(m, 3)) * .05); a = rng.uniform(0, 2 * math.pi, m); M = [frame((0, 0, 0), (math.cos(q), math.sin(q), 0), u)[:3, :3] for q, u in zip(a, up)]
    s = rng.uniform(size[0], size[1], m) * (.8 + .3 * thick); o = tree._points(name, P, M, s, rng.integers(0, len(sources), m), {'limb': rng.random(m), 'reach': np.zeros(m)}, sources); (collection or bpy.context.scene.collection).objects.link(o)
    for p in sources:
        for c in [bpy.context.scene.collection, *bpy.context.scene.collection.children_recursive]:
            if p.name in c.objects and p.matrix_world.translation.length < 1e-6 and not p.parent: c.objects.unlink(p)      # a plant still where it was made is only a pattern; one that was given a place stays there
    o['nature'] = 'cover'; o['count'] = m; o['faces'] = int(sum(len(p.data.polygons) for p in sources) / len(sources) * m); return o


def ivy(on, start=(0, 0, 0), reach=2.0, shoots=9, leaf=.065, seed=1, name='ivy', collection=None, materials=None):
    """Climbing ivy: shoots that creep over an object from `start`, upward and sideways, with leaves left and right, larger and closer low down.
    Leaves are five-lobed, as on real climbing shoots. on: any object; the shoots stay on its surface. -> object"""
    from mathutils.bvhtree import BVHTree
    T, A, N = _surface(on); V = T.reshape(-1, 3); bvh = BVHTree.FromPolygons([tuple(v) for v in V], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(len(T))]); rng = np.random.default_rng(seed); k = Kit(); mats = materials or [green.bark('maple', f'{name} stem', size=.2)] + _mats('ivy', ('leaf', '#2f5527', dict(back='#7f9a66', vary=.7, through=.22, gloss=.32)))
    todo = [(np.array(start, float), unit((rng.normal() * .5, rng.normal() * .5, 1.0)), reach * rng.uniform(.7, 1.0), .006) for _ in range(shoots)]; step = .045; many = 0; give, own = [], []
    while todo:
        p, d, L, thick = todo.pop(); P, Q = [], []; side = 1; total = L
        while L > 0 and many < 6000:
            hit, nor, _, _ = bvh.find_nearest(Vector(p))
            if hit is None: break
            nor = np.array(nor); q = np.array(hit) + nor * thick * .8
            if P and np.linalg.norm(q - P[-1]) < step * .25: break                              # stuck at an edge
            P.append(q); Q.append(nor); d = unit(d + rng.normal(size=3) * .20 + (0, 0, .07)); d = unit(d - nor * np.dot(d, nor)); p = q + d * step; L -= step
            if len(P) > 3 and L > .25 and rng.random() < .075 and thick > .0018: todo.append((q, unit(d + np.cross(nor, d) * rng.choice([-1, 1]) * rng.uniform(.6, 1.4)), L * rng.uniform(.35, .8), thick * .62))
        if len(P) < 3: continue
        k.tube(P, np.linspace(thick * .5, .0009, len(P)), 4); m = len(P); give.append(np.zeros((len(k.v[-1]), 3))); own.append(np.zeros(len(k.v[-1])))
        for i in range(1, m):
            if rng.random() > .92: continue
            u = i / m; side = -side; h = unit(P[i] - P[i - 1]); nor = Q[i]; across = np.cross(nor, h) * side; size = leaf * rng.uniform(.65, 1.15) * (1.05 - .55 * u ** 2); d = unit(across * .8 + h * .35 + (0, 0, -.28) + nor * .32); face = unit(nor + rng.normal(size=3) * .22 + (0, 0, .25)); k.add(*parts.palm_leaf(size, size * 1.02, tips=((0, 1.0), (50, .78), (112, .50)), bay=.66, stalk=size * .28, droop=.16, fold=.12), mat=1, at=frame(P[i], d, face)); many += 1; give.append(np.linalg.norm(k.v[-1] - P[i], axis=1)[:, None] * nor); own.append(np.full(len(k.v[-1]), rng.random()))
    if not give: raise ValueError(f'no ivy could start at {tuple(start)}: give a place on the surface of {on.name}')
    o = k.object(name, mats, collection); parts.vectors(o.data, 'give', np.concatenate(give)); a = o.data.attributes.new('limb', 'FLOAT', 'POINT'); a.data.foreach_set('value', np.concatenate(own).astype(np.float32))       # for the wind: how far each point of a leaf can lift off, and when
    o['nature'] = 'ivy'; o['count'] = many; return o
