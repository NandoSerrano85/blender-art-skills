"""A small house and a corner of a street from the modular kit of blender-architecture, with its pieces laid out, in clay and in toon.

    python examples/town.py out_folder [pieces] [house] [eye] [street] [glb]     # pictures: all without a choice; PCT=50 for half-size trials

SMALL and street() are the plans; the tests read them from here."""
import math, os, sys
import bpy
from mathutils import Vector
K = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skills') + os.sep
for d in ('blender-architecture', 'blender-cel-shading'): sys.path.append(K + d + '/scripts')
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import kit
from cottage import figure

# an L: the house behind (3 cells by 2, two storeys) and a low wing that comes forward under its own roof
SMALL = '''
house small at 0,0
level 0
  ###
  ###
  .##
  south .DW  north .W.  west W.W  east WWW
level 1
  ###
  ###
  ...
  south W..  north .W.  west WW  east WW
roof 0..2 1..2 at 2 ridge x
roof 1..2 0 at 1 ridge y abut north
'''

FIRST = ['wall', 'wall_window', 'wall_door', 'corner_out', 'corner_in', 'floor', 'roof', 'roof_end', 'step']


def _house(name, x, y, w, storeys, front, turn=0, walls='a', tiles='a', deco=1, deep=2):
    """A row house, two or four cells deep: front is the letters of each storey's street side."""
    lines = [f'house {name} at {x},{y} turn {turn} walls {walls} tiles {tiles}' + ('' if deco is None else f' deco {deco}')]
    for lv in range(storeys):
        lines += [f'level {lv}'] + ['  ' + '#' * w] * deep + [f'  south {front[lv]}  north {"." * w}  west {"." * deep}  east {"." * deep}']
    lines.append(f'roof 0..{w - 1} 0..{deep - 1} at {storeys} ridge x')
    return '\n'.join(lines) + '\n'


# the house on the corner: one roof that turns, a hip outside and a valley inside
CORNER = '''house corner at 6,-2 deco 5
level 0
  ####
  ####
  ..##
  ..##
  south DS..  north ....  west WD..  east ....
level 1
  ####
  ####
  ..##
  ..##
  south WW..  north ....  west WW..  east ....
roof 0..3 2..3 at 2 ridge x
roof 2..3 0..3 at 2 ridge y
'''


def street():
    """Ten houses round the corner of a street: a row that faces south, one along its east end that faces west, and one across the way."""
    return (_house('a', 0, 0, 3, 2, ['ADA', 'WWW'], deco=2) + _house('b', 3, 0, 3, 3, ['DSW', 'WWW', 'WWW'], walls='b', tiles='b') + CORNER +
            _house('e', 8, -2, 2, 1, ['DA'], turn=270, walls='b') + _house('f', 8, -4, 3, 3, ['WSD', 'WWW', 'WWW'], turn=270, tiles='b', deco=3) +
            _house('g', 8, -7, 2, 2, ['WD', 'WW'], turn=270, deco=4) +
            _house('h', 2, -6, 2, 2, ['DW', 'WW'], turn=180, walls='b') + _house('i', 5, -6, 3, 1, ['DSW'], turn=180, deco=6) +
            _house('j', 7, -6, 2, 2, ['WD', 'WW'], turn=180, tiles='b', deco=7) + _house('k', -4, 0, 3, 1, ['WDW'], walls='b', deep=4, deco=8))


# ---------------------------------------------------------------- looks and pictures

def _plain(name, colour, rough=.9):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*colour, 1); b.inputs['Roughness'].default_value = rough; m.diffuse_color = (*colour, 1)
    return m


def clay(made=()):
    """Every mesh in one grey clay: the shapes alone."""
    m = bpy.data.materials.get('clay') or _plain('clay', (.55, .50, .46))
    for o in bpy.context.scene.objects:
        if o.type == 'MESH' and o.name != 'ground':
            for s in o.material_slots: s.material = m


def toon():
    """The sheet as a picture in one two-tone material, for the kit; flat tones for the rest."""
    import toon as t
    mat = kit.toon(t)
    t.light((0.42, -0.68, 0.6), cast=True)
    grass = t.toon('toon ground', '#c2bca6', shadow='#958f9d', cast=True); skin = t.toon('toon figure', '#e9a96f', cast=True)
    for o in list(bpy.context.scene.objects):
        if o.type == 'LIGHT' and o.name == 'sun': bpy.data.objects.remove(o)          # the toon light brings its own
    sc = bpy.context.scene; sc.render.engine = 'BLENDER_EEVEE'; sc.eevee.taa_render_samples = int(os.environ.get('SPP', 32))
    for o in bpy.context.scene.objects:
        if o.type != 'MESH': continue
        use = grass if o.name == 'ground' or o.name.startswith('cell') else mat if 'kit piece' in o else skin
        for s in o.material_slots: s.material = use


