"""blender-cel-shading, toon.contact, fringe_shade and carry_shade: the dark where one thing lies on another, worked out once on the mesh. The
shapes are plain ones with known answers, so no picture is needed; one case dresses a figure of the kit, for the time it takes.
"""
SECONDS = 60
import contextlib, io, json, math, struct, time
from harness import case, expect, metric, main, use, out, reset
use('blender-cel-shading', 'blender-modeling', 'blender-character-modeling', 'blender-character-animation')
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


def read(obj, name='shade'):
    return np.array([x.value for x in obj.data.attributes[name].data])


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
    expect('shade' not in belt.data.attributes and not shaded(body, .5).any(), 'a skipped belt still casts')
    t.contact([body, belt], skip=[belt], power={belt: 1})
    expect(shaded(body).any(), 'a skipped belt named in power casts nothing')


@case('a blocker of power 0.3 lowers the map by no more than 0.3 of what power 1 does')
def _():
    body, belt = belted(); t.contact([body], [belt]); full = .5 - read(body)
    body, belt = belted(); t.contact([body], [belt], power={'belt': .3}); weak = .5 - read(body)
    expect(full.max() > .45, f'power 1 lowers the map by only {full.max():.2f}')
    expect(weak.max() > .1 and np.all(weak <= .3 * full + 1e-5), f'power 0.3 lowers by up to {weak.max():.3f}, where power 1 lowers by {full.max():.3f}')


# ------------------------------------------------------------------ the paint that was there
@case('a painted map is added to, not wiped; a second call gives the same; paint laid afterwards is taken')
def _():
    body, belt = belted(); t.paint(body, lambda p, n: 0.0 if p.z > 1.5 else 1.0 if p.z < .2 else .5)
    z = heights(body); t.contact([body], [belt]); once = read(body)
    expect(np.allclose(once[z > 1.5], 0) and np.allclose(once[z < .2], 1), 'hand paint far from the belt is gone')
    t.contact([body], [belt]); expect(np.allclose(read(body), once, atol=1e-6), f'a second call moved the map by {np.abs(read(body) - once).max():.3f}')
    t.paint(body, lambda p, n: .8); t.contact([body], [belt]); again = read(body)
    expect(np.allclose(again[z < .2], .8), 'paint laid after contact() was thrown away')
    expect(np.allclose(again[(z > .82) & (z < .825)], .3, atol=.02), 'contact shade does not lie on the new paint')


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
        co = np.array([v.co for v in body.data.vertices]); got.append((co, read(body)))
    co, v = got[0]; mirror = got[1][1]
    expect(v.min() < .2, 'the lump casts nothing')
    other = np.array([int(np.argmin(((co - p * (1, -1, 1)) ** 2).sum(1))) for p in co[v < .45]])
    expect(other.size and np.abs(mirror[other] - v[v < .45]).max() < .08, 'mirrored, the shade is not the mirror image')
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
    body, belt = belted(); n = 341 * 48; t.contact([body], [body, belt]); plain = read(body)
    for how in ('ink', 'ink_mesh'):
        body, belt = belted()
        for o in (body, belt): getattr(t, how)(o, .01)
        t.contact([body], [body, belt])
        v = read(body)[:n]; z = heights(body)[:n]
        expect(np.allclose(v[np.abs(z - .85) > .12], .5), f'{how}: the outline casts shade')
        expect(v[(z < .825) & (z > .815)].max() < .25, f'{how}: no shade under the belt')
        expect(np.abs(v - plain).max() < .03, f'{how}: the outline moves the shade by {np.abs(v - plain).max():.2f}')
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
    body, belt = belted(); t.contact([body], [belt]); plain = read(body)
    body, belt = belted()
    body.data.normals_split_custom_set_from_vertices([(Vector((v.co.x, v.co.y, 0)).normalized() * .2 + Vector((0, 0, -1))).normalized() for v in body.data.vertices])
    t.contact([body], [belt])
    expect(np.allclose(read(body), plain, atol=.02), f'with custom normals the shade differs by {np.abs(read(body) - plain).max():.2f}')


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


