"""A character made from drawings: measure the drawing, render the model at the drawing's scale, lay one over the other and say how far
they agree. The loop is anime-pilot's (Andrew DiZenzo, MIT, https://github.com/andrewtdiz/anime-pilot); the code is our own.

    import drawing
    t = drawing.trace('turnaround.png', 1.70, box=(0, 0, 600, 1500))     # millimetres per pixel, middle line, soles, width per height
    shot = drawing.studio(objs, t, 'out/studio', views='full')           # orthographic, the drawing's scale and grey
    r = drawing.overlay(t, shot['front'], 'out/front.png')               # three shares, a picture in two colours, "at 1.09 m: 155 mm too wide"
    drawing.sweep((eye.scale, 'x'), [.8, .9, 1, 1.1, 1.2], 'out/eyes.png')  # five values of one number on one sheet
    blender -b model.blend --python-exit-code 2 -P drawing.py -- front.png 1.70 out [--box ...] [--marks top,bottom] [--leave-out ...] [--view left] [--json out.json]

Pictures are in pixels from the top left, boxes are (x0, y0, x1, y1) with x1 and y1 outside. Where the picture does not say (cut off, two
figures, a background that is not plain, a glow, something narrow standing highest) there is a must fix and no number.
"""
import contextlib, hashlib, json as json_, math, os, sys, tempfile
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'drawing.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import numpy as np
from mathutils import Vector
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # blender -P does not look beside the script
import finding, review
from finding import must, note, should

STEP = 0.08                 # how far (of 1) a pixel differs from the paper to belong to the figure, at the least
NOISE = 5.0                 # and at the least this many times the noise of the paper
WIDE, FAR = 0.10, 0.01      # a width wrong by this share of the drawn width and of the height is a must fix
AGREE = 0.90                # silhouettes that agree less than this are a should fix


# ------------------------------------------------------------------ reading a picture

def _runs(m):
    """The stretches of True in each row: arrays (row, first, past the last)."""
    p = np.zeros((m.shape[0], m.shape[1] + 2), np.int8); p[:, 1:-1] = m
    d = np.diff(p, axis=1); y, a = np.nonzero(d == 1); _, b = np.nonzero(d == -1)
    return y, a, b


def _pieces(m):
    """The connected pieces of a mask (corners touch): (label image, -1 outside; areas; boxes (x0, y0, x1, y1))."""
    ys, a, b = _runs(m); n = len(ys); up = list(range(n))
    def top(i):
        while up[i] != i: up[i] = up[up[i]]; i = up[i]
        return i
    start = np.searchsorted(ys, np.arange(m.shape[0] + 1)); al, bl, st = a.tolist(), b.tolist(), start.tolist()
    for y in range(1, m.shape[0]):
        i, j = st[y - 1], st[y]
        while i < st[y] and j < st[y + 1]:
            if al[i] <= bl[j] and al[j] <= bl[i]:
                p, q = top(i), top(j)
                if p != q: up[q] = p
            if bl[i] < bl[j]: i += 1
            else: j += 1
    roots = np.array([top(i) for i in range(n)], np.int64); names, ids = np.unique(roots, return_inverse=True); k = len(names)
    label = np.full(m.shape, -1, np.int32)
    if n:
        length = b - a; at = np.repeat(ys * m.shape[1] + a - np.concatenate(([0], np.cumsum(length)[:-1])), length) + np.arange(length.sum())
        label.flat[at] = np.repeat(ids, length)
    area = np.bincount(ids, b - a, k).astype(int); box = np.zeros((k, 4), int); box[:, :2] = 10 ** 9
    np.minimum.at(box[:, 0], ids, a); np.minimum.at(box[:, 1], ids, ys); np.maximum.at(box[:, 2], ids, b); np.maximum.at(box[:, 3], ids, ys + 1)
    return label, area, box


def _median3(d):
    """3 x 3 median, a band of rows at a time so that a large picture fits in memory."""
    p = np.pad(d, 1, mode='edge'); out = np.empty_like(d)
    for y in range(0, d.shape[0], 256):
        part = p[y:y + 258]; h = part.shape[0] - 2
        out[y:y + h] = np.median(np.stack([part[i:i + h, j:j + d.shape[1]] for i in range(3) for j in range(3)]), 0)
    return out


def _smooth(v, k):
    """A running median down the rows."""
    p = np.pad(v, ((k, k), (0, 0)), mode='edge')
    return np.median(np.lib.stride_tricks.sliding_window_view(p, 2 * k + 1, axis=0), -1)


