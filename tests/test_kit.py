"""blender-architecture, the modular kit: every pair of pieces that may meet has no gap, no overlap, no T join and one normal across the
seam; kit_check names each fault put into a joint on purpose (a millimetre is enough) and says nothing about sound towns. Everything is
read from the finished meshes.
"""
SECONDS = 20
import math, os, sys
from harness import case, expect, near, main, use, out
use('blender-architecture', 'blender-textures')
import bpy, bmesh
from mathutils import Vector
import kit, kit_check as kc, pbr
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'examples'))
import town


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def stand(name, x=0, y=0, level=0, turn=0, made=None):
    """An instance of a piece on its grid point."""
    src = (made or {}).get(name)
    if src is None:
        src = kit.make(name)
        if made is not None: made[name] = src; bpy.context.collection.objects.unlink(src)
    o = bpy.data.objects.new(f'{name}@{x},{y},{level}', src.data); bpy.context.collection.objects.link(o)
    for k, v in src.items(): o[k] = v
    o.location = kit.position(x, y, level); o.rotation_euler.z = math.radians(turn)
    bpy.context.view_layer.update(); return o


def own(o):
    """Its own copy of the mesh, to break."""
    o.data = o.data.copy(); return o


def text(found): return ' | '.join(f'{f.severity}: {f}' for f in found)


def says(found, words, severity='must fix'):
    expect(any(words in f and f.severity == severity for f in found), f'nothing says {words!r} ({severity}): {text(found)}')


STRAIGHT = ['wall', 'wall_window', 'wall_door', 'wall_b', 'wall_window_b']


@case('side by side: every straight wall meets every other, turned any way, and the storeys stack')
def _():
    fresh(); made = {}; n = 0
    for turn in kit.TURNS:
        step = (round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn))))
        for a in STRAIGHT:
            for b in STRAIGHT:
                x = stand(a, turn=turn, made=made); y = stand(b, *step, turn=turn, made=made)
                found = kc.fit(x, y); expect(not found, text(found)); n += 1
                for o in (x, y): bpy.data.objects.remove(o)
    for a in ('wall', 'wall_window', 'wall_door'):
        for b in ('wall_up', 'wall_window_up'):
            x = stand(a, made=made); y = stand(b, level=1, made=made)
            found = kc.fit(x, y); expect(not found, text(found)); n += 1
            for o in (x, y): bpy.data.objects.remove(o)
    expect(n == 106, n)


@case('both ends of an outer corner meet a wall, on all four corners of a house, with and without openings')
def _():
    fresh(); made = {}
    for turn in kit.TURNS:
        c, s = round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn)))
        for corner in ('corner_out', 'corner_out-wn', 'corner_out-nw', 'corner_out-dw', 'corner_out-ww_b', 'corner_out_up'):
            up = '_up' if corner.endswith('_up') else ''; lv = 1 if up else 0
            k = stand(corner, level=lv, turn=turn, made=made)
            # the corner's south wall runs on to its local east, its west wall to its local north
            for wall, dx, dy, t in (('wall' + up, c, s, turn), ('wall_window' + up, -s, c, (turn + 270) % 360)):
                w = stand(wall, dx, dy, lv, t, made=made)
                found = kc.fit(k, w); expect(not found, f'{corner} turned {turn}: {text(found)}'); bpy.data.objects.remove(w)
            bpy.data.objects.remove(k)


@case('the sound towns: a house with a wing and a corner of a street, every check silent')
def _():
    for plan in (town.SMALL, town.street()):
        fresh(); made = kit.place(plan)
        found = kc.check(made, quiet=True); expect(not found, text(found))


@case('an L of storeys with its inner corner, every way it can be turned')
def _():
    plan = '''
    house a at 0,0 turn {}
    level 0
      ##..
      ##..
      ####
      ####
      south ....  north ....  west ....  east ....
    '''
    for turn in kit.TURNS:
        fresh(); made = kit.place(plan.format(turn))
        posts = [o for o in made.values() if o['kit piece'] == 'corner_in']; expect(len(posts) == 1, [p.name for p in posts])
        found = [f for f in kc.joints(made)]; expect(not found, f'turned {turn}: {text(found)}')
        walls = [o for o in made.values() if o['kit layer'] == 'walls']
        touching = sum(bool(kc._joint(posts[0], w, {})) for w in walls); expect(touching == 2, touching)


@case('a millimetre apart is a gap, a millimetre into each other an overlap, and a millimetre off the grid is said')
def _():
    fresh(); a = stand('wall'); b = stand('wall_window', 1)
    expect(not kc.fit(a, b) and not kc.grid([a, b]), 'sound as placed')
    b.location.x += .001; bpy.context.view_layer.update()
    says(kc.fit(a, b), 'a gap or a step'); says(kc.grid([a, b]), 'off the grid by 1.0 mm')
    b.location.x -= .002; bpy.context.view_layer.update()
    says(kc.fit(a, b), 'they overlap'); says(kc.grid([a, b]), 'off the grid by 1.0 mm')
    b.location.x += .001; b.location.z += .001; bpy.context.view_layer.update()
    says(kc.fit(a, b), 'a gap or a step'); says(kc.grid([a, b]), 'off the grid')


