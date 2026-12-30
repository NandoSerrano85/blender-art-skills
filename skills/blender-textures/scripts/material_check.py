"""Find the material and texture faults that make a render look waxy, lilac, pink, plastic or lit from the wrong side.

    blender -b scene.blend -P material_check.py        (or)        import material_check; material_check.check(objs)

    rows = material_check.check(objs)                   # [(material or object name, [notes])]
    material_check.check(objs, export=True)             # also what a game engine or glTF cannot read, and what it reads as something else
    material_check.check(objs, strict=True)             # also surfaces with nothing varying, which read as plastic
    done = material_check.merge(objs)                   # copies of one material become one, across all the objects; each change listed
    done = material_check.merge(objs, bake='tex/house') # then each object that still has several materials is baked to one texture set

It reads the node setup and the picture settings; it does not render. A material built by pbr.material or procedural.py passes. What each
fault looks like is in references/pitfalls.md.
"""
import os, re, sys
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'material_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # blender -P does not look beside the script
import finding, leaving
from finding import must, note, should

COLOUR = {'Base Color', 'Emission Color', 'Color', 'Subsurface Color', 'Sheen Tint', 'Coat Tint', 'Specular Tint', 'Tint'}
PROCEDURAL = {'TEX_NOISE', 'TEX_VORONOI', 'TEX_WAVE', 'TEX_MUSGRAVE', 'TEX_MAGIC', 'TEX_GRADIENT', 'TEX_CHECKER', 'TEX_BRICK', 'TEX_GABOR', 'AMBIENT_OCCLUSION', 'BEVEL', 'NEW_GEOMETRY', 'OBJECT_INFO'}


def kind_of(name):
    """What a picture is, from its file name: 'colour', 'data', 'normal', 'normal_dx' or None when the name does not say."""
    import pbr
    k = pbr.kind(name or '')
    return {'color': 'colour', 'emit': 'colour', 'normal': 'normal', 'normal_dx': 'normal_dx', None: None}.get(k, 'data')


def _srgb(c): return [x * 12.92 if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055 for x in c[:3]]


def _reaches(sock, seen=None):
    """Where a node output ends up: a set of ('colour' | 'data' | 'normal' | 'normal map', socket name)."""
    out, seen = set(), seen if seen is not None else set()
    for l in sock.links:
        n, s = l.to_node, l.to_socket
        if (n.name, s.identifier) in seen: continue
        seen.add((n.name, s.identifier))
        if n.type == 'NORMAL_MAP': out.add(('normal map', s.name))
        elif n.type in {'BUMP', 'DISPLACEMENT'}: out.add(('data', 'Height') if s.name != 'Normal' else ('normal', 'Normal'))
        elif n.type.startswith('BSDF') or n.type in {'EMISSION', 'SUBSURFACE_SCATTERING', 'PRINCIPLED_VOLUME', 'OUTPUT_MATERIAL'}:
            out.add(('normal' if s.name == 'Normal' else 'colour' if s.name in COLOUR else 'data', s.name))
        elif n.type in {'MIX', 'MIX_RGB'} and s.name in {'Factor', 'Fac'}: out.add(('data', 'mix factor'))
        elif n.type in {'TEX_IMAGE', 'TEX_NOISE', 'TEX_VORONOI', 'TEX_WAVE', 'MAPPING'}: continue        # used as coordinates
        else:
            for o in n.outputs: out |= _reaches(o, seen)
    return out


def _back(sock, stop, seen=None):
    """Picture nodes that feed a socket without passing one of the `stop` node types."""
    found, seen = [], seen if seen is not None else set()
    for l in sock.links:
        n = l.from_node
        if n.name in seen or n.type in stop: continue
        seen.add(n.name)
        if n.type == 'TEX_IMAGE': found.append(n); continue
        for i in n.inputs:
            if i.name not in {'Vector'}: found += _back(i, stop, seen)
    return found


