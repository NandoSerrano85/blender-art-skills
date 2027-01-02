"""blender-cel-shading, toon.contact, fringe_shade and carry_shade: the dark where one thing lies on another, worked out once on the mesh. The
shapes are plain ones with known answers, so no picture is needed; one case dresses a figure of the kit, for the time it takes.
"""
SECONDS = 60
import contextlib, io, json, math, struct, time
from harness import case, expect, metric, main, use, out, reset, pixels
use('blender-cel-shading', 'blender-modeling', 'blender-character-modeling', 'blender-character-animation', 'blender-export')
import bpy
import numpy as np
from mathutils import Matrix, Vector
import toon as t


# ------------------------------------------------------------------ plain shapes
def mesh(name, verts, faces, paint=True):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    if paint: me.materials.append(t.toon('grey', '#888888', paint='shade'))
    bpy.context.view_layer.update()
    return o


def tube(name, radius, z0, z1, rows, around=48, **k):
    """An open tube round Z with its faces out."""
    V = [(radius * math.cos(2 * math.pi * i / around), radius * math.sin(2 * math.pi * i / around), z0 + (z1 - z0) * j / rows) for j in range(rows + 1) for i in range(around)]
    F = [(j * around + i, j * around + (i + 1) % around, (j + 1) * around + (i + 1) % around, (j + 1) * around + i) for j in range(rows) for i in range(around)]
    return mesh(name, V, F, **k)


def box(name, low, high, **k):
    V = [(x, y, z) for z in (low[2], high[2]) for y in (low[1], high[1]) for x in (low[0], high[0])]
    return mesh(name, V, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], **k)


def belted(proud=.012, rows=340):
    """A body 1.7 m high and a belt 5 cm wide that stands `proud` off it, round its middle."""
    reset()
    return tube('body', .15, 0, 1.7, rows), tube('belt', .15 + proud, .825, .875, 1)


def raw(obj, name):
    return np.array([x.value for x in obj.data.attributes[name].data])


def read(obj, name='shade'):
    """The map as the shader takes it: the paint, and 0 where a worked-out shade lies on it."""
    v = raw(obj, name)
    return np.where(raw(obj, name + ' edge') > 0, 0.0, v) if name + ' edge' in obj.data.attributes else v


def heights(obj): return np.array([(obj.matrix_world @ v.co).z for v in obj.data.vertices])


def shaded(obj, below=.25): return read(obj) < below


def said(call, *a, **k):
    text = io.StringIO()
    with contextlib.redirect_stdout(text): call(*a, **k)
    return text.getvalue()


def band(body):
    """How far the shade reaches under and over the belt, metres."""
    z = heights(body)[shaded(body)]
    under, over = z[z < .825], z[z > .875]
    return (float(.825 - under.min()) if under.size else 0.0), (float(over.max() - .875) if over.size else 0.0)


# ------------------------------------------------------------------ the three cases of the issue
@case('a belt darkens more under it than over it, because light comes from above')
def _():
    body, belt = belted(); t.contact([body], [belt])
    under, over = band(body)
    expect(under > .01, f'no shade under the belt: {under * 100:.1f} cm')
    expect(under > over + .008, f'the shade under the belt ({under * 100:.1f} cm) is not wider than over it ({over * 100:.1f} cm)')
    expect(under < .05, f'the shade under a thin belt runs {under * 100:.1f} cm down')
    expect(np.allclose(read(body)[np.abs(heights(body) - .85) > .1], .5), 'points far from the belt are painted')
    metric('contact: shade under a 12 mm belt', under * 100, better='higher', unit='cm')


@case('a face given as skip keeps its map untouched, and casts only when power names it')
def _():
    body, belt = belted(); face = tube('face', .15, .6, .82, 40)
    t.paint(face, lambda p, n: .8 if p.z > .7 else .3); before = read(face)
    t.contact([body, face], [belt], skip=[face])
    expect(np.array_equal(read(face), before) and 'shade contact' not in face.data.attributes, 'a skipped object was painted')
    body, belt = belted(); t.contact([body, belt], skip=[belt])
    expect('shade contact' not in belt.data.attributes and not shaded(body, .5).any(), 'a skipped belt still casts')
    t.contact([body, belt], skip=[belt], power={belt: 1})
    expect(shaded(body).any(), 'a skipped belt named in power casts nothing')
    body, belt = belted(); t.contact([body], [body], power={belt: 1})
    expect(shaded(body).any(), 'a thing named in power and not among the blockers casts nothing')


@case('power sets how wide a blocker casts, and hair that swings casts narrower unasked')
def _():
    def under(power={}, kind=None):
        body, belt = belted()
        if kind: belt.data.materials.clear(); belt.data.materials.append(t.toon('locks', '#5a3b52', kind=kind, paint='shade')); t.paint(belt, lambda p, n: .5)
        t.contact([body], [belt], power=power)
        return band(body)[0]
    full, half, hair, named = under(), under({'belt': .5}), under(kind='hair'), under({'belt': 1}, kind='hair')
    expect(.3 * full < half < .7 * full, f'at power .5 the shade is {half * 1000:.0f} mm, at 1 it is {full * 1000:.0f} mm')
    expect(abs(hair - .6 * full) < .006 and hair < full - .002 and abs(named - full) < .001, f'hair casts {hair * 1000:.0f} mm, and {named * 1000:.0f} mm at power 1; the belt casts {full * 1000:.0f} mm')
    expect(under({'belt': 0}) == 0, 'power 0 casts something')


# ------------------------------------------------------------------ the paint that was there
@case('a painted map is added to, not wiped; a second call gives the same; paint laid afterwards is taken')
def _():
    body, belt = belted(); t.paint(body, lambda p, n: 0.0 if p.z > 1.5 else 1.0 if p.z < .2 else .5)
    z = heights(body); t.contact([body], [belt]); once = read(body)
    expect(np.allclose(once[z > 1.5], 0) and np.allclose(once[z < .2], 1), 'hand paint far from the belt is gone')
    t.contact([body], [belt]); expect(np.allclose(read(body), once, atol=1e-6), f'a second call moved the map by {np.abs(read(body) - once).max():.3f}')
    t.paint(body, lambda p, n: .8); t.contact([body], [belt]); again = read(body)
    expect(np.allclose(again[z < .2], .8), 'paint laid after contact() was thrown away')
    expect(np.allclose(again[(z > .82) & (z < .825)], 0) and np.allclose(raw(body, 'shade'), .8), 'the shade does not lie over the new paint, or the paint was changed')