@case('a piece leaned, turned by a degree or scaled is not on the grid')
def _():
    fresh(); a = stand('wall')
    for change, words in (((0, 0, math.radians(1)), 'whole quarter'), ((math.radians(1), 0, 0), 'whole quarter')):
        a.rotation_euler = change; bpy.context.view_layer.update(); says(kc.grid([a]), words)
    a.rotation_euler = (0, 0, 0); a.scale = (-1, 1, 1); bpy.context.view_layer.update(); says(kc.grid([a]), 'is scaled')


@case('a point in the middle of the neighbour\'s edge is a T join')
def _():
    fresh(); a = stand('wall'); b = own(stand('wall', 1))
    bm = bmesh.new(); bm.from_mesh(b.data)
    # take one point out of b's west seam: the edges at its sides become one
    v = next(v for v in bm.verts if abs(v.co.x + 1) < 1e-5 and abs(v.co.z - 1.5) < 1e-5 and abs(v.co.y + 1 - kit.PROUD) < 1e-5)
    bmesh.ops.dissolve_verts(bm, verts=[v]); bm.to_mesh(b.data); bm.free(); b.data.update()
    found = kc.fit(a, b); says(found, 'a T join')


@case('faces that lie in one plane and shade differently across the seam are said')
def _():
    fresh(); a = stand('wall'); b = own(stand('wall', 1))
    b.data.shade_smooth()
    says(kc.fit(a, b), 'the normals turn')


@case('two pieces of one wall with different dirt at the seam are said')
def _():
    fresh(); a = stand('wall'); b = own(stand('wall', 1))
    colour = b.data.color_attributes['dirt']
    for d in colour.data: d.color = (.3, .3, .3, 1)
    says(kc.fit(a, b), 'the dirt steps', 'should fix')


@case('a seam with an edge the other does not have is a slit')
def _():
    fresh(); a = stand('wall'); b = own(stand('wall', 1))
    bm = bmesh.new(); bm.from_mesh(b.data)
    e = next(e for e in bm.edges if e.is_boundary and all(abs(v.co.x + 1) < 1e-5 and abs(v.co.y + 1 - kit.PROUD) < 1e-5 for v in e.verts))
    bmesh.ops.delete(bm, geom=e.link_faces[:], context='FACES_ONLY'); bm.to_mesh(b.data); bm.free(); b.data.update()
    found = kc.fit(a, b); expect(found, 'a face is gone at the seam and nothing is said')


@case('a piece taken out of a town leaves a hole, and it is named')
def _():
    fresh(); made = kit.place(town.SMALL)
    expect(not kc.open_seams(made), text(kc.open_seams(made)))
    gone = next(k for k, o in made.items() if o['kit piece'] == 'wall_window_up'); bpy.data.objects.remove(made.pop(gone))
    says(kc.open_seams(made), 'a hole that shows')


@case('the sheet lies at one size on every piece, as pbr.texel_density measures it too; a stretched face is said')
def _():
    fresh(); made = kit.place(town.street())
    expect(not kc.texture(made), text(kc.texture(made)))
    sheet = kit.sheet(); width, height = kit.SHEET
    densities = {}
    for name, o in made.pieces.items():
        bpy.context.collection.objects.link(o)
        # pbr's measure takes a square picture: the sheet's UVs are stretched to one first
        layer = o.data.uv_layers['UVMap']; keep = [tuple(d.uv) for d in layer.data]
        for d, (u, v) in zip(layer.data, keep): d.uv = (u, v * height / width)
        densities[name] = pbr.texel_density(o, width)
        for d, uv in zip(layer.data, keep): d.uv = uv
        bpy.context.collection.objects.unlink(o)
    for name, d in densities.items(): near(d, kit.PIXELS, kit.PIXELS * .02, name)
    o = made.pieces['wall']; layer = o.data.uv_layers['UVMap']
    face = o.data.polygons[0]
    for i in face.loop_indices: layer.data[i].uv.x *= 1.5
    placed = [m for m in made.values() if m['kit piece'] == 'wall']
    says(kc.texture(placed), 'pixels a metre')


@case('a face that reaches over its strip into the next is said')
def _():
    fresh(); a = stand('wall'); layer = a.data.uv_layers['UVMap']
    for i in a.data.polygons[0].loop_indices: layer.data[i].uv.y += .03
    says(kc.texture([a]), 'reach over a strip', 'should fix')


