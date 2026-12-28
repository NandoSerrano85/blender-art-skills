"""Find the material and texture faults that make a render look waxy, lilac, pink, plastic or lit from the wrong side.

    blender -b scene.blend -P material_check.py        (or)        import material_check; material_check.check(objs)

    rows = material_check.check(objs)                   # [(material or object name, [notes])]
    material_check.check(objs, export=True)             # also what a game engine or glTF cannot read
    material_check.check(objs, strict=True)             # also surfaces with nothing varying, which read as plastic

It reads the node setup and the picture settings; it does not render. A material built by pbr.material or procedural.py passes. What each
fault looks like is in references/pitfalls.md.
"""
import os, re
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'material_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')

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


def _feeds(sock, seen=None):
    """Every node that feeds a socket, however far back."""
    seen = seen if seen is not None else {}
    for l in sock.links:
        n = l.from_node
        if n.name in seen: continue
        seen[n.name] = n
        for i in n.inputs: _feeds(i, seen)
    return list(seen.values())


def drawn(mat):
    """Is this a material that is worked out in Blender and drawn flat, as the cel-shading kit makes them? 'toon': tones from the light's
    direction; 'ink': an outline shell that shows only from behind; 'flat': one colour with no shading; None: an ordinary material.
    None of the three is carried by a .glb or .fbx as it looks, and none must be baked."""
    nt = getattr(mat, 'node_tree', None)
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.inputs['Surface'].links), None) if nt else None
    if not out: return None
    back = _feeds(out.inputs['Surface']); kinds = {n.type for n in back}
    lit = [n for n in back if (n.type.startswith('BSDF') and n.type != 'BSDF_TRANSPARENT') and not any(l.to_node.type == 'SHADERTORGB' for l in n.outputs[0].links)]
    em = [n for n in back if n.type == 'EMISSION']
    if lit: return None                                     # something is shaded by the renderer: not ours
    if 'SHADERTORGB' in kinds: return 'toon'                # shading turned into a colour and cut into steps, glow or no glow
    if not em: return None
    if any(n.type == 'MIX_SHADER' and any(l.from_socket.name == 'Backfacing' for l in n.inputs[0].links) for n in back): return 'ink'
    if any(e.inputs['Color'].links for e in em): return 'toon' if 'NEW_GEOMETRY' in kinds else None
    return 'flat' if len(back) == 1 and not em[0].inputs['Strength'].links and abs(em[0].inputs['Strength'].default_value - 1) < 1e-6 else None      # brighter than 1 is a lamp, and a lamp is meant to glow