# ------------------------------------------------------------------ what casts, and how big the figure is
@case('a blocker that is hidden casts nothing')
def _():
    for how in ('hide_render', 'hide_viewport', 'eye'):
        body, belt = belted()
        if how == 'eye': belt.hide_set(True)
        else: setattr(belt, how, True)
        t.contact([body], [belt])
        expect(np.allclose(read(body), .5), f'a blocker hidden by {how} still casts')


@case('reach grows with the figure: a chibi of 1 m and a giant of 3 m get the same shade, sized to them')
def _():
    body, belt = belted(); t.contact([body], [belt]); base = read(body)
    for size in (1.0 / 1.7, 3.0 / 1.7):
        for how in ('mesh', 'object'):
            body, belt = belted()
            for o in (body, belt):
                if how == 'mesh': o.data.transform(Matrix.Scale(size, 4)); o.data.update()
                else: o.scale = (size,) * 3
            bpy.context.view_layer.update(); t.contact([body], [belt])
            far = np.abs(read(body) - base).max()
            expect(far < .02, f'at {size * 1.7:.0f} m, scaled by the {how}, the shade differs from the figure of 1.7 m by {far:.2f}')
    body, belt = belted(); t.contact([body], [belt], height=3.4); expect(band(body)[0] > .02, 'height= does not widen the reach')


@case('a blocker that is mirrored casts as the one it mirrors, and thin trim on the cloth casts none')
def _():
    got = []
    for sign in (1, -1):
        reset(); body = tube('body', .15, 0, 1.7, 340); lump = box('lump', (.156, -.02, .85), (.18, .06, .9))
        lump.scale = (1, sign, 1); bpy.context.view_layer.update(); t.contact([body], [lump], rays=400)
        co = np.array([v.co for v in body.data.vertices]); got.append((co, raw(body, 'shade edge')))
    co, v = got[0]; mirror = got[1][1]
    expect(v.max() > .2, 'the lump casts nothing')
    other = np.array([int(np.argmin(((co - p * (1, -1, 1)) ** 2).sum(1))) for p in co[v > -.5]])
    expect(other.size and np.abs(mirror[other] - v[v > -.5]).mean() < .08, 'mirrored, the shade is not the mirror image')
    body, belt = belted(proud=.003); t.contact([body], [belt])
    expect(np.allclose(read(body), .5), f'trim that stands 3 mm off the cloth draws a line round it ({read(body).min():.2f})')


@case('a figure scaled unevenly is shaded as the same figure with its scale applied')
def _():
    maps = []
    for applied in (False, True):
        reset(); body = tube('body', .15, 0, 1.7, 340, around=96); belt = tube('belt', .162, .825, .875, 1, around=96)
        for o in (body, belt):
            o.scale = (1.8, .6, 1)
            if applied: o.data.transform(Matrix.Diagonal((1.8, .6, 1, 1))); o.scale = (1, 1, 1)
        bpy.context.view_layer.update(); t.contact([body], [belt]); maps.append(read(body))
    worst = float(np.abs(maps[0] - maps[1]).max())
    expect(maps[1].min() < .25 and worst < .03, f'scaled on the object and scaled in the mesh differ by {worst:.2f}')


# ------------------------------------------------------------------ modifiers, outlines, poses, normals
@case('a cloth with a Solidify modifier, outward or inward, is measured from its outer side')
def _():
    for offset in (1, -1):
        for extra in (False, True):
            body, belt = belted(proud=.022, rows=170)
            m = body.modifiers.new('s', 'SOLIDIFY'); m.thickness, m.offset = .008, offset
            if extra: body.modifiers.new('d', 'SUBSURF').subdivision_type = 'SIMPLE'
            bpy.context.view_layer.update(); t.contact([body], [belt])
            z = heights(body)
            expect(np.allclose(read(body)[np.abs(z - .85) > .15], .5), f'offset {offset}, subdivided {extra}: the cloth shades itself far from the belt')
            expect(read(body)[(z < .825) & (z > .81)].min() < .25, f'offset {offset}, subdivided {extra}: no shade under the belt')


@case('a sharp fold in a cloth with an even Solidify does not shade itself')
def _():
    reset(); n, w = 60, .06
    # two leaves of a turned collar that meet in a narrow fold, its point toward -X; the faces look out of the fold
    line = [(w - w * i / 30, -.25 * (w - w * i / 30)) for i in range(30)] + [(0, 0)] + [(w * i / 30, .25 * w * i / 30) for i in range(1, 31)]
    V = [(x, y, .8 + .2 * k / n) for k in range(n + 1) for x, y in line]; m = len(line)
    F = [(k * m + i, k * m + i + 1, (k + 1) * m + i + 1, (k + 1) * m + i) for k in range(n) for i in range(m - 1)]
    fold = mesh('fold', V, F)
    s = fold.modifiers.new('s', 'SOLIDIFY'); s.thickness, s.offset, s.use_even_offset = .008, 1, True
    bpy.context.view_layer.update(); t.contact([fold])
    v = read(fold); expect(v.min() > .45, f'the fold shades itself: {v.min():.2f} in {int((v < .45).sum())} points')


@case('outlines block nothing, as a modifier or in the mesh')
def _():
    body, belt = belted(); n = 341 * 48; t.contact([body], [body, belt]); plain = raw(body, 'shade edge')
    for how in ('ink', 'ink_mesh'):
        body, belt = belted()
        for o in (body, belt): getattr(t, how)(o, .01)
        t.contact([body], [body, belt])
        v = read(body)[:n]; z = heights(body)[:n]
        expect(np.allclose(v[np.abs(z - .85) > .12], .5), f'{how}: the outline casts shade')
        expect(v[(z < .825) & (z > .815)].max() < .25, f'{how}: no shade under the belt')
        moved = float(np.abs(raw(body, 'shade edge')[:n] - plain).max())
        expect(moved < .03, f'{how}: the outline moves the edge of the shade by {moved:.2f}')
        if how == 'ink': expect(body.modifiers['ink'].show_viewport, 'the outline was left switched off')


