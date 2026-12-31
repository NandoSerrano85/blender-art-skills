"""Find what will waste a render before it starts: a subject out of frame or out of focus, lights that do nothing or burn everything, settings
that give noise, a grey veil or the wrong file. Takes a second; a final render takes minutes.

    import shot_check
    notes = shot_check.check(subject_objects)          # [] when the shot is ready; each note names the fault and the cure
    shot_check.frame(subject_objects)                  # {'left','right','bottom','top','fill','behind'}: where the subject sits in the frame

Run it after the lights and camera are set and before the final render. What each fault looks like in the picture is in
references/pitfalls.md.
"""
import math, os, sys
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'shot_check.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
from mathutils import Vector
if __name__ == '__main__': sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # blender -P does not look beside the script
import finding
from finding import must, note, should


def _points(objs):
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); P = []
    for o in objs:
        if o.type != 'MESH': continue
        ev = o.evaluated_get(dg); me = ev.to_mesh(); step = max(1, len(me.vertices) // 4000)
        P += [o.matrix_world @ me.vertices[i].co for i in range(0, len(me.vertices), step)]; ev.to_mesh_clear()
    return P


def _subject(objs):
    sc = bpy.context.scene
    return list(objs) if objs else [o for o in sc.objects if o.type == 'MESH' and not o.hide_render and o.name not in ('sweep', 'ground', 'floor', 'backdrop')]


def frame(objs=None, cam=None):
    """Where the subject sits in the picture, as shares of the frame: left 0 and right 1 are the edges, values outside are cut off.
    fill: the share of the frame's width or height it takes, whichever is larger. behind: True when part of it is behind the camera."""
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene; cam = cam or sc.camera; bpy.context.view_layer.update()
    S = [world_to_camera_view(sc, cam, p) for p in _points(_subject(objs))]
    if not S: return None
    xs, ys = [s.x for s in S], [s.y for s in S]
    return {'left': min(xs), 'right': max(xs), 'bottom': min(ys), 'top': max(ys), 'fill': max(max(xs) - min(xs), max(ys) - min(ys)),
            'behind': any(s.z <= 0 for s in S), 'near': min(s.z for s in S), 'far': max(s.z for s in S)}


def _blocked(light, subject):
    """The name of the object that shades the whole subject from this light, or None when some of its light arrives."""
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); P = _points(subject); names = {o.name for o in subject}; hit_by = {}
    if not P: return None
    size = max((max(p[i] for p in P) - min(p[i] for p in P)) for i in range(3)) or 1.0
    for p in P[::max(1, len(P) // 60)]:
        if light.data.type == 'SUN': way, reach = light.matrix_world.to_3x3() @ Vector((0, 0, 1)), 1e6
        else: way = light.matrix_world.translation - p; reach = way.length
        way = way.normalized(); at = p + way * size * 1e-3
        for _ in range(8):                                  # walk through the subject's own far side: only something else counts as in the way
            ok, where, _, _, obj, _ = sc.ray_cast(dg, at, way, distance=max(reach - (at - p).length, 0))
            if not ok: return None
            if obj.name not in names: hit_by[obj.name] = hit_by.get(obj.name, 0) + 1; break
            at = where + way * size * 1e-3
    return max(hit_by, key=hit_by.get) if hit_by else None


def check(objs=None, final=False, quiet=False, json=None):
    """objs: the subject. Without it everything visible is taken for the subject, walls included, so what depends on where the subject is
    can only be a guess: a wall behind the camera is then a note, not a must fix.
    final=True: also what only matters for the finished picture (full size, enough samples)."""
    sc = bpy.context.scene; notes = []; bpy.context.view_layer.update(); cam = sc.camera
    subject = _subject(objs); sure = must if objs else note
    if not subject: notes.append(must('nothing to render: no visible mesh in the scene', 'Turn on the camera icon of the objects that should show'))
    if cam is None: notes.append(must('no camera', 'add one with studio.camera(objects), which frames the subject by itself'))
    elif subject:
        f = frame(subject, cam); d = cam.data
        if f['behind'] and objs: notes.append(must('part of the subject is behind the camera: the camera is inside or too close', 'Reframe with studio.camera'))
        elif f['behind']: notes.append(note('part of what is visible is behind the camera: right for a camera in a room, wrong when it stands inside the subject', 'Name the subject, check(objects), to have its place in the frame checked'))
        elif f['right'] < 0 or f['left'] > 1 or f['top'] < 0 or f['bottom'] > 1: notes.append(must('the subject is outside the frame: the picture will show only background', 'Reframe with studio.camera'))
        else:
            cut = [side for side, v in (('left', -f['left']), ('right', f['right'] - 1), ('bottom', -f['bottom']), ('top', f['top'] - 1)) if v > 0.01]
            if cut: notes.append(should(f'the subject is cut off at the {" and ".join(cut)} of the frame', 'widen the margin, unless the crop is meant'))
            if f['fill'] < 0.25: notes.append(should(f'the subject takes only {f["fill"]:.0%} of the frame: move in, most of the picture is empty'))
        if f['near'] > 0 and (f['near'] < d.clip_start or f['far'] > d.clip_end): notes.append(sure(f'the camera only draws from {d.clip_start:g} to {d.clip_end:g} m and the subject lies from {f["near"]:.3g} to {f["far"]:.3g} m: part of it is sliced away', 'Set clip start and end around the subject'))
        if max(abs(s - 1) for s in cam.matrix_world.to_scale()) > 1e-3: notes.append(should('the camera is scaled: focus distance and the size of the blur are measured wrong', 'Set its scale to 1'))
        if d.dof.use_dof and not f['behind']:
            dist = d.dof.focus_distance if d.dof.focus_object is None else (cam.matrix_world.inverted() @ d.dof.focus_object.matrix_world.translation).length
            if not (f['near'] * 0.9 <= dist <= f['far'] * 1.1): notes.append(must(f'focus is set to {dist:.3g} m and the subject lies from {f["near"]:.3g} to {f["far"]:.3g} m: it will be blurred', 'Focus on the subject (studio.camera(..., fstop=...) does)'))
            elif d.dof.aperture_fstop < 1.0 and d.type == 'PERSP': notes.append(note(f'f/{d.dof.aperture_fstop:g} is wider than real lenses: the subject looks like a miniature', 'Use f/2 to f/8'))
        if d.type == 'PERSP' and d.lens < 20: notes.append(should(f'a {d.lens:g} mm lens stretches whatever is near the edge', 'Use 50 to 85 mm for objects and people, 24 to 35 for rooms'))
    lights = [o for o in sc.objects if o.type == 'LIGHT' and not o.hide_render]
    world = sc.world; glow = 0.0
    if world and world.node_tree:
        for n in world.node_tree.nodes:
            if n.type == 'BACKGROUND' and n.outputs[0].is_linked: glow = max(glow, n.inputs[1].default_value * (1 if n.inputs[0].is_linked else max(n.inputs[0].default_value[:3])))
    elif world: glow = max(world.color[:3])
    shining = any(s.material and s.material.node_tree and any(n.type in ('EMISSION', 'BACKGROUND') for n in s.material.node_tree.nodes) for o in sc.objects if o.type == 'MESH' for s in o.material_slots)
    if not any(o.data.energy > 0 for o in lights) and glow < 0.1 and not shining: notes.append(must('no light to speak of: the render will be black or nearly', 'Start with studio.three_point(objects) or studio.softbox(objects)'))
    shut = 0                                                # lamps that something keeps from the subject
    for o in lights:
        L = o.data
        if L.energy <= 0: notes.append(should(f'{o.name} has strength 0: it does nothing', 'Give it strength or delete it', object=o.name))
        if L.type == 'SUN' and L.energy > 20: notes.append(must(f'{o.name} is a sun with strength {L.energy:g}. A sun is measured in watts per square metre, not watts: {L.energy:g} burns the picture white', 'Give it 2 to 6, which is daylight', object=o.name))
        if L.type in ('POINT', 'SPOT', 'AREA') and subject:
            dist = min((o.matrix_world.translation - p).length for p in _points(subject)[::8] or [Vector()])
            if 0 < L.energy < 0.3 * dist * dist: notes.append(should(f'{o.name} has {L.energy:g} W at {dist:.2g} m from the subject: too weak to see', 'Lamps need tens to thousands of watts, growing with the square of the distance', object=o.name))
        if subject and L.energy > 0 and L.use_shadow:
            by = _blocked(o, subject)
            if by: shut += 1; notes.append(should(f'{o.name} cannot reach the subject: {by} is in the way. This is read from straight lines, not from brightness: what bounces or shines through may still light it, or nothing may', 'Move the light to the open side, or drop the backdrop for outdoor light', object=o.name))
        if L.type in ('POINT', 'SPOT') and L.shadow_soft_size < 1e-4: notes.append(should(f'{o.name} has size 0: shadows come out razor sharp, which no real lamp gives', 'Give it a radius', object=o.name))
        if max(abs(s) for s in o.matrix_world.to_scale()) > 1.001 and L.type == 'AREA': notes.append(should(f'{o.name} is an area light enlarged by scale', 'set its size instead, or the strength no longer matches', object=o.name))
    if shut and shut == sum(o.data.energy > 0 for o in lights) and glow < 0.1 and not shining: notes.append(should('no lamp reaches the subject in a straight line and nothing else gives light: the picture may come out black', 'Render it small and look at the brightness before the final render'))
    if len([o for o in lights if o.data.energy > 0 and o.data.use_shadow]) > 6: notes.append(note(f'{len(lights)} lights cast shadows: several shadows from one object look staged', 'Three lights are enough for most subjects'))
    if glow > 3 and lights: notes.append(should(f'the world shines with strength {glow:.2g}: it washes out every shadow the lights make', 'Keep it under 1 when lamps do the work'))
    r = sc.render; v = sc.view_settings
    if r.engine == 'CYCLES':
        cy = sc.cycles
        if not cy.use_denoising and cy.samples < 512: notes.append(should(f'{cy.samples} samples with no denoiser: the picture will be grainy', 'Turn denoising on (studio.settings does)'))
        if final and cy.samples < 128: notes.append(should(f'{cy.samples} samples is a preview setting', 'use studio.settings("final")'))
        if cy.use_denoising and cy.samples < 16: notes.append(should(f'{cy.samples} samples is too few even for the denoiser: detail turns to smears', 'Use at least 24'))
    if final and r.resolution_percentage < 100: notes.append(should(f'the render size is at {r.resolution_percentage} %: the picture will be {r.resolution_x * r.resolution_percentage // 100} pixels wide, not {r.resolution_x}'))
    if r.film_transparent and r.image_settings.color_mode != 'RGBA' and r.image_settings.file_format in ('PNG', 'OPEN_EXR', 'TIFF', 'WEBP'): notes.append(must('the background is set transparent but the file keeps no alpha', 'set the colour mode to RGBA, or the background saves as black'))
    if r.film_transparent and r.image_settings.file_format == 'JPEG': notes.append(must('JPEG cannot store a transparent background', 'save PNG or WebP'))
    if abs(v.exposure) > 3: notes.append(should(f'exposure is {v.exposure:+.1f} stops: a setup that needs this much has lights of the wrong strength', 'Fix the lights and bring exposure back near 0'))
    if abs(v.gamma - 1) > 0.01: notes.append(should(f'gamma is {v.gamma:g}', 'leave it at 1 and change contrast with the look, or colours shift'))
    finding.done(notes, '', 'shot_check.check', quiet, 'The shot is ready to render.')
    if json: finding.write(json, notes)                     # with the stamp (finding.py)
    return notes


if __name__ == '__main__':
    finding.command(check)