def _lilac(img):
    """True when the picture is mostly the pale blue-violet of a tangent normal map."""
    if not img or not img.size[0] or not img.has_data and not img.filepath: return False
    try:
        import numpy as np
        w, h = img.size; a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); a = a.reshape(-1, 4)[:: max(1, w * h // 4000)]
        m = a[:, :3].mean(0); return bool(abs(m[0] - .5) < .08 and abs(m[1] - .5) < .08 and m[2] > .85)
    except Exception: return False


def _sample(img, count=4000):
    """Some pixels of a picture as they look on screen (0 to 1), or None when it holds no data."""
    try:
        import numpy as np
        w, h = img.size
        if not w or not h: return None
        a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); a = a.reshape(-1, 4)[:: max(1, w * h // count)]
        if img.is_float and not img.colorspace_settings.is_data: a = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.clip(a, 0, None) ** (1 / 2.4) - 0.055)
        return a
    except Exception: return None


def material_notes(mat, export=False, strict=False):
    return finding.about(_material_notes(mat, export, strict), mat.name, 'material_check.check')


def _material_notes(mat, export, strict):
    notes = []
    nt = mat.node_tree if getattr(mat, 'node_tree', None) else None
    if not nt or not nt.nodes: return [should('no nodes: the material is a plain grey')]
    outs = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.inputs['Surface'].links]
    if not outs: return [must('nothing is connected to the material output: it renders black', 'Connect a shader to Surface')]
    for n in nt.nodes:
        if n.type != 'TEX_IMAGE' or not any(o.links for o in n.outputs): continue
        img = n.image
        if img is None: notes.append(must(f'picture node "{n.name}" has no picture: it renders pink', 'Load one into it, or delete the node')); continue
        path = bpy.path.abspath(img.filepath) if img.filepath else ''
        if img.source == 'FILE' and not img.packed_file and (not path or not os.path.exists(path)) and not img.has_data:
            notes.append(must(f'{img.name}: the file is missing, it renders pink', 'Give the path again, or pack the pictures into the .blend')); continue
        to = _reaches(n.outputs['Color']) | (_reaches(n.outputs['Alpha']) if 'Alpha' in n.outputs else set())
        uses = {k for k, _ in to}; name = kind_of(img.filepath or img.name) or kind_of(img.name); data = img.colorspace_settings.is_data
        wants_data = name in {'data', 'normal', 'normal_dx'} if name else bool(uses & {'data', 'normal', 'normal map'})
        looks_normal = name in {'normal', 'normal_dx'} or (name is None and _lilac(img))
        if looks_normal and any(k == 'colour' for k, _ in to):
            notes.append(must(f'{img.name}: a normal map is plugged into a colour input, so the surface turns lilac', 'It goes through a Normal Map node into Normal')); continue
        if wants_data and not data and uses:
            what = 'normal map' if looks_normal else 'data map (roughness, metal, height, occlusion)'
            notes.append(must(f'{img.name}: a {what} read as {img.colorspace_settings.name}', 'Set it to Non-Color, or the surface looks waxy and the light falls wrongly'))
        elif not wants_data and data and uses == {'colour'}:
            notes.append(must(f'{img.name}: a colour map read as Non-Color', 'Set it to sRGB, or the colours come out pale and washed'))
        if name == 'normal_dx' and any(l.to_node.type == 'NORMAL_MAP' and getattr(l.to_node, 'convention', '') != 'DIRECTX' for l in n.outputs['Color'].links):
            notes.append(must(f'{img.name}: a DirectX normal map used as it is', 'Blender expects OpenGL: flip its green channel (from 5.1 the Normal Map node can be set to DirectX instead), or dents look like bumps'))
        px = _sample(img) if uses else None
        if px is not None and not looks_normal:
            top = px[:, :3].max(1)
            if ('colour', 'Base Color') in to and not wants_data:
                if float((top < 30 / 255).mean()) > 0.5: notes.append(should(f'{img.name}: more than half of this colour map is darker than 30 of 255. Nothing real is that black (charcoal is about 40): it swallows the light'))
                elif float((px[:, :3].min(1) > 243 / 255).mean()) > 0.5: notes.append(should(f'{img.name}: more than half of this colour map is brighter than 243 of 255. Nothing real is that white (snow is about 237): it burns out'))
            if ('data', 'Metallic') in to and uses <= {'data'} and float(((px[:, 0] > 0.15) & (px[:, 0] < 0.85)).mean()) > 0.3:
                notes.append(should(f'{img.name}: a third or more of this metal map is grey. A point is metal (white) or not (black); grey belongs only to thin edges between the two'))
        if export and (n.projection != 'FLAT' or any(l.from_socket.name in {'Object', 'Generated', 'Camera', 'Window'} for l in n.inputs['Vector'].links) or any(l.from_socket.name in {'Object', 'Generated'} for m_ in nt.nodes if m_.type == 'MAPPING' and any(k.to_node == n for k in m_.outputs[0].links) for l in m_.inputs['Vector'].links)):
            notes.append(must(f'{img.name} is placed by box projection or object coordinates, which only Blender understands', 'Unwrap and bake it (uv_bake.bake_set) before export'))
        if max(img.size) > 4096: notes.append(note(f'{img.name} is {img.size[0]} x {img.size[1]}: 4K is enough for a close-up, the rest only fills memory'))
        if export and (img.is_dirty or (not img.filepath and not img.packed_file)): notes.append(must(f'{img.name} was never saved to a file: it is lost when Blender closes and cannot be exported', 'Save or pack it'))
    for n in nt.nodes:
        if 'Normal' in n.inputs and (n.type.startswith('BSDF') or n.type == 'BUMP'):
            for t in _back(n.inputs['Normal'], {'NORMAL_MAP', 'BUMP', 'DISPLACEMENT', 'VECTOR_DISPLACEMENT'}):
                notes.append(must(f'{t.image.name if t.image else t.name}: a picture goes straight into Normal', 'Put a Normal Map node between, with the picture as Non-Color'))
    for n in nt.nodes:
        if n.type != 'BSDF_PRINCIPLED' or not n.outputs[0].links: continue
        base, metal, rough = n.inputs['Base Color'], n.inputs['Metallic'], n.inputs['Roughness']
        glassy = n.inputs['Transmission Weight'].default_value > 0.5 if 'Transmission Weight' in n.inputs else False
        if not base.links:
            c = _srgb(base.default_value); lum = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
            if not metal.links and metal.default_value > 0.9:
                if max(c) < 0.66: notes.append(should(f'metal with a dark base colour (brightest channel {max(c) * 255:.0f} of 255): on a metal the base colour is the colour of its reflection, 180 to 255. Iron is 192, gold 255, 228, 150', 'Darken it with roughness or dirt, not with the colour'))
            elif not glassy:
                if min(c) > 243 / 255: notes.append(should(f'base colour is {min(c) * 255:.0f} of 255 in every channel: nothing real is pure white (fresh snow is about 237, paper 220). It burns out under any light'))
                elif max(c) < 30 / 255: notes.append(should(f'base colour is {max(c) * 255:.0f} of 255 at its brightest: nothing real is pure black (charcoal is about 40, a tyre 42). It swallows the light and hides the form'))
        if not metal.links and 0.1 < metal.default_value < 0.9:
            notes.append(should(f'metallic is {metal.default_value:.2f}: a surface is metal (1) or it is not (0). Values between are only right inside a mask, where rust or paint meets bare metal'))
        if strict and not base.links and not rough.links and not n.inputs['Normal'].links and not glassy:
            notes.append(should('one flat colour, one roughness, no relief: this is what reads as plastic', 'Vary the roughness first (stylised work excepted)'))
    said = leaving.note(mat) if export else None            # a cel, ink or glow material: never baked, and the file holds something else
    if said: notes.append(said)
    elif export and leaving.drawn(mat) is None:
        live = {l.from_node.name for l in nt.links}
        proc = sorted({n.type for n in nt.nodes if n.type in PROCEDURAL and n.name in live})
        if proc: notes.append(must(f'built from procedural nodes ({", ".join(proc).lower()}): a game engine, glTF or FBX cannot read them', 'Bake to pictures first (uv_bake.bake_set)'))
    return notes


def check(objects=None, quiet=False, export=False, strict=False, json=None, hero=None):
    """Every material on the objects (default: the scene), and whether each object has the UVs its materials ask for.
    json: a path to write the findings to, with the stamp (finding.py).
    hero: 'pbr_ultra' or 'stylized_toon' holds the objects to hero() as one asset; left alone it is every object that says so itself
    (obj['hero'], which uv_bake.bake_hero_asset writes); False leaves it out. Its findings come as a row of their own, "hero asset"."""
    objects = [o for o in (objects or bpy.context.scene.objects) if o.type == 'MESH']
    rows, seen = [], set()
    for o in objects:
        own = []
        for s in o.material_slots:
            m = s.material
            if m is None: continue
            if m.name not in seen:
                seen.add(m.name); rows.append((m.name, material_notes(m, export, strict)))
            nt = m.node_tree
            if nt and not o.data.uv_layers:
                for n in nt.nodes:
                    if n.type == 'TEX_IMAGE' and n.image and any(x.links for x in n.outputs) and n.projection == 'FLAT':
                        src = n.inputs['Vector'].links[0].from_socket if n.inputs['Vector'].links else None
                        if src is None or src.name == 'UV' or src.node.type == 'UVMAP':
                            own.append(must(f'{m.name} places {n.image.name} by UVs, but the object has none', 'unwrap it (uv_bake.unwrap) or use box mapping')); break
        if own: rows.append((o.name, own))
    for name, notes in rows: finding.about(notes, name, 'material_check.check')
    clean = f'{sum(1 for r in rows if not r[1])} of {len(rows)} materials are clean'
    for mode in ([] if hero is False else [hero] if isinstance(hero, str) else sorted({o['hero'] for o in objects if o.get('hero')})):
        asset = objects if isinstance(hero, str) else [o for o in objects if o.get('hero') == mode]; rows.append(('hero asset', globals()['hero'](asset, mode, quiet=True)['notes']))
    if json: finding.write(json, rows)
    if not quiet:
        for name, notes in rows:
            if notes: print(f'  {name}'); finding.show(notes)
        print(clean)
    return rows


HERO_MODES = ('pbr_ultra', 'stylized_toon')
MADE = {'TEX_NOISE', 'TEX_VORONOI', 'TEX_WAVE', 'TEX_MAGIC', 'TEX_BRICK', 'TEX_CHECKER', 'TEX_GRADIENT', 'TEX_GABOR', 'TEX_WHITE_NOISE', 'BUMP', 'BEVEL', 'AMBIENT_OCCLUSION'}


def _feeds(mat):
    """What drives the surface of a material: {'nodes': types that reach the output, 'pictures': {'color', 'normal', 'roughness', 'metallic', 'ao': image}}"""
    nt = mat.node_tree; out = {'nodes': set(), 'pictures': {}, 'mapped': []}
    if not nt: return out
    def up(node, seen):
        if node in seen: return
        seen.add(node)
        for s in node.inputs:
            for l in s.links: up(l.from_node, seen)
    end = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output] or [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL']; seen = set()
    for n in end: up(n, seen)
    out['nodes'] = {n.type for n in seen}
    for n in seen:
        if n.type == 'GROUP' and n.node_tree and n.node_tree.name != 'glTF Material Output': out['nodes'] |= {x.type for x in n.node_tree.nodes}
        if n.type == 'TEX_IMAGE':
            v = n.inputs['Vector'].links; src = v[0].from_socket if v else None
            if n.projection != 'FLAT' or src and not (src.name == 'UV' or src.node.type in ('UVMAP', 'MAPPING')): out['mapped'].append(n.image.name if n.image else n.name)
    for n in seen:
        if n.type != 'BSDF_PRINCIPLED': continue
        for k, name in (('color', 'Base Color'), ('roughness', 'Roughness'), ('metallic', 'Metallic'), ('normal', 'Normal')):
            got = [x.image for x in _back(n.inputs[name], set()) if x.image]
            if got: out['pictures'][k] = got[0]
            if k == 'color' and len(got) > 1 and any(x.type == 'MIX' and x.blend_type == 'MULTIPLY' for x in seen): out['pictures']['ao'] = got[1]
    for n in nt.nodes:                                      # the group Blender's glTF exporter reads the occlusion from
        if n.type == 'GROUP' and n.node_tree and n.node_tree.name == 'glTF Material Output':
            for s in n.inputs:
                if s.name == 'Occlusion':
                    for x in _back(s, set())[:1]: out['pictures'].setdefault('ao', x.image)
    return out


def hero(objects, mode='pbr_ultra', size=2048, quiet=False):
    """Is this asset finished as files, so that it looks the same in another program? objects: all its parts. mode:
    'pbr_ultra'      color, normal and roughness as pictures placed by UVs, a roughness that varies, and occlusion that darkens the hollows
    'stylized_toon'  a colour picture without light in it (cel_check holds the shading and the lines)
    Both: no procedural nodes left, no more than 1% of the used picture claimed twice, no UVs outside it. size: the smallest side a picture should have.
    Returns {'overlap', 'pictures', 'notes'}."""
    import numpy as np, uv_bake
    if mode not in HERO_MODES: raise ValueError(f'mode is one of {", ".join(HERO_MODES)}, not {mode!r}')
    objects = [o for o in objects if o.type == 'MESH']; mats = {}; N = []; pics = {}; groups = {}
    for o in objects:
        for s in o.material_slots:
            m = s.material
            if m and not m.name.startswith('ink ') and leaving.drawn(m) != 'ink': mats.setdefault(m, []).append(o)
    if not mats: N.append(must('the hero asset has no material at all', 'Bake one (uv_bake.bake_hero_asset)'))
    need = ('color', 'normal', 'roughness') if mode == 'pbr_ultra' else ('color',)
    for m, on in mats.items():
        f = _feeds(m); toon = mode == 'stylized_toon'
        if toon and not f['pictures'].get('color'):         # a toon material mixes emission from its picture: any picture that reaches the output
            i = next((n.image for n in (m.node_tree.nodes if m.node_tree else ()) if n.type == 'TEX_IMAGE' and n.image and any(x.links for x in n.outputs)), None)
            if i: f['pictures']['color'] = i
        pics[m] = f['pictures']; live = sorted(f['nodes'] & MADE); gone = [k for k in need if k not in f['pictures']]
        if toon and 'cel' in m: live = []; gone = []        # flat colours are the design here, not something forgotten
        if live: N.append(must(f'{m.name} still computes its surface ({", ".join(x.lower().replace("tex_", "") for x in live[:4])}): no other program can read that', 'Bake it to pictures (uv_bake.bake_hero_asset)', object=m.name))
        if gone: N.append(must(f'{m.name} has no picture for {", ".join(gone)}', 'Bake the full set (uv_bake.bake_hero_asset)', object=m.name))
        if f['mapped']: N.append(must(f'{m.name} places {f["mapped"][0]} without UVs (box or object mapping)', 'Bake it onto the UVs: engines read nothing else', object=m.name))
        if mode == 'pbr_ultra' and 'ao' not in f['pictures']: N.append(must(f'{m.name} has no occlusion: hollows stay as bright as the open faces', 'Bake ao and multiply it into the colour in the shader, not into the picture (uv_bake.bake_hero_asset, cavity=)', object=m.name))
        for o in on: groups.setdefault(tuple(sorted(i.name for i in f['pictures'].values())), set()).add(o)
    small = sorted({i for f in pics.values() for i in f.values() if i.size[0] and min(i.size) < size}, key=lambda i: (min(i.size), i.name))
    if small: N.append(should(f'{len(small)} picture{"s" * (len(small) > 1)} under the {size} pixels asked of a hero ({small[0].name} is {small[0].size[0]} by {small[0].size[1]})', f'Bake at {size}'))
    bare = [o.name for o in objects if not o.data.uv_layers]; twice = 0.0
    if bare: N.append(must(f'no UVs on {", ".join(bare[:6])}', 'Unwrap them together (uv_bake.unwrap_together)'))
    for key, objs in groups.items():
        objs = [o for o in objs if o.data.uv_layers]
        if not key or not objs: continue
        for o in objs:
            uv = np.empty(len(o.data.loops) * 2, np.float32); o.data.uv_layers.active.data.foreach_get('uv', uv)
            if len(uv) and (uv.min() < -1e-3 or uv.max() > 1.001): N.append(must(f'{o.name} has UVs outside the picture', 'Pack them inside 0 to 1: the pixels out there belong to somebody else', object=o.name))
        x = uv_bake.overlap(sorted(objs, key=lambda o: o.name)); twice = max(twice, x)
        if x > .01: N.append(must(f'{x:.1%} of the picture that {", ".join(sorted(o.name for o in objs)[:4])} use is claimed by more than one face: what is baked or painted on one shows on the other', 'Unwrap them together (uv_bake.unwrap_together) and bake again'))
    done = set()
    for m, f in pics.items():
        i = f.get('roughness')
        if mode == 'pbr_ultra' and i:
            spread = _spread(i, mats[m], m)
            if spread is not None and spread < .02: N.append(must(f'{i.name}: the roughness hardly varies ({spread:.3f} between its low and high tenth)', 'Vary it: hands, dust and wear leave no surface even (uv_bake.bake_hero_asset, micro=.06)', object=m.name))
        i = f.get('color')
        if i and (i, 'c') not in done:
            done.add((i, 'c')); big = max(mats[m], key=lambda o: len(o.data.polygons)); lit = uv_bake.baked_light(big, i)
            if lit and lit['lit']: N.append(should(f'{i.name}: the colour follows the way the surface faces (the bright side is {lit["ratio"]:.1f} times the dark one): light is baked into it', 'Take it out (bake_hero_asset with delight=True). A change of colour from top to bottom painted on purpose looks the same to this check', object=m.name))
    finding.done(N, 'hero asset', 'material_check.hero', quiet, f'hero asset, {mode}: {len(mats)} materials, pictures complete, {twice:.1%} claimed twice')
    return {'overlap': twice, 'pictures': {m.name: {k: i.name for k, i in f.items()} for m, f in pics.items()}, 'notes': N}


def _spread(img, objs, mat):
    """How far apart the low and the high tenth of a grey picture are, where the faces of this material use it."""
    import numpy as np
    if not img.size[0]: return None
    w, h = img.size; px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px); g = px.reshape(h, w, 4)[..., 1]; out, area = [], 0.0
    for o in set(objs):
        if not o.data.uv_layers: continue
        uv = o.data.uv_layers.active.data; own = [i for i, s in enumerate(o.material_slots) if s.material is mat]
        for p in o.data.polygons:
            if p.material_index not in own: continue
            c = [uv[i].uv for i in p.loop_indices]; area += abs(sum(a.x * b.y - b.x * a.y for a, b in zip(c, c[1:] + c[:1]))) / 2; mid = sum(c, c[0] * 0) / len(c)
            out += [g[int(y % 1 * h) % h, int(x % 1 * w) % w] for x, y in (mid, (mid + c[0]) / 2, (mid + c[1]) / 2)]      # three points in every face
    return float(np.percentile(out, 90) - np.percentile(out, 10)) if len(out) > 50 and area > .005 else None       # a lash or a drawn line is too small to vary