@case('a rig in a pose is measured at rest, and left in its pose')
def _():
    def build(posed):
        body, belt = belted()
        data = bpy.data.armatures.new('rig'); rig = bpy.data.objects.new('rig', data); bpy.context.scene.collection.objects.link(rig)
        bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
        b = data.edit_bones.new('b'); b.head, b.tail = (0, 0, 0), (0, 0, 1.7); bpy.ops.object.mode_set(mode='OBJECT')
        belt.vertex_groups.new(name='b').add(range(len(belt.data.vertices)), 1, 'REPLACE'); belt.modifiers.new('a', 'ARMATURE').object = rig
        if posed: rig.pose.bones['b'].location = (0, .3, 0)
        bpy.context.view_layer.update(); t.contact([body], [belt])
        return read(body), rig
    rest, _ = build(False); posed, rig = build(True)
    expect(rest.min() < .2 and np.allclose(rest, posed, atol=1e-5), f'posed, the shade differs by {np.abs(rest - posed).max():.2f}')
    expect(rig.data.pose_position == 'POSE', 'the rig was left at rest')


@case('custom normals, as round_normals lays them, do not turn the rays into the surface')
def _():
    body, belt = belted(); t.contact([body], [belt]); plain = raw(body, 'shade edge')
    body, belt = belted()
    body.data.normals_split_custom_set_from_vertices([(Vector((v.co.x, v.co.y, 0)).normalized() * .2 + Vector((0, 0, -1))).normalized() for v in body.data.vertices])
    t.contact([body], [belt])
    moved = float(np.abs(raw(body, 'shade edge') - plain).max())
    expect(moved < .05, f'with custom normals the edge of the shade differs by {moved:.2f}')


# ------------------------------------------------------------------ what must not go dark
def bent(gap=.03):
    """One mesh: a trunk and an arm beside it, `gap` apart, joined at the top only, as an arm hangs from a shoulder."""
    reset(); o = None; cuts = .02
    xs = [0, .1, .1 + gap, .1 + gap + .06]
    V, index, F = [], {}, []

    def point(x, y, z):
        key = (round(x, 4), round(y, 4), round(z, 4))
        if key not in index: index[key] = len(V); V.append(key)
        return index[key]

    def sheet(a, b, c, d, out):
        na = max(1, round((Vector(b) - Vector(a)).length / cuts)); nb = max(1, round((Vector(d) - Vector(a)).length / cuts))
        def at(i, j):
            u, v = i / na, j / nb
            return point(*((Vector(a) * (1 - u) + Vector(b) * u) * (1 - v) + (Vector(d) * (1 - u) + Vector(c) * u) * v))
        for i in range(na):
            for j in range(nb):
                f = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
                n = (Vector(V[f[1]]) - Vector(V[f[0]])).cross(Vector(V[f[3]]) - Vector(V[f[0]]))
                F.append(f if n.dot(Vector(out)) > 0 else f[::-1])
    top, fork = 1.7, 1.6
    for y, out in ((-.05, (0, -1, 0)), (.05, (0, 1, 0))):
        for x0, x1, z0, z1 in [(xs[0], xs[1], 0, fork), (xs[2], xs[3], 1.0, fork)] + [(xs[i], xs[i + 1], fork, top) for i in range(3)]:
            sheet((x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1), out)
    def side(x, z0, z1, out): sheet((x, -.05, z0), (x, .05, z0), (x, .05, z1), (x, -.05, z1), out)
    side(xs[0], 0, fork, (-1, 0, 0)); side(xs[0], fork, top, (-1, 0, 0)); side(xs[1], 0, fork, (1, 0, 0))
    side(xs[2], 1.0, fork, (-1, 0, 0)); side(xs[3], 1.0, fork, (1, 0, 0)); side(xs[3], fork, top, (1, 0, 0))
    sheet((xs[1], -.05, fork), (xs[2], -.05, fork), (xs[2], .05, fork), (xs[1], .05, fork), (0, 0, -1))
    return mesh('u', V, F)


@case('an arm beside the trunk in one mesh does not darken the whole side, and the fork under it is shaded')
def _():
    o = bent(); t.contact([o])
    v = read(o); side = np.array([abs(p.co.x - .1) < 1e-3 and abs(p.co.y) < .04 for p in o.data.vertices]); z = heights(o)
    low = side & (z > 1.05) & (z < 1.3)
    expect(low.any() and v[low].min() > .45, f'the side of the trunk is dark down where the arm only lies beside it ({v[low].min():.2f})')
    high = side & (z > 1.55) & (z < 1.6)
    expect(v[high].min() < .25, f'the fork under the arm is not shaded ({v[high].min():.2f})')


@case('a body inside its cloth shades nothing, even where it shows a little through')
def _():
    reset(); cloth = tube('cloth', .15, 0, 1.7, 170); skin = tube('skin', .148, 0, 1.7, 85)
    for v in skin.data.vertices:
        if .7 < v.co.z < 1.0: v.co.x *= 1.03; v.co.y *= 1.03          # 2.4 mm through the cloth
    skin.data.update(); t.contact([cloth], [skin])
    expect(np.allclose(read(cloth), .5), f'the body under the cloth darkens it ({read(cloth).min():.2f})')


# ------------------------------------------------------------------ the edge
@case('cut splits only where a blocker stands over the surface, keeps weights, shape keys and shading, and a second call gives the same')
def _():
    reset(); body = tube('body', .15, 0, 1.7, 34); belt = tube('belt', .165, .825, .875, 1); inner = tube('inner', .14, 0, 1.7, 34, paint=False)
    body.vertex_groups.new(name='g').add(range(len(body.data.vertices)), 1, 'REPLACE')
    body.shape_key_add(name='Basis'); key = body.shape_key_add(name='wide')
    for i, p in enumerate(key.data): p.co = body.data.vertices[i].co * Vector((1.5, 1.5, 1)).x
    before = len(body.data.polygons)
    t.contact([body], [belt, inner], cut=.012)
    after = len(body.data.polygons); z = heights(body)
    expect(after > before + 200, f'cut split nothing ({before} to {after} faces)')
    far = [e for e in body.data.edges if min(abs(body.data.vertices[i].co.z - .85) for i in e.vertices) > .2]
    expect(max((body.data.vertices[e.vertices[0]].co - body.data.vertices[e.vertices[1]].co).length for e in far) > .045, 'the mesh was split far from the belt, over the body beneath')
    expect(all(any(g.weight > .99 for g in v.groups) for v in body.data.vertices), 'new points lost their weights')
    keys = body.data.shape_keys.key_blocks
    expect(all((keys['wide'].data[i].co - keys['Basis'].data[i].co * 1.5).length < 1e-4 for i in range(len(body.data.vertices))), 'new points do not follow the shape key')
    off = max(abs(Vector((n.vector.x, n.vector.y)).normalized().dot(Vector(body.data.vertices[body.data.loops[i].vertex_index].co.xy).normalized()) - 1) for i, n in enumerate(body.data.corner_normals))
    expect(off < 2e-3, f'the shading normals changed with the split ({off:.4f})')
    once = read(body); t.contact([body], [belt, inner], cut=.012)
    expect(len(body.data.polygons) == after and np.allclose(read(body), once, atol=1e-5), f'a second call differs: {len(body.data.polygons) - after} more faces')