@case('instances share a mesh; a copy is said')
def _():
    fresh(); made = kit.place(town.street())
    walls = [o for o in made.values() if o['kit piece'] == 'wall_window_up']
    expect(len(walls) > 2 and len({o.data.name for o in walls}) == 1, (len(walls), len({o.data.name for o in walls})))
    expect(not kc.instances(made), text(kc.instances(made)))
    own(walls[0]); says(kc.instances(made), 'copies of its mesh', 'should fix')
    expect(len(made.pieces) < len(made) / 4, (len(made.pieces), len(made)))


@case('kit.piece: a mesh of your own is cut to its cell, and what is no piece is refused')
def _():
    fresh()
    def box(x0, x1, y0, y1, z0, z1):
        bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.object
        for v in o.data.vertices: v.co = (x0 if v.co.x < 0 else x1, y0 if v.co.y < 0 else y1, z0 if v.co.z < 0 else z1)
        return o
    o = kit.piece(box(-1, 1, -.9, -.6, 0, 3), meets=('-x', '+x', '-z', '+z'))
    expect(len(o.data.polygons) == 2 and list(o['kit seams']) == ['-x', '+x', '-z', '+z'], (len(o.data.polygons), list(o['kit seams'])))
    for bad, words in ((box(-1, 1.004, -.9, -.6, 0, 3), '4.0 mm past the side +x'), (box(-1, 1, -1.2, -.6, 0, 3), 'past the side -y')):
        try: kit.piece(bad)
        except ValueError as e: expect(words in str(e), str(e))
        else: raise AssertionError(f'not refused: {words}')
    kit.piece(box(-1, 1, -1.2, -.6, 0, 3), over={'-y': .2})
    try: kit.piece(box(-1, 1, -.9, -.6, 0, 3), cell=(2.5, 2, 3))
    except ValueError as e: expect('whole number' in str(e), str(e))
    else: raise AssertionError('a cell of 2.5 m was taken')


@case('a plan that cannot be built is refused in words')
def _():
    fresh()
    good = 'house a at 0,0\nlevel 0\n  ###\n  ###\n  south .D.\n'
    for plan, words in (('level 0', 'starts with a house'), (good.replace('south .D.', 'south .D'), 'names 2 walls and 3'), (good.replace('.D.', '.X.'), 'is no wall'),
                        (good.replace('  ###\n  ###', '  ###', 1), 'two cells of width'), (good + 'roof 0..2 0..0 at 1 ridge x', 'two or four cells deep'),
                        (good + good.replace('house a', 'house b'), 'overlap there'), (good + good, 'named a already'), (good.replace('at 0,0', 'at 0,0 turn 45'), '0, 90, 180 or 270')):
        try: kit.cells(plan)
        except ValueError as e: expect(words in str(e), f'{words!r} not in: {e}')
        else: raise AssertionError(f'built, though it should say {words!r}')
    for name in ('wall_door_up', 'corner_out-dn_up', 'wall-wn', 'tower'):
        try: kit.make(name)
        except ValueError: pass
        else: raise AssertionError(f'{name} was made')


@case('roofs of two houses side by side join, and one against a taller wall runs into it')
def _():
    fresh(); names = [c[0] for c in kit.cells(town._house('a', 0, 0, 2, 2, ['WW', 'WW']) + town._house('b', 2, 0, 2, 2, ['WW', 'WW']))]
    expect(names.count('roof') == 4 and sum(n.startswith('roof_end') for n in names) == 4, [n for n in names if n.startswith('roof')])
    listed = kit.cells(town._house('a', 0, 0, 2, 1, ['WW']) + town._house('b', 2, 0, 2, 2, ['WW', 'WW']))
    low = sorted(c[0] for c in listed if c[0].startswith('roof') and c[1] == 1)
    expect(low == ['roof_abut', 'roof_abut_m'], low)


@case('a strip can be baked from one of our procedural materials, and it repeats from cell to cell')
def _():
    fresh(); use('blender-textures')
    import procedural
    import numpy as np
    stone = procedural.stone('test stone')
    m = kit.trim([('stone', .5, stone)] + [s for s in kit.STRIPS if s[0] != 'stone'])
    img = next(n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE').image
    px = np.empty(len(img.pixels), np.float32); img.pixels.foreach_get(px); px = px.reshape(img.size[1], img.size[0], 4)[..., :3]
    v0, metres = m['strips']['stone']; strip = px[round(v0 * img.size[1]):round(v0 * img.size[1]) + round(metres * kit.PIXELS)]
    expect(strip.std() > .01, f'nothing was baked: {strip.std():.4f}')
    across = float(np.abs(strip[:, 0] - strip[:, -1]).mean()); inside = float(np.abs(strip[:, 1:] - strip[:, :-1]).mean())
    expect(across < inside * 2.5 + .01, f'the edge where the strip repeats differs by {across:.3f}, neighbours inside by {inside:.3f}')
    o = kit.make('wall'); expect(not kc.texture([o]), text(kc.texture([o])))


if __name__ == '__main__': main()
