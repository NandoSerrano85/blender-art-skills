"""What the two test files of blender-export share: small scenes made in code, and ways to ask about the notes."""
import numpy as np
from harness import expect, flagged, out, use
use('blender-export', 'blender-textures', 'blender-character-animation', 'blender-cel-shading')
import bpy
from mathutils import Matrix, Vector
import motion


def named(notes, *words, severity=None):
    expect(flagged(notes, *words), f'nothing says {words}: {notes}')
    if severity: expect(any(n.severity == severity and all(w.lower() in n.lower() for w in words) for n in notes), f'{words} is not a {severity}: {notes}')


def quiet(notes, *words): expect(not flagged(notes, *words), f'a false alarm with {words}: {notes}')


def raises(f, text, kind=ValueError):
    try: f()
    except kind as e: expect(text in str(e), f'refused, but it says: {e}'); return
    raise AssertionError(f'nothing was refused; expected words with {text!r}')


def link(o): bpy.context.scene.collection.objects.link(o); return o


def paint(name, colour=(.6, .2, .1), rough=.5):
    m = bpy.data.materials.new(name); b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*colour, 1); b.inputs['Roughness'].default_value = rough; return m


def noisy(name='noisy'):
    m = paint(name, (.8, .8, .8)); nt = m.node_tree; r = nt.nodes.new('ShaderNodeValToRGB'); n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 3
    r.color_ramp.elements[0].color = (.8, .05, .02, 1); r.color_ramp.elements[1].color = (.9, .08, .03, 1)
    nt.links.new(n.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], nt.nodes['Principled BSDF'].inputs['Base Color']); return m


def picture(name, w, h):
    """A picture that is a file on disk: the only kind every format can take along."""
    img = bpy.data.images.new(name, w, h); img.filepath_raw = out(name + '.png'); img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img)
    return bpy.data.images.load(out(name + '.png'))


def mesh(name, verts, faces, at=(0, 0, 0), material=None, linked=True):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); o = bpy.data.objects.new(name, me); o.location = at
    if material: me.materials.append(material)
    if linked: link(o)
    return o


def box(name, w=1.0, d=1.0, h=1.0, at=(0, 0, 0), material=None, **k):
    V = [(x, y, z) for z in (0, h) for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]
    return mesh(name, V, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], at, material or paint(name + ' paint'), **k)


def lamp(name, kind, energy, at=(0, 0, 4), **k):
    d = bpy.data.lights.new(name, kind); d.energy = energy
    for a, v in k.items(): setattr(d, a, v)
    o = link(bpy.data.objects.new(name, d)); o.location = at; return o


def camera(at=(0, -9, 5), to=(0, 0, .5)):
    o = link(bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))); o.location = at; o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = o; return o


def scatter(surface, piece):
    """Geometry nodes: a copy of `piece` on every point of `surface`, as a scatter does it."""
    ng = bpy.data.node_groups.new('scatter', 'GeometryNodeTree')
    for way in ('INPUT', 'OUTPUT'): ng.interface.new_socket('Geometry', in_out=way, socket_type='NodeSocketGeometry')
    i, o = ng.nodes.new('NodeGroupInput'), ng.nodes.new('NodeGroupOutput'); on = ng.nodes.new('GeometryNodeInstanceOnPoints'); info = ng.nodes.new('GeometryNodeObjectInfo'); info.inputs[0].default_value = piece
    ng.links.new(i.outputs[0], on.inputs['Points']); ng.links.new(info.outputs['Geometry'], on.inputs['Instance']); ng.links.new(on.outputs[0], o.inputs[0])
    surface.modifiers.new('scatter', 'NODES').node_group = ng


def yard():
    """A floor, a crate of odd scale with a subdivided knob on it, sixteen scattered blades, three collection instances, and two things that
    a render does not show."""
    green = paint('green', (.1, .4, .05))
    floor = box('floor', 6, 6, .1, at=(0, 0, -.1), material=paint('floor', (.3, .3, .3)))
    crate = box('crate', at=(1, 1, 0), material=paint('wood', (.5, .25, .08))); crate.scale = (1, 2, .5)
    bpy.ops.mesh.primitive_cube_add(size=.5, location=(1, 1, .75)); knob = bpy.context.object; knob.name = 'knob'; knob.data.materials.append(paint('brass', (.8, .6, .2), .3))
    knob.parent = crate; knob.matrix_parent_inverse = Matrix.LocRotScale(crate.location, None, crate.scale).inverted()
    sub = knob.modifiers.new('s', 'SUBSURF'); sub.subdivision_type = 'SIMPLE'; sub.levels, sub.render_levels = 0, 2
    blade = mesh('blade', [(0, 0, 0), (.2, 0, 0), (.1, 0, .4)], [(0, 1, 2)], material=green, linked=False)
    field = mesh('field', [(x * .4 - 2.6, y * .4 - 2.6, 0) for x in range(4) for y in range(4)], [])
    scatter(field, blade)
    col = bpy.data.collections.new('post'); post = box('post', .2, .2, 1, linked=False); col.objects.link(post)
    for k in range(3):
        e = link(bpy.data.objects.new(f'fence{k}', None)); e.instance_type = 'COLLECTION'; e.instance_collection = col; e.location = (-2 + k, 2.5, 0); e.rotation_euler.z = k * .4
    box('scale figure', .5, .3, 1.7, at=(-2, 0, 0)).hide_render = True
    box('put aside', at=(2, -2, 0)).hide_set(True)                     # hidden with the eye: a render still shows it
    bpy.context.view_layer.update()


YARD_TRIANGLES = 12 + 12 + 6 * 2 * 16 + 16 + 3 * 12 + 12            # floor, crate, knob at level 2, blades, posts, the box put aside


def snapshot():
    sc, vl = bpy.context.scene, bpy.context.view_layer
    return (motion.state()[0], sorted(o.name for o in bpy.data.objects), sorted(m.name for m in bpy.data.meshes), sorted(m.name for m in bpy.data.materials), len(bpy.data.images), len(bpy.data.lights), len(bpy.data.collections),
            sorted(o.name for o in vl.objects if o.select_get()), vl.objects.active.name if vl.objects.active else None, sc.frame_current, sc.unit_settings.scale_length,
            sorted((o.name, o.hide_get(), o.hide_viewport, o.hide_select, tuple(m.levels for m in o.modifiers if m.type == 'SUBSURF')) for o in sc.objects))


def nodes_by_name(doc): return {n.get('name', ''): n for n in doc.get('nodes', [])}