def edges(obj, window=.045):
    """The lines where the map passes `level`, as the toon step draws them through the faces: how far each point of them stands off the same
    line evened over `window` to each side, metres, measured across the line within the surface (the faces' own flatness is not the line's)."""
    me = obj.data; v = raw(obj, 'shade edge'); co = [obj.matrix_world @ x.co for x in me.vertices]; at = {}; linked = {}; up = {}
    for f in me.polygons:
        cross = []
        for a, b in f.edge_keys:
            if (v[a] < 0) != (v[b] < 0):
                at[a, b] = co[a].lerp(co[b], v[a] / (v[a] - v[b])); up[a, b] = (me.vertices[a].normal + me.vertices[b].normal).normalized(); cross.append((a, b))
        for a, b in zip(cross[::2], cross[1::2]): linked.setdefault(a, []).append(b); linked.setdefault(b, []).append(a)
    off = []
    for i in linked:
        sides = []
        for first in linked[i][:2]:                          # along the line one way, then the other
            last, here, gone, path = i, first, (at[i] - at[first]).length, [first]
            while gone < window:
                on = [x for x in linked[here] if x != last]
                if not on: break
                last, here = here, on[0]; gone += (at[here] - at[last]).length; path.append(here)
            if gone >= window: sides.append(path)
        if len(sides) < 2: continue                          # too near an end to say
        ends = [at[s[-1]] for s in sides]; chord = ends[1] - ends[0]
        pts = [at[k] for k in [i, *sides[0], *sides[1]]]
        # how far this point stands off the parabola through the ends and the middle of the stretch, which a calm curve follows
        mean = sum(pts, Vector()) / len(pts); u = chord.normalized()
        X = np.array([(p - mean).dot(u) for p in pts]); Y = np.array([list(p - mean) for p in pts])
        fit = np.polynomial.polynomial.polyfit(X, Y, 2)
        miss = Vector((Y[0] - np.polynomial.polynomial.polyval(X[0], fit)).tolist())
        off.append((miss - up[i] * miss.dot(up[i])).length)
    return np.array(off)


def kit(height=1.6, heads=7.0):
    import figure as f, garment as g, motion as m
    fine = f.body(height, heads, name='b'); light = f.retopo(fine); bpy.data.objects.remove(fine.mesh)
    m.bind_auto(light.mesh, m.rig('rig', light.bones))
    return light, g


def girdle(shirt, middle, wide=.04):
    """A belt that stands 12 mm off a shirt of the kit, its lower edge at height `middle`."""
    from mathutils.bvhtree import BVHTree
    ring = [v.co for v in shirt.data.vertices if abs(v.co.z - middle) < wide]
    axis = Vector((0, (min(c.y for c in ring) + max(c.y for c in ring)) / 2, 0))
    cloth = BVHTree.FromPolygons([v.co for v in shirt.data.vertices], [tuple(p.vertices) for p in shirt.data.polygons])
    out = []                                                 # how far the cloth is from the axis, all round
    for i in range(96):
        d = Vector((math.cos(2 * math.pi * i / 96), math.sin(2 * math.pi * i / 96), 0)); far_, from_ = 0.0, axis + Vector((0, 0, middle + wide / 2))
        while (hit := cloth.ray_cast(from_ + d * (far_ + 1e-4), d, 1.0))[0] is not None: far_ = (hit[0] - from_).dot(d)
        out.append(far_)
    for _ in range(8): out = [(out[i - 1] + 2 * out[i] + out[(i + 1) % 96]) / 4 for i in range(96)]
    V = [(axis.x + (out[i] + .012) * math.cos(2 * math.pi * i / 96), axis.y + (out[i] + .012) * math.sin(2 * math.pi * i / 96), middle + h) for h in (0, wide) for i in range(96)]
    return mesh('belt', V, [(i, (i + 1) % 96, 96 + (i + 1) % 96, 96 + i) for i in range(96)], paint=False)


@case('the edge of the shade on a garment of the kit is a calm line')
def _():
    reset(); light, g = kit(); mat = t.toon('shirt', '#e9e4d8', paint='shade')
    shirt = g.tshirt(light, material=mat); z = [v.co.z for v in shirt.data.vertices]
    belt = girdle(shirt, min(z) + .3 * (max(z) - min(z)))
    t.contact([shirt], [belt]); off = edges(shirt)
    expect(off.size > 40, f'only {off.size} points of an edge were found')
    usual, worst = (float(x) * 1000 for x in np.percentile(off, [50, 95]))
    metric('contact: how far the edge wanders on the kit T-shirt, median', usual, better='lower', unit='mm')
    metric('contact: how far the edge wanders on the kit T-shirt, 95th point', worst, better='lower', unit='mm')
    expect(usual < .5 and worst < 2.5, f'the edge wanders {usual:.2f} mm from its own smoothed curve as a rule, and {worst:.2f} mm at the 95th point')


@case('what cannot be done is refused, and what would not be seen is said')
def _():
    body, belt = belted(rows=20)
    for kw, word in ((dict(reach=0), 'reach'), (dict(rays=2), 'rays'), (dict(power={belt: 2}), 'power'), (dict(blockers=['nothing']), 'nothing')):
        try: t.contact([body], **{'blockers': [belt], **kw}); expect(False, f'{kw} was accepted')
        except ValueError as e: expect(word in str(e), f'{kw}: {e}')
    t.ink_mesh(body, .004)
    try: t.contact([body], [belt], cut=.012); expect(False, 'cut on a mesh with its outline in it was accepted')
    except ValueError as e: expect('ink_mesh' in str(e), str(e))
    body, belt = belted(rows=20); body.data.materials.clear(); body.data.materials.append(t.flat('f', '#ffffff'))
    expect('no material that reads' in said(t.contact, [body], [belt]), 'a map that nothing reads is not said')


