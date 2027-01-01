"""The ages side by side as plain clothed mannequins (a shirt and shorts from figure.garment, arms 66 degrees down, no face):
seven_ages.png beside this script. From left to right: infant, toddler, young child, older child, preteen, teenager, adult,
middle age, elder, and the elder again with stoop=45. Rows: clay at true heights in three-quarter view, silhouette at true heights, clay and silhouette scaled to
one height, silhouette from the side scaled to one height.

    python "research_notes/People of every age/seven_ages.py" out.png      # needs Pillow and a graphics context (Workbench)
"""
import math, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'skills', 'blender-character-modeling', 'scripts'))
import bpy
from mathutils import Vector
import figure as f
from PIL import Image, ImageDraw

AGES = (*(dict(age=a) for a in ('infant', 'toddler', 'young child', 'older child', 'preteen', 'teenager', 'adult', 'middle age', 'elder')), dict(age='elder', stoop=45))


def material(name, rgb):
    m = bpy.data.materials.new(name); m.diffuse_color = (*rgb, 1); return m


def mannequin(**kw):
    """A figure in a shirt and shorts, standing at the origin. Returns its objects and its height."""
    skin, shirt_, shorts_ = material('skin', (.62, .52, .45)), material('shirt', (.20, .33, .46)), material('shorts', (.16, .17, .19))
    b = f.body(material=skin, arms=66, **kw); J = b.joints; H = max(max(h.z, t.z) for h, t, _ in b.bones.values())
    S, E = J['shoulder.L'], J['elbow.L']; hip, knee, waist, neck = J['hip.L'].z, J['knee.L'].z, J['waist'].z, J['neck']
    def near(p, a, c):                                      # how far p is from the segment a to c, and how far along it
        q = Vector((abs(p.x), p.y, p.z)); t = (q - a).dot(c - a) / (c - a).length_squared; return (q - a.lerp(c, max(0, min(1, t)))).length, t
    W, T = J['wrist.L'], J['hand.L']
    def limb(p):                                            # 0 not an arm, else how far down the upper arm (1 and more: forearm and hand)
        d, t = near(p, S, E)
        if min(near(p, E, W)[0], near(p, W, T)[0]) < .045 * H and near(p, E, W)[0] <= d: return 2
        return max(t, 0) if d < .052 * H and t > .05 and abs(p.x) > S.x * .9 else 0
    low, top = hip - .015 * H, max(neck.z, S.z + .03 * H)
    def shirt(p): return limb(p) < .55 and low < p.z < top and (p.z < neck.z - .012 * H or Vector((p.x, p.y - neck.y)).length > .042 * H)
    def shorts(p): return limb(p) == 0 and knee + .42 * (hip - knee) < p.z < hip + .045 * H
    head = f.Head(size=b.head_size, at=tuple(b.head_at), material=skin)
    made = [b.mesh, head.mesh, f.garment(b.mesh, shirt, .0065 * H, name='shirt', material=shirt_), f.garment(b.mesh, shorts, .0085 * H, name='shorts', material=shorts_)]
    return made, H


def picture(path, scaled, black, turn, width, height=350, **kw):
    """One row: every age, feet on one line, seen by a level orthographic camera. turn: degrees, 0 the front."""
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    tall = 1.6 * f.AGES['adult']['grown']; cell = .80; x = 0
    for age in AGES:
        made, H = mannequin(**age)
        root = bpy.data.objects.new(age['age'], None); sc.collection.objects.link(root)
        for o in made: o.parent = root
        k = tall / H if scaled else 1
        root.scale = (k, k, k); root.rotation_euler.z = math.radians(turn); root.location.x = x; x += cell
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = cell * len(AGES)
    cam.location = (cell * (len(AGES) - 1) / 2, -10, tall * .515); cam.rotation_euler = (math.pi / 2, 0, 0)
    sc.render.engine = 'BLENDER_WORKBENCH'; sc.render.resolution_x = width; sc.render.resolution_y = height; sc.render.film_transparent = True
    sh = sc.display.shading; sh.light = 'FLAT' if black else 'STUDIO'; sh.color_type = 'SINGLE' if black else 'MATERIAL'
    if black: sh.single_color = (0, 0, 0)
    else: sh.show_cavity = True; sh.show_shadows = False
    sc.view_settings.view_transform = 'Standard'; sc.render.filepath = path; bpy.ops.render.render(write_still=True)
    return Image.open(path).convert('RGBA')


def sheet(out, width=1500):
    rows = [(False, False, 45), (False, True, 0), (True, False, 0), (True, True, 0), (True, True, 90)]
    with tempfile.TemporaryDirectory() as d:
        got = [picture(os.path.join(d, f'{i}.png'), s, b, t, width) for i, (s, b, t) in enumerate(rows)]
    page = Image.new('RGB', (width, sum(g.height for g in got)), (236, 234, 230)); y = 0
    for g in got:
        page.paste(g, (0, y), g); y += g.height; ImageDraw.Draw(page).line([(0, y - 1), (width, y - 1)], fill=(160, 160, 160))
    page.quantize(96).save(out, optimize=True)


if __name__ == '__main__': sheet(sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else sys.argv[1])
