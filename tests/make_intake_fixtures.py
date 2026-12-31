"""Write the deliberately broken model files that tests/test_intake.py imports: tests/fixtures/intake_*.

    python tests/make_intake_fixtures.py [folder]

Each file carries the faults that real downloads and exports from other programs carry, put there on purpose and listed in FAULTS,
so that a test can demand that intake.report names every one. The files in the repository were written by Blender 5.3.1; run this
again only to change them, and then update FAULTS and the tests with it."""
import math, os, sys
import bpy, bmesh

FAULTS = {
    'intake_house.obj': 'a house drawn in centimetres (100 times too big), every face split from its neighbours, all triangles, one wall turned '
                        'inside out, twelve copies of one material, a picture that is not there; OBJ import leaves a quarter turn',
    'intake_part.stl': 'a bracket in millimetres (1000 times too big); STL has no shared points and no materials',
    'intake_animal.fbx': 'an animal with its rig, exported with a scale of 100 on the objects, leaf bones, and standing 0.3 m below the ground',
    'intake_props.glb': 'two crates in exactly the same place, a 2 m crate with a 16 pixel picture, a second material that is a copy of the first',
    'intake_tank.abc': 'a tank drawn in centimetres, every face split from its neighbours, one side turned inside out; a lid that moves over ten frames '
                       'and a flag whose points move, which arrive driven by the file (a cache), so nothing about them may be changed',
}

def fresh(): bpy.ops.wm.read_factory_settings(use_empty=True)

def box(name, size, at=(0, 0, 0)):
    me = bpy.data.meshes.new(name); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]; v.co.z += size[2] / 2
    bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); o.location = at; bpy.context.scene.collection.objects.link(o); return o

def mat(name, colour):
    m = bpy.data.materials.new(name); m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*colour, 1); return m

def only(objs):
    for o in bpy.data.objects: o.select_set(o in objs)
    bpy.context.view_layer.objects.active = objs[0]

def house(folder):
    fresh(); walls = box('house', (800, 600, 300)); roof = box('roof', (860, 660, 40), (0, 0, 300))
    for i, o in enumerate((walls, roof)):
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True); bmesh.ops.triangulate(bm, faces=bm.faces[:])
        if i == 0:
            for f in bm.faces:
                if f.normal.x > .9: f.normal_flip()                                    # one wall inside out
        bmesh.ops.split_edges(bm, edges=bm.edges[:]); bm.to_mesh(o.data); bm.free()
        for k in range(6): o.data.materials.append(mat('plaster' if i + k == 0 else f'plaster.{i * 6 + k:03d}', (.8, .78, .7)))
        for k, p in enumerate(o.data.polygons): p.material_index = k % 6
    path = os.path.join(folder, 'intake_house.obj'); only([walls, roof]); bpy.ops.wm.obj_export(filepath=path, export_selected_objects=True, export_triangulated_mesh=True)
    mtl = path[:-4] + '.mtl'; text = open(mtl).read().replace('newmtl plaster\n', 'newmtl plaster\nmap_Kd textures/plaster_diffuse.jpg\n', 1); open(mtl, 'w').write(text)

def part(folder):
    fresh(); o = box('bracket', (40, 25, 6)); only([o]); bpy.ops.wm.stl_export(filepath=os.path.join(folder, 'intake_part.stl'), export_selected_objects=True)

def animal(folder):
    fresh(); body = box('animal', (.3, .9, .5), (0, 0, -.3)); body.data.materials.append(mat('hide', (.5, .35, .2)))
    arm = bpy.data.armatures.new('rig'); rig = bpy.data.objects.new('rig', arm); bpy.context.scene.collection.objects.link(rig); rig.location = (0, 0, -.3)
    bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
    spine = arm.edit_bones.new('spine'); spine.head = (0, .4, .4); spine.tail = (0, 0, .4); neck = arm.edit_bones.new('neck'); neck.head = (0, 0, .4); neck.tail = (0, -.4, .5); neck.parent = spine; neck.use_connect = True
    bpy.ops.object.mode_set(mode='OBJECT')
    for b in ('spine', 'neck'): body.vertex_groups.new(name=b)
    for v in body.data.vertices: body.vertex_groups['spine' if v.co.y > 0 else 'neck'].add([v.index], 1.0, 'REPLACE')
    body.parent = rig; body.modifiers.new('Armature', 'ARMATURE').object = rig
    for o in (rig,): o.scale = (.01, .01, .01)                                          # the scale a centimetre program leaves on the objects
    body.data.transform(__import__('mathutils').Matrix.Scale(100, 4)); arm.transform(__import__('mathutils').Matrix.Scale(100, 4)); rig.location = (0, 0, -.3); body.location = (0, 0, 0)
    only([rig, body]); bpy.ops.export_scene.fbx(filepath=os.path.join(folder, 'intake_animal.fbx'), use_selection=True, apply_scale_options='FBX_SCALE_NONE', add_leaf_bones=True, bake_anim=False)

def tank(folder):
    fresh(); t = box('tank', (200, 150, 120)); bm = bmesh.new(); bm.from_mesh(t.data)
    for f in bm.faces:
        if f.normal.y > .9: f.normal_flip()
    bmesh.ops.split_edges(bm, edges=bm.edges[:]); bm.to_mesh(t.data); bm.free()
    lid = box('lid', (210, 160, 8), (0, 0, 120)); lid.keyframe_insert('location', frame=1); lid.location.z = 180; lid.keyframe_insert('location', frame=10)
    flag = box('flag', (60, 2, 40), (0, 0, 200)); flag.shape_key_add(name='Basis'); k = flag.shape_key_add(name='wave')
    for i, p in enumerate(k.data): p.co.y += 15 * (i % 2)
    k.value = 0; k.keyframe_insert('value', frame=1); k.value = 1; k.keyframe_insert('value', frame=10)
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 10; only([t, lid, flag])
    bpy.ops.wm.alembic_export(filepath=os.path.join(folder, 'intake_tank.abc'), selected=True, start=1, end=10)

def props(folder):
    fresh(); img = bpy.data.images.new('crate_16px', 16, 16); img.pixels = [.6, .4, .2, 1] * 256; img.pack()
    def wood(name):
        m = mat(name, (.6, .4, .2)); t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img; m.node_tree.links.new(t.outputs['Color'], m.node_tree.nodes['Principled BSDF'].inputs['Base Color']); return m
    big = box('crate_big', (2, 2, 2)); big.data.uv_layers.new(name='UVMap'); big.data.materials.append(wood('wood')); big.data.materials.append(wood('wood_copy'))
    big.data.polygons[0].material_index = 1
    a = box('crate', (.5, .5, .5), (3, 0, 0)); b = box('crate_again', (.5, .5, .5), (3, 0, 0))
    for o in (a, b): o.data.uv_layers.new(name='UVMap'); o.data.materials.append(big.data.materials[0])
    only([big, a, b]); bpy.ops.export_scene.gltf(filepath=os.path.join(folder, 'intake_props.glb'), use_selection=True)

if __name__ == '__main__':
    folder = next((a for a in sys.argv[1:] if not a.startswith('-') and not a.endswith('.py')), os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures'))
    os.makedirs(folder, exist_ok=True)
    for make in (house, part, animal, props, tank): make(folder)
    for name in FAULTS: print(f'{name}: {os.path.getsize(os.path.join(folder, name)):,} bytes. {FAULTS[name]}')