# ------------------------------------------------------------------ the fringe
def face_and_lock(turn=0.0):
    reset()
    V = [(-.12 + .24 * i / 60, 0, 1.4 + .24 * j / 60) for j in range(61) for i in range(61)]
    face = mesh('face', V, [(j * 61 + i, j * 61 + i + 1, (j + 1) * 61 + i + 1, (j + 1) * 61 + i) for j in range(60) for i in range(60)])
    lock = box('lock', (-.02, -.03, 1.56), (.02, -.02, 1.66))
    for o in (face, lock): o.data.transform(Matrix.Rotation(turn, 4, 'Z')); o.data.update()
    face.matrix_world = Matrix.Identity(4)
    if turn: face.data.transform(Matrix.Rotation(-turn, 4, 'Z')); face.matrix_world = Matrix.Rotation(turn, 4, 'Z')
    bpy.context.view_layer.update()
    return face, lock


@case('the fringe casts a band under the locks, as wide as reach')
def _():
    for turn in (0.0, 1.2):
        face, lock = face_and_lock(turn); t.paint(face, lambda p, n: .8 if p.x < 0 else .5)
        t.fringe_shade(face, [lock]); v = read(face); co = np.array([p.co for p in face.data.vertices])
        size = float(np.ptp(co[:, 2])); wide = .008 * size / .24
        dark = co[v < .2]; under = 1.56 - dark[:, 2].min() if dark.size else 0.0
        expect(abs(under - wide) < .004, f'turned {turn}: the band runs {under * 1000:.1f} mm under the lock, where {wide * 1000:.1f} mm was asked')
        expect(dark.size and dark[:, 0].max() < .024, f'turned {turn}: the band runs out beside the lock')
        expect(np.allclose(v[co[:, 2] < 1.5], np.where(co[co[:, 2] < 1.5, 0] < 0, .8, .5)), 'the hand paint is gone')
        once = v; t.fringe_shade(face, [lock]); expect(np.allclose(read(face), once), 'a second call differs')
    face, lock = face_and_lock(); t.fringe_shade(face, [lock], reach=0)
    expect(np.array([p.co.z for p in face.data.vertices])[read(face) < .2].min() > 1.556, 'with no reach the shade hangs under the lock')
    face, lock = face_and_lock(); lock.hide_render = True; t.fringe_shade(face, [lock]); expect(np.allclose(read(face), .5), 'hidden hair shades the face')


@case('fringe and contact shade each keep their own layer on one map')
def _():
    face, lock = face_and_lock(); shelf = box('shelf', (-.12, -.03, 1.52), (.12, 0.0, 1.525))
    t.fringe_shade(face, [lock]); fringe = read(face)
    t.contact([face], [shelf]); both = read(face)
    t.fringe_shade(face, [lock]); t.contact([face], [shelf])
    expect(np.allclose(read(face), both), 'calling them again changed the map')
    expect(np.all(both <= fringe + 1e-6) and (both < fringe - .2).any() and (both[fringe < .25] < .25).all(), 'one took the other away')


# ------------------------------------------------------------------ into a game
def glb_colours(path):
    data = open(path, 'rb').read(); n = struct.unpack('<I', data[12:16])[0]; doc = json.loads(data[20:20 + n]); blob = data[28 + n:]
    p = doc['meshes'][0]['primitives'][0]['attributes']; got = {}
    for key, i in p.items():
        if not key.startswith('COLOR'): continue
        a = doc['accessors'][i]; view = doc['bufferViews'][a['bufferView']]
        kind = {5126: np.float32, 5123: np.uint16, 5121: np.uint8}[a['componentType']]; width = {'VEC3': 3, 'VEC4': 4}[a['type']]
        x = np.frombuffer(blob, kind, a['count'] * width, view.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, width).astype(float)
        got[key] = x / (np.iinfo(kind).max if kind != np.float32 else 1)
    return got


@case('carry_shade puts the paint and the shade in a .glb as COLOR_0: red the map, green over a half in shade')
def _():
    body, belt = belted(rows=100); t.paint(body, lambda p, n: .8 if p.z > 1.5 else .5); t.contact([body], [belt]); t.carry_shade([body])
    path = out('carried.glb'); bpy.data.objects.remove(belt)
    bpy.ops.export_scene.gltf(filepath=path, export_vertex_color='NAME', export_vertex_color_name='shade colour', export_all_vertex_colors=False)
    got = glb_colours(path)
    expect(sorted(got) == ['COLOR_0'], f'the file holds {sorted(got)}')
    red, green = got['COLOR_0'][:, 0], got['COLOR_0'][:, 1]; paint, edge = raw(body, 'shade'), raw(body, 'shade edge')
    expect(abs(red.min() - paint.min()) < .01 and abs(red.max() - .8) < .01, f'red is {red.min():.2f} to {red.max():.2f}, not the painted map')
    expect(abs((green > .5).mean() - (edge > 0).mean()) < .02 and (green > .5).any(), f'green marks {(green > .5).mean():.0%} as shade, the mesh {(edge > 0).mean():.0%}')


# ------------------------------------------------------------------ how it is drawn
@case('the material draws the shade where the distance is over 0, under any sun, over the paint', needs='eevee')
def _():
    reset(); sun = t.light((0, -1, .3))
    wall = mesh('wall', [(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], [(0, 1, 2, 3)], paint=False)
    wall.data.materials.append(t.toon('wall', '#c08060', shadow='#203040', deep='#060606', paint='shade')); t.paint(wall, lambda p, n: .5)
    wall.data.attributes.new('shade edge', 'FLOAT', 'POINT').data.foreach_set('value', [-.1, .1, .1, -.1])     # the edge, at 0, runs up the middle; .1 is just inside
    t.setup((64, 64)); cam = bpy.data.cameras.new('c'); cam.type, cam.ortho_scale = 'ORTHO', 1.8
    c = bpy.data.objects.new('c', cam); bpy.context.scene.collection.objects.link(c); c.location, c.rotation_euler = (0, -3, 0), (math.pi / 2, 0, 0); bpy.context.scene.camera = c
    for direction in ((0, -1, .3), (.5, -.3, .8)):
        sun.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(direction).normalized()); bpy.context.view_layer.update()
        bpy.context.scene.render.filepath = out('edge.png'); bpy.ops.render.render(write_still=True); a = pixels(out('edge.png'))[..., :3]
        lit, dark = np.array((192, 128, 96)) / 255, np.array((32, 48, 64)) / 255
        expect(np.abs(a[32, 10] - lit).max() < .03 and np.abs(a[32, 54] - dark).max() < .03, f'sun {direction}: {a[32, 10]} left of the edge, {a[32, 54]} right of it')