def look(mat):
    """What a material looks like, as one value that can be compared: the kinds of its nodes, their settings, the pictures they name and
    how they are wired. Two materials with the same look are copies of each other, whatever they are called."""
    if mat is None: return None
    if not mat.node_tree: return ('plain', tuple(round(c, 4) for c in mat.diffuse_color))
    nodes = sorted(mat.node_tree.nodes, key=lambda n: (n.bl_idname, n.name.rstrip('0123456789.'), n.name)); place = {n: i for i, n in enumerate(nodes)}; out = []
    for n in nodes:
        vals = []
        for i in n.inputs:
            v = getattr(i, 'default_value', None)
            if i.is_linked: vals.append((i.identifier, 'from', place[i.links[0].from_node], i.links[0].from_socket.identifier))
            elif isinstance(v, bpy.types.ID): vals.append((i.identifier, v.name))
            elif v is not None and not isinstance(v, str): vals.append((i.identifier, tuple(round(x, 4) for x in v) if hasattr(v, '__len__') else round(v, 4) if isinstance(v, float) else v))
            elif isinstance(v, str): vals.append((i.identifier, v))
        img = getattr(n, 'image', None)
        own = tuple((p.identifier, getattr(n, p.identifier)) for p in n.bl_rna.properties if p.type in ('ENUM', 'BOOLEAN') and not p.is_readonly and p.identifier not in ('select', 'hide', 'mute', 'show_options', 'show_preview', 'show_texture', 'use_custom_color', 'warning_propagation') and not p.is_enum_flag)
        out.append((n.bl_idname, img and (img.name, img.colorspace_settings.name), getattr(getattr(n, 'node_tree', None), 'name', None), own, tuple(vals)))
    return tuple(out)