def _paper(a):
    """How far each pixel differs from the paper behind it. The paper is read from the left and right edge of each row, so a soft gradient
    either way is fine. Returns (difference, noise of the paper, the paper's middle colour, how unlike the two sides are)."""
    h, w = a.shape[:2]; k = max(2, min(w // 100, 12)); rgb = a[..., :3]
    sides = [np.median(rgb[:, :k], 1), np.median(rgb[:, -k:], 1)]
    unlike = float(np.median(np.abs(sides[0] - sides[1]).max(1)))
    ys = np.linspace(-1, 1, h); both = np.concatenate(sides); A = np.tile(np.stack([np.ones(h), ys, ys * ys], 1), (2, 1))
    xs = np.repeat([-1.0, 1.0], h); A = np.column_stack([A, xs, xs * np.tile(ys, 2)])
    keep = np.ones(2 * h, bool)
    for _ in range(4):                                       # a smooth paper through both edges, without the rows that something else holds
        c = np.linalg.lstsq(A[keep], both[keep], rcond=None)[0]; off = np.abs(A @ c - both).max(1)
        keep = off <= max(STEP, 3 * np.median(off))
        if keep.sum() < 10: keep = np.ones(2 * h, bool); break
    off = np.abs(A @ c - both).max(1); strange = off > max(STEP, 3 * np.median(off)); fit = A @ c
    sides = [np.where(strange[i * h:(i + 1) * h, None], fit[i * h:(i + 1) * h], s) for i, s in enumerate(sides)]
    sides = [_smooth(s, max(2, h // 100)) for s in sides]
    t = ((np.arange(w) - (k - 1) / 2) / max(w - k, 1))[None, :, None]
    d = np.zeros((h, w), np.float32)
    for c_ in range(3): d = np.maximum(d, np.abs(rgb[..., c_] - (sides[0][:, None, c_] * (1 - t[..., 0]) + sides[1][:, None, c_] * t[..., 0])))
    rest = np.concatenate([d[~strange[:h], :k].ravel(), d[~strange[h:], -k:].ravel()])
    noise = float(np.median(rest)) * 1.5 if rest.size else 0.0
    return d, noise, np.median(fit, 0), unlike


def _spread(d, r):
    """The largest value within r pixels, either way."""
    out = d.copy()
    for k in range(1, r + 1): np.maximum(out[k:], d[:-k], out=out[k:]); np.maximum(out[:-k], d[k:], out=out[:-k])
    wide = out.copy()
    for k in range(1, r + 1): np.maximum(wide[:, k:], out[:, :-k], out=wide[:, k:]); np.maximum(wide[:, :-k], out[:, k:], out=wide[:, :-k])
    return wide


def _peel(d, low):
    """Blur off the edge: at most three pixels, each next to the paper, under half of the strongest near it, and with a stronger one inward of
    it, so that the values fall steadily to the paper. A flat pale area is never taken, however dark its neighbour, nor a line cut through."""
    mask = low.copy(); v = np.pad(d, 1); strong = _spread(np.where(low, d, 0), 3)
    for _ in range(3):
        m = np.pad(mask, 1); take = np.zeros(mask.shape, bool)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            out = m[1 + dy:m.shape[0] - 1 + dy, 1 + dx:m.shape[1] - 1 + dx]; into = m[1 - dy:m.shape[0] - 1 - dy, 1 - dx:m.shape[1] - 1 - dx]
            take |= ~out & into & (v[1 - dy:v.shape[0] - 1 - dy, 1 - dx:v.shape[1] - 1 - dx] > 1.12 * d)
        take &= mask & (d < .5 * strong)
        if not take.any(): break
        mask &= ~take
    return mask


def _none(finding_, notes): return {'mask': None, 'notes': notes + [finding_]}


def _soft(d, mask):
    """The share of the left and right edges facing the paper round the figure that have no step: the figure fades into the paper. mask has
    its closed areas filled."""
    label, area, box = _pieces(~mask); h, w = mask.shape
    if not len(area): return 0.0
    round_ = ((box[:, 0] == 0) | (box[:, 1] == 0) | (box[:, 2] == w) | (box[:, 3] == h))[label] & (label >= 0)
    y, a, b = _runs(mask); wide = (b - a >= 10) & (a >= 4) & (b <= w - 4); y, a, b = y[wide], a[wide], b[wide]
    if not len(y): return 0.0
    inside = np.concatenate([np.max([d[y, a + k] for k in range(4)], 0), np.max([d[y, b - 1 - k] for k in range(4)], 0)]); outside = np.concatenate([d[y, a - 4], d[y, b + 3]])
    faces = np.concatenate([round_[y, a - 4], round_[y, b + 3]])
    return float(((inside - outside) < .35 * inside)[faces].mean()) if faces.any() else 0.0


def _where(box, x0, y0): return f'({box[0] + x0}, {box[1] + y0}, {box[2] + x0}, {box[3] + y0})'


def _silhouette(path, box, leave_out, holes, everything=False, belongs=()):
    """The figure in a picture: {'mask', 'doubt', 'out' (left out), 'aside' (beside the figure, nobody has said what it is), 'paper', 'rgb', 'notes'} in the pixels of the whole picture; 'mask' is None
    when no figure can be told apart."""
    a = review.load(path) if isinstance(path, str) else path; H, W = a.shape[:2]
    x0, y0, x1, y1 = box or (0, 0, W, H); x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 - x0 < 8 or y1 - y0 < 8: return _none(must(f'the box {box} holds nothing of this {W} x {H} picture', 'Give (x0, y0, x1, y1) in pixels from the top left'), [])
    part = a[y0:y1, x0:x1]; h, w = part.shape[:2]; notes = []
    edge = np.concatenate([part[0, :, 3], part[-1, :, 3], part[:, 0, 3], part[:, -1, 3]])
    clear = float((edge < .5).mean()) > .5
    out = np.zeros((h, w), bool)
    for bx0, by0, bx1, by1 in leave_out: out[max(0, by0 - y0):max(0, by1 - y0), max(0, bx0 - x0):max(0, bx1 - x0)] = True
    d, noise = None, 0.0
    if clear:
        fg = (part[..., 3] > .5) & ~out; paper = np.array([.5, .5, .5]); holes = 'gap' if holes == 'ask' else holes
    else:
        d, noise, paper, unlike = _paper(part)
        if unlike > .3: return _none(must('the left and right edges of the picture are not the same paper: the figure runs off one side, or the ground is not plain', 'Give a box with paper all round, or cut the figure out on a transparent background'), notes)
        if noise > .012: d = _median3(d); noise *= .45
        t = max(STEP, NOISE * noise); low = (d > t) & ~out
        if t > .45: return _none(must('the edge of the picture is not paper (a frame, a border, a patterned ground): what is figure cannot be told', 'Give box= inside the frame, or cut the figure out on a transparent background'), notes)
        if t > .2: notes.append(should(f'the paper is so noisy that only what differs from it by {t:.0%} is read as the figure', 'Pale edges can be lost: use a cleaner scan or picture'))
        fg = _peel(d, low) if low.mean() <= .85 else low
    if everything and clear and fg.any(): return {'mask': fg, 'doubt': np.zeros_like(fg), 'out': out, 'paper': [float(v) for v in paper], 'clear': True, 'aside': np.zeros_like(fg), 'shade': np.zeros_like(fg), 'rgb': a, 'box': (x0, y0, x1, y1), 'notes': notes}
    label, area, boxes = _pieces(fg)
    if not len(area) or area.max() < 20: return _none(must('no figure: nothing differs from the paper', 'Check the picture and the box'), notes)
    for i in range(len(area)):                                  # a thin ring round nearly the whole picture is a frame, not the figure
        bx = boxes[i]
        if bx[2] - bx[0] > .85 * w and bx[3] - bx[1] > .85 * h and area[i] < .12 * (bx[2] - bx[0]) * (bx[3] - bx[1]) and len(area) > 1:
            area[i] = 0; label[label == i] = -1; notes.append(note('a frame round the picture is left out'))
    if area.max() < 20: return _none(must('no figure: nothing but a frame differs from the paper', 'Check the picture and the box'), notes)
    main = int(area.argmax()); mb = boxes[main]; tall = mb[3] - mb[1]; body = label == main
    twins = [i for i in range(len(area)) if i != main and area[i] > .15 * area[main] and boxes[i][3] - boxes[i][1] > .5 * tall]
    if twins: return _none(must(f'{1 + len(twins)} figures stand in the picture, and it does not say which one is meant', 'Give box=(x0, y0, x1, y1) round one of them'), notes)
    if fg.mean() > .85: return _none(must('nearly everything differs from the edge of the picture: the background is not plain', 'Cut the figure out (transparent background) or give a box with paper all round'), notes)
    if not clear and float(np.mean(paper)) < .2: return _none(must('the ground of the drawing is nearly black: dark lines and clothes cannot be told from it', 'Use a drawing on a light ground, or cut the figure out on a transparent background'), notes)
    column = body.sum(0); posts = np.nonzero(column > .5 * tall)[0]
    for i in np.nonzero(np.diff(posts) > .25 * tall)[0]:
        if max((b - a for a, b in _stretches(column[posts[i] + 1:posts[i + 1]] < .15 * tall, 0)), default=0) > .15 * tall:          # a long way of nothing but something thin
            return _none(must('two tall things are joined by something thin: two figures whose hands touch, or a staff or banner held out', 'Give box= round one figure, or leave_out= the staff'), notes)
    faint = .5 * float(np.median(d[body])) if d is not None else 0.0
    near = body
    for _ in range(max(3, tall // 300)): near = _grow(near)
    mine = np.zeros(len(area), bool); mine[main] = True; lost = []
    for i in range(len(area)):
        if i == main or area[i] < max(6, .0005 * area[main]): continue
        bx = boxes[i]; piece = label[bx[1]:bx[3], bx[0]:bx[2]] == i
        strong = d is None or float(d[bx[1]:bx[3], bx[0]:bx[2]][piece].max()) >= faint
        touches = bool((piece & near[bx[1]:bx[3], bx[0]:bx[2]]).any())
        over = area[i] > .05 * area[main] and min(bx[2], mb[2]) - max(bx[0], mb[0]) > .5 * (bx[2] - bx[0])
        size = area[i] > .003 * area[main] or bx[3] - bx[1] > .1 * tall or bx[2] - bx[0] > .1 * tall
        if strong and (touches or over):
            mine[i] = True
            if area[i] > .005 * area[main]: notes.append(should(f'a part that stands free of the figure is counted with it, at {_where(bx, x0, y0)}', 'Leave it out (leave_out=) if it is not the figure'))
        else: lost.append((size, bx, i))
    def open_to_the_edge(m):                                              # what can be reached from the border of the picture without crossing m
        bg, _, bb = _pieces(~m & ~out)
        rim = [k for k, b in enumerate(bb) if b[0] == 0 or b[1] == 0 or b[2] == w or b[3] == h]
        return np.isin(bg, rim) & (bg >= 0)
    mask = mine[label] & (label >= 0)
    outside = open_to_the_edge(mask); features = np.zeros((h, w), bool)
    for l in list(lost):                                                  # what lies inside the filled outline is the figure's (eyes, a mouth, a belt)
        piece = label == l[2]
        if not (piece & outside).any() and not (_grow(piece) & outside).any(): mine[l[2]] = True; features |= piece; lost.remove(l)
    for i in range(len(area)):                                            # small ones too: they say which closed areas are faces
        if not mine[i] and area[i] >= 6 and not ((label == i) & outside).any(): features |= label == i
    mask = mine[label] & (label >= 0)
    # what is left out, with the pale pixels that run on from it: a part lost to the ground is more than the piece that still shows
    faint_ = (d > max(.025, 3 * noise)) & ~out if d is not None else fg
    g = mask
    for _ in range(3): g = _grow(g)
    loose = faint_ & ~g | np.isin(label, [i for _, _, i in lost])
    pid, _, pbox = _pieces(loose)
    def reach(at): return [int(k) for k in np.unique(pid[at]) if k >= 0]
    for bp in belongs:                                                    # the caller says this is the figure
        bx_, by_ = int(bp[0]) - x0, int(bp[1]) - y0; r_ = max(4, tall // 100)
        ks = reach((slice(max(0, by_ - r_), max(0, by_ + r_ + 1)), slice(max(0, bx_ - r_), max(0, bx_ + r_ + 1))))
        if not ks: notes.append(should(f'belongs names {tuple(bp)}, and nothing left out lies there', 'Give a point on the part')); continue
        part_ = np.isin(pid, ks)
        join = part_
        for _ in range(4): join = _grow(join)
        mask = mask | part_ | join & faint_
        lost = [l for l in lost if not part_[label == l[2]].any()]
    aside = np.zeros((h, w), bool); big = []; top_, low_ = _rows_of(mask) if mask.any() else (0, 0)
    for size, bx, i in lost:
        if not size: continue
        ks = reach(label == i); ex = [bx] + [pbox[k] for k in ks]
        x_0, y_0, x_1, y_1 = (int(f_(e[j] for e in ex)) for j, f_ in enumerate((min, min, max, max)))
        beside = bx[3] > top_ + .02 * tall and bx[1] < low_ - .02 * tall
        big.append((bx, beside))
        if beside: m_ = max(3, tall // 100); aside[max(0, y_0 - m_):y_1 + m_, max(0, x_0 - m_):x_1 + m_] = True
    for bx, beside in big[:6]:
        if beside: notes.append(should(f'something beside the figure is left out, at {_where(bx, x0, y0)}', 'If it belongs to the figure, give belongs=[(x, y)] with a point on it, or cut the figure out; if it does not, leave_out= it'))
        else: notes.append(should(f'something above or below the figure is left out, at {_where(bx, x0, y0)}', 'If it belongs to the figure, give belongs=[(x, y)] with a point on it, or marks= for the crown and the soles'))
    if len(big) > 6: notes.append(should(f'{len(big) - 6} more separate things are left out', 'Give box= round the figure'))
    # a shade or a pale part in nearly the ground's tone, lying against the figure: the edge there cannot be told
    shade = np.zeros((h, w), bool)
    if d is not None:
        beyond = loose & faint_ & open_to_the_edge(mask) & ~aside
        g = mask; deep = max(6, round(.008 * tall))                       # a soft edge does not reach this far
        for _ in range(deep - 1): g = _grow(g)
        touch = (beyond & _grow(g) & ~g).any(1); need = max(4, int(.01 * tall))
        edges = np.diff(np.r_[0, touch.astype(np.int8), 0])
        for a_, b_ in zip(np.nonzero(edges == 1)[0], np.nonzero(edges == -1)[0]):
            if b_ - a_ >= need: shade[a_:b_] = beyond[a_:b_]
        if shade.any(): notes.append(note('something in nearly the ground\'s tone lies against the figure (a shade, a pale part): those heights are not judged. Cut the figure out to have them'))
    if len(lost) > len(big): notes.append(note(f'{len(lost) - len(big)} small separate mark(s) are left out (a speck, a letter)'))
    if d is not None:
        pale, _, pb = _pieces((d > max(.025, 3 * noise)) & ~out | mask)
        k = pale[np.nonzero(mask)][0] if mask.any() else -1
        if k >= 0:
            ys = np.nonzero(mask.any(1))[0]; gap = max(ys[0] - pb[k][1], pb[k][3] - 1 - ys[-1])
            if gap > .02 * tall: notes.append(should(f'something pale, hardly differing from the paper, goes on {"above" if ys[0] - pb[k][1] >= pb[k][3] - 1 - ys[-1] else "below"} the figure as it is read (a head or shoe without a line, a glow)', 'If it belongs to the figure, give marks= for the crown and the soles'))
    inside, sizes, ib = _pieces(~mask & ~out)
    shut = (ib[:, 0] > 0) & (ib[:, 1] > 0) & (ib[:, 2] < w) & (ib[:, 3] < h) if len(sizes) else np.zeros(0, bool)
    doubt = np.zeros((h, w), bool)
    if shut.any():
        small = shut & (sizes <= max(9, .0005 * mask.sum())); large = shut & ~small
        mask |= small[inside] & (inside >= 0)
        if isinstance(holes, (list, tuple)):                              # the places that are gaps; every other closed area is figure
            for g in holes:
                gx0, gy0 = int(g[0]) - x0, int(g[1]) - y0; gx1, gy1 = (int(g[2]) - x0, int(g[3]) - y0) if len(g) == 4 else (gx0 + 1, gy0 + 1)
                found = [k for k in np.unique(inside[max(0, gy0):max(0, gy1), max(0, gx0):max(0, gx1)]) if k >= 0 and shut[k]]
                if not found: notes.append(should(f'holes names {tuple(g)}, and no closed area lies there', 'Give a point or a box inside the gap'))
                for k in found: large[k] = small[k] = False; mask[inside == k] = False
            holes = 'fill'
        lines = holes == 'ask' and sizes[large].sum() > .5 * mask.sum()          # more closed in than drawn: line art, or white all over
        if large.any() and holes != 'gap':
            enclosed = large[inside] & (inside >= 0); mid = _middle(mask | enclosed, *_rows_of(mask))[0]; mask |= enclosed
            if lines:
                away = large & ~((ib[:, 0] <= mid) & (ib[:, 2] > mid)); doubt = away[inside] & (inside >= 0)
                notes.append(note('the figure is an outline round paper: what it closes in at the middle line counts as figure', "Say holes='fill' or holes='gap', or holes=[(x, y), ...] for the gaps"))
            elif holes == 'ask':                                    # a closed area with eyes or a mouth in it is a face, not a gap
                held = np.unique(inside[_grow(_grow(features))]) if features.any() else []
                doubt = enclosed & ~np.isin(inside, held)
            if doubt.any(): notes.append(note(f'{doubt.sum() / mask.sum():.1%} of the figure is closed in by it and has the colour of the paper: pale clothes or a gap, the picture does not say, so it counts for neither', "Say holes='fill' or holes='gap', or holes=[(x, y), ...] for the gaps"))
    if d is not None and _soft(d, mask) > .15: return _none(must('much of the outline fades into the paper without a step (a glow, a shadow, a soft wash): where the figure ends cannot be told', 'Cut the figure out (transparent background) or use a drawing with a clean ground'), notes)
    spans = np.where(mask.any(1), w - mask[:, ::-1].argmax(1) - mask.argmax(1), 0).sum()
    if d is not None and mask.sum() < .25 * spans: return _none(must('only lines are drawn and they close nothing in: neither the inside nor the middle line can be told', 'Use a drawing with a closed outline or filled shapes'), notes)
    full = lambda m: _put(m, (H, W), x0, y0)
    return {'mask': full(mask), 'doubt': full(doubt), 'out': full(out), 'aside': full(aside), 'shade': full(shade), 'paper': [float(v) for v in paper], 'clear': clear, 'rgb': a, 'box': (x0, y0, x1, y1), 'notes': notes}


def _rows_of(mask):
    ys = np.nonzero(mask.any(1))[0]; return int(ys[0]), int(ys[-1]) + 1


def _put(m, shape, x, y):
    out = np.zeros(shape, bool); out[y:y + m.shape[0], x:x + m.shape[1]] = m; return out


def _extent(mask, y0, y1):
    """(left edge, right edge) of the figure over these rows, outer edge to outer edge, the middle value; None where nothing is."""
    part = mask[max(0, y0):max(0, y1)]
    if not part.size: return None
    any_ = part.any(1)
    if not any_.any(): return None
    part = part[any_]
    return float(np.median(part.argmax(1))), float(np.median(part.shape[1] - part[:, ::-1].argmax(1)))


def _middle(mask, top, bottom):
    """The middle line, read at the head: the middle of the longest stretch in each row just under the top. Also that of the whole figure."""
    ys, a, b = _runs(mask[top:bottom]); order = np.lexsort((b - a, ys)); last = np.r_[ys[order][1:] != ys[order][:-1], True]
    rows, mid = ys[order][last], ((a + b) / 2)[order][last]; H = bottom - top
    head = mid[(rows >= .02 * H) & (rows <= .10 * H)]
    return float(np.median(head if head.size else mid)), float(np.median(mid))


def _figure(s, marks):
    """Top, bottom and middle of a silhouette, with what the picture cannot say. marks: (top row, bottom row) given by hand."""
    mask = s['mask']; x0, y0, x1, y1 = s['box']; xs = np.nonzero(mask.any(0))[0]
    first, last = _rows_of(mask); notes = []
    cut = [w for w, hit in (('top', first <= y0), ('bottom', last >= y1), ('left', xs[0] <= x0), ('right', xs[-1] + 1 >= x1)) if hit]
    if marks:
        if not (0 <= y0 <= marks[0] < marks[1] - 8 and marks[1] <= y1): return None, [must(f'marks={tuple(marks)} are not two rows of the picture or its box, the upper one first', 'Give (top, bottom) in pixels from the top')]
        k = max(4, int(.03 * (marks[1] - marks[0])))
        empty = [int(m) for m in marks if not mask[max(0, int(m) - k):int(m) + k].any()]
        if empty: return None, [must(f'nothing is drawn at the marked row(s) {empty}', 'Put each mark on the figure: the crown of the head, the chin or the soles')]
        top, bottom = int(marks[0]), int(marks[1])
    elif set(cut) & {'top', 'bottom'}:
        return None, [must(f'the figure is cut off at the {" and ".join(w for w in cut if w in ("top", "bottom"))}: its height cannot be found', 'Give marks=(crown row, chin row) and the metres between them, or a box with the whole figure')]
    else: top, bottom = first, last
    if set(cut) & {'left', 'right'} and not marks:
        return None, [must(f'the figure reaches the {" and ".join(w for w in cut if w in ("left", "right"))} side of the picture: it is cut off, or the background is not plain', 'Give a box with paper all round, or leave_out= what runs off')]
    mid, body = _middle(mask, top, bottom); H = bottom - top
    if not marks:
        part = mask[top:bottom]; any_ = part.any(1); left = part.argmax(1); right = part.shape[1] - part[:, ::-1].argmax(1); wide = np.where(any_, right - left, 0)
        enough = np.nonzero(wide >= .055 * H)[0]
        if not enough.size or enough[0] > .02 * H:
            return None, [must('something narrower than a neck stands highest (a line, a spike, a raised arm, a weapon): the crown cannot be told', 'Give marks=(crown row, soles row), or leave_out= the thing')]
        k = max(2, int(.025 * H)); peak, deep, step = 0, k, False             # the head's own curve: down to where it is widest for the first time
        for i, v in enumerate(wide[:int(.55 * H)]):
            if i > k and i < int(.2 * H) and v > 1.5 * wide[i - 3] > 0: step = True      # a brim: the width jumps before it ever fell
            if v > peak: peak, deep = v, i + 1
            elif v < .9 * peak: break
        oval = peak * math.sqrt(max(0.0, 1 - (1 - min(1.0, k / deep)) ** 2)); crest = wide[:max(2, int(.025 * H))]; at = np.nonzero(crest)[0]
        if crest.max() > .22 * H: notes.append(should('the highest part is as wide as shoulders: a hat, something joined to the head, or a head too pale to be seen', 'Check the height: marks=(crown row, soles row)'))
        elif step or crest.max() < .6 * oval or sum(len(_stretches(part[k])) > 1 for k in at) > len(at) / 2: notes.append(should('the top of the figure is much narrower than what is under it, or in several points (a hat, spikes, a bun, or a head too pale to be seen): the crown, and with it the scale, may be wrong', 'Give marks=(crown row, soles row)'))
        if abs(float(np.median(((left + right) / 2)[at])) - body) > .08 * H: notes.append(should('what stands highest is far to the side of the body: a raised arm or a weapon', 'Leave it out (leave_out=) or give marks='))
        span = lambda a, b: _extent(mask, bottom - max(1, int(b * H)), bottom - int(a * H))
        foot, shin = span(0, .015), span(.06, .14)
        if foot and shin and shin[0] - foot[0] > .035 * H and foot[1] - shin[1] > .035 * H and foot[1] - foot[0] > 1.3 * (shin[1] - shin[0]):
            notes.append(should('something wide lies under the feet (a floor, a shadow, a stand): the soles, and with them the scale, may be read too low', 'Leave it out (leave_out=)'))
        low = mask[bottom - max(2, H // 10):bottom]; cols = [low[:, :int(mid)], low[:, int(mid):]]
        soles = [int(np.nonzero(c.any(1))[0][-1]) for c in cols if c.any()]
        if len(soles) == 2 and abs(soles[0] - soles[1]) > .01 * H:
            notes.append(note(f'the lowest points of the two sides are {abs(soles[0] - soles[1]) / H:.1%} of the height apart: one foot forward, or a cape or blade lower than a foot', 'The lower one is taken as the soles; say marks= where it should be another'))
        feet = _extent(mask, bottom - max(2, H // 20), bottom)
        if feet and abs((feet[0] + feet[1]) / 2 - mid) > .03 * H:
            notes.append(should('the head does not stand over the middle of the feet: a drawing turned on the page, or a figure that leans', 'Level the drawing; of a leaning pose, trust the rows less'))
        if H >= 200:
            low_ = wide[-max(2, int(.012 * H)):]
            if low_.max() <= .012 * H: notes.append(should(f'the lowest thing drawn is only {int(low_.max())} pixels wide (the end of a line, a blade, a toe point): the soles, and with them the scale, may be read too low', 'Give marks=(crown row, soles row), or leave_out= the thing'))
    if abs(mid - body) > .08 * H: notes.append(should('the middle line, read at the head, lies far from the middle of the body', 'Leave out what stands beside the head (leave_out=)'))
    return {'top': top, 'bottom': bottom, 'middle': mid}, notes


def _stretches(line, gap=2):
    """The stretches of a row of the mask, [first, past the last]; breaks of a pixel or two are closed."""
    d = np.diff(np.concatenate(([0], line.astype(np.int8), [0]))); out = []
    for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
        if out and a - out[-1][1] <= gap: out[-1][1] = int(b)
        else: out.append([int(a), int(b)])
    return out


def _core(line, mid):
    """(the stretch on the middle line, or the nearest on each side of it when the middle falls between two legs; the others)."""
    runs = _stretches(line)
    if not runs: return None, []
    on = [r for r in runs if r[0] - 1 <= mid < r[1] + 1]
    if len(runs) == 2 and abs((runs[0][1] + runs[1][0]) / 2 - mid) < .06 * (runs[1][1] - runs[0][0]): on = runs          # two legs
    if not on: on = [r for r in (max((r for r in runs if r[1] <= mid), default=None), min((r for r in runs if r[0] > mid), default=None)) if r]
    return (on[0][0], on[-1][1]), [r for r in runs if r not in on]


def _measure(mask, doubt, gone, mid, y, half):
    """One row of a silhouette in pixels: outermost edges, the stretch on the middle line (the trunk, or both legs), what stands apart."""
    e = _extent(mask, y - half, y + half + 1)
    if e is None: return None
    y = min(max(y, 0), mask.shape[0] - 1); core, apart = _core(mask[y], mid)
    hid = np.nonzero(gone[max(0, y - half):y + half + 1].any(0))[0]
    row = {'e': list(e), 'core': list(core) if core else None, 'apart': apart, 'left_out': hid.size > 0}
    for i, sign in ((0, -1), (1, 1)):
        for k in ('e', 'core'):                               # a side that a left-out box reaches to is not known
            if not row[k] or not hid.size or row[k][i] is None: continue
            gap = sign * (hid + .5 - row[k][i])                 # outward from the edge: anything left out beyond the outermost may be figure;
            if ((gap > -3) & (sign * (hid + .5 - mid) > 0) & ((gap < 4) | (k == 'e'))).any(): row[k][i] = None        # the trunk only if touched
    if core and doubt[y, core[0]:core[1]].any(): row['core'] = [None, None]
    return row


def _arms_joined(rows):
    """Above the highest row where an arm stands apart, a trunk that is much wider than it was there has the arms in it: not known."""
    free = [i for i, r in enumerate(rows) if r and r['apart'] and r['core'] and None not in r['core']]
    if not free: return
    top = free[0]; base = rows[top]['core'][1] - rows[top]['core'][0]
    for r in rows[:top][::-1]:
        if not r or not r['core'] or None in r['core'] or r['core'][1] - r['core'][0] <= 1.15 * base: break
        r['core'] = [None, None]; r['joined'] = True


def _behind(mask, f):
    """[(first, past the last)] rows of the lower half where, over one level edge, the figure becomes more than twice and a half as wide."""
    H = f['bottom'] - f['top']; wide = np.where(mask.any(1), mask.shape[1] - mask[:, ::-1].argmax(1) - mask.argmax(1), 0); out = []; y = f['top'] + int(.4 * H)
    while y < f['bottom']:
        before = wide[y - 4]
        if before and wide[y] > 2.5 * before and wide[y] > .4 * H:
            end = y
            while end < mask.shape[0] and wide[end] > 1.6 * before: end += 1
            out.append((y - 3, end)); y = end + 4
        else: y += 1
    return out


def _sticker(s, H):
    """Whether the outer few pixels of the figure are one even light band, unlike what lies inside them."""
    if s.get('clear') or H < 200: return False
    mask = s['mask']; value = s['rgb'][..., :3].mean(-1); paper = float(np.mean(s['paper']))
    def inner(m, n):
        for _ in range(n): e = m.copy(); e[1:] &= m[:-1]; e[:-1] &= m[1:]; e[:, 1:] &= m[:, :-1]; e[:, :-1] &= m[:, 1:]; m = e
        return m
    in2 = inner(mask, 2); in5 = inner(in2, 3); ring = value[in2 & ~in5]; deep = value[inner(in5, 6) & ~inner(in5, 11)]
    if ring.size < 100 or deep.size < 100: return False
    return float(np.median(ring)) > paper + .02 and float(np.mean(np.abs(ring - np.median(ring)) < .03)) > .85 and float(np.median(np.abs(deep - np.median(ring)))) > .15


def _lines(mask, H):
    """Where a thin upright line stands: as high as a third of the figure and a few pixels wide, which no part of a body is."""
    at = np.zeros(mask.shape, bool); t = max(2, int(.006 * H))
    if H < 300: return at
    for y in range(mask.shape[0]):
        for a, b in _stretches(mask[y]):
            if b - a <= t: at[y, a:b] = True
    near_ = at.copy()
    for k in range(1, 3): near_[:, k:] |= at[:, :-k]; near_[:, :-k] |= at[:, k:]
    return at & (near_.sum(0) >= .3 * H)[None, :]


def trace(picture, height, rows=40, box=None, leave_out=(), marks=None, holes='ask', belongs=()):
    """Read a drawing. height: metres from crown to soles, or between the two marks (for a bust: marks=(crown row, chin row) and the head's
    height). box: one figure of a sheet. leave_out: boxes of a stand, a weapon, an effect. holes: what an area closed in by the figure in the
    paper's colour is: 'ask' (counted for neither), 'fill', 'gap', or the gaps as points or boxes. Returns {'mm_per_px', 'top', 'bottom' (the
    soles, or the lower mark), 'middle', 'rows': [{'z' (metres above that), 'width' (outermost to outermost), 'left', 'right' (from the middle
    line), 'trunk' (the stretch on the middle line, or both legs; None where arms are joined to it or it cannot be told), 'apart' (the other
    stretches, as (from, to) from the middle line)}], 'notes', ...}, in millimetres; None where a left-out box hides the edge. When the
    picture does not say, 'mm_per_px' is None, 'rows' is empty and the notes hold a must fix."""
    if not height > 0 or rows < 1: raise ValueError('height is in metres and over 0, rows at least 1')
    if isinstance(holes, str) and holes not in ('ask', 'fill', 'gap'): raise ValueError(f"holes is 'ask', 'fill', 'gap' or a list of points and boxes, not {holes!r}")
    s = _silhouette(picture, box, leave_out, holes, belongs=belongs)
    t = {'picture': picture if isinstance(picture, str) else None, 'digest': digest(picture) if isinstance(picture, str) else None, 'mm_per_px': None, 'rows': [], 'notes': s['notes'], 'height': height, 'marks': marks, 'leave_out': [tuple(b) for b in leave_out]}
    if s['mask'] is not None:
        f, more = _figure(s, marks); t['notes'] += more
        if f:
            px = f['bottom'] - f['top']; mm = 1000 * height / px
            if px < 24: t['notes'].append(must(f'the figure is only {px} pixels high', 'Use a larger drawing'))
            else:
                if px < 200: t['notes'].append(should(f'one pixel of this drawing is {mm:.0f} mm', 'A width is no surer than twice that: use a larger drawing'))
                t.update(f, mm_per_px=mm, silhouette=s)
                t['unsure_height'] = not marks and any(w in n for n in more for w in ('the highest part', 'the top of the figure', 'what stands highest', 'under the feet', 'the lowest thing'))
                lines = _heights(s['mask'], f, rows); half = max(1, int((_rows_of(s['mask'])[1] - _rows_of(s['mask'])[0]) / rows / 8))
                found = [_measure(s['mask'], s['doubt'], s['out'], f['middle'], y, half) for y in lines]; _arms_joined(found)
                behind = [] if marks else _behind(s['mask'], f)
                if behind:
                    t['notes'].append(should('something several times as wide as the figure above it lies behind or under it (a floor, a meadow, a shadow): the widths there are not given', 'Cut the figure out, or give the thing as leave_out='))
                    for y, r in zip(lines, found):
                        if r and any(a <= y < b for a, b in behind): r['e'] = [None, None]; r['core'] = None
                if _sticker(s, px): t['notes'].append(should('an even light band runs all round the figure (a sticker edge): it is counted with the figure', 'Use the drawing without it, or cut the figure out'))
                thin = _lines(s['mask'], px)
                if thin.any():
                    t['notes'].append(should('a thin upright line stands at the figure (a height line, a centre line, a staff): where it is the outermost thing, the width is not given', 'Rub it out, or give it as leave_out='))
                    for y, r in zip(lines, found):
                        for i, x in ((0, r and r['e'][0]), (1, r and r['e'][1] - 1)):
                            if r and x is not None and thin[min(y, thin.shape[0] - 1), max(0, min(int(x), thin.shape[1] - 1))]: r['e'][i] = None
                for y, r in zip(lines, found):
                    if r and (s['aside'] | s['shade'])[min(y, s['aside'].shape[0] - 1)].any(): r['e'] = [None, None]; r['core'] = None
                mid = f['middle']; side = lambda v, sign: None if v is None else sign * (v - mid) * mm
                for y, r in zip(lines, found):
                    if not r: continue
                    left, right = side(r['e'][0], -1), side(r['e'][1], 1)
                    core = r['core']
                    t['rows'].append({'z': round((f['bottom'] - y - .5) * mm / 1000, 4), 'left': left, 'right': right, 'width': None if None in (left, right) else left + right,
                                      'trunk': None if not core or None in core else (core[1] - core[0]) * mm,
                                      'apart': [((a - mid) * mm, (b - mid) * mm) for a, b in r['apart']], 'left_out': r['left_out']})
    finding.about(t['notes'], os.path.basename(picture) if isinstance(picture, str) else '', 'drawing.trace')
    return t


def _heights(mask, f, rows):
    """The picture rows that are measured, evenly over all that is drawn (a bust goes on below its chin mark)."""
    first, last = _rows_of(mask); first, last = min(first, f['top']), max(last, f['bottom'])
    return [int(first + (i + .5) * (last - first) / rows) for i in range(rows)]


# ------------------------------------------------------------------ the studio

# (degrees round from the front, lowest and highest share of the height). left is seen from the character's own left (+X): it looks to the
# left of the picture; right is the other way round; side is left
NAMED = {'front': (0, 0, 1), 'left': (90, 0, 1), 'right': (270, 0, 1), 'side': (90, 0, 1), 'back': (180, 0, 1)}
SETS = {'full': [('front', 0, 0, 1), ('side', 90, 0, 1), ('back', 180, 0, 1)],
        'bust': [(f'bust-{a}', a, .68, 1) for a in (0, 40, 90)],
        'face': [(f'face-{a}', a, .82, 1) for a in (0, 30, 45, 60, 75, 90)],
        'turn': [(f'turn-{a:03d}', a, .82, 1) for a in range(0, 360, 5)],
        'close': [('hands', 0, .35, .55), ('hem', 0, .18, .45), ('boots', 40, 0, .15)]}          # by height, for a standing adult


def _views(views):
    out = []
    for v in ([views] if isinstance(views, str) else views):
        if isinstance(v, str):
            if v in SETS: out += [dict(zip(('name', 'turn', 'low', 'high'), x)) for x in SETS[v]]
            elif v in NAMED: out.append(dict(zip(('name', 'turn', 'low', 'high'), (v, *NAMED[v]))))
            else: raise ValueError(f'no view is named {v}. There are {", ".join([*NAMED, *SETS])}, or give a dict: name, turn, low, high, frame')
        else: out.append({'low': 0, 'high': 1, 'turn': 0, **v})
    names = [v['name'] for v in out]
    if len(set(names)) != len(names): raise ValueError(f'two views of one name would be one file: {names}')
    return out


@contextlib.contextmanager
def _still(sc, subject):
    """Blinking and wind off (shape keys named for them are muted, and said), the seed the same in every frame."""
    keys = _set_aside(subject)
    places = [(k, 'mute') for k in keys] + ([(sc.cycles, 'seed'), (sc.cycles, 'use_animated_seed')] if hasattr(sc, 'cycles') else [])
    with review._kept(places):
        for k in keys: k.mute = True
        if keys: print(f'Studio: shape keys set aside: {", ".join(sorted({k.name for k in keys}))}')
        if hasattr(sc, 'cycles'): sc.cycles.seed, sc.cycles.use_animated_seed = 0, False
        yield


POSED = ('location', 'rotation_euler', 'rotation_quaternion', 'rotation_axis_angle', 'scale')


def _posed(sc):
    """What stands where right now, keyed or not: [(thing, name, value)] of objects, pose bones and shape keys."""
    things = list(sc.objects) + [b for o in sc.objects if o.pose for b in o.pose.bones]
    out = [(x, k, tuple(getattr(x, k))) for x in things for k in POSED]
    return out + [(k, 'value', k.value) for o in sc.objects if getattr(o.data, 'shape_keys', None) for k in o.data.shape_keys.key_blocks]


def _pose(saved):
    for x, k, v in saved:
        now = getattr(x, k)
        if (tuple(now) if isinstance(v, tuple) else now) != v: setattr(x, k, v)
    bpy.context.view_layer.update()


def _by_hand(frame):
    """The animated values that are not what their curve gives at this frame: a render would put them back. Nothing is changed."""
    from bpy_extras import anim_utils
    lost = set()
    for block, users in bpy.data.user_map().items():
        for it in (block, getattr(block, 'node_tree', None), getattr(block, 'shape_keys', None)):
            ad = getattr(it, 'animation_data', None)
            if not ad or not ad.action or not ad.action_slot: continue
            bag = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
            for curve in bag.fcurves if bag else ():
                try:
                    v = it.path_resolve(curve.data_path)
                    if hasattr(v, '__len__') and not isinstance(v, str): v = v[curve.array_index]
                except (ValueError, IndexError): continue
                key = curve.evaluate(frame)
                if not curve.mute and isinstance(v, (int, float)) and abs(float(v) - (round(key) if isinstance(v, int) else key)) > 1e-4: lost.add(f'{it.name} {curve.data_path}')
    return sorted(lost)


def shape(o):
    """A checksum of the points of a mesh as it is now, to the millimetre. An overlay keeps it, so that hero.check can tell whether the model
    has changed since."""
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); n = len(me.vertices)
    co = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', co); ev.to_mesh_clear()
    co = co.reshape(n, 3) @ np.array(o.matrix_world.to_3x3(), np.float32).T + np.array(o.matrix_world.translation, np.float32)
    return hashlib.sha1(np.round(co * 1000).astype(np.int64).tobytes()).hexdigest()[:16]


def _set_aside(objects):
    """The shape keys of blinking and wind, which are muted for a render and for its print."""
    return [k for o in objects if getattr(o.data, 'shape_keys', None) for k in o.data.shape_keys.key_blocks
            if finding.named(k.name, 'blink', 'wind', 'gust') or finding.named(k.name, 'eye') and finding.named(k.name, 'close', 'closed')]


def prints(objects, frame):
    """{name: shape} of the meshes at this frame, with blinking and wind set aside. The frame, the pose and the keys are as before after it."""
    sc = bpy.context.scene; now, sub = sc.frame_current, sc.frame_subframe; posed = _posed(sc); keys = _set_aside(objects)
    with review._kept([(k, 'mute') for k in keys]):
        try:
            for k in keys: k.mute = True
            if frame is not None and frame != now and not _by_hand(now + sub): sc.frame_set(frame)
            bpy.context.view_layer.update()
            return {o.name: shape(o) for o in objects if o.type == 'MESH'}
        finally:
            if sc.frame_current != now: sc.frame_set(now, subframe=sub)
            _pose(posed)


def digest(path):
    """A checksum of a file, or None."""
    try:
        with open(path, 'rb') as f: return hashlib.sha1(f.read()).hexdigest()[:16]
    except (OSError, TypeError): return None


def _free(path):
    """A file may be written where there is none, or one of ours: never over a drawing or anything else of the person's."""
    if not os.path.exists(path): return
    if path.lower().endswith('.json'):
        try:
            with open(path, encoding='utf-8') as f: d = json_.load(f)
            if 'stamp' in d and 'findings' in d: return
        except (OSError, ValueError, TypeError): pass
    elif finding.marked(path): return
    raise ValueError(f'{path} is there already and was not written by this kit: write the result somewhere else')


def studio(subject, drawing, folder, views='full', times=1, samples=16):
    """The model as the drawing shows it: orthographic, on the drawing's own grey, one sun, at the drawing's millimetres per pixel or `times`
    as fine (a whole number), rendered at twice that and averaged down. subject: its objects. drawing: what trace() returned. Writes
    <view>.png (on the grey) and <view>.cut.png (transparent, for overlay) into `folder`; it never replaces a file that it did not write.
    views: 'full', 'bust', 'face', 'turn', 'close', 'front', 'left', 'right', 'back' or dicts (name, turn in degrees from the front, low and
    high as shares of the height, frame for a pose). The scene, the pose and the frame are left as they were. Returns {view: the cut picture}."""
    if not drawing.get('mm_per_px'): raise ValueError('the drawing was not read: ' + '; '.join(drawing.get('notes', [])))
    if times != int(times) or times < 1: raise ValueError('times is a whole number, 1 or more')
    sc, r = bpy.context.scene, bpy.context.scene.render
    subject = [o for o in review._with_children(review._listed(subject)) if review._shows(o)]
    if not subject: raise ValueError('nothing of the subject shows in a render')
    want = _views(views); mm = drawing['mm_per_px'] / times; paper = np.array(drawing['silhouette']['paper'], np.float32)
    folder = os.path.abspath(folder)
    paths = {v['name']: (os.path.join(folder, v['name'] + '.png'), os.path.join(folder, v['name'] + '.cut.png')) for v in want}
    every = [p for two in paths.values() for p in two]
    _apart(every, [drawing.get('picture'), bpy.data.filepath])
    for p in every: _free(p)
    os.makedirs(folder, exist_ok=True)
    cam = bpy.data.objects.new('drawing camera', bpy.data.cameras.new('drawing camera')); sun = bpy.data.objects.new('drawing sun', bpy.data.lights.new('drawing sun', 'SUN'))
    world = bpy.data.worlds.new('drawing world'); world.color = (.25, .25, .25)
    if world.node_tree:
        back = world.node_tree.nodes.get('Background')
        if back: back.inputs[0].default_value = (.25, .25, .25, 1); back.inputs[1].default_value = 1
    others = [o for o in sc.objects if not o.hide_render and (o.type == 'LIGHT' or review._shows(o) and o not in subject)]
    plain = {'resolution_x': 8, 'resolution_y': 8, 'resolution_percentage': 100, 'pixel_aspect_x': 1, 'pixel_aspect_y': 1, 'use_border': False,
             'use_compositing': False, 'use_sequencer': False, 'use_multiview': False}
    out = {}; frame, sub = sc.frame_current, sc.frame_subframe
    moves = any(v.get('frame') is not None for v in want); posed = _posed(sc)
    lost = _by_hand(sc.frame_current + sc.frame_subframe)
    if lost: raise ValueError(f'{", ".join(lost[:5])}: changed by hand and animated, so a render would show the keyed value instead. Key the change, or take the animation off')
    with review._marker_cameras_off(sc), review._kept([(r, k) for k in plain] + [(sc, 'camera'), (sc, 'world')] + [(o, 'hide_render') for o in others]), _still(sc, subject):
        try:
            sc.collection.objects.link(cam); sc.collection.objects.link(sun); sc.camera = cam; sc.world = world
            for k, v in plain.items(): setattr(r, k, v)
            for o in others: o.hide_render = True
            cam.data.type, cam.data.sensor_fit = 'ORTHO', 'VERTICAL'; sun.data.energy = 3.0
            for v in want:
                if moves:
                    if v.get('frame') is not None: sc.frame_set(v['frame'])
                    else: sc.frame_set(frame, subframe=sub); _pose(posed)          # a view that names no frame is the model as it stood
                bpy.context.view_layer.update()
                P = [p for ps in review._corners(subject).values() for p in ps]
                lo, hi = review._box(P); turn = math.radians(v['turn']); right = Vector((math.cos(turn), math.sin(turn), 0))
                away = Vector((math.sin(turn), -math.cos(turn), 0))
                across = [p.dot(right) for p in P]; depth = (hi - lo).length + 1
                tall = hi.z - lo.z; z0, z1 = lo.z + v['low'] * tall, lo.z + v['high'] * tall; edge = .04 * tall
                wide = max(across) - min(across) + 2 * edge; high = z1 - z0 + 2 * edge
                W, H = max(8, math.ceil(wide * 1000 / mm)), max(8, math.ceil(high * 1000 / mm))
                fine = 2 if max(W, H) <= 4096 else 1
                if max(W, H) > 8192: raise ValueError(f'{v["name"]} would be {W} x {H} pixels: lower times, or shrink the drawing')
                r.resolution_x, r.resolution_y = W * fine, H * fine
                middle = right * (min(across) + max(across)) / 2 + Vector((0, 0, (z0 + z1) / 2))
                cam.location = middle + away * depth; cam.rotation_euler = (math.pi / 2, 0, turn)
                cam.data.ortho_scale = H * mm / 1000; cam.data.clip_start, cam.data.clip_end = depth / 100, depth * 10
                sun.rotation_euler = (math.radians(50), 0, turn - math.radians(35))
                bpy.context.view_layer.update()
                a = review.shoot(W * fine, samples, transparent=True)
                alpha = a[..., 3:]; colour = review.fit(a[..., :3] * alpha, W, H); alpha = review.fit(alpha, W, H)
                shown = colour + paper * (1 - alpha)
                cut = np.dstack([colour / np.maximum(alpha, 1e-4), alpha])
                on, cp = paths[v['name']]
                review.save(shown, on); review.save(cut, cp)
                said = {**finding.stamp(shown=subject), 'mm_per_px': mm, 'view': v['name'], 'soles': H / 2 - (lo.z - middle.z) * 1000 / mm,
                        'tall': tall,
                        'drawing': os.path.basename(drawing.get('picture') or ''), 'parts': {o.name: shape(o) for o in subject if o.type == 'MESH'}, 'frame': sc.frame_current}
                for p in (on, cp): finding.mark(p, said)
                out[v['name']] = cp
        finally:
            if moves: sc.frame_set(frame, subframe=sub)
            _pose(posed)
            sc.camera = None; sc.world = None
            for o in (cam, sun): data = o.data; bpy.data.objects.remove(o); (bpy.data.cameras if isinstance(data, bpy.types.Camera) else bpy.data.lights).remove(data)
            bpy.data.worlds.remove(world)
    print(f'Studio: {folder} ({", ".join(out)}, {mm:.2f} mm a pixel)'); return out


def _apart(outputs, inputs):
    """Never write over something that was read."""
    for o in outputs:
        for i in inputs:
            if i and o and (os.path.abspath(o) == os.path.abspath(i) or os.path.exists(o) and os.path.exists(i) and os.path.samefile(o, i)):
                raise ValueError(f'{o} is an input: write the result somewhere else')


# ------------------------------------------------------------------ the overlay

CYAN, RED, BOTH, PAPER, UNSURE = (0, .70, .90), (.92, .12, .08), (.55, .55, .55), (.93, .93, .93), (.95, .85, .45)


def _shift(m, dy, dx, shape_):
    """The mask moved into a canvas of this shape."""
    c = np.zeros(shape_, bool); ys0, xs0 = max(0, -dy), max(0, -dx); ys1, xs1 = min(m.shape[0], shape_[0] - dy), min(m.shape[1], shape_[1] - dx)
    if ys1 > ys0 and xs1 > xs0: c[dy + ys0:dy + ys1, dx + xs0:dx + xs1] = m[ys0:ys1, xs0:xs1]
    return c


def _best(D, R, judged, dy, dx, reach):
    """The shift near (dy, dx) with which the two cover each other best: (share that agrees, dy, dx). Coarse first, on smaller pictures."""
    k = max(1, max(D.shape) // 300); d, j = D[::k, ::k], judged[::k, ::k]
    def score(step, mask_d, mask_j, y, x):
        r = _shift(R[::step, ::step], y, x, mask_d.shape)
        union = ((mask_d | r) & mask_j).sum(); return float((mask_d & r & mask_j).sum() / union) if union else 0.0
    cy, cx = round(dy / k), round(dx / k); far = max(2, reach // k)
    for span, step in ((far, max(1, far // 8)), (max(1, far // 8), 1)):
        _, cy, cx = max(((score(k, d, j, y, x), y, x) for y in range(cy - span, cy + span + 1, step) for x in range(cx - span, cx + span + 1, step)), key=lambda t: (t[0], -abs(t[1] - round(dy / k)) - abs(t[2] - round(dx / k))))
    near_ = [(score(1, D, judged, y, x), y, x) for y in range(cy * k - k, cy * k + k + 1) for x in range(cx * k - k, cx * k + k + 1)] + [(score(1, D, judged, dy, dx), dy, dx)]
    return max(near_, key=lambda t: (t[0], -abs(t[1] - dy) - abs(t[2] - dx)))


def overlay(drawing, render, path, marks=None, render_marks=None, height=None, rows=40, box=None, leave_out=(), holes='ask', view='', json=None, crown=None, belongs=()):
    """Lay a render over a drawing. drawing: what trace() returned, or a picture with height=. render: a picture of the model from the same
    side, on a transparent or a plain background. One made by studio() carries its scale and the row of its soles, and is laid soles on soles
    (the drawing's lowest point or lower mark) and its middle line, read at the head as the drawing's is, on the drawing's. Any other is scaled so that its two marks (crown
    and soles, or marks= and render_marks=) match the drawing's. For a bust, crown= is the height of the drawn crown on the model in metres
    above its soles. Writes the drawing, the render and both to `path`: what only the render has in red, what only the drawing has in cyan and
    hatched. Returns {'agree', 'only_render', 'only_drawing' (shares of all that either covers), 'rows', 'notes', 'path', 'view', 'drawing',
    'parts'}; the notes say how much too wide or narrow at which height, the trunk first. When a picture does not say, the shares are None."""
    if not isinstance(drawing, dict):
        if not height: raise ValueError('give height= (metres) with a picture, or the result of trace()')
        drawing = trace(drawing, height, rows, box, leave_out, marks, holes, belongs)
    marks = drawing['marks']; said = (finding.marked(render) or {}) if isinstance(render, str) else {}
    claimed = view or said.get('view') or os.path.basename(render).split('.')[0]
    out = {'agree': None, 'only_render': None, 'only_drawing': None, 'rows': [], 'path': None, 'view': claimed,
           'drawing': os.path.basename(drawing['picture'] or ''), 'parts': said.get('parts'),
           'frame': said.get('frame'), 'digest': drawing.get('digest')}
    notes = list(drawing['notes'])
    if json: _apart([json], [drawing['picture'], render, path]); _free(json)
    def done():
        finding.about(notes, out['view'], 'drawing.overlay'); out['notes'] = finding.first(notes)
        if json: finding.write(json, out['notes'])
        return out
    _apart([path], [drawing['picture'], render]); _free(path)
    if not path.lower().endswith('.png'): raise ValueError(f'{path}: the overlay is a PNG, give it that ending')
    if not drawing.get('mm_per_px'): return done()
    if said.get('view') and claimed != said['view']: notes.append(must(f'the render shows the {said["view"]} view and is laid over the drawing as the {claimed} view', 'Render the view that was drawn'))
    r = _silhouette(render, None, (), 'gap', everything=True); notes += r['notes']
    if r['mask'] is None: return done()
    mm, s = drawing['mm_per_px'], drawing['silhouette']; known = said.get('mm_per_px')
    ys = _rows_of(r['mask'])
    whole = not marks or not known or drawing['height'] >= .7 * said.get('tall', 0)          # crown and soles, and not a bust
    if known:
        rf = {'top': ys[0], 'bottom': ys[1]}
        if render_marks: rf['top'], rf['bottom'] = int(render_marks[0]), int(render_marks[1])
        soles = said.get('soles', rf['bottom']) if not render_marks else rf['bottom']
    else:
        rf, more = _figure(r, render_marks)
        if rf is None: notes += more; return done()
        if marks and not render_marks:
            notes.append(must('the drawing is measured between marks, and nothing says which rows of the render they are', 'Give render_marks=, or render with studio()')); return done()
        soles = rf['bottom']
    f = known / mm if known else (drawing['bottom'] - drawing['top']) / (rf['bottom'] - rf['top'])       # drawing pixels for one of the render
    rgba = r['rgb'].copy()
    if not r['clear']: rgba[..., 3] = r['mask']
    else: rgba[..., 3] *= r['mask'] | (rgba[..., 3] < .5)
    rgba[..., :3] *= rgba[..., 3:]
    h, w = rgba.shape[:2]
    if abs(f - 1) > 1e-3:
        nw, nh = max(1, round(w * f)), max(1, round(h * f))
        if f < 1: rgba = review.fit(rgba, nw, nh)
        else: rgba = rgba[np.minimum((np.arange(nh) / f).astype(int), h - 1)][:, np.minimum((np.arange(nw) / f).astype(int), w - 1)]
    D = s['mask']; Rm = rgba[..., 3] >= .5
    # the drawing's row that a row of the render lies on
    if whole: dy = round(drawing['bottom'] - soles * f)
    elif render_marks: dy = round(drawing['bottom'] - rf['bottom'] * f)
    elif crown: dy = round(drawing['top'] - (soles * f - crown * 1000 / mm))
    else:
        dy = round(drawing['top'] - rf['top'] * f)
        notes.append(should("the bust is laid with the model's highest point on its crown mark: hair or a hat that stands higher moves everything", 'Give crown= (the height of the drawn crown on the model, metres above its soles)'))
    axis = _middle(r['mask'], rf['top'], rf['bottom'])[0]                                    # as the drawing's middle is read
    dx = round(drawing['middle'] - axis * f)
    dys, dxs = np.nonzero(D); bx0, by0, bx1, by1 = s['box']
    below = marks is not None and not whole or dys.max() + 1 >= by1          # a bust says nothing about what is under it
    judged = ~(s['doubt'] | s['out'] | s['aside'] | s['shade'])
    if below: judged = judged.copy(); judged[dys.max() + 1:] = False
    # a second opinion: where the two cover each other best. D and the render share one frame, larger than both
    pad = int(.15 * (drawing['bottom'] - drawing['top'])) + 4
    ry, rx = np.nonzero(Rm)
    X0, X1 = min(dxs.min(), rx.min() + dx) - pad, max(dxs.max() + 1, rx.max() + 1 + dx) + pad
    Y0, Y1 = min(dys.min(), ry.min() + dy, drawing['top']) - pad, max(dys.max() + 1, ry.max() + 1 + dy) + pad
    size = (Y1 - Y0, X1 - X0)
    def canvas(a, ox=0, oy=0, fill=0):
        c = np.full((*size, *a.shape[2:]), fill, a.dtype)
        sx, sy = ox - X0, oy - Y0; ys0, xs0 = max(0, -sy), max(0, -sx); ys1, xs1 = min(a.shape[0], size[0] - sy), min(a.shape[1], size[1] - sx)
        if ys1 > ys0 and xs1 > xs0: c[sy + ys0:sy + ys1, sx + xs0:sx + xs1] = a[ys0:ys1, xs0:xs1]
        return c
    dm = canvas(D); jm = canvas(judged, fill=True)
    if below: jm[dys.max() + 1 - Y0:] = False
    here = (dy - Y0, dx - X0)
    share = lambda m: float((dm & m & jm).sum() / max(1, ((dm | m) & jm).sum()))
    laid = share(_shift(Rm, *here, size))
    best, by, bx = _best(dm, Rm, jm, *here, reach=pad)
    H = drawing['height']; px = drawing['bottom'] - drawing['top']
    off = None
    if whole and known and not render_marks:
        off = ((soles - ys[0]) * f - (drawing['bottom'] - dys.min())) * mm          # all that is drawn against all that is built
        if abs(off) <= max(.01 * H * 1000, 3 * mm): off = None
    if off is not None:
        words = f'the model is {abs(off):.0f} mm {"taller" if off > 0 else "shorter"} than the drawn figure'
        if drawing.get('unsure_height'):
            notes.append(should(words, 'Only after the marks: the widths below are read with the two laid at their best fit'))
        else:
            top_ = abs(ys[0] * f + by + Y0 - dys.min()) * mm; foot = abs(soles * f + by + Y0 - drawing['bottom']) * mm
            where = 'head and trunk lie right at the best fit, so the difference is at the legs or feet' if top_ < .3 * abs(off) else 'feet and legs lie right at the best fit, so the difference is at the head or trunk' if foot < .3 * abs(off) else 'the difference is spread over the height'
            notes.append(must(f'the model is {abs(off):.0f} mm {"taller" if off > 0 else "shorter"} than the drawn figure', f'Make it {H:.2f} m first ({where}): the widths below are read with the two laid at their best fit'))
    move = (by - here[0], bx - here[1]); apart_mm = (abs(move[0]) * mm, abs(move[1]) * mm)
    if off is not None or best - laid > .03:
        if off is None: notes.append(should(f'laid on soles and middle line the two agree {laid:.1%}, and {best:.1%} when moved {apart_mm[1]:.0f} mm sideways and {apart_mm[0]:.0f} mm up or down: they are laid at that best fit', 'Something on one figure and not on the other (hair to one side, a tail, feet) pulls the anchor'))
        here = (by, bx)
    elif best - laid > .005 and max(apart_mm) > max(5, 2 * mm): notes.append(note(f'the two are laid {max(apart_mm):.0f} mm apart from their best fit'))
    dy, dx = here[0] + Y0, here[1] + X0
    rc = canvas(rgba, dx, dy); rm = rc[..., 3] >= .5
    union = int(((dm | rm) & jm).sum())
    if not union: notes.append(must('nothing is left to compare', 'Check leave_out=')); return done()
    out.update(agree=float((dm & rm & jm).sum() / union), only_render=float((rm & ~dm & jm).sum() / union), only_drawing=float((dm & ~rm & jm).sum() / union))
    mid = drawing['middle'] - X0
    flipped = _shift(Rm[:, ::-1], here[0], int(round(2 * mid - here[1] - Rm.shape[1])), size) if size[1] else rm
    if share(flipped) > out['agree'] + .05:
        notes.append(should(f'the render mirrored agrees {share(flipped):.1%}, as it is {out["agree"]:.1%}: the drawing looks the other way', "For a side view render views='right' (or 'left')"))

    gone, doubt, aside, shade = canvas(s['out']), canvas(s['doubt']), canvas(s['aside']), canvas(s['shade']); base = drawing['bottom'] - Y0
    lines = [y - Y0 for y in _heights(D, drawing, rows)]; half = max(1, int((dys.max() - dys.min()) / rows / 8))
    near_ = max(2, int(.012 * (drawing['bottom'] - drawing['top'])))              # this far round a row, parts must not join or end
    lean = [_lean(m, *_rows_of(m)) * mm for m in (dm, rm)]; leans = abs(lean[1] - lean[0]) > .02 * H * 1000
    if leans: notes.append(should(f'from the feet to the head the model leans {abs(lean[1] - lean[0]):.0f} mm further to the {"right" if lean[1] > lean[0] else "left"} of the picture than the drawing', 'Stand it as it is drawn: the widths below hold, which side to change does not'))
    for y, here_ in zip(lines, range(len(lines))):
        if not 0 <= y < size[0] or below and y > dys.max() - Y0: continue
        d, m = _measure(dm, doubt, gone, mid, y, half), _measure(rm, np.zeros_like(rm), gone, mid, y, half)
        if not d and not m: continue
        row = {'z': round((base - y - .5) * mm / 1000, 4), 'drawing': None, 'model': None, 'left': None, 'right': None, 'difference': None,
               'parts': {}, 'why': None}
        out['rows'].append(row)
        for name, q in (('drawing', d), ('model', m)):
            if q and None not in q['e']: row[name] = (q['e'][1] - q['e'][0]) * mm
        runs = [[_stretches(fig[k]) for k in (y - near_, y, y + near_) if 0 <= k < size[0]] for fig in (dm, rm)]
        ds, ms = _stretches(dm[y]), _stretches(rm[y])
        if (d and d['left_out']) or (m and m['left_out']): row['why'] = 'left'
        if aside[y].any(): row['why'] = 'aside'; continue
        if shade[y].any(): row['why'] = 'shade'; continue
        if doubt[y].any(): row['why'] = 'gap' if len(ms) > len(ds) else 'closed'
        elif not ms and ds and row['why'] is None:
            if all(not r for r in runs[1]): row['parts']['missing'] = (-row['drawing'], row['drawing'], 0.0, 0.0, 0.0, 0.0)
            else: row['why'] = 'parts'
            continue
        elif len({len(r) for fig in runs for r in fig}) > 1 or any(a[1] <= b[0] or b[1] <= a[0] for a, b in zip(ds, ms)): row['why'] = row['why'] or 'parts'
        if row['why'] == 'left' and len(ds) == len(ms) == 1 and None not in d['e']: pass
        if row['why'] in ('parts', 'gap', 'closed') or len(ds) != len(ms): continue
        for i, (a_, b_) in enumerate(zip(ds, ms)):
            if gone[y, max(0, min(a_[0], b_[0]) - 4):max(a_[1], b_[1]) + 4].any(): row['why'] = 'left'; continue
            side = 'left' if (a_[0] + a_[1]) / 2 < mid else 'right'
            if len(ds) == 1: name = ''
            elif a_[0] - 1 <= mid < a_[1] + 1: name = 'trunk'
            elif len(ds) in (2, 4) and i in (len(ds) // 2 - 1, len(ds) // 2): name = f'leg on the {side}'
            else: name = f'part apart on the {side}'
            left, right = (a_[0] - b_[0]) * mm, (b_[1] - a_[1]) * mm
            level = sum(max((max(r[i][k] for r in fig) - min(r[i][k] for r in fig) for fig in runs if all(len(r) > i for r in fig)), default=0) for k in (0, 1))     # both edges
            row['parts'][name] = (left + right, (a_[1] - a_[0]) * mm, (b_[1] - b_[0]) * mm, left, right, level * mm if level > 3 else 0.0)          # where an outline steps or runs level
        if row['parts'] and row['why'] is None:
            row['left'], row['right'] = (-(m['e'][0] - d['e'][0]) * mm, (m['e'][1] - d['e'][1]) * mm) if None not in (*d['e'], *m['e']) else (None, None)
            if row['left'] is not None: row['difference'] = row['left'] + row['right']
    judged_rows = [r for r in out['rows'] if r['why'] is None or r['parts']]
    out['judged'] = len(judged_rows) / max(1, len(out['rows']))
    _unjudged([r for r in out['rows'] if r not in judged_rows], notes, rows, H)
    before = len(notes); flagged = _say(out['rows'], notes, max(H, said.get('tall', 0) if not whole else H), mm, leans)
    if drawing.get('unsure_height'):                                  # with the scale in doubt no width is sure enough to stop a build
        notes[before:] = [finding.Finding('should fix', n.seen, n.fix) for n in notes[before:]]
        notes.insert(before, should('the height of the drawing is in doubt (see what is said of its top and soles): settle that before the model is changed', 'Give marks=(crown row, soles row) to trace'))
    words = f'the silhouettes agree {out["agree"]:.1%}; {out["only_render"]:.1%} is only in the render, {out["only_drawing"]:.1%} only in the drawing'
    if out['judged'] < 1: words += f'; only {out["judged"]:.0%} of the heights could be judged'
    if out['agree'] < AGREE: notes.append(should(words, 'Work from the large to the small: outline, then jaw, waist and hem'))
    else: notes.append(note(words))
    paper = np.array(s['paper'], np.float32)
    rgb = canvas(s['rgb'][..., :3] * s['rgb'][..., 3:] + paper * (1 - s['rgb'][..., 3:])) + (canvas(np.zeros(D.shape, np.float32), fill=1))[..., None] * paper
    shown = rc[..., :3] + paper * (1 - rc[..., 3:])
    keep = np.nonzero((dm | rm).any(1))[0], np.nonzero((dm | rm).any(0))[0]; m_ = max(4, D.shape[0] // 50)
    cy0, cy1, cx0, cx1 = max(0, keep[0][0] - m_), min(size[0], keep[0][-1] + 1 + m_), max(0, keep[1][0] - m_), min(size[1], keep[1][-1] + 1 + m_)
    cut = lambda a: a[cy0:cy1, cx0:cx1]
    _sheet(path, cut(rgb), cut(shown), cut(dm), cut(rm), cut(~jm), flagged, base - cy0, mm, out)
    finding.mark(path); out['path'] = os.path.abspath(path)
    print(f'Overlay: {path}: agree {out["agree"]:.1%}, only the render {out["only_render"]:.1%}, only the drawing {out["only_drawing"]:.1%}')
    return done()


def _lean(mask, top, bottom):
    """How far, in pixels, the head stands to the right of the middle between the feet."""
    feet = _extent(mask, bottom - max(2, (bottom - top) // 20), bottom)
    return _middle(mask, top, bottom)[0] - (feet[0] + feet[1]) / 2 if feet else 0.0


WHY = {'parts': 'the drawing and the model do not have the same parts side by side there (an arm, hand or leg joins or ends at another height)',
       'gap': 'the model shows a gap where the drawing is closed in and has the colour of the paper',
       'closed': 'the drawing is closed in there and has the colour of the paper: pale clothes or a gap', 'left': 'something is left out there',
       'aside': 'something beside the figure was left out here: say what it is (leave_out= if it is not the figure, belongs=[(x, y)] if it is, or a cut-out picture)',
       'shade': "something in nearly the ground's tone lies against the figure (a shade, a pale part): where its edge is cannot be told"}


def _unjudged(rows, notes, total, H):
    """One finding for the heights where nothing can be said, and why."""
    if not rows: return
    step = H / total; said = []
    for why in WHY:
        zs = sorted(r['z'] for r in rows if r['why'] == why); spans = []
        for z in zs:
            if spans and z - spans[-1][1] < 1.6 * step: spans[-1][1] = z
            else: spans.append([z, z])
        if spans: said.append(', '.join(f'{a:.2f} to {b:.2f} m' if b > a else f'at {a:.2f} m' for a, b in spans[:4]) + (f' and {len(spans) - 4} more places' if len(spans) > 4 else '') + f': {WHY[why]}')
    words = f'{len(rows)} heights are not judged: ' + '; '.join(said)
    if any(r['why'] == 'gap' for r in rows): notes.append(should(words, "Say holes='gap' if the drawing's closed areas are gaps, or holes=[(x, y), ...]; then trace and lay over again"))
    else: notes.append(note(words, 'Judge them in the picture'))


def _say(rows, notes, H, mm, leans=False):
    """One finding for each stretch of heights that is wrong one way: the trunk first, then the rest, each the worst first. Returns
    [(z, mm)] of them in that order."""
    line = max(2 * mm, .005 * H * 1000); floor = max(3 * mm, FAR * H * 1000); found = []
    def bands(name):
        out, last, before = [], 0, 0.0
        for row in rows:
            v = row['parts'].get(name); kind = 0
            if v is not None and abs(v[0]) > max(line, v[5] + line if v[5] else 0): kind = 1 if v[0] > 0 else -1
            if kind:
                if kind != last or abs(v[0] - before) > max(2 * line, .2 * abs(v[0])): out.append([])          # a step is another thing to mend
                out[-1].append((row, v)); before = v[0]
            last = kind
        return out
    names = sorted({n for row in rows for n in row['parts']}, key=lambda n: (n != 'trunk', n != '', n))
    for name in names:
        for band in bands(name):
            row, (v, drawn, built, left, right, _) = max(band, key=lambda x: abs(x[1][0])); z = row['z']; zs = [b[0]['z'] for b in band]
            span = f'at {z:.2f} m' + (f' (from {min(zs):.2f} to {max(zs):.2f} m)' if len(zs) > 1 else '')
            word = 'wide' if v > 0 else 'narrow'; verb = 'Narrow' if v > 0 else 'Widen'; off = f'{abs(v):.0f}'
            if name == 'missing':
                big = True; made = must(f'{span}: the drawing is {drawn:.0f} mm wide and the model is not there', 'Build it')
            else:
                big = abs(v) > WIDE * drawn and abs(v) > floor
                what = f'the {name} is ' if name else ''
                numbers = f'{abs(v) / drawn:.0%}; drawn {drawn:.0f}, built {built:.0f} mm'
                fix = f'{verb} it there by {off} mm' + ('' if leans else f' (left of the picture {round(left):+d}, right {round(right):+d})')
                made = must(f'{span}: {what}{off} mm too {word} ({numbers})', fix) if big else should(f'{span}: {what}{off} mm too {word} ({numbers})', fix)
            found.append((not big, names.index(name), -abs(v), made, (z, v)))
    found.sort(key=lambda x: x[:3]); notes += [x[3] for x in found]
    return [x[4] for x in found]


def _grow(m):
    g = m.copy(); g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= g[:, :-1].copy(); g[:, :-1] |= g[:, 1:].copy(); return g


def _sheet(path, drawn, render, dm, rm, unsure, flagged, base, mm, out):
    """The drawing, the render, and the two laid over each other, with the numbers."""
    both = np.empty((*dm.shape, 3), np.float32); both[:] = PAPER
    both[dm & rm] = BOTH; both[dm & ~rm] = CYAN; both[rm & ~dm] = RED; both[unsure & (dm | rm)] = UNSURE
    yy, xx = np.indices(dm.shape); step = max(6, dm.shape[0] // 110)
    both[dm & ~rm & ~unsure & ((xx + yy) % step < step // 3)] = (0, .30, .45)          # hatched: told from red without colour
    for m, c in ((dm, (0, .25, .45)), (rm, (.45, 0, 0))): both[_grow(m) & ~m] = c
    H = dm.shape[0]; scale = min(900 / H, 8) if H < 600 or H > 1200 else 1
    def sized(a):
        h, w = max(1, round(a.shape[0] * scale)), max(1, round(a.shape[1] * scale))
        if scale < 1: return review.fit(a, w, h)
        return a[np.minimum((np.arange(h) / scale).astype(int), a.shape[0] - 1)][:, np.minimum((np.arange(w) / scale).astype(int), a.shape[1] - 1)]
    panels = [sized(np.clip(drawn, 0, 1).astype(np.float32)), sized(np.clip(render, 0, 1).astype(np.float32)), sized(both)]
    h, w = panels[0].shape[:2]; cell = max(w, 260); gap = 8
    def widen(p, extra=0):
        c = np.full((h, cell + extra, 3), .2, np.float32); x = (cell - p.shape[1]) // 2; c[:, :x + p.shape[1]][:, x:] = p; return c
    side = 190; third = widen(panels[2], side); used = []; more = 0
    for z, v in flagged:                               # the first first: a label that would lie on another is counted instead
        y = int((base - z * 1000 / mm) * scale)
        if not 0 <= y < h or len(used) >= 12 or any(abs(y - u) < 22 for u in used): more += 1; continue
        used.append(y); third[y, cell - 12:cell + 6] = (1, 1, 1)
        words = finding.caption(f'{z:.2f} m  {v:+.0f} mm', side - 8, 15); top = min(max(0, y - words.shape[0] // 2), h - words.shape[0])
        if top >= 0: third[top:top + words.shape[0], cell + 6:cell + 6 + words.shape[1]] = words
    if more:
        words = finding.caption(f'+{more} more in the notes', side - 8, 15); third[h - words.shape[0]:, cell + 6:cell + 6 + words.shape[1]] = words
    wall = np.full((h, gap, 3), 0, np.float32)
    panels = [widen(panels[0]), wall, widen(panels[1]), wall, third]
    heads = [finding.caption(t, p.shape[1], 15) for t, p in zip(('Drawing', 'Render', 'Both: red = TOO MUCH (only the model), hatched cyan = MISSING (only the drawing)'), panels[::2])]
    high = max(x.shape[0] for x in heads)
    heads = [np.vstack([x, np.full((high - x.shape[0], x.shape[1], 3), x[0, 0], x.dtype)]) for x in heads]
    top = np.hstack([heads[0], wall[:1].repeat(high, 0), heads[1], wall[:1].repeat(high, 0), heads[2]])
    body = np.hstack(panels)
    foot = finding.caption(f'Agree {out["agree"]:.1%}   only the render {out["only_render"]:.1%}   only the drawing {out["only_drawing"]:.1%}', body.shape[1], 17)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    review.save(np.vstack([top, body, foot]).astype(np.float32), path)


# ------------------------------------------------------------------ one number, five ways

def _said(v): return f'{v:g}' if isinstance(v, (int, float)) else ', '.join(_said(x) for x in v) if hasattr(v, '__iter__') else str(v)


def sweep(change, values, path, now=None, subject=None, view='front', cell=400, samples=24):
    """Five values of one number on one sheet, for matters of taste. change: (thing, name), an attribute or a custom property of it, or a
    function of the value, with now= the value to put back. For one axis of a vector: (eye.scale, 'x'). Each is rendered by the scene's camera, or without one from `view` of review.views
    (one framing for all). The number is put back. Returns the path."""
    values = list(values)
    if len(values) < 2 or len({_said(v) for v in values}) != len(values): raise ValueError('give several different values (five is usual)')
    if callable(change):
        if now is None: raise ValueError('with a function, give now= so that it can be put back')
        set_ = change
    else:
        thing, name = change; custom = not hasattr(thing, name)
        if custom and name not in thing: raise ValueError(f'{thing} has no {name}')
        now = thing[name] if custom else getattr(thing, name)
        now = tuple(now) if hasattr(now, '__len__') and not isinstance(now, str) else now
        def set_(v):
            if custom: thing[name] = v
            else: setattr(thing, name, v)
            if hasattr(thing, 'update_tag'): thing.update_tag()
    _apart([path], [bpy.data.filepath]); _free(path); held = []; sc = bpy.context.scene; panels = []; first = None
    with tempfile.TemporaryDirectory() as d:
        try:
            for i, v in enumerate(values):
                set_(v); bpy.context.view_layer.update()
                if sc.camera:
                    a = review.shoot(cell * sc.render.resolution_x // max(sc.render.resolution_x, sc.render.resolution_y), samples, transparent=False)
                    a = review.fit(a[..., :3], cell, max(1, round(cell * a.shape[0] / a.shape[1])))
                else:
                    shot = review.views(os.path.join(d, f'{i}.png'), subject, cell=cell, names=(view,), like=first, samples=samples); first = first or shot
                    a = review.load(shot)[:, :, :3]; head = len(finding.caption(view, cell)); a = a[head:head + cell]
                panels.append(a)
                if not callable(change):
                    got = thing[name] if custom else getattr(thing, name)
                    held.append(_said(tuple(got) if hasattr(got, '__len__') else got) == _said(v))
        finally:
            set_(now); bpy.context.view_layer.update()
    if held and not all(held): print(f'  LOOK   {name} did not stay as set while it was rendered: a key or a driver puts it back. These pictures do not show the values')
    if all(np.array_equal(panels[0], p) for p in panels[1:]): print('  LOOK   every picture is the same: the number does not change what this camera sees')
    def same(a, b): return _said(a) == _said(b)
    heads = [finding.caption(_said(v) + ('  (as it is)' if same(v, now) else '') + ('  (did not hold)' if held and not held[i] else ''), cell, 17) for i, v in enumerate(values)]; high = max(x.shape[0] for x in heads)
    heads = [np.vstack([x, np.full((high - x.shape[0], cell, 3), x[0, 0], x.dtype)]) for x in heads]
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    review.save(np.vstack([np.hstack(heads), np.hstack(panels)]).astype(np.float32), path); finding.mark(path); print(f'Sweep: {path} ({values})')
    return os.path.abspath(path)


def _command():
    args, js = finding.arguments(); given = {'--box': None, '--marks': None, '--holes': 'ask', '--view': 'front', '--crown': None}; left = []; points = []
    def numbers(v): return tuple(int(x) for x in v.split(','))
    def work():
        rest = []; k = 0
        while k < len(args):
            a = args[k]
            if a in given or a in ('--leave-out', '--belongs'):
                if k + 1 >= len(args): raise ValueError(f'{a} needs a value')
                if a == '--leave-out': left.append(numbers(args[k + 1]))
                elif a == '--belongs': points.append(numbers(args[k + 1]))
                else: given[a] = args[k + 1]
                k += 2
            else: rest.append(a); k += 1
        if len(rest) != 3: raise ValueError('after --: the drawing, the height in metres, the folder to write to; and --box x0,y0,x1,y1, --marks top,bottom, --leave-out x0,y0,x1,y1 and --belongs x,y (more than once), --holes fill|gap, --view front|left|right|back, --crown metres, --json out.json')
        picture, height, folder = rest[0], float(rest[1]), rest[2]
        sheet = os.path.join(folder, 'overlay.png')
        if js: _apart([js], [picture, bpy.data.filepath, sheet]); _free(js)
        t = trace(picture, height, box=numbers(given['--box']) if given['--box'] else None, leave_out=left, marks=numbers(given['--marks']) if given['--marks'] else None, holes=given['--holes'], belongs=points)
        if not t['mm_per_px']: return t['notes']
        subject = [o for o in bpy.context.scene.objects if review._shows(o) and not o.hide_render]          # curves and hair too
        if bpy.context.scene.camera: subject = [o for o in subject if o not in review._set_pieces(bpy.context.scene, ())]          # the floor and the walls are not the figure
        if given['--view'] not in NAMED: raise ValueError(f'--view is one of {", ".join(NAMED)}, not {given["--view"]}')
        shot = studio(subject, t, folder, views=given['--view'])
        return overlay(t, shot[given['--view']], sheet, crown=float(given['--crown']) if given['--crown'] else None)['notes']
    notes = finding.run(work); finding.show(notes)
    there = finding.saved(js, notes) if js else True; bad = finding.must_fix(notes); sys.stdout.flush()
    if bad or not there: sys.exit(1 if bad else 2)


if __name__ == '__main__': _command()