@case('a shade too small to be drawn is left out, and a larger one is kept')
def _():
    got = []
    for half in (.006, .03):
        reset(); body = tube('body', .15, 0, 1.7, 340, around=190)
        lump = box('lump', (.156, -half, .86 - half), (.17, half, .86 + half)); t.contact([body], [lump]); got.append(int((raw(body, 'shade edge') > 0).sum()))
    expect(got[0] == 0 and got[1] > 20, f'a lump of 12 mm leaves {got[0]} points in shade, one of 6 cm {got[1]}')


# ------------------------------------------------------------------ what a user does
def armature(bones):
    data = bpy.data.armatures.new('rig'); rig = bpy.data.objects.new('rig', data); bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
    for name, head, tail, deform in bones:
        b = data.edit_bones.new(name); b.head, b.tail, b.use_deform = head, tail, deform
    bpy.ops.object.mode_set(mode='OBJECT')
    return rig


@case('no point of a garment that nothing covers is drawn in shade, on the mesh of the kit and on a finer one')
def _():
    import bmesh
    for cuts in (0, 2):
        reset(); light, g = kit(); mat = t.toon('cloth', '#e9e4d8', paint='shade')
        wear = [g.tshirt(light, material=mat), g.trousers(light, material=mat)]
        for o in wear:
            if cuts:
                bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=cuts, use_grid_fill=True); bm.to_mesh(o.data); bm.free()
        real, bare = t._drawn, {}
        def watch(me, at, normals, share, *a):
            field = real(me, at, normals, share, *a)
            bare[me.name] = sum(1 for i, v in enumerate(field) if v > 0 and share(at[i], normals[i]) == 0)
            return field
        t._drawn = watch
        try: t.contact(wear, [*wear, light.mesh])
        finally: t._drawn = real
        expect(len(bare) == 2 and not any(bare.values()), f'cut {cuts}: points in shade that nothing covers: {bare}')


@case("the page's example runs as written, and the jaw shades the neck while the face is left alone")
def _():
    import os, figure as f, garment as g, motion as m
    page = open(os.path.join(os.path.dirname(t.__file__), '..', 'SKILL.md'), encoding='utf-8').read()
    code = page.split('**Contact shade**', 1)[1].split('```python', 1)[1].split('```', 1)[0]
    reset(); body = f.body(1.7, 7.5, name='b'); m.bind_auto(body.mesh, m.rig('rig', body.bones))
    skin = t.toon('skin', '#ffd9c4', kind='skin', paint='shade'); body.mesh.data.materials.clear(); body.mesh.data.materials.append(skin)
    head = f.Head(size=body.head_size, at=body.head_at, material=skin); hair = f.hair(head, t.toon('hair', '#5a3b52', kind='hair', paint='shade'))
    trousers = g.trousers(body, material=t.toon('legs', '#5a6fa8', paint='shade'))
    belt = tube('belt', .02, 0, .01, 1); collar = tube('collar', .02, 0, .01, 1)
    names = dict(t=t, shirt=g.tshirt(body, material=t.toon('c', '#e9e4d8', paint='shade')), trousers=trousers, skin=body.mesh, belt=belt, collar=collar, head=head, hair=hair)
    exec(code.replace("cloth = t.toon('shirt'", "cloth = t.toon('again'"), names)
    expect('shade contact' not in head.mesh.data.attributes and 'shade fringe' in head.mesh.data.attributes, 'the face took contact shade, or no fringe')
    chin = min((head.mesh.matrix_world @ v.co).z for v in head.mesh.data.vertices)
    e = raw(body.mesh, 'shade edge')
    neck = [e[v.index] > 0 for v in body.mesh.data.vertices if chin - .03 < v.co.z < chin - .005 and abs(v.co.x) < .025 and v.normal.y < -.7]
    expect(len(neck) > 3 and np.mean(neck) > .7, f'under the jaw {np.mean(neck) if neck else 0:.0%} of the neck is in shade ({len(neck)} points)')


@case('one mesh on two objects keeps the shade of both, and that is said')
def _():
    body, belt = belted(); other = body.copy(); bpy.context.scene.collection.objects.link(other); other.location.x = 1; bpy.context.view_layer.update()
    text = said(t.contact, [body, other], [belt])
    expect(shaded(body).any(), 'the second object wiped the shade of the first')
    expect('share one mesh' in text, 'a shared mesh is not said')


@case('a thing that stands over a surface and leaves no shade is said, with the height and the way out')
def _():
    reset(); top = box('top', (-.6, -.4, -.05), (.6, .4, 0)); cup = tube('cup', .04, 0, .1, 2)
    text = said(t.contact, [top], [cup])
    expect(not shaded(top).any() and all(w in text for w in ('no shade', 'height=', 'cut=', 'mm')), f'nothing said: {text!r}')
    body, belt = belted(); expect('no shade' not in said(t.contact, [body], [belt]), 'said although there is shade')
    body, belt = belted(); belt.location.x = 3; bpy.context.view_layer.update()
    expect('no shade' not in said(t.contact, [body], [belt]), 'said although nothing stands near')


@case('a caster that reads the map is left to the light, blockers=[] takes the shade off, and an old material is named')
def _():
    body, belt = belted(); t.contact([body], [belt])
    expect(np.allclose(raw(belt, 'shade'), .5), 'a caster that reads the map is drawn all in shade')
    t.contact([body], blockers=[]); expect(not shaded(body).any(), 'blockers=[] leaves the shade on')
    for node in body.data.materials[0].node_tree.nodes:
        if node.bl_idname == 'ShaderNodeAttribute' and node.attribute_name == 'shade edge': node.attribute_name = 'gone'
    expect('made before contact shade' in said(t.contact, [body], [belt]), 'a material that cannot draw the shade is not named')


