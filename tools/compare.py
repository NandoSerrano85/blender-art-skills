#!/usr/bin/env python3
"""Measure and picture finished models side by side, wherever they came from: ours, a generator's, a shop's.

    python tools/compare.py out/compare ours/fox.glb tripo/fox.glb meshy/fox.glb     # also .fbx .obj .usd; a folder stands for the models in it
    blender -b --factory-startup -P tools/compare.py -- out/compare ours/ tripo/

Writes out/compare/table.md, table.json and sheet.png: one row for each model, the same camera, light and size for all: finished, from behind, clay,
edges, and the colour alone (where light that was baked in shows). The numbers say whether a model can be worked with; which one looks better is for
eyes, and only a fair question between models of the same subject. Models are named by folder and file, never judged by who made them."""
import json, math, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'skills', 'blender-' + s, 'scripts') for s in ('modeling', 'textures', 'lighting-render', 'art-director')]
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
import intake, material_check, mesh_check, review, studio, uv_bake

CELL = 420
ROWS = (('faces', 'triangles', '{:,}'), ('quads', 'quads (in the file, or that its triangles pair up to)', '{:.0%}'), ('parts', 'separate objects', '{}'), ('shells', 'loose pieces', '{:,}'),
        ('materials', 'materials', '{}'), ('open', 'open edges', '{:.1%}'), ('crossing', 'faces that pass through their own skin', '{:,}'), ('uneven', 'points without four edges', '{:.0%}'),
        ('maps', 'pictures', '{}'), ('size', 'colour picture', '{}'), ('overlap', 'UVs claimed twice', '{:.1%}'), ('used', 'picture used', '{:.0%}'), ('texels', 'pixels of colour per size', '{:,}'),
        ('roughness', 'spread of roughness', '{:.2f}'), ('light', 'light in the colour, whole model: bright side to dark side', '{:.2f}'), ('explained', 'how much of the brightness that light explains', '{:.0%}'), ('lit parts', 'parts whose colour has light in it', '{}'), ('bones', 'bones', '{}'))


def _joined(objs):
    """One welded mesh in the world, as large as 1 m: importers split points along every seam of the UVs, and that is not how it was modelled."""
    bm = bmesh.new()
    for o in objs:
        me = o.data.copy(); me.transform(o.matrix_world); bm.from_mesh(me); bpy.data.meshes.remove(me)
    return bm


def measure(objs):
    """The numbers for the meshes of one model, already scaled to 1 m."""
    meshes = [o for o in objs if o.type == 'MESH' and o.data.polygons]; r = {k: None for k, _, _ in ROWS}
    if not meshes: raise ValueError('there is no mesh in this file')
    r['faces'] = sum(p.loop_total - 2 for o in meshes for p in o.data.polygons); r['parts'] = len(meshes); bm = _joined(meshes)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    r['open'] = sum(e.is_boundary for e in bm.edges) / max(1, len(bm.edges)); left, r['shells'] = set(bm.verts), 0
    while left:
        r['shells'] += 1; todo = [left.pop()]
        while todo:
            v = todo.pop()
            for e in v.link_edges:
                w = e.other_vert(v)
                if w in left: left.discard(w); todo.append(w)
    share = sum(len(f.verts) == 4 for f in bm.faces) / len(bm.faces)
    if share < .5:                                          # a .glb holds triangles only: pair them up again, as an artist would on opening it
        n = len(bm.faces); bmesh.ops.join_triangles(bm, faces=bm.faces[:], angle_face_threshold=math.radians(40), angle_shape_threshold=math.radians(40)); q = sum(len(f.verts) == 4 for f in bm.faces); share = q / len(bm.faces)
    r['quads'] = share; inner = [v for v in bm.verts if not v.is_boundary]; r['uneven'] = sum(len(v.link_edges) != 4 for v in inner) / max(1, len(inner)); bm.free()
    if r['faces'] <= 400_000: r['crossing'] = sum(mesh_check.self_hits(o, quiet=True)['inside'] for o in meshes)
    mats = sorted({s.material for o in meshes for s in o.material_slots if s.material}, key=lambda m: m.name); r['materials'] = len(mats)
    pics = {m: material_check._feeds(m)['pictures'] for m in mats}; r['maps'] = ', '.join(k for k in uv_bake.HERO_MAPS if any(k in p for p in pics.values())) or 'none'
    r['bones'] = sum(len(o.data.bones) for o in objs if o.type == 'ARMATURE'); mapped = [o for o in meshes if o.data.uv_layers]
    groups = {}
    for o in mapped:
        for s in o.material_slots:
            if s.material and pics[s.material].get('color'): groups.setdefault(pics[s.material]['color'], []).append(o)
    if groups:
        r['overlap'] = max(uv_bake.overlap(sorted(set(g), key=lambda o: o.name), materials={m for m in mats if pics[m].get('color') == i}) for i, g in groups.items()); w = max(groups, key=lambda i: i.size[0]); r['size'] = f'{w.size[0]} x {w.size[1]}'
        on = {i: float((uv_bake._cover(sorted(set(g), key=lambda o: o.name), 512, {m for m in mats if pics[m].get('color') == i}) > 0).mean()) for i, g in groups.items()}; r['used'] = sum(on.values()) / len(on)
        area = sum(p.area for o in mapped for p in o.data.polygons); r['texels'] = int(math.sqrt(sum(i.size[0] * i.size[1] * s for i, s in on.items()) / max(area, 1e-9)))
        worn = {i: {m: [o for o in mapped if m in [s.material for s in o.material_slots]] for m in mats if pics[m].get('color') == i} for i in groups}
        # a model is measured as one thing, whether it is one object or twenty: the ratio of a small part alone is mostly chance
        lit = [x for i in groups if (x := uv_bake.baked_light(sorted(set(groups[i]), key=lambda o: o.name), i, materials=set(worn[i])))]; r['light'], r['explained'] = (max((x[k] for x in lit), default=None) for k in ('ratio', 'share'))
        r['lit parts'] = sum(bool((x := uv_bake.baked_light(o, i, materials=set(worn[i]))) and x['lit']) for i in groups for o in set(groups[i]))
    rough = [x for m, p in pics.items() if p.get('roughness') for x in [material_check._spread(p['roughness'], [o for o in mapped if m in [s.material for s in o.material_slots]], m)] if x is not None]
    r['roughness'] = max((x for x, _ in rough), default=None); return r


