"""What a material keeps when it leaves Blender in a .glb or .fbx, told from both ends: from the material before the export, and from
the file after it. One detector serves every check that reports on this, so their reports cannot drift apart.

    import leaving
    leaving.drawn(material)            # 'toon', 'ink', 'unlit', 'glow', or None for a material the renderer shades
    leaving.note(material)             # what the file will hold of it, in a sentence; None when it arrives as it looks
    leaving.arrives(gltf_material)     # the same question asked of the file: 'pictures', 'colour', 'unlit', 'glow', 'white glow', 'blank'
    leaving.EXPECT['toon']             # how a material of each kind arrives; tests export one of each and compare

The same file sits in blender-cel-shading, blender-textures and blender-character-animation, and tests/test_static.py keeps the copies
word for word the same. Plain Python: it reads what it is given and needs no Blender, so the file side works anywhere.

Nothing here guesses what a material was meant to be. A kind is decided by how the nodes are wired, because that is what the exporter reads.
"""
LUX_PER_WATT = 683                                          # Blender gives a sun in W/m2, glTF wants lux: the exporter multiplies by this

# how a material of each kind arrives in a .glb written by Blender 5.0 and 5.3 (measured; tests/test_cel.py exports one of each)
EXPECT = {'toon': ('white glow', 'unlit', 'pictures'),      # the kit's toon is a white glow; a hand-made one that ends in a colour is white and unlit;
                                                            # a picture mixed into the tones is written as the glow's picture, with no tones over it
          'ink': ('glow',),
          'unlit': ('unlit',),
          'glow': ('glow', 'white glow')}                   # a white light of strength 1 cannot be told from a lost toon material in the file


def _feeds(sock, seen=None):
    """Every node that feeds a socket, however far back, and every node inside the groups on the way."""
    seen = seen if seen is not None else {}
    for l in sock.links:
        n = l.from_node
        if id(n) in seen: continue
        seen[id(n)] = n
        if n.type == 'GROUP' and getattr(n, 'node_tree', None): _inside(n.node_tree, seen)
        for i in n.inputs: _feeds(i, seen)
    return list(seen.values())


def _inside(tree, seen):
    for n in tree.nodes:
        if id(n) in seen: continue
        seen[id(n)] = n
        if n.type == 'GROUP' and getattr(n, 'node_tree', None): _inside(n.node_tree, seen)


def _graph(mat):
    nt = getattr(mat, 'node_tree', None)
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.inputs['Surface'].links), None) if nt else None
    return _feeds(out.inputs['Surface']) if out else []


def drawn(mat):
    """Is this a material that Blender works out and draws flat, instead of one the renderer shades?
    'toon': its tones come from the light's direction, by Shader to RGB (whatever follows it: a ramp, a comparison, a mix, a group) or by
            the surface normal fed into a glow.
    'ink': an outline shell, shown only from behind.
    'unlit': one colour wired to the output through a Background node or straight in. A file marks it unlit and keeps the colour.
    'glow': one colour through an Emission node. A file keeps it as emission.
    None: anything with a surface shader that is not turned into a colour. Procedural and picture materials are None."""
    back = _graph(mat)
    if not back: return None
    kinds = {n.type for n in back}
    lit = [n for n in back if (n.type.startswith('BSDF') or n.type in {'SUBSURFACE_SCATTERING', 'PRINCIPLED_VOLUME'}) and n.type != 'BSDF_TRANSPARENT'
           and not any(l.to_node.type == 'SHADERTORGB' for l in n.outputs[0].links)]
    if lit: return None                                     # something is shaded by the renderer
    if any(n.type == 'MIX_SHADER' and any(l.from_socket.name == 'Backfacing' for l in n.inputs[0].links) for n in back): return 'ink'
    if 'SHADERTORGB' in kinds: return 'toon'
    em = [n for n in back if n.type == 'EMISSION']
    if any(e.inputs['Color'].links for e in em) and 'NEW_GEOMETRY' in kinds: return 'toon'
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
        said, pics = colours(mat), pictures(mat)
        frm = f'from its colours ({said})' if said and not pics else 'from its colours'
        if pics: frm += f' and its pictures ({", ".join(pics[:4])}; the file holds a picture only where the exporter can follow it to a surface or a glow, and never the tones laid over it)'
        return ('a cel material: its tones are worked out from the light inside Blender, so a .glb or .fbx holds none of them and it arrives plain white '
                f'(as a glow, or unlit). Do not bake it: that paints one moment of the light into the picture. Rebuild the look in the engine {frm}, or show the piece as rendered frames')
    if kind == 'ink':
        return ('an ink line material: it shows only from behind, on a shell turned inside out. A shell made by the ink() modifier is not in a .glb unless every modifier is applied, '
                'which throws shape keys away: toon.ink_mesh puts the shell in the mesh itself. In the file it is a one-sided dark shell, a line only where the engine hides back faces')
    if kind == 'glow':
        e = _graph(mat)[0]; s = e.inputs['Strength']; strength = 'a wired strength' if s.links else f'strength {s.default_value:g}'
        return (f'one colour through an Emission node ({strength}): the file keeps it as emission on a black, shiny base, which an engine blooms and exposes like a lamp. '
                'Right for a light. For a flat drawn colour use toon.flat, which the file marks unlit')
    return None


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
    """Notes on what a file holds. materials: {name: arrives(...)}; required: its extensionsRequired; lights: [(type, intensity)];
    unmapped: names of materials for which no_uv is true."""
    N = []
    if unmapped: N.append(f'{", ".join(list(unmapped)[:4])} has a picture and its mesh has no UV map for it: the file is not valid glTF, and a strict reader refuses it. Unwrap the mesh before the export')
    white = [n for n, k in materials.items() if k == 'white glow']; blank = [n for n, k in materials.items() if k == 'blank']
    if white: N.append(f'{", ".join(white[:4])} arrives as a plain white glow. If it was a cel material, that is all a file holds of one: its tones are worked out from the light inside Blender. '
                       'Rebuild the look in the engine from its colours, or show rendered frames. Do not bake it. (A white light of strength 1 looks the same in the file, and is fine.)')
    if blank: N.append(f'{", ".join(blank[:4])} arrives plain white with no pictures. That is all a file holds of a material built from procedural nodes: bake it to pictures before export (uv_bake.bake_set)')
    if required: N.append(f'the file requires {", ".join(required)}: a viewer or engine without it refuses the whole file. Export without that compression unless the target is known to read it')
    suns = [i for k, i in lights if k == 'directional']
    if suns: N.append(light_note(max(suns)))
    return N


def light_note(lux):
    """One sentence on a sun in the file: its number is a change of unit, not a fault."""
    return (f'a sun is in the file at {lux:,.0f} lux, which is {lux / LUX_PER_WATT:g} W/m2 in Blender times {LUX_PER_WATT} lm/W: the exporter changes the unit, and the light is no stronger than it was. '
            'A viewer with no exposure control shows it burnt out. Light the scene in the engine, or leave lights out of the export (they are left out unless asked for)')