def _plain_name(m): return (len(re.sub(r'\.\d{3}$', '', m.name)) != len(m.name), m.name)        # a name without a number is kept before plaster.001


def unbakeable(mat):
    """(missing, lost): the pictures of this material that are not there, and what a set of colour, roughness, normal and metal
    pictures cannot hold of it (see-through parts, light that passes through, glow). Both are lists of words."""
    missing, lost = [], []
    for n in (mat.node_tree.nodes if mat and mat.node_tree else ()):
        img = getattr(n, 'image', None)
        if n.type == 'TEX_IMAGE' and img and img.source == 'FILE' and not img.packed_file and not img.size[0]: missing.append(img.name)
        if n.type == 'BSDF_PRINCIPLED':
            on = lambda name, least=0.0: n.inputs[name].is_linked or n.inputs[name].default_value > least
            if n.inputs['Alpha'].is_linked or n.inputs['Alpha'].default_value < .999: lost.append('it is see-through (alpha)')
            if on('Transmission Weight'): lost.append('light passes through it (transmission)')
            if on('Emission Strength') and (n.inputs['Emission Color'].is_linked or max(n.inputs['Emission Color'].default_value[:3]) > 0): lost.append('it glows (emission)')
        elif n.type in ('BSDF_GLASS', 'BSDF_TRANSPARENT', 'BSDF_REFRACTION', 'BSDF_TRANSLUCENT', 'EMISSION', 'HOLDOUT', 'VOLUME_ABSORPTION', 'VOLUME_SCATTER', 'PRINCIPLED_VOLUME'):
            lost.append(f'it uses {n.bl_label}')
    return missing, list(dict.fromkeys(lost))