@case('a map of another name is worked out and drawn by that name')
def _():
    body, belt = belted(); body.data.materials.clear(); body.data.materials.append(t.toon('d', '#888888', paint='dirt'))
    text = said(t.contact, [body], [belt], name='dirt')
    expect('dirt edge' in body.data.attributes and 'shade edge' not in body.data.attributes, 'name= was not used')
    expect('no material' not in text and any(n.bl_idname == 'ShaderNodeAttribute' and n.attribute_name == 'dirt edge' for n in body.data.materials[0].node_tree.nodes), 'the material does not draw it')


@case('the height is the rig\'s, without the bones that move no mesh; a collection may hold the rig too')
def _():
    def under(bones, collection=False):
        body, belt = belted(); rig = armature(bones)
        for o in (body, belt): o.modifiers.new('a', 'ARMATURE').object = rig; o.vertex_groups.new(name='b').add(range(len(o.data.vertices)), 1, 'REPLACE')
        bpy.context.view_layer.update()
        if collection:
            c = bpy.data.collections.new('character'); bpy.context.scene.collection.children.link(c)
            for o in (body, belt, rig): c.objects.link(o)
            t.contact(c)
        else: t.contact([body], [belt])
        return band(body)[0]
    own = ('b', (0, 0, 0), (0, 0, 1.7), True)
    plain, tall, control = under([own]), under([('b', (0, 0, 0), (0, 0, 3.4), True)]), under([own, ('ctrl', (0, 0, 3), (0, 0, 3.4), False)])
    expect(tall > plain * 1.3, f'a rig of 3.4 m gives {tall * 1000:.0f} mm, one of 1.7 m {plain * 1000:.0f} mm')
    expect(abs(control - plain) < .001, f'a control bone overhead makes the shade {control * 1000:.0f} mm, not {plain * 1000:.0f}')
    expect(abs(under([own], collection=True) - plain) < .006, 'a collection with a rig in it is not taken')


@case('an error half way leaves the rig in its pose')
def _():
    body, belt = belted(rows=20); rig = armature([('b', (0, 0, 0), (0, 0, 1.7), True)]); belt.modifiers.new('a', 'ARMATURE').object = rig
    bpy.context.view_layer.update(); real = t._drawn
    def broken(*a): raise RuntimeError('half way')
    t._drawn = broken
    try: t.contact([body], [belt]); expect(False, 'no error')
    except RuntimeError: pass
    finally: t._drawn = real
    expect(rig.data.pose_position == 'POSE', 'the rig was left at rest')


@case('what was carried is named when the scene is to be exported, and an object without a map is carried as light')
def _():
    import cel_check
    body, belt = belted(rows=100); bare = tube('bare', .1, 0, 1, 2, paint=False); t.contact([body], [belt]); t.carry_shade([body, bare])
    c = bare.data.color_attributes['shade colour'].data[0].color
    expect(abs(c[0] - .5) < .01 and c[1] <= .5, f'an object with no map is carried as red {c[0]:.2f}, green {c[1]:.2f}: shade all over')
    text = said(cel_check.leaving, [body])
    expect('COLOR_0' in text and "'shade colour'" in text, 'a default export that shades all over is not warned of')
    expect('COLOR_0' not in said(cel_check.leaving, [belt]), 'warned for a mesh with nothing carried')


@case('on a figure of 3 heads a coarse mesh is said, and with cut=.03 the band under the belt is whole')
def _():
    def lit_in_the_shade(cut):
        reset(); light, g = kit(1.0, 3.0); mat = t.toon('cloth', '#e9e4d8', paint='shade')
        shirt = g.tshirt(light, material=mat); z = [v.co.z for v in shirt.data.vertices]
        low = min(z) + .35 * (max(z) - min(z)); belt = girdle(shirt, low, .025); under = .05 / 1.7
        real, found = t._drawn, []
        def watch(me, at, normals, share, *a):
            field = real(me, at, normals, share, *a)
            for f in me.polygons:                            # places all over the faces under the belt that are covered: what is drawn there?
                c = list(f.vertices)
                for i in range(1, len(c) - 1):
                    for u, v in ((1 / 3, 1 / 3), (.6, .2), (.2, .6), (.2, .2), (.45, .45), (.45, .1), (.1, .45)):
                        w = (1 - u - v, u, v); tri = (c[0], c[i], c[i + 1])
                        p = sum((at[j] * k for j, k in zip(tri, w)), Vector()); n = sum((normals[j] * k for j, k in zip(tri, w)), Vector()).normalized()
                        if low - under < p.z < low and share(p, n) > .6: found.append(sum(field[j] * k for j, k in zip(tri, w)) <= 0)
            return field
        t._drawn = watch
        try: text = said(t.contact, [shirt], [shirt, belt], cut=cut)
        finally: t._drawn = real
        expect(len(found) > 100, f'only {len(found)} covered places under the belt were found')
        return float(np.mean(found)), text
    coarse, told = lit_in_the_shade(None); fine, quiet = lit_in_the_shade(.03)
    expect(coarse > .15 and 'cut=.03' in told, f'without cut {coarse:.0%} of the shade is drawn lit, and it is said: {"cut=.03" in told}')
    expect(fine < .05 and 'cut=.03' not in quiet, f'with cut=.03 {fine:.0%} of the shade is drawn lit: {quiet!r}')


