"""What a material keeps when it leaves Blender in a .glb or .fbx, told from both ends: from the material before the export, and from
the file after it. One detector serves every check that reports on this, so their reports cannot drift apart.

    import leaving
    leaving.drawn(material)            # 'toon', 'ink', 'unlit', 'glow', 'mixed', or None for a material the renderer shades
    leaving.note(material)             # what the file will hold of it, in a sentence; None when it arrives as it looks
    leaving.arrives(gltf_material)     # the same question asked of the file: 'pictures', 'colour', 'unlit', 'glow', 'white glow', 'blank'
    leaving.EXPECT['toon']             # how a material of each kind arrives; tests export one of each and compare

The same file sits in blender-cel-shading (the source), blender-textures and blender-character-animation, because each skill is installed by
itself and must hold what it imports. Edit the source, then run `python tools/package.py sync`; packaging refuses copies that differ, and
tests/test_static.py fails on them. Plain Python: it reads what it is given and needs no Blender, so the file side works anywhere
(finding.py, which it takes the three severities from, imports Blender only if it is there).

Nothing here guesses what a material was meant to be. A kind is decided by how the nodes are wired, because that is what the exporter reads.

What is read, walking back from the output (each row is exported in tests/test_cel.py and compared with the file):
    which output          the active Material Output, as the exporter does; a second output is not looked at
    reroutes              passed through
    node groups           entered through the socket that is used, to any depth; a wrapper around one node counts as that node
    muted nodes           passed through to what feeds them: a muted Shader to RGB makes no cel material
    unlinked nodes        not seen: only what reaches the output counts
    Shader to RGB         makes 'toon', whatever follows it (ramp, comparison, mix, group)
    a surface shader      that reaches the output without going through Shader to RGB makes the material None (the renderer shades it),
                          or 'mixed' when a cel branch reaches the output beside it
What is not read: the values on sockets other than the strength quoted in a note, drivers and keyframes on them (a file holds the value at
the moment of export), whether a picture is packed or on disk (both are written the same), and a picture with no pixels (material_check
reports that one; the file is written without it and the surface arrives blank).
"""
import finding

LUX_PER_WATT = 683                                          # Blender gives a sun in W/m2, glTF wants lux: the exporter multiplies by this

# how a material of each kind arrives in a .glb written by Blender 5.0 and 5.3 (measured; tests/test_cel.py exports one of each)
EXPECT = {'toon': ('white glow', 'unlit', 'pictures'),      # the kit's toon is a white glow; a hand-made one that ends in a colour is white and unlit;
                                                            # a picture mixed into the tones is written as the glow's picture, with no tones over it
          'ink': ('glow',),
          'unlit': ('unlit',),
          'mixed': ('colour', 'pictures'),                  # the surface, with the cel branch laid over it as a white glow
          'glow': ('glow', 'white glow')}                   # a white light of strength 1 cannot be told from a lost toon material in the file


SURFACE = {'SUBSURFACE_SCATTERING', 'PRINCIPLED_VOLUME'}      # with every BSDF_* but the transparent one: shaders the renderer lights


def _walk(sock, seen, through, stack=()):
    """Collect every node that feeds a socket, however far back. Reroutes and muted nodes are passed through; a group is entered by the
    socket in use and left again by its inputs (stack: the group nodes we are inside). through=False stops at a Shader to RGB node, so what
    is left is what reaches the output still as a shader."""
    for l in sock.links:
        n = l.from_node
        if n.type == 'GROUP':
            tree = getattr(n, 'node_tree', None)
            out = next((g for g in tree.nodes if g.type == 'GROUP_OUTPUT' and getattr(g, 'is_active_output', True)), None) if tree else None
            inner = next((i for i in out.inputs if i.identifier == l.from_socket.identifier), None) if out else None
            if inner is not None: _walk(inner, seen, through, stack + (n,))
            continue
        if n.type == 'GROUP_INPUT':
            outer = next((i for i in stack[-1].inputs if i.identifier == l.from_socket.identifier), None) if stack else None
            if outer is not None: _walk(outer, seen, through, stack[:-1])
            continue
        if n.type != 'REROUTE' and not getattr(n, 'mute', False):
            key = (id(n),) + tuple(id(g) for g in stack)
            if key in seen: continue
            seen[key] = n
            if n.type == 'SHADERTORGB' and not through: continue
        for i in n.inputs: _walk(i, seen, through, stack)
    return list(seen.values())


def _graph(mat, through=True):
    """The nodes that reach the surface of the active output."""
    nt = getattr(mat, 'node_tree', None)
    outs = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.inputs['Surface'].links] if nt else []
    out = next((n for n in outs if getattr(n, 'is_active_output', False)), outs[0] if outs else None)
    return _walk(out.inputs['Surface'], {}, through) if out else []