@case('cut makes the edge of the band straighter on a coarse mesh')
def _():
    def ragged(cut):
        reset(); body = tube('body', .15, 0, 1.7, 40); rng = np.random.default_rng(1)
        for v in body.data.vertices: v.co.z += float(rng.uniform(-.015, .015))       # a mesh that no edge of the band runs along
        body.data.update(); belt = tube('belt', .165, .825, .875, 1); t.contact([body], [belt], cut=cut)
        co = [v.co for v in body.data.vertices]; v = read(body); ends = []
        for e in body.data.edges:
            a, b = e.vertices
            if (v[a] - .25) * (v[b] - .25) < 0 and co[a].z < .85:
                s = (.25 - v[a]) / (v[b] - v[a]); z = co[a].z + s * (co[b].z - co[a].z)
                if z < .824: ends.append(z)                                           # under the belt, not hidden by it
        expect(len(ends) > 20, f'only {len(ends)} crossings of the band found')
        return float(np.std(ends))
    coarse, fine = ragged(None), ragged(.012)
    expect(fine < coarse * .6, f'the edge wanders {fine * 1000:.1f} mm with cut and {coarse * 1000:.1f} mm without')
    metric('contact: how far the edge wanders, 4 cm faces', coarse * 1000, better='lower', unit='mm')
    metric('contact: how far the edge wanders with cut=.012', fine * 1000, better='lower', unit='mm')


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
    body, belt = belted(rows=20)
    expect('all in shade' in said(t.contact, [body], [belt]), 'a blocker that reads a map it does not carry is not said')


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


@case('the fringe shades what lies behind it from the front, and 4 mm past itself')
def _():
    for turn in (0.0, 1.2):
        face, lock = face_and_lock(turn); t.paint(face, lambda p, n: .8 if p.x < 0 else .5)
        t.fringe_shade(face, [lock]); v = read(face); co = np.array([p.co for p in face.data.vertices])
        dark = co[v < .45]
        expect(dark.size and abs(dark[:, 0].max() - .024) < .004 and abs(1.56 - dark[:, 2].min() - .004) <= .004,
               f'turned {turn}: the shade is {dark[:, 0].min() if dark.size else 0:.3f} to {dark[:, 0].max() if dark.size else 0:.3f} wide')
        expect(np.allclose(v[co[:, 2] < 1.5], np.where(co[co[:, 2] < 1.5, 0] < 0, .8, .5)), 'the hand paint is gone')
        once = v; t.fringe_shade(face, [lock]); expect(np.allclose(read(face), once), 'a second call differs')
    face, lock = face_and_lock(); t.fringe_shade(face, [lock], reach=0)
    expect(np.array([p.co.x for p in face.data.vertices])[read(face) < .25].max() < .021, 'with no reach the shade goes past the lock')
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
        got[key] = x[:, 0] / (np.iinfo(kind).max if kind != np.float32 else 1)
    return got


@case('carry_shade puts the map in a .glb as COLOR_1, with the same numbers')
def _():
    body, belt = belted(rows=100); t.contact([body], [belt]); t.carry_shade([body])
    path = out('carried.glb'); bpy.data.objects.remove(belt); bpy.ops.export_scene.gltf(filepath=path)
    got = glb_colours(path)
    expect('COLOR_1' in got, f'the file holds {sorted(got)}')
    want = read(body)
    expect(abs(got['COLOR_1'].min() - want.min()) < .01 and abs(got['COLOR_1'].max() - .5) < .01 and abs((got['COLOR_1'] < .25).mean() - (want < .25).mean()) < .02, 'the numbers in the file are not those of the map')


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
    wear = [light.mesh, shirt, legs]; swing = {h: .8 for h in hair}
    began = time.time(); t.contact(wear, parts, skip=[head.mesh], power=swing, cut=.012); t.fringe_shade(head.mesh, hair); took = time.time() - began
    first = [read(o) for o in wear]
    metric('contact: faces of the dressed figure after cut', sum(len(o.data.polygons) for o in wear), better='lower', unit='faces')
    expect(took < 90, f'contact shade on a dressed figure took {took:.0f} s')
    expect((read(legs) < .25).any() and (read(shirt) < .25).any() and (read(head.mesh) < .25).any(), 'a dressed figure got no shade')
    hem = min(v.co.z for v in shirt.data.vertices); z = heights(legs)       # what is seen of the legs: under the shirt they are dark and hidden
    bare = (z < hem - .08) & (z > .2)
    expect(bare.sum() > 200 and (read(legs)[bare] < .25).mean() < .12, f'the trouser legs are dirty: {(read(legs)[bare] < .25).mean():.0%} of them is dark')
    expect((read(legs)[(z < hem - .002) & (z > hem - .02)] < .45).any(), 'no shade under the hem of the shirt')
    t.contact(wear, parts, skip=[head.mesh], power=swing, cut=.012)
    for a, o in zip(first, wear):
        expect(len(a) == len(o.data.vertices), f'a second call split {o.name} again: {len(o.data.vertices) - len(a)} more points')
        expect(np.allclose(a, read(o), atol=1e-4), f'a second call moved {int((np.abs(a - read(o)) > 1e-4).sum())} points of {o.name} by up to {np.abs(a - read(o)).max():.3f}')
    metric('contact: a dressed figure', took, better='lower', unit='s')


if __name__ == '__main__': main()