def scene(engine_samples=48):
    sc = bpy.context.scene
    sun = bpy.data.lights.new('sun', 'SUN'); sun.energy, sun.angle, sun.color = 3.2, math.radians(2), (1.0, .93, .84)
    o = bpy.data.objects.new('sun', sun); sc.collection.objects.link(o); o.rotation_euler = (math.radians(48), 0, math.radians(-38))
    w = bpy.data.worlds.new('sky'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (.55, .68, .9, 1); bg.inputs['Strength'].default_value = .75
    sc.render.engine = 'CYCLES'; sc.cycles.samples = int(os.environ.get('SPP', engine_samples)); sc.cycles.use_denoising = True
    sc.view_settings.view_transform = 'Standard'
    import toon as t
    t.light((0.55, -0.55, 0.62))
    bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, -.002)); g = bpy.context.object; g.name = 'ground'
    g.data.materials.append(_plain('ground', (.33, .31, .27)))


def camera(at, to, lens=45):
    sc = bpy.context.scene; d = bpy.data.cameras.new('cam'); d.lens = lens; c = bpy.data.objects.new('cam', d); sc.collection.objects.link(c)
    c.location = at; c.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); sc.camera = c
    return c


def render(path, w, h):
    r = bpy.context.scene.render; r.resolution_x, r.resolution_y = w, h; r.resolution_percentage = int(os.environ.get('PCT', 100))
    r.filepath = path; bpy.ops.render.render(write_still=True); print('saved', path)


def layout():
    """The first pieces in two rows, each on its cell, with a figure of 1.7 m."""
    for i, name in enumerate(FIRST):
        x, y = (i % 5) * 3.3, -(i // 5) * 7.0
        o = kit.make(name); turn = {'roof_end': 270, 'roof': 270, 'corner_in': 180}.get(name, 0)
        o.location = (x, y, kit.BASE); o.rotation_euler.z = math.radians(turn)
        bpy.ops.mesh.primitive_plane_add(size=kit.CELL, location=(x, y, .004)); p = bpy.context.object; p.name = 'cell'
        p.data.materials.append(bpy.data.materials.get('cell') or _plain('cell', (.22, .2, .18)))
    figure((4 * 3.3, -7.0, 0))


def shot(what, look, folder):
    bpy.ops.wm.read_factory_settings(use_empty=True); kit.trim()
    made = None
    if what == 'pieces': layout()
    elif what == 'house': made = kit.place(SMALL, name='small'); figure((1.2, -1.2, 0))
    else:
        made = kit.place(street()); figure((5.2, -2.4, 0)); figure((2.5, -4.4, 0))
    scene()
    {'clay': clay, 'toon': toon}[look]()
    if look == 'toon' and made:
        import toon as t
        kit.lines(t, made)
    if what == 'pieces': camera((3.0, -28, 20), (6.6, -3.6, 0.8), 52); size = (1800, 900)
    elif what == 'house': camera((-6.5, -10.5, 4.2), (3.1, 2.0, 2.8), 45); size = (1800, 1100)
    elif what == 'eye': camera((-4.5, -3.4, 1.6), (8.0, -2.4, 3.0), 26); size = (1800, 1100)          # a person's eyes in the street
    else: camera((-14, -26, 30), (3.0, -2.5, 1.0), 36); size = (1800, 1100)
    render(os.path.join(folder, f'{what}_{look}.png'), *size)


def glb(folder):
    """The street as a game takes it: town.glb (one mesh a piece, linked copies), town.json (the cells, for a script or GridMap) and
    shade.png (the sheet in toon shade). kit_godot.gd (beside kit.py) builds it again in Godot from these three."""
    import json
    sys.path.append(K + 'blender-export/scripts'); import export
    os.makedirs(folder, exist_ok=True); bpy.ops.wm.read_factory_settings(use_empty=True)
    made = kit.place(street())
    # no kit.toon and no kit.lines before this: a file holds neither, and the ink would travel as a second mesh beside every piece
    path = os.path.join(folder, 'town.glb'); sent = export.prop(made.root, path, target='godot')
    got = export.report(path, target='godot', scope='scene'); got['notes'] = [str(n) for n in sent['notes']]
    with open(os.path.join(folder, 'town.json'), 'w', encoding='utf-8') as f: json.dump(kit.listing(made), f)
    shade = bpy.data.images['kit trim shade']; shade.filepath_raw = os.path.join(folder, 'shade.png'); shade.file_format = 'PNG'; shade.save()
    return made, got


if __name__ == '__main__':
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else 'town'); os.makedirs(out, exist_ok=True)
    for what in sys.argv[2:] or ('pieces', 'house', 'eye', 'street'):
        if what == 'glb':
            made, got = glb(out); print(f'{len(made)} pieces placed, {len(made.pieces)} meshes, {got["triangles"]} triangles, {len(got["materials"])} material, {got["megabytes"]:.1f} MB'); continue
        for look in ('clay', 'toon'): shot(what, look, out)