def fit(objs):
    """Scale the whole model to 1 m and stand it on the ground at the middle: a generator writes no real size."""
    bpy.context.view_layer.update(); P = [o.matrix_world @ Vector(c) for o in objs if o.type == 'MESH' for c in o.bound_box]; lo, hi = [min(p[i] for p in P) for i in range(3)], [max(p[i] for p in P) for i in range(3)]
    k = 1 / max(b - a for a, b in zip(lo, hi)); M = Matrix.Scale(k, 4) @ Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
    for o in objs:
        if o.parent not in objs: o.matrix_world = M @ o.matrix_world
    bpy.context.view_layer.update()


def _wire(meshes):
    m = review._override((.75, .75, .75), False); nt = m.node_tree; w, mix, ink = (nt.nodes.new('ShaderNode' + n) for n in ('Wireframe', 'MixShader', 'Emission')); w.use_pixel_size = True; w.inputs[0].default_value = .8
    ink.inputs[0].default_value = (.02, .02, .03, 1); end = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'); pale = end.inputs[0].links[0].from_socket; nt.links.new(w.outputs[0], mix.inputs[0]); nt.links.new(pale, mix.inputs[1]); nt.links.new(ink.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], end.inputs[0]); return m


def _flat(meshes):
    """Every material shows its colour picture and nothing else."""
    for m in {s.material for o in meshes for s in o.material_slots if s.material}:
        nt = m.node_tree; end = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None) if nt else None; b = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None) if nt else None
        if not end or not b: continue
        e = nt.nodes.new('ShaderNodeEmission'); got = material_check._feeds(m)['pictures'].get('color'); src = next((n.outputs[0] for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image == got and got), None)
        if src: nt.links.new(src, e.inputs[0])
        else: e.inputs[0].default_value = b.inputs['Base Color'].default_value
        nt.links.new(e.outputs[0], end.inputs[0])


def pictures(objs, azimuth=30):
    """Five square pictures of the model, as arrays."""
    meshes = [o for o in objs if o.type == 'MESH']; sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.view_settings.view_transform = 'Standard'; layer = bpy.context.view_layer; out = []
    studio.softbox(meshes)
    for name, side, over in (('finished', azimuth, None), ('behind', azimuth + 180, None), ('clay', azimuth, 'clay'), ('edges', azimuth, 'wire'), ('colour', azimuth, 'flat')):
        if sc.camera: bpy.data.objects.remove(sc.camera)
        studio.camera(meshes, azimuth=side, elevation=12, size=(CELL, CELL), margin=1.12)
        if over == 'clay': layer.material_override = review._override((.6, .58, .56), False)
        elif over == 'wire': layer.material_override = _wire(meshes)
        else: layer.material_override = None
        if over == 'flat': _flat(meshes)
        out.append(review.shoot(CELL, 24)[:, :, :3])
    layer.material_override = None; return out


def compare(out, paths):
    files = []
    for p in paths:
        files += sorted(os.path.join(d, f) for d, _, fs in os.walk(p) for f in fs if os.path.splitext(f)[1].lower() in intake.READERS) if os.path.isdir(p) else [p]
    if not files: raise ValueError('no model file was found in ' + ', '.join(paths))
    os.makedirs(out, exist_ok=True); rows, sheet = [], []
    for f in files:
        bpy.ops.wm.read_factory_settings(use_empty=True); name = '/'.join(os.path.normpath(os.path.splitext(f)[0]).split(os.sep)[-2:])
        try: objs = intake.load(f); fit(objs); r = measure(objs); shots = pictures(objs)
        except Exception as e: print(f'{name}: {type(e).__name__}: {e}'); rows.append({'model': name, 'error': f'{type(e).__name__}: {e}'}); continue
        rows.append({'model': name, **r}); sheet.append(np.concatenate(shots, 1)); print(f'{name}: {r["faces"]:,} triangles, {r["parts"]} parts, {r["maps"]}', flush=True)
    good = [r for r in rows if 'error' not in r]
    lines = ['| | ' + ' | '.join(r['model'] for r in good) + ' |', '|---' * (len(good) + 1) + '|'] + [f'| {label} | ' + ' | '.join('-' if r[k] is None else form.format(r[k]) for r in good) + ' |' for k, label, form in ROWS]
    lines += [''] + [f'Could not be read: {r["model"]}: {r["error"]}' for r in rows if 'error' in r]
    open(os.path.join(out, 'table.md'), 'w', encoding='utf-8').write('\n'.join(lines).rstrip() + '\n'); json.dump(rows, open(os.path.join(out, 'table.json'), 'w', encoding='utf-8'), indent=1)
    if sheet: review.save(np.concatenate(sheet, 0), os.path.join(out, 'sheet.png'))
    return rows


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    if len(args) < 2: sys.exit(__doc__)
    sys.exit(0 if any('error' not in r for r in compare(args[0], args[1:])) else 1)