def material_notes(mat, export=False, strict=False):
    notes = []
    nt = mat.node_tree if getattr(mat, 'node_tree', None) else None
    if not nt or not nt.nodes: return ['no nodes: the material is a plain grey']
    outs = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.inputs['Surface'].links]
    if not outs: return ['nothing is connected to the material output: it renders black']
    for n in nt.nodes:
        if n.type != 'TEX_IMAGE' or not any(o.links for o in n.outputs): continue
        img = n.image
        if img is None: notes.append(f'picture node "{n.name}" has no picture: it renders pink'); continue
        path = bpy.path.abspath(img.filepath) if img.filepath else ''
        if img.source == 'FILE' and not img.packed_file and (not path or not os.path.exists(path)) and not img.has_data:
            notes.append(f'{img.name}: the file is missing, it renders pink. Give the path again, or pack the pictures into the .blend'); continue
        to = _reaches(n.outputs['Color']) | (_reaches(n.outputs['Alpha']) if 'Alpha' in n.outputs else set())
        uses = {k for k, _ in to}; name = kind_of(img.filepath or img.name) or kind_of(img.name); data = img.colorspace_settings.is_data
        wants_data = name in {'data', 'normal', 'normal_dx'} if name else bool(uses & {'data', 'normal', 'normal map'})
        looks_normal = name in {'normal', 'normal_dx'} or (name is None and _lilac(img))
        if looks_normal and any(k == 'colour' for k, _ in to):
            notes.append(f'{img.name}: a normal map is plugged into a colour input, so the surface turns lilac. It goes through a Normal Map node into Normal'); continue
        if wants_data and not data and uses:
            what = 'normal map' if looks_normal else 'data map (roughness, metal, height, occlusion)'
            notes.append(f'{img.name}: a {what} read as {img.colorspace_settings.name}. Set it to Non-Color, or the surface looks waxy and the light falls wrongly')
        elif not wants_data and data and uses == {'colour'}:
            notes.append(f'{img.name}: a colour map read as Non-Color. Set it to sRGB, or the colours come out pale and washed')
        if name == 'normal_dx' and any(l.to_node.type == 'NORMAL_MAP' and getattr(l.to_node, 'convention', '') != 'DIRECTX' for l in n.outputs['Color'].links):
            notes.append(f'{img.name}: a DirectX normal map used as it is. Blender expects OpenGL: flip its green channel (from 5.1 the Normal Map node can be set to DirectX instead), or dents look like bumps')
        px = _sample(img) if uses else None
        if px is not None and not looks_normal:
            top = px[:, :3].max(1)
            if ('colour', 'Base Color') in to and not wants_data:
                if float((top < 30 / 255).mean()) > 0.5: notes.append(f'{img.name}: more than half of this colour map is darker than 30 of 255. Nothing real is that black (charcoal is about 40): it swallows the light')
                elif float((px[:, :3].min(1) > 243 / 255).mean()) > 0.5: notes.append(f'{img.name}: more than half of this colour map is brighter than 243 of 255. Nothing real is that white (snow is about 237): it burns out')
            if ('data', 'Metallic') in to and uses <= {'data'} and float(((px[:, 0] > 0.15) & (px[:, 0] < 0.85)).mean()) > 0.3:
                notes.append(f'{img.name}: a third or more of this metal map is grey. A point is metal (white) or not (black); grey belongs only to thin edges between the two')
        if export and (n.projection != 'FLAT' or any(l.from_socket.name in {'Object', 'Generated', 'Camera', 'Window'} for l in n.inputs['Vector'].links) or any(l.from_socket.name in {'Object', 'Generated'} for m_ in nt.nodes if m_.type == 'MAPPING' and any(k.to_node == n for k in m_.outputs[0].links) for l in m_.inputs['Vector'].links)):
            notes.append(f'{img.name} is placed by box projection or object coordinates, which only Blender understands. Unwrap and bake it (uv_bake.bake_set) before export')
        if max(img.size) > 4096: notes.append(f'{img.name} is {img.size[0]} x {img.size[1]}: 4K is enough for a close-up, the rest only fills memory')
        if export and (img.is_dirty or (not img.filepath and not img.packed_file)): notes.append(f'{img.name} was never saved to a file: it is lost when Blender closes and cannot be exported')
    for n in nt.nodes:
        if 'Normal' in n.inputs and (n.type.startswith('BSDF') or n.type == 'BUMP'):
            for t in _back(n.inputs['Normal'], {'NORMAL_MAP', 'BUMP', 'DISPLACEMENT', 'VECTOR_DISPLACEMENT'}):
                notes.append(f'{t.image.name if t.image else t.name}: a picture goes straight into Normal. Put a Normal Map node between, with the picture as Non-Color')
    for n in nt.nodes:
        if n.type != 'BSDF_PRINCIPLED' or not n.outputs[0].links: continue
        base, metal, rough = n.inputs['Base Color'], n.inputs['Metallic'], n.inputs['Roughness']
        glassy = n.inputs['Transmission Weight'].default_value > 0.5 if 'Transmission Weight' in n.inputs else False
        if not base.links:
            c = _srgb(base.default_value); lum = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
            if not metal.links and metal.default_value > 0.9:
                if max(c) < 0.66: notes.append(f'metal with a dark base colour (brightest channel {max(c) * 255:.0f} of 255): on a metal the base colour is the colour of its reflection, 180 to 255. Iron is 192, gold 255, 228, 150. Darken it with roughness or dirt, not with the colour')
            elif not glassy:
                if min(c) > 243 / 255: notes.append(f'base colour is {min(c) * 255:.0f} of 255 in every channel: nothing real is pure white (fresh snow is about 237, paper 220). It burns out under any light')
                elif max(c) < 30 / 255: notes.append(f'base colour is {max(c) * 255:.0f} of 255 at its brightest: nothing real is pure black (charcoal is about 40, a tyre 42). It swallows the light and hides the form')
        if not metal.links and 0.1 < metal.default_value < 0.9:
            notes.append(f'metallic is {metal.default_value:.2f}: a surface is metal (1) or it is not (0). Values between are only right inside a mask, where rust or paint meets bare metal')
        if strict and not base.links and not rough.links and not n.inputs['Normal'].links and not glassy:
            notes.append('one flat colour, one roughness, no relief: this is what reads as plastic. Vary the roughness first (stylised work excepted)')
    kind = drawn(mat) if export else None
    if kind == 'toon':
        c = mat.get('cel'); c = dict(c) if c is not None else {}
        said = f' (base {c["base"]}, shadow {c["shadow"]})' if c.get('base') and c.get('shadow') else ''
        notes.append(f'a cel material: its tones are worked out from the light inside Blender, so a .glb or .fbx holds none of them and it arrives plain white (as a glow, or unlit). Do not bake it: that paints one moment of the light into the picture. Rebuild the look in the engine from its colours{said}, or show the piece as rendered frames')
    elif kind == 'ink':
        notes.append('an ink line material: it shows only from behind, on a shell turned inside out. A shell made by the ink() modifier is not in a .glb at all unless every modifier is applied, which throws shape keys away: toon.ink_mesh makes one that is in the file. There it is a one-sided dark shell, a line only where the engine hides back faces')
    elif kind == 'flat':
        notes.append('a flat colour made as a glow: it arrives in a .glb as that glow on a black, shiny base, not as an unlit material. Mark it unlit in the engine, or highlights slide over it')
    elif export:
        live = {l.from_node.name for l in nt.links}
        proc = sorted({n.type for n in nt.nodes if n.type in PROCEDURAL and n.name in live})
        if proc: notes.append(f'built from procedural nodes ({", ".join(proc).lower()}): a game engine, glTF or FBX cannot read them. Bake to pictures first (uv_bake.bake_set)')
    return notes


def check(objects=None, quiet=False, export=False, strict=False):
    """Every material on the objects (default: the scene), and whether each object has the UVs its materials ask for."""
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
                            own.append(f'{m.name} places {n.image.name} by UVs, but the object has none: unwrap it (uv_bake.unwrap) or use box mapping'); break
        if own: rows.append((o.name, own))
    if not quiet:
        for name, notes in rows:
            if notes: print(f'  {name}'); [print('     -', n) for n in notes]
        print(f'{sum(1 for r in rows if not r[1])} of {len(rows)} materials are clean')
    return rows


if __name__ == '__main__':
    check()