def drawn(mat):
    """Is this a material that Blender works out and draws flat, instead of one the renderer shades?
    'toon': its tones come from the light's direction, by Shader to RGB (whatever follows it: a ramp, a comparison, a mix, a group) or by
            the surface normal (or a normal map) fed into a glow.
    'ink': an outline shell, shown only from behind.
    'unlit': one colour wired to the output through a Background node or straight in. A file marks it unlit and keeps the colour.
    'glow': one colour through an Emission node. A file keeps it as emission.
    'mixed': a surface the renderer shades, with a cel branch mixed or added in. A file keeps the surface and adds the branch as a white glow.
    None: anything else with a surface shader that is not turned into a colour. Procedural and picture materials are None."""
    back = _graph(mat)
    if not back: return None
    kinds = {n.type for n in back}
    lit = [n for n in _graph(mat, through=False) if (n.type.startswith('BSDF') or n.type in SURFACE) and n.type != 'BSDF_TRANSPARENT']
    if lit: return 'mixed' if 'SHADERTORGB' in kinds else None          # something is shaded by the renderer
    if any(n.type == 'MIX_SHADER' and any(l.from_socket.name == 'Backfacing' for l in n.inputs[0].links) for n in back): return 'ink'
    if 'SHADERTORGB' in kinds: return 'toon'
    em = [n for n in back if n.type == 'EMISSION']
    if any(e.inputs['Color'].links for e in em) and kinds & {'NEW_GEOMETRY', 'NORMAL_MAP'}: return 'toon'   # a normal map may stand for the normal
    if len(back) == 1 and back[0].type in {'BACKGROUND', 'RGB'}: return 'unlit'
    if len(back) == 1 and em: return 'glow'
    return None


def pictures(mat):
    """Names of the pictures a material reads on its way to the output."""
    return sorted({n.image.name for n in _graph(mat) if n.type == 'TEX_IMAGE' and getattr(n, 'image', None)})


def colours(mat):
    """The colours a toon material of the kit was made with, as text for a note; '' when it was not made by the kit."""
    c = mat.get('cel') if hasattr(mat, 'get') else None
    c = dict(c) if c is not None else {}
    named = [f'{k} {c[k]}' for k in ('base', 'shadow', 'deep', 'rim', 'band', 'fade') if isinstance(c.get(k), str) and c[k]]
    return ', '.join(named)


def note(mat):
    """What an exported file will hold of this material, when that is not what it looks like in Blender. None otherwise."""
    kind = drawn(mat)
    if kind == 'toon':
        said, pics = colours(mat), pictures(mat); c = mat.get('cel') if hasattr(mat, 'get') else None
        frm = f'from its colours ({said})' if said and not pics else 'from its colours'
        if pics: frm += f' and its pictures ({", ".join(pics[:4])}; the file holds a picture only where the exporter can follow it to a surface or a glow, and never the tones laid over it)'
        also = ''
        maps = sorted({l.from_node.image.name for n in _graph(mat) if n.type == 'NORMAL_MAP' for l in n.inputs['Color'].links if getattr(l.from_node, 'image', None)})
        if maps:
            also += (f'. Its normal map ({", ".join(maps[:2])}) moves the shadow edge in Blender only: a .glb holds it only when there is no painted picture, in the glow\'s place and not '
                     'as a normal map; an .fbx does not hold it; a .usd holds it only for a material made with cast=True. A normal mask is in none of them as a mask. Ship both pictures beside the file')
        if c is not None and 'rim_from' in c: also += '. Its aimed rim (rim_from) is in no file: neither the direction nor the rim'
        return finding.should('a cel material: its tones are worked out from the light inside Blender, so a .glb or .fbx holds none of them and it arrives plain white '
                f'(as a glow, or unlit). Do not bake it: that paints one moment of the light into the picture. Rebuild the look in the engine {frm}, or show the piece as rendered frames{also}')
    if kind == 'ink':
        return finding.should('an ink line material: it shows only from behind, on a shell turned inside out. A shell made by the ink() modifier is not in a .glb unless every modifier is applied, '
                'which throws shape keys away: toon.ink_mesh puts the shell in the mesh itself. In the file it is a one-sided dark shell, a line only where the engine hides back faces')
    if kind == 'mixed':
        return finding.should('a surface with a cel branch mixed in: the file keeps the surface, and writes the cel branch as a plain white glow over it, which washes the colour out '
                'in an engine. Its tones are worked out from the light inside Blender and are not in the file. Leave the cel branch out for the export, or rebuild it in the engine')
    if kind == 'unlit':
        b = _graph(mat)[0]; s = b.inputs['Strength'] if b.type == 'BACKGROUND' else None
        if s is not None and (s.links or abs(s.default_value - 1) > 1e-6):
            return finding.should(f'a flat colour at {"a wired strength" if s.links else f"strength {s.default_value:g}"}: the file marks it unlit and keeps the colour, and no file holds the strength, '
                    'so it arrives as it looks at strength 1. Put the brightness in the colour, or use toon.flat(..., light=True) for something that should shine')
        return None
    if kind == 'glow':
        e = _graph(mat)[0]; s = e.inputs['Strength']; strength = 'a wired strength' if s.links else f'strength {s.default_value:g}'
        return finding.note(f'one colour through an Emission node ({strength}): the file keeps it as emission on a black, shiny base, which an engine blooms and exposes like a lamp. '
                'Right for a light. For a flat drawn colour use toon.flat, which the file marks unlit')
    return None