def drawn_wall(kind, field, **more):
    """A wall seen head on under a sun in front, whose shade edge is `field` at its corners: the picture, 64 pixels wide."""
    reset(); sun = t.light((0, -1, .3))
    wall = mesh('wall', [(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], [(0, 1, 2, 3)], paint=False)
    wall.data.materials.append(t.toon('wall', '#c08060', shadow='#203040', paint='shade', **more)); t.paint(wall, lambda p, n: .5)
    wall.data.attributes.new('shade edge', 'FLOAT', 'POINT').data.foreach_set('value', field)
    t.setup((64, 64)); cam = bpy.data.cameras.new('c'); cam.type, cam.ortho_scale = 'ORTHO', 1.8
    c = bpy.data.objects.new('c', cam); bpy.context.scene.collection.objects.link(c); c.location, c.rotation_euler = (0, -3, 0), (math.pi / 2, 0, 0); bpy.context.scene.camera = c
    bpy.context.scene.render.filepath = out('wall.png'); bpy.ops.render.render(write_still=True)
    return pixels(out('wall.png'))[..., :3]


@case('the material draws the shade where the distance says so in the shadow colour, also without deep and under a brush', needs='eevee')
def _():
    dark = np.array((32, 48, 64)) / 255
    for more in (dict(), dict(texture='brush')):
        a = drawn_wall('plain', [.04] * 4, **more)[8:56, 8:56]           # just inside the edge, all over
        off = float((np.abs(a - dark).max(axis=2) > .03).mean())
        expect(off < .01, f'{more}: {off:.0%} of a shaded wall is not in the shadow colour')


@case('reach and smooth are taken as given')
def _():
    def under(**kw):
        body, belt = belted(); t.contact([body], [belt], **kw); return band(body)[0]
    short, long_ = under(reach=.04), under(reach=.09)
    expect(long_ > short * 1.6, f'a reach of 9 cm gives {long_ * 1000:.0f} mm of shade, one of 4 cm {short * 1000:.0f} mm')
    fields = []
    for smooth in (0, 8):
        reset(); body = tube('body', .15, 0, 1.7, 170, around=96); lump = box('lump', (.156, -.03, .84), (.18, .03, .9))
        t.contact([body], [lump], smooth=smooth); fields.append(raw(body, 'shade edge'))
    expect(float(np.abs(fields[0] - fields[1]).max()) > .1, 'smooth= changes nothing')


@case('a skipped face that casts nothing is left to the light, and a face whose material cannot draw the fringe is said')
def _():
    body, belt = belted(); face = tube('face', .15, .6, .82, 40)
    t.contact([body, face], [belt], skip=[face])
    expect(np.allclose(raw(face, 'shade'), .5), 'a skipped face that reads the map goes dark all over')
    face, lock = face_and_lock(); face.data.materials.clear(); face.data.materials.append(t.flat('f', '#ffffff'))
    expect('no material that reads' in said(t.fringe_shade, face, [lock]), 'a fringe that nothing draws is not said')


@case('cut splits until nothing more comes in reach, so that a second call finds nothing to split')
def _():
    reset(); light, g = kit(1.0, 3.0); mat = t.toon('cloth', '#e9e4d8', paint='shade')
    wear = [g.tshirt(light, material=mat), g.trousers(light, material=mat)]
    t.contact(wear, [*wear, light.mesh], cut=.02); first = [len(o.data.polygons) for o in wear]
    t.contact(wear, [*wear, light.mesh], cut=.02); again = [len(o.data.polygons) for o in wear]
    expect(first == again, f'a second call split more: {first} faces, then {again}')


@case('the exports of the kit say that a carried shade would be misread, and count what they do not name')
def _():
    import export, motion as m, leaving
    body, belt = belted(rows=20); t.contact([body], [belt]); t.carry_shade([body])
    expect('COLOR_0' in said(export.scene, out('carried_scene.glb')), 'export.scene says nothing of the carried shade')
    body, belt = belted(rows=20); t.contact([body], [belt]); t.carry_shade([body]); rig = armature([('b', (0, 0, 0), (0, 0, 1.7), True)])
    body.vertex_groups.new(name='b').add(range(len(body.data.vertices)), 1, 'REPLACE'); body.modifiers.new('a', 'ARMATURE').object = rig
    expect('COLOR_0' in said(m.export_gltf, out('carried_rig.glb'), rig, [body]), 'motion.export_gltf says nothing of the carried shade')
    many = [tube(f'tube{i}', .1, 0, 1, 2) for i in range(6)]; t.carry_shade(many)
    expect('and 2 more' in str(leaving.carried(many)[0]), 'the others are not counted')


# ------------------------------------------------------------------ a whole figure
@case('a dressed figure of the kit is done in seconds, and again gives the same')
def _():
    import figure as f, garment as g, motion as m
    reset(); fine = f.body(1.7, 7.0, name='b'); light = f.retopo(fine); bpy.data.objects.remove(fine.mesh)
    rig = m.rig('rig', light.bones); m.bind_auto(light.mesh, rig)
    mats = {n: t.toon(n, c, paint='shade') for n, c in (('skin', '#ffd9c4'), ('shirt', '#e9e4d8'), ('legs', '#5a6fa8'), ('hair', '#5a3b52'))}
    light.mesh.data.materials.clear(); light.mesh.data.materials.append(mats['skin'])
    shirt = g.tshirt(light, material=mats['shirt']); legs = g.trousers(light, material=mats['legs'])
    head = f.Head(size=.238, at=(0, light.joints['neck'].y, 1.576), material=mats['skin']); hair = f.hair(head, mats['hair'])
    parts = [light.mesh, shirt, legs, head.mesh, *hair]
    for o in parts: t.paint(o, lambda p, n: .5)
    wear = [light.mesh, shirt, legs]
    began = time.time(); t.contact(wear, parts, skip=[head.mesh]); t.fringe_shade(head.mesh, hair); took = time.time() - began
    first = [read(o) for o in wear]
    expect(took < 90, f'contact shade on a dressed figure took {took:.0f} s')
    expect((read(legs) < .25).any() and (read(shirt) < .25).any() and (read(head.mesh) < .25).any(), 'a dressed figure got no shade')
    hem = min(v.co.z for v in shirt.data.vertices); z = heights(legs)       # what is seen of the legs: under the shirt they are dark and hidden
    bare = (z < hem - .08) & (z > .2)
    expect(bare.sum() > 200 and (read(legs)[bare] < .25).mean() < .12, f'the trouser legs are dirty: {(read(legs)[bare] < .25).mean():.0%} of them is dark')
    expect((read(legs)[(z < hem - .002) & (z > hem - .02)] < .45).any(), 'no shade under the hem of the shirt')
    t.contact(wear, parts, skip=[head.mesh])
    for a, o in zip(first, wear):
        expect(len(a) == len(o.data.vertices), f'contact() changed the mesh of {o.name}')
        expect(np.allclose(a, read(o), atol=1e-4), f'a second call moved {int((np.abs(a - read(o)) > 1e-4).sum())} points of {o.name} by up to {np.abs(a - read(o)).max():.3f}')
    metric('contact: a dressed figure', took, better='lower', unit='s')


if __name__ == '__main__': main()
