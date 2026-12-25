"""Find the modelling faults that make renders look wrong. Run on a file, or call check() inside Blender.

    blender -b scene.blend -P mesh_check.py            (or)            import mesh_check; mesh_check.check()
"""
import math, sys
import bpy, bmesh


def check(objects=None, budget=2_000_000, quiet=False):
    objects = [o for o in (objects or bpy.context.scene.objects) if o.type == 'MESH' and not o.hide_render]
    dg = bpy.context.evaluated_depsgraph_get()
    rows, total, seen = [], 0, {}
    for o in objects:
        ev = o.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles()
        tris = len(me.loop_triangles); total += tris
        ev.to_mesh_clear()
        if o.data.name in seen: continue
        seen[o.data.name] = 1
        bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update()
        notes = []
        size = max(o.dimensions) or 1
        thin = any(m.type == 'SOLIDIFY' for m in o.modifiers)
        solid = [e for e in bm.edges if not e.is_manifold and not e.is_boundary]
        edge = [e for e in bm.edges if e.is_boundary]
        mirrored = any(m.type == 'MIRROR' for m in o.modifiers)
        if solid: notes.append(f'{len(solid)} edges shared by more than two faces, or loose')
        if edge and not thin and not mirrored: notes.append(f'{len(edge)} open edges: fine for a card or a plane, a hole in anything solid')
        flat = [f for f in bm.faces if f.calc_area() < (size * 1e-6) ** 2]
        if flat: notes.append(f'{len(flat)} faces with no area')
        flipped = [e for e in bm.edges if len(e.link_faces) == 2 and not e.is_contiguous]
        if flipped: notes.append(f'{len(flipped)} edges between faces that point opposite ways: recalculate normals')
        doubles = len(bmesh.ops.find_doubles(bm, verts=bm.verts, dist=size * 1e-5)['targetmap'])
        if doubles: notes.append(f'{doubles} points on top of each other: merge by distance')
        s = o.matrix_world.to_scale()
        if max(s) / max(1e-9, min(s)) > 1.01 and any(m.type in {'BEVEL', 'SOLIDIFY', 'SUBSURF'} for m in o.modifiers):
            notes.append('stretched scale under a bevel or solidify: apply the scale or the edges come out uneven')
        if min(s) < 0: notes.append('negative scale: normals are inside out')
        sharp = sum(1 for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(60))
        if sharp and not any(m.type in {'BEVEL', 'SUBSURF'} for m in o.modifiers) and len(bm.faces) < 200:
            notes.append(f'{sharp} razor-sharp edges and no bevel: nothing will catch the light')
        if not o.data.polygons or not any(p.use_smooth for p in o.data.polygons):
            if len(bm.faces) > 60: notes.append('flat shaded: facets will show')
        if not o.material_slots or not any(m.material for m in o.material_slots): notes.append('no material')
        bm.free()
        rows.append((o.name, tris, notes))
    if not quiet:
        for name, tris, notes in rows:
            if notes: print(f'  {name} ({tris:,} triangles)'); [print('     -', n) for n in notes]
        clean = sum(1 for r in rows if not r[2])
        print(f'{clean} of {len(rows)} meshes are clean. {len(objects)} objects, {total:,} triangles' + ('' if total < budget else f', over the {budget:,} budget'))
    return rows, total


if __name__ == '__main__':
    check()
