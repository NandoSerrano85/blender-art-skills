"""Find what turns a cel-shaded picture grey, jagged, faceted or unlit before it is rendered.

    import cel_check
    notes = cel_check.check()                 # [] when the scene is ready; each note names the fault and the cure
    cel_check.tones('picture.png')            # after rendering: how many flat tones the picture really has, and how much is in between
    cel_check.leaving()                       # before a .glb or .fbx: what of the look the file will not hold

What each fault looks like in the picture is in references/pitfalls.md.
"""
import math
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'cel_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector


def _toon(mat):
    """Is this one of the kit's toon materials (lit by the light empty through drivers)?"""
    nt = mat.node_tree if mat else None
    return bool(nt and nt.animation_data and nt.animation_data.drivers)


def _curved_but_flat(me):
    if len(me.polygons) < 60 or sum(p.use_smooth for p in me.polygons) > 0.5 * len(me.polygons): return False
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me); a = sorted(e.calc_face_angle(0) for e in bm.edges if len(e.link_faces) == 2); bm.free()
    return bool(a) and math.radians(1) < a[len(a) // 2] < math.radians(30)


def check(objs=None, quiet=False):
    sc = bpy.context.scene; notes = []; bpy.context.view_layer.update(); r, v = sc.render, sc.view_settings
    objs = list(objs) if objs else [o for o in sc.objects if o.type == 'MESH' and not o.hide_render]
    mats = {s.material for o in objs for s in o.material_slots if s.material}
    toon = [m for m in mats if _toon(m)]
    if v.view_transform != 'Standard': notes.append(f'the view transform is {v.view_transform}: it greys and shifts every flat colour, so #e2574c on the palette is not #e2574c in the picture. Use Standard (toon.setup does)')
    if v.look not in ('None', ''): notes.append(f'the look "{v.look}" changes contrast after the colours were chosen: set it to None')
    if abs(v.exposure) > 0.01 or abs(v.gamma - 1) > 0.01: notes.append(f'exposure {v.exposure:+.2f}, gamma {v.gamma:.2f}: flat colours only come out as chosen at exposure 0 and gamma 1')
    casting = [m.name for m in toon if any(n.bl_idname == 'ShaderNodeShaderToRGB' for n in m.node_tree.nodes)]
    if casting and r.engine == 'CYCLES': notes.append(f'{", ".join(casting[:4])} receive cast shadows, which only Eevee can do: in Cycles they render black. Render with Eevee, or make them without cast=True')
    suns = [o for o in sc.objects if o.type == 'LIGHT' and o.data.type == 'SUN' and not o.hide_render and o.data.energy > 0]
    if casting and not suns: notes.append(f'{", ".join(casting[:4])} wait for a cast shadow but there is no sun: they come out all in shadow. Call toon.light(direction, cast=True)')
    if casting and len(suns) > 1: notes.append(f'{len(suns)} suns light the cast-shadow materials: shadows double up. Keep the one that toon.light made')
    for m in toon:
        bad = [d for d in m.node_tree.animation_data.drivers if not d.is_valid or any(t.id is None for var in d.driver.variables for t in var.targets)]
        if bad: notes.append(f'{m.name} has lost its light: the empty it reads was deleted or renamed, so the whole object is one tone. Call toon.light(...) again, then remake the material')
    if r.engine != 'CYCLES' and hasattr(sc, 'eevee') and sc.eevee.taa_render_samples < 8: notes.append(f'{sc.eevee.taa_render_samples} samples: lines and tone edges come out jagged. Use 16 or more, or supersample=2 in toon.setup')
    if r.film_transparent and r.image_settings.color_mode != 'RGBA': notes.append('the background is transparent but the file keeps no alpha: set the colour mode to RGBA (toon.setup(transparent=True) does)')
    if r.resolution_percentage < 100 and any(o.modifiers.get('ink') for o in objs): notes.append(f'the render is at {r.resolution_percentage} %: outlines were measured for the full size and come out {r.resolution_percentage} % as wide in pixels')
    cam = sc.camera
    for o in objs:
        me = o.data
        if any(_toon(s.material) for s in o.material_slots) and _curved_but_flat(me): notes.append(f'{o.name} is flat shaded: every face takes its own tone and the shadow edge turns into steps. Shade it smooth (by angle), then round_normals for faces and hair')
        ink = o.modifiers.get('ink')
        if not ink: continue
        s = o.matrix_world.to_scale(); big = max(abs(x) for x in s); small = min(abs(x) for x in s)
        if big / max(small, 1e-9) > 1.05: notes.append(f'{o.name} is scaled unevenly ({s.x:.2g}, {s.y:.2g}, {s.z:.2g}): its outline is thicker along one axis. Apply the scale, then add the line')
        if cam:
            import toon as t
            one = t.px(1, o, cam) * 100 / max(r.resolution_percentage, 1); wide = abs(ink.thickness) * big / max(one, 1e-12)
            if wide > 9: notes.append(f'{o.name}: the outline is about {wide:.0f} pixels wide, a sticker edge. 2 to 4 pixels at 1080 lines reads as drawn: take the width from toon.px(3, object)')
            elif wide < 0.6: notes.append(f'{o.name}: the outline is about {wide:.1f} pixels wide and will flicker or vanish. Take the width from toon.px(2.5, object)')
        after = [m.type for m in list(o.modifiers)[list(o.modifiers).index(ink) + 1:]]
        if any(k in after for k in ('ARMATURE', 'MIRROR')): notes.append(f'{o.name}: the outline comes before {", ".join(a.lower() for a in after)} in the stack. Add the line last, so it is grown from the final shape')
    if not quiet: [print('  -', n) for n in notes] or print('The cel scene is ready to render.')
    return notes


def leaving(objs=None, quiet=False):
    """What of a cel look an exported .glb or .fbx will not hold. The file carries the mesh, the skin, the shape keys and the clips; the look
    is worked out inside Blender. Returns notes, [] when nothing made with this kit is on the objects. Each note says what arrives instead
    and what to do: rebuild the look in the engine from the colours named, or show the piece as rendered frames. Never bake a toon material."""
    sc = bpy.context.scene; notes = []
    objs = list(objs) if objs else [o for o in sc.objects if o.type == 'MESH' and not o.hide_render]
    mats = sorted({s.material for o in objs for s in o.material_slots if s.material}, key=lambda m: m.name)
    for m in mats:
        if not _toon(m): continue
        c = m.get('cel'); c = dict(c) if c is not None else {}
        said = f' (base {c["base"]}, shadow {c["shadow"]})' if isinstance(c.get('base'), str) and isinstance(c.get('shadow'), str) else ''
        notes.append(f'{m.name}: the file holds none of its tones. They are worked out from the light inside Blender, and what arrives is plain white and glowing. Rebuild the look in the engine from its colours{said}, or show rendered frames. Do not bake it: that paints one moment of the light into the picture')
    flat = [m.name for m in mats if not _toon(m) and m.node_tree and [n.type for n in m.node_tree.nodes if n.type != 'OUTPUT_MATERIAL'] == ['EMISSION'] and abs(m.node_tree.nodes[[n.type for n in m.node_tree.nodes].index('EMISSION')].inputs['Strength'].default_value - 1) < 1e-6]
    if flat: notes.append(f'{", ".join(flat[:4])}: a flat colour arrives as a glow on a black, shiny base, not as an unlit material. Mark it unlit in the engine, or highlights slide over it')
    for o in objs:
        if not o.modifiers.get('ink'): continue
        keys = bool(o.data.shape_keys and len(o.data.shape_keys.key_blocks) > 1)
        notes.append(f'{o.name}: its outline is a modifier, so it is not in the file' + (', and applying modifiers on export to write it throws the shape keys away' if keys else ' unless modifiers are applied on export') + '. toon.ink_mesh(obj, width) makes the line a mesh of its own that is exported' + (', shape keys and all' if keys else '') + '; there it is a one-sided dark shell, a line only where the engine hides back faces')
    if any(o.type == 'LIGHT' and o.data.type == 'AREA' and not o.hide_render for o in sc.objects): notes.append('area lights are not written to a .glb; a sun, a point or a spot light is, when lights are exported')
    if not quiet: [print('  -', n) for n in notes] or print('Nothing made with the cel kit is on these objects.')
    return notes


def tones(path, mask=None, quiet=False):
    """Count the flat tones in a rendered picture. Returns {'tones': [(hex, share)], 'between': share of pixels that belong to no flat tone,
    'notes'}. A cel picture is a few flat tones with thin edges between them: when 'between' passes about a sixth, it has turned into soft 3D."""
    import numpy as np
    img = bpy.data.images.load(path); img.colorspace_settings.name = 'Non-Color'      # the numbers as saved, which are the colours as chosen
    w, h = img.size; a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img)
    a = a.reshape(h, w, 4); keep = a[..., 3] > 0.99 if mask is None else mask
    c = np.round(np.clip(a[..., :3][keep], 0, 1) * 255).astype(np.int32); n = max(len(c), 1); left = np.ones(len(c), bool); hexes = []
    for _ in range(40):                                     # take the commonest colour and everything within a dither step of it, again and again
        if not left.any(): break
        keys = (c[left, 0] << 16) | (c[left, 1] << 8) | c[left, 2]; vals, counts = np.unique(keys, return_counts=True); k = int(vals[counts.argmax()])
        centre = np.array([(k >> 16) & 255, (k >> 8) & 255, k & 255]); near = left & (np.abs(c - centre).max(1) <= 2)
        if near.sum() / n < 0.02: break
        hexes.append((centre, float(near.sum() / n))); left &= ~near
    # A flat tone stands alone. A soft gradient saved with 8 bits falls into bands a few levels apart, each of them common enough to pass for
    # a tone: so a colour with a neighbour of comparable size within 8 levels is a band in a gradient, and counts as in between.
    band = [any(j != i and np.abs(ci - cj).max() <= 8 and sj >= si / 2 for j, (cj, sj) in enumerate(hexes)) for i, (ci, si) in enumerate(hexes)]
    between = float(left.sum() / n) + sum(s for (c_, s), b in zip(hexes, band) if b)
    hexes = [('#%02x%02x%02x' % tuple(c_), s) for (c_, s), b in zip(hexes, band) if not b]; flat = hexes; notes = []
    if between > 0.15: notes.append(f'{between:.0%} of the picture lies between the flat tones: it reads as soft 3D, not as a drawing. Lower soft= in toon(), check the view transform is Standard, and remove ordinary lights and bloom')
    if len(flat) > 12: notes.append(f'{len(flat)} separate flat tones: too many to read as designed. Two tones a material and a small palette look drawn')
    if not quiet: print(f'{len(flat)} flat tones, {between:.0%} in between'); [print('  -', x) for x in notes]
    return {'tones': hexes, 'between': between, 'notes': notes}


if __name__ == '__main__':
    check()