def merge(objects=None, bake=None, size=1024, maps=('color', 'roughness', 'normal'), lossy=False, quiet=False):
    """Fewer materials, nothing changed that is not listed. Returns the list of sentences.

    First, across all the objects: materials that are copies of each other (same nodes, same values, same pictures, another name, as an
    importer leaves them by the dozen) become one. Every face keeps the look it had.

    With bake='folder/name', each object that still has more than one material is then baked to one texture set
    (folder/name_<object>_color.png and so on) on a new UV map named "atlas" in which no two faces overlap, and gets one material
    made of those files; its old UV maps are removed, because the new pictures fit only the new one. The pictures are colour (sRGB)
    and roughness, normal and, where there is any metal, metallic (Non-Color), as uv_bake.bake_set writes them. The step needs
    Cycles and is for handing a model to a game engine, not for a render in Blender. An object whose mesh is shared with another
    is baked once, for all of them. The old materials and their pictures stay in the file for as long as anything else uses them.

    Not baked, and said so: an object with a material whose picture is missing (it would bake pink), and one with a material such
    a set cannot hold (see-through, light passing through, glow). lossy=True bakes the second kind anyway and lists what was lost.

    Left alone, and said so: a mesh linked from another file, and an object whose materials are tied to the object and not to its
    mesh. Only objects are read: a mesh no object uses (the copies intake.clean keeps) is never changed."""
    objects = [o for o in (objects or bpy.context.scene.objects) if o.type == 'MESH']; done = []
    for o in list(objects):
        why = 'its mesh is linked from another file' if o.data.library or o.library else 'its materials are tied to the object, not the mesh' if any(s.link == 'OBJECT' for s in o.material_slots) else None
        if why: objects.remove(o); done.append(f'{o.name}: left alone, {why}')
    groups = {}
    for o in objects:
        for s in o.material_slots:
            if s.material: groups.setdefault(look(s.material), set()).add(s.material)
    keep = {}
    for g in groups.values():
        if len(g) > 1:
            first = min(g, key=_plain_name); keep.update({m: first for m in g if m != first})
            done.append(f'{len(g)} materials were copies of each other and are now "{first.name}": ' + ', '.join(sorted(m.name for m in g if m != first)[:6]) + (' ...' if len(g) > 7 else ''))
    for o in objects:                                       # a mesh shared by several objects is put right by the first and found in order by the rest
        me = o.data
        mats = [keep.get(s.material, s.material) for s in o.material_slots]; order = []
        for m in mats:
            if m is not None and m not in order: order.append(m)
        if [s.material for s in o.material_slots] == order: continue
        to = [order.index(m) if m is not None else 0 for m in mats]; index = [to[p.material_index] if p.material_index < len(to) else 0 for p in me.polygons]
        before = len(mats); me.materials.clear()
        for m in order: me.materials.append(m)
        me.polygons.foreach_set('material_index', index); me.update()
        done.append(f'{o.name}: {before} material slots became {len(order)}')
    if bake:
        import uv_bake
        seen = set()
        for o in objects:
            if o.data.name in seen or len([s for s in o.material_slots if s.material]) < 2: continue
            seen.add(o.data.name); n = len(o.material_slots); missing, lost = [], []
            for s in o.material_slots:
                gone, cannot = unbakeable(s.material); missing += [f'"{g}" of {s.material.name}' for g in gone]; lost += [f'{s.material.name}: {c}' for c in cannot]
            if missing: done.append(f'{o.name}: not baked, the picture {", ".join(missing[:4])} is missing and would bake pink. Find the file or give the material a colour'); continue
            if lost and not lossy: done.append(f'{o.name}: not baked, a set of colour, roughness and normal pictures cannot hold what these are ({"; ".join(lost[:4])}). Give those faces to an object of their own, or bake anyway with lossy=True'); continue
            old = [l.name for l in o.data.uv_layers if l.name != 'atlas']
            render = next((l.name for l in o.data.uv_layers if l.active_render and l.name != 'atlas'), None)     # the name: a layer in hand goes stale when one is added
            uv_bake.unwrap(o, layer='atlas')                    # the target of the bake is the active map; the old materials go on reading the one marked for render
            if render: o.data.uv_layers[render].active_render = True
            o.data.uv_layers.active = o.data.uv_layers['atlas']
            files = uv_bake.bake_set(o, None, f'{bake}_{bpy.path.clean_name(o.name)}', size=size, maps=maps)
            for name in old: o.data.uv_layers.remove(o.data.uv_layers[name])
            o.data.uv_layers['atlas'].active_render = True
            done.append(f'{o.name}: {n} materials baked to one texture set of {size} pixels ({", ".join(os.path.basename(f) for f in files.values())}) on a new UV map "atlas"' + (f'; removed the UV maps {", ".join(old)}' if old else '') + (f'. Lost in the bake: {"; ".join(lost[:6])}' if lost else ''))
    if not quiet:
        for d in done: print('  -', d)
        if not done: print('  nothing to merge')
    return done


if __name__ == '__main__':
    finding.command(check)