def carried(objects):
    """A note for meshes that carry_shade wrote on: an exporter left to itself puts their shade where an engine does not look, and a white colour
    where it does."""
    names = sorted(o.name for o in objects if o.type == 'MESH' and o.data.get('cel_carried') in o.data.color_attributes.keys())
    if not names: return []
    where = next(o.data['cel_carried'] for o in objects if o.name == names[0])
    return finding.about([finding.should(f'{", ".join(names[:4])}{f" and {len(names) - 4} more" if len(names) > 4 else ""}: its shade is in the colour attribute {where!r}, and an engine reads the first colour of the file, COLOR_0. A default .glb holds a white one there, which reads as shade all over',
                           "Export a .glb with Blender's own call: export_vertex_color='NAME', export_vertex_color_name as above, export_all_vertex_colors=False. For an .fbx give colors_type='LINEAR'")], '', 'leaving.carried')


def arrives(m):
    """How one material of a glTF file (its dictionary) will look to whatever opens the file."""
    pbr = m.get('pbrMetallicRoughness', {}); base = pbr.get('baseColorFactor', [1, 1, 1, 1])[:3]; glow = m.get('emissiveFactor', [0, 0, 0]); ext = m.get('extensions', {})
    if any(k in m for k in ('normalTexture', 'emissiveTexture', 'occlusionTexture')) or any(k in pbr for k in ('baseColorTexture', 'metallicRoughnessTexture')): return 'pictures'
    if 'KHR_materials_unlit' in ext: return 'unlit'
    if max(base) < 1e-3 and max(glow) > 1e-3: return 'white glow' if min(glow) > 0.999 and 'KHR_materials_emissive_strength' not in ext else 'glow'
    if min(base) > 0.999 and not any(glow): return 'blank'
    return 'colour'


def no_uv(m, attributes):
    """Does a glTF material point a picture at a UV map its mesh part does not have? attributes: the part's attribute names.
    For a picture on a mesh with no UV map Blender 5.3 writes texture coordinate set -1, and 5.0 writes set 0 with no TEXCOORD_0: both are invalid."""
    refs = [m.get(k) for k in ('normalTexture', 'emissiveTexture', 'occlusionTexture')] + [m.get('pbrMetallicRoughness', {}).get(k) for k in ('baseColorTexture', 'metallicRoughnessTexture')]
    return any(r is not None and (r.get('texCoord', 0) < 0 or f'TEXCOORD_{r.get("texCoord", 0)}' not in attributes) for r in refs)


def file_notes(materials, required=(), lights=(), unmapped=()):
    """Notes on what a file holds. materials: {name: arrives(...)}; required: its extensionsRequired; lights: [light(...)];
    unmapped: names of materials for which no_uv is true."""
    N = []
    if unmapped: N.append(finding.must(f'{", ".join(list(unmapped)[:4])} has a picture and its mesh has no UV map for it: the file is not valid glTF, and a strict reader refuses it', 'Unwrap the mesh before the export'))
    white = [n for n, k in materials.items() if k == 'white glow']; blank = [n for n, k in materials.items() if k == 'blank']
    if white: N.append(finding.should(f'{", ".join(white[:4])} arrives as a plain white glow. If it was a cel material, that is all a file holds of one: its tones are worked out from the light inside Blender. '
                       'Rebuild the look in the engine from its colours, or show rendered frames. Do not bake it. (A white light of strength 1 looks the same in the file, and is fine.)'))
    if blank: N.append(finding.must(f'{", ".join(blank[:4])} arrives plain white with no pictures. That is all a file holds of a material built from procedural nodes', 'bake it to pictures before export (uv_bake.bake_set)'))
    if required: N.append(finding.should(f'the file requires {", ".join(required)}: a viewer or engine without it refuses the whole file', 'Export without it (a compression, or the lights) unless the target is known to read it'))
    suns = [l['intensity'] for l in lights if l['type'] == 'directional']
    if suns: N.append(light_note(max(suns)))
    return finding.about(N, '', 'leaving.file_notes')


def light(kind, intensity):
    """One light of a glTF file with its units spelled out. A sun (directional) is in lux, and also given back in Blender's own unit:
    {'type', 'intensity', 'unit': 'lux', 'w_per_m2': intensity / 683, 'lm_per_w': 683}. A point or spot light is in candela."""
    d = {'type': kind, 'intensity': intensity, 'unit': 'lux' if kind == 'directional' else 'candela'}
    if kind == 'directional': d.update(w_per_m2=intensity / LUX_PER_WATT, lm_per_w=LUX_PER_WATT)
    return d


def light_note(lux):
    """One sentence on a sun in the file: its number is a change of unit, not a fault."""
    return finding.note(f'a sun is in the file at {lux:,.0f} lux, which is {lux / LUX_PER_WATT:g} W/m2 in Blender times {LUX_PER_WATT} lm/W: the exporter changes the unit, and the light is no stronger than it was. '
            'A viewer with no exposure control shows it burnt out. Light the scene in the engine, or leave lights out of the export (they are left out unless asked for)')
