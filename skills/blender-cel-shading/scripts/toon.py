"""A cel-shading kit: flat tones with chosen shadow colours, ink lines that behave, and lighting that is decided by the artist.

    import toon as t
    t.setup()                                               # Eevee, exact colours, one sample is enough
    t.light((-0.5, -0.7, 0.6))                              # one direction for the whole picture
    red = t.toon('red', '#e2574c')                          # the shadow colour is worked out, or give your own
    t.ink(obj, 0.012);  t.creases(obj, 0.008)               # outline, then the lines inside the form
    t.toon('cloth', '#5a6fa8', normal_map='folds.png', rim_from=(.6, .7, .4))      # baked folds in the shadow edge, a rim aimed in the world
    t.ink_mesh(obj, 0.012)                                  # the outline inside the mesh itself, for a file that leaves Blender
    t.look(objects, 'fish.look.json')                       # the look as data beside fish.glb
    t.contact([shirt, belt, skin], skip=[head])             # the dark under belts and collars, drawn by toon(paint='shade')

A toon material is not inside an exported .glb or .fbx: its tones are worked out from the light, in Blender. A flat() colour is, marked unlit.
What a file can carry is in references/pitfalls.md, "Leaving Blender"; cel_check.leaving() says it for the scene at hand.
"""
import colorsys, hashlib, math, numbers
import bpy, bmesh
if bpy.app.version < (5, 0): raise RuntimeError(f'toon.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')
import finding, leaving
from finding import note, should
from mathutils import Vector

LIGHT = 'toon light'


def lin(c):
    if not isinstance(c, str): return (*tuple(c)[:3], 1.0)
    v = [int(c.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v) + (1.0,)


def shadow_of(color, depth=0.74, cool=0.10, rich=1.18):
    """A painter's shadow: darker, richer, and turned toward blue-violet instead of toward black."""
    r, g, b = (int(color.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    target = 0.70                                          # blue-violet
    d = ((target - h + 0.5) % 1.0) - 0.5
    h = (h + d * cool) % 1.0
    s = min(1.0, s * rich + (0.07 if s < 0.15 else 0.0))   # greys and whites get a tint, or they look dirty
    if s < 0.16: h = 0.68
    return '#%02x%02x%02x' % tuple(round(x * 255) for x in colorsys.hsv_to_rgb(h, s, v * depth))


def light_of(color, amount=0.35):
    r, g, b = (int(color.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    d = ((0.13 - h + 0.5) % 1.0) - 0.5
    return '#%02x%02x%02x' % tuple(round(x * 255) for x in colorsys.hsv_to_rgb((h + d * 0.06) % 1, s * (1 - amount * 0.7), v + (1 - v) * amount))


# ------------------------------------------------------------------ what a thing is made of
# The multiples of the lit paint, on the numbers of '#rrggbb' as the screen shows them. A shade colour by material after Andrew DiZenzo's
# anime-pilot (MIT, https://github.com/andrewtdiz/anime-pilot), as issue 135 records it; the light ends of cloth and skin, the steps and the
# line tints are ours, chosen by eye.
SHADE_OF = {'skin': ((.927, .765, .78), (.80, .74, .78)), 'cloth': ((.79, .78, .92), (.62, .62, .76)),      # two rows: (light paint, dark paint)
            'gear': (.52, .52, .64), 'hair': (.60, .60, .74)}
BETWEEN = {'skin': (.40, .88), 'cloth': (.20, 1.0)}        # the brightness of the paint at which the dark and the light row hold alone
STEP_OF = {'skin': (.04, .014), 'cloth': (.02, .012), 'gear': (.02, .012), 'hair': (.04, .012)}      # (at, soft): one hard step; softer is soft=, by hand
LINE_OF = {'skin': (.58, .33, .29), 'cloth': (.38, .36, .48), 'gear': (.30, .29, .38), 'hair': (.40, .37, .50), None: (.38, .34, .44)}
CEILING = .97                                              # of white on the screen (247 of 255): no channel of cloth is painted brighter, so white does not burn out or bloom


def _rgb(color):
    if isinstance(color, str): return tuple(int(color.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return tuple(12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055 for x in tuple(color)[:3])      # given as linear light, as lin() takes it


def _times(color, factors): return _hex_of(a * b for a, b in zip(_rgb(color), factors))


def _capped(color, ceiling):
    p = _rgb(color)
    return _hex_of(x * ceiling / max(p) for x in p) if ceiling < 1 and max(p) > ceiling else color


def _hex_of(rgb): return '#%02x%02x%02x' % tuple(round(min(1.0, max(0.0, x)) * 255) for x in rgb)


def _kind(kind):
    if kind is not None and kind not in SHADE_OF: raise ValueError(f'kind={kind!r}: one of {", ".join(sorted(SHADE_OF))}, or None')
    return kind


def kind_shade(color, kind):
    """The shade of a paint by what it is made of: skin stays rosy, white cloth goes lavender (an off-white too),
    black cloth deep blue. A warm paint of cloth,
    gear or hair shades warm. 'skin' is for human skin: a green or blue one takes shadow= by hand. -> '#rrggbb'"""
    p = _rgb(color); m = SHADE_OF[_kind(kind)]
    if kind in BETWEEN:
        low, high = BETWEEN[kind]; light = min(1.0, max(0.0, (_luma(p) - low) / (high - low))); m = tuple(b + (w - b) * light for w, b in zip(*m))
    shade = tuple(a * b for a, b in zip(p, m))
    if kind == 'cloth':                 # a neutral or warm off-white cloth shades cool: a warm tint on it reads as grime
        _, s, v = colorsys.rgb_to_hsv(*p); r, g, bl = p
        pink = _smooth(((r - g) - (g - bl) - .005) / .06)     # redder than orange: pale pink is a colour of its own, and so is
        mint = _smooth((g - r) / .05)                         # greener than yellow. Both measured in the paint, so near paints stay near
        white = _smooth((v - .80) / .08) * (1 - _smooth((s - .072) / .043)) * (1 - pink) * (1 - mint)      # none of it where a cream begins
        return _hex_of(a + (b - a) * white for a, b in zip(_warm(p, shade), shade))
    return _hex_of(_warm(p, shade)) if kind != 'skin' else _hex_of(shade)


def _luma(rgb): return .2126 * rgb[0] + .7152 * rgb[1] + .0722 * rgb[2]


def _smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _warm(paint, cool, line=False):
    """A cool factor cancels the colour of a cream or a beige and leaves grey, and turns a yellow olive. A warm paint (red through yellow)
    takes a warm tint in its place: all of it from a little saturation up, none for a neutral paint, and every step between is gradual, so
    that two near paints have near shades. Red, orange and brown of full colour keep the cool one. cool: what the kind's factor gave.
    line: for the ink, which stays as dark as it was."""
    h, s, v = colorsys.rgb_to_hsv(*paint); h = (h * 360 + 180) % 360 - 180
    yellow = _smooth((h - 18) / 24)
    r, g, b = paint
    red_over_blue = (max(r, (r + g) / 2) - b) / max(v, .3)       # how warm or yellow the paint is: 0 for a neutral one, and it grows evenly from there
    share = _smooth((red_over_blue - .02) / .07) * (yellow + (1 - yellow) * (1 - _smooth((s - .3) / .3)))
    if not share: return _greened(paint, cool, cool, line)
    green = .87 - .125 * _smooth((s - .2) / .2)          # of red, at most: under .75 for a yellow of any strength, or it reads olive
    capped = 1 - _smooth((h - 62) / 18)                  # past yellow the paint is green, and keeps its green
    warm = (r, g * .86 + min(0.0, green * r - g * .86) * capped, b * .80)
    if line: k = max(cool) / max(warm)
    else:
        k = _luma(cool) / max(_luma(warm), 1e-6)            # as bright as the cool shade, and a strong yellow brighter: honey, amber
        k += max(0.0, .68 - k) * _smooth((v - .75) / .2)    # a pale paint in a dark shade looks like another material
        k += max(0.0, min(.82, max(.65, .95 - .3 * s)) - k) * yellow * _smooth((s - .1) / .4)
    r, g, b = (c + (min(1.0, w * k) - c) * share for c, w in zip(cool, warm))
    if not line:                     # half way from the cool tint to the warm one a pale yellow would pass through grey: taken through rose instead
        g -= max(0.0, .08 * _smooth(share * 6) * max(r, g, b) - (max(r, g, b) - min(r, g, b)))
    return _greened(paint, (r, g, b), cool, line)


def _greened(paint, shade, cool, line):
    """From yellow on to green a warm tint turns a paint tan, and a cool factor leaves olive dull: the shade goes over to what shadow_of(paint)
    does for a green, which keeps it a green, as dark as the kind made it (cool). All of it from hue 75, none up to 55; a dim yellow-green (olive) goes
    over sooner, by hue 60. Not for a paint of little colour, and done with by hue 180, where blue begins."""
    h, s, v = colorsys.rgb_to_hsv(*paint); h *= 360
    olive = _smooth((s - .35) / .3) * (1 - _smooth((v - .6) / .3))
    share = _smooth((h + 12 * olive - 55) / 20) * (1 - _smooth((h - 150) / 30)) * _smooth((s - .02) / .09)
    if not share: return shade
    green = colorsys.hsv_to_rgb((h + (252 - h) * .10 * _smooth((h - 60) / 20)) / 360, min(1.0, max(.1, s * 1.18)), v * .74)      # shadow_of, but olive is not turned
    k = max(cool) / max(max(green), 1e-6) if line else _luma(shade) / max(_luma(green), 1e-6)      # as bright as the warm one it takes over from
    r, g, b = (a + (min(1.0, c * k) - a) * share for a, c in zip(shade, green))
    if not line: b -= max(0.0, .07 * _smooth(share * 6) * max(r, g, b) - (max(r, g, b) - min(r, g, b)))      # nor grey on the way to green
    return r, g, b


def line_of(color, kind=None):
    """The ink round a paint: a dark tint of it, warmer on skin. -> '#rrggbb'"""
    p = _rgb(color); line = tuple(a * b for a, b in zip(p, LINE_OF[_kind(kind)]))
    return _hex_of(_warm(p, line, line=True)) if kind != 'skin' else _hex_of(line)


def setup(size=(1600, 1200), transparent=False, supersample=1):
    """Standard view, so '#e2574c' on the palette is '#e2574c' in the picture. AgX or Filmic would grey every flat colour."""
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.eevee.taa_render_samples = 32
    v = sc.view_settings; v.view_transform, v.look, v.exposure, v.gamma = 'Standard', 'None', 0, 1
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *size, 100 * supersample
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = 'PNG', 'RGBA' if transparent else 'RGB'


def light(direction, name=LIGHT, cast=False):
    """Where the light comes FROM. Kept on an empty: turn it to move every shadow in the picture, or give one character its own (name=).
    cast=True adds a real sun that turns with it, so materials made with toon(cast=True) receive hard shadows from other objects."""
    e = bpy.data.objects.get(name) or bpy.data.objects.new(name, None)
    if not e.users_collection: bpy.context.scene.collection.objects.link(e)
    e.empty_display_type = 'SINGLE_ARROW'
    e.rotation_mode = 'QUATERNION'; e.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(direction).normalized())
    if cast and not bpy.data.objects.get(name + ' sun'):
        L = bpy.data.lights.new(name + ' sun', 'SUN'); L.energy, L.angle = 100.0, 0.0
        o = bpy.data.objects.new(name + ' sun', L); o.parent = e; bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    return e


class _N:
    def __init__(self, mat): self.nt = mat.node_tree; self.nt.nodes.clear()
    def add(self, kind, inputs=None, **props):
        n = self.nt.nodes.new('ShaderNode' + kind)
        for k, v in props.items(): setattr(n, k, v)
        for k, v in (inputs or {}).items(): self.put(n, k, v)
        return n
    def put(self, n, k, v):
        s = n.inputs[k]
        if isinstance(v, bpy.types.NodeSocket): self.nt.links.new(v, s)
        else: s.default_value = v
    def m(self, op, a, b=0.0, c=0.0):
        n = self.add('Math', operation=op)
        for i, v in enumerate((a, b, c)): self.put(n, i, v)
        return n.outputs[0]
    def v(self, op, a, b=(0, 0, 0)):
        n = self.add('VectorMath', operation=op); self.put(n, 0, a); self.put(n, 1, b)
        return n.outputs['Value' if op in ('DOT_PRODUCT', 'LENGTH') else 'Vector']
    def step(self, x, at, soft):                            # 0 below, 1 above, across a band `soft` wide
        n = self.add('MapRange', {'Value': x, 'From Min': at - soft / 2, 'From Max': at + soft / 2}, interpolation_type='SMOOTHSTEP')
        return n.outputs[0]
    def mix(self, f, a, b, blend='MIX'):
        n = self.add('Mix', data_type='RGBA', blend_type=blend)
        for i, v in ((0, f), (6, a), (7, b)):
            if isinstance(v, bpy.types.NodeSocket): self.nt.links.new(v, n.inputs[i])
            else: n.inputs[i].default_value = v if i == 0 else lin(v)
        return n.outputs[2]


# ------------------------------------------------------------------ the pictures a material reads as numbers
def _data_picture(given, what):
    """An image that holds numbers and not colour: given as an image or as a path. A path that is not loaded yet is loaded as data."""
    if isinstance(given, bpy.types.Image): img = given
    else:
        before = set(bpy.data.images)
        try: img = bpy.data.images.load(bpy.path.abspath(str(given)), check_existing=True)
        except RuntimeError as e: raise ValueError(f'{what}: {given} cannot be read as a picture ({str(e).strip()[:120]})')
        if img not in before: img.colorspace_settings.name = 'Non-Color'
    if not img.colorspace_settings.is_data and img.colorspace_settings.name != 'Linear Rec.709':      # Blender's own linear space changes no number
        raise ValueError(f'{what}: {img.name} is read as colour ({img.colorspace_settings.name}), which changes its numbers. Set image.colorspace_settings.name = "Non-Color"')
    if not img.size[0] or not img.size[1]: raise ValueError(f'{what}: {img.name} holds no pixels')
    return img


def _pixels_of(img):
    import numpy as np
    w, h = img.size; a = np.empty(w * h * img.channels, np.float32); img.pixels.foreach_get(a); a = a.reshape(h, w, img.channels)
    return a if img.channels >= 3 else np.repeat(a[..., :1], 3, axis=2)


def green_of(image):
    """Which way up the green channel of a tangent normal map is: 'up' (OpenGL, what Blender reads), 'down' (DirectX), or None when the
    picture cannot say. The slopes a map gives must be those of one surface: how the slope across changes going up equals how the slope
    up changes going across. With green turned over the two come out opposite. Folds or ridges that run straight across or straight up
    have neither, and nothing can be told from them; noise drowns it too."""
    return _green(_pixels_of(image)[..., :3])[0]


def _green(a):
    """(which way up green is, or None; whether the map has slopes at all) from its pixels."""
    import numpy as np
    good = a.max(axis=2) > 2 / 255
    k = max(1, max(a.shape[:2]) // 256); h, w = a.shape[0] // k * k, a.shape[1] // k * k
    if k > 1:
        a = a[:h, :w].reshape(h // k, k, w // k, k, 3).mean(axis=(1, 3)); good = good[:h, :w].reshape(h // k, k, w // k, k).all(axis=(1, 3))
    a = a.astype(np.float64)
    if min(a.shape[:2]) < 3: return None, False
    n = a * 2 - 1; z = np.maximum(n[..., 2], 0.2); p, q = -n[..., 0] / z, -n[..., 1] / z
    inner = good[1:-1, 1:-1] & good[:-2, 1:-1] & good[2:, 1:-1] & good[1:-1, :-2] & good[1:-1, 2:]      # pixel rows run up the picture
    up = (p[2:, 1:-1] - p[:-2, 1:-1])[inner]; across = (q[1:-1, 2:] - q[1:-1, :-2])[inner]
    if up.size < 16: return None, False
    jump = np.maximum(np.abs(up), np.abs(across)); slopes = jump > 0.02          # over one step of an 8-bit map
    if int(slopes.sum()) < 16: return None, False
    keep = jump <= np.percentile(jump[slopes], 99.5)        # seams give jumps that belong to no surface; one small bump is not a seam
    up, across = up[keep], across[keep]; size = math.sqrt(float((up * up).sum()) * float((across * across).sum()))
    if size <= 0: return None, True
    c = float((up * across).sum()) / size
    return ('up' if c > 0.4 else 'down' if c < -0.4 else None), True


_READ = {}                                                  # what was found in a normal map, by its pixels: every material on it asks


def _normal_picture(given):
    import numpy as np
    img = _data_picture(given, 'normal_map'); a = _pixels_of(img)[..., :3]
    thin = max(1, max(a.shape[:2]) // 1024)                  # a big map is judged by every second, fourth ... pixel
    key = (a.shape, hashlib.blake2b(np.ascontiguousarray(a[::thin, ::thin]).tobytes(), digest_size=16).digest())
    if key not in _READ:
        some = a[::thin, ::thin]; used = some.max(axis=2) > 2 / 255                          # what a bake never wrote is black
        if not used.any(): raise ValueError(f'normal_map: {img.name} is black all over, so it is no normal map. Bake it (uv_bake.bake_set)')
        v = some[used] * 2 - 1; high = float((v[:, 2] > 0).mean()); unit = float((np.abs(np.linalg.norm(v, axis=1) - 1) < 0.25).mean())
        _READ[key] = (high, unit, *(_green(a) if high >= 0.9 and unit >= 0.9 else (None, False)))
    high, unit, green, slopes = _READ[key]
    if high < 0.9 or unit < 0.9:
        raise ValueError(f'normal_map: {img.name} is no tangent normal map: blue is high in {high:.0%} of it and {unit:.0%} of its points are a direction of length 1 (a flat spot is 128, 128, 255). '
                         'A colour, roughness or height picture, or an object-space map, cannot be read here')
    if green == 'down' and img.get('green') != 'up':
        raise ValueError(f'normal_map: the green channel of {img.name} is the other way up (a DirectX map): Blender reads OpenGL maps, and bumps would be lit as hollows along it. '
                         'Turn green over (1 - green). If the map is right, set image["green"] = "up"')
    if green is None and slopes and img.get('green') != 'up':
        finding.done([note(f'{img.name}: which way up its green channel is cannot be told from this picture, so it was not checked',
                           'Look at one bump under a light from above: lit on top is right. Then image["green"] = "up" says so')], '', 'toon.toon')
    return img


def _direction(given):
    """rim_from as a direction in the world, or the name of an empty that gives one."""
    if isinstance(given, str):
        if given not in bpy.data.objects: raise ValueError(f'rim_from: there is no object named {given!r}. Make it with toon.light(direction, name={given!r}), or give (x, y, z)')
        return bpy.data.objects[given]
    try: v = Vector(given)
    except (TypeError, ValueError): v = None
    if v is None or len(v) != 3 or not all(map(math.isfinite, v)) or v.length < 1e-6:
        raise ValueError(f'rim_from is a direction in the world, (x, y, z) and not all zero, or the name of an empty: not {given!r}')
    return v.normalized()


def _driven(n, obj):
    """The way an empty's Z axis points, read live into a shader (driver paths count columns first)."""
    vec = n.add('CombineXYZ')
    for i in range(3):
        d = vec.inputs[i].driver_add('default_value').driver
        d.type, d.expression = 'SCRIPTED', 'v'
        var = d.variables.new(); var.name, var.type = 'v', 'SINGLE_PROP'
        var.targets[0].id, var.targets[0].data_path = obj, f'matrix_world[2][{i}]'
    return n.v('NORMALIZE', vec.outputs[0])


def toon(name, color, shadow=None, highlight=None, at=None, soft=None, deep=None, deep_at=-0.55, shine=0.0, shine_size=0.12, rim=0.0, rim_color='#fff4dc', rim_width=0.30,
         fade=None, cast=False, texture=None, texture_scale=1.0, band=None, light=LIGHT, paint=None, picture=None, layers=(),
         normal_map=None, normal_mask=None, rim_from=None, rim_from_color=None, rim_from_strength=1.0, rim_from_angle=(50, 75), on=(), *, kind=None, ceiling=None, lift=None, lit_from=None):
    """One flat material.
    Colours are '#rrggbb' or linear numbers, as lin() takes them; numbers are kept to 8 bits unless over 1 (a glow).
    kind: what it is made of, 'skin', 'cloth', 'gear' or 'hair'. Without shadow= the kind makes the shade from the paint (kind_shade), and
    without at= and soft= it gives the step, hard for all four (a wider one is soft=, by hand). ink(tint=True) reads the kind too.
    Two near paints on either side of warm and cool (two off-whites) can shade visibly apart: give them one shadow=.
    ceiling: a paint with a channel above this share of white on the screen is scaled down until it is not ('cloth': 0.97; 1 is no ceiling;
    0.945 is 0.88 of linear light, for an engine with bloom). It dims any bright cloth, a full yellow or red as well as white. It keeps
    paint from burning out and from bloom; it does not make a highlight on white easy to see: tint highlight= or darken the cloth for that.
    It works on color and on layers=. lift: shade that faces the viewer is this much lighter, as a second flat tone that stays under the
    lit paint (none unless asked; 0.1 is a start); not with picture= or layers=.
    at: where light turns to shadow (-1 all lit, 0 half, 1 all shadow). soft: 0.01 a clean edge, 0.15 an airbrushed one.
    deep: a third, darkest tone. shine: a hard highlight (1 for glass and hair, 0.4 for plastic). rim: a lit edge on the light side.
    fade: (colour, z_low, z_high), a soft wash up the object in world height, like an airbrush over the cel.
    cast=True lets other objects throw shadows on it: Eevee only, and light(..., cast=True) must be on. texture: 'hatch', 'dots' or 'brush', drawn in the shadow or on the edge.
    paint: name of a grey vertex colour, 0.5 neutral, that pushes parts into light or shadow whatever the lamp does.
    band: (z, height, colour) the jagged halo of light on anime hair.
    picture: a colour picture placed by UVs, for a painted or baked surface; it must hold no light of its own (bake_hero_asset takes it out).
    color is then the one colour that stands for it: its shadow is turned and darkened the way the shade of color is (shadow_of, or with
    kind= kind_shade: one multiplier for the whole picture, so a yellow stand-in colour shades the white and blue parts of it warm too).
    layers: [(attribute, colour) or (attribute, colour, shadow), ...], other colours painted over color where that point attribute (0 to 1) is over a half, each
    over those before it, with a torn edge about a metre wide: a drawn ground from the masks of a layered one, e.g. ('mask.path', '#e2c98c').
    normal_map: a baked tangent normal map (an image or a path; OpenGL, read as data) on the mesh's UV map. It moves the edge of the shadow
    and of deep, so sculpted folds and muscles cut the tones with no more faces. The highlight and both rims keep the plain normal.
    normal_mask: a black and white picture on the same UVs; where it is white the plain surface normal stays (a face, a clean patch).
    on: the objects that will wear the material (one, a list or a collection): one without a UV map is refused here. cel_check.check asks again of whatever wears it.
    rim_from: a second rim, aimed: a direction (x, y, z) in the world, from the surface toward where the rim should come from, whatever the
    light does. It paints the edge of the form (rim_width) on that side, in rim_from_color (rim_color). (0, 0, 1) is along the top;
    (.6, .7, .4) is down one side and over the top, as a lamp behind and to the right. rim_from_angle=(full, gone): degrees between the
    surface and that direction; the rim is full up to the first and gone at the second. rim_width=1.1 drops the edge and paints all that
    faces that way. rim_width is an angle, not a distance: on a flat part of cloth the rim widens into a patch and on a round arm it
    is a hairline; where a flaring hem gets a blot, give that garment its own material with a smaller one. In the world the rim stays
    put when the camera moves, and when the figure turns; to fix it to the camera or to a figure, give
    the name of an empty made by light(direction, name=...) and parent that."""
    if normal_mask is not None and normal_map is None: raise ValueError('normal_mask without normal_map: there is nothing for it to hold back')
    _kind(kind)
    as_hex = lambda c: c if isinstance(c, str) else _hex_of(_rgb(c))      # linear numbers, as lin() takes them: kept as '#rrggbb' for the line and the check
    over = lambda c: None if c is None or c is True or isinstance(c, str) or max(tuple(c)[:3]) <= 1 else tuple(c)[:3]
    glow, glow_shadow, glow_deep = over(color), over(shadow), over(deep)      # over 1 is a glow: the nodes keep the numbers, the record cannot
    color = as_hex(color); shadow = as_hex(shadow) if shadow else shadow; deep = as_hex(deep) if deep and deep is not True else deep
    step = STEP_OF.get(kind, (0.02, 0.012)); at = step[0] if at is None else at; soft = step[1] if soft is None else soft
    ceiling = (CEILING if kind == 'cloth' else 1.0) if ceiling is None else ceiling
    lift = 0.0 if lift is None else lift
    if not 0 < ceiling <= 1: raise ValueError(f'ceiling={ceiling}: the brightest that paint may be, over 0 to 1 (1 is no ceiling)')
    if not 0 <= lift <= 1: raise ValueError(f'lift={lift}: how much lighter the shade is where it faces the viewer, from 0 to 1')
    if lift and (picture or layers): raise ValueError('lift= lightens one shade colour: leave it out with picture= or layers=')
    color = _capped(color, ceiling)
    bumps = _normal_picture(normal_map) if normal_map is not None else None
    hold = _data_picture(normal_mask, 'normal_mask') if normal_mask is not None else None
    aim = _direction(rim_from) if rim_from is not None else None
    full, gone = rim_from_angle
    if not 0 <= full < gone <= 180: raise ValueError(f'rim_from_angle is (full, gone) in degrees, 0 <= full < gone <= 180, not {rim_from_angle!r}')
    near, far = math.cos(math.radians(full)), math.cos(math.radians(gone))
    if isinstance(on, bpy.types.Object): on = [on]
    else:
        try: on = None if isinstance(on, str) or on is None else list(on)
        except TypeError: on = None
    if on is None or not all(isinstance(o, bpy.types.Object) for o in on): raise ValueError('on= takes the objects that will wear the material: one object, or a list or collection of them (not names)')
    if bumps:
        worn = [o for o in bpy.data.objects if o.type == 'MESH' and any(s.material and s.material.name == name for s in o.material_slots)]
        bare = sorted({o.name for o in [*on, *worn] if o.type == 'MESH' and not o.data.uv_layers})
        if bare: raise ValueError(f'normal_map: {", ".join(bare[:4])} has no UV map, so the picture cannot be placed and its bends point anywhere. Unwrap it (uv_bake.unwrap)')
        outside = sorted({o.name for o in [*on, *worn] if o.type == 'MESH' and _far_outside(o.data)})
        if outside: raise ValueError(f'normal_map: the UV map of {", ".join(outside[:4])} runs far outside 0 to 1 (a map in millimetres, as head.uv_mm writes?), so the picture would repeat many times over. Unwrap it (uv_bake.unwrap)')
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if hasattr(mat, 'use_nodes') and not mat.use_nodes: mat.use_nodes = True
    n = _N(mat)
    if light not in bpy.data.objects: globals()['light']((-0.45, -0.65, 0.62), light)
    geo = n.add('NewGeometry')
    normal, view = geo.outputs['Normal'], geo.outputs['Incoming']
    vec = n.add('CombineXYZ')
    lamp = bpy.data.objects[light]
    for i in range(3):                                      # read the light's direction off the empty, live (driver paths count columns first)
        d = vec.inputs[i].driver_add('default_value').driver
        d.type, d.expression = 'SCRIPTED', 'v'
        var = d.variables.new(); var.name, var.type = 'v', 'SINGLE_PROP'
        var.targets[0].id, var.targets[0].data_path = lamp, f'matrix_world[2][{i}]'
    L = n.v('NORMALIZE', vec.outputs[0])
    bent = normal                                           # the normal that the tones read: the surface's own, or the one a normal map gives
    if bumps:
        img = n.add('TexImage'); img.image = bumps; img_bumps = img.outputs[0]
        node = n.add('NormalMap', {'Color': img_bumps})
        bent = node.outputs[0]
        if hold:                                            # normalise(bumpy + mask (plain - bumpy)). The map stands first: a writer that
            m = n.add('TexImage'); m.image = hold           # takes the first picture for a normal then never takes the mask for one
            back = n.add('VectorMath', operation='SCALE'); n.put(back, 0, n.v('SUBTRACT', normal, bent)); n.put(back, 'Scale', m.outputs[0])
            bent = n.v('NORMALIZE', n.v('ADD', bent, back.outputs[0]))
    lit = n.v('DOT_PRODUCT', bent, L)
    if lit_from: lit = lit_from(n, lit, L)                  # face_map: the value the tones are read from, drawn on a face
    if paint:
        a = n.add('Attribute', attribute_name=paint)
        lit = n.m('ADD', lit, n.m('MULTIPLY', n.m('SUBTRACT', a.outputs['Fac'], 0.5), 2.0))
    if texture == 'brush':                                  # an uneven, painted edge between the tones
        co = n.add('TexCoord').outputs['Object']
        lit = n.m('ADD', lit, n.m('MULTIPLY', n.m('SUBTRACT', n.add('TexNoise', {'Vector': co, 'Scale': 9 * texture_scale, 'Detail': 4.0}).outputs[0], 0.5), 0.5))
    if paint:                                               # after the brush, or its noise tears holes in a shade that lies just under the step
        # contact() and fringe_shade(): in shade where '<paint> edge' is over 0, whatever the sun. The attribute reads 0 where there is none
        under = n.step(n.add('Attribute', attribute_name=paint + ' edge').outputs['Fac'], 0.015, 0.03)
        dark = at - soft - .03 if deep is None else max(at - soft - .03, deep_at + soft)
        lit = n.m('ADD', lit, n.m('MULTIPLY', under, n.m('SUBTRACT', n.m('MINIMUM', lit, dark), lit)))
    rim_lit = lit                                           # the old rim is a clean edge: it asks the surface's own normal, not the map's
    if bumps and rim:
        rim_lit = n.v('DOT_PRODUCT', normal, L)
        if paint or texture == 'brush': rim_lit = n.m('ADD', rim_lit, n.m('SUBTRACT', lit, n.v('DOT_PRODUCT', bent, L)))
    tone = n.step(lit, at, soft)
    if cast:
        s = n.add('ShaderToRGB'); flat_ = n.add('BsdfDiffuse', {'Color': (1, 1, 1, 1)}); n.nt.links.new(flat_.outputs[0], s.inputs[0])
        if bumps: n.nt.links.new(bent, flat_.inputs['Normal'])     # or the sun's own edge would cut off what the map turns toward the light
        bw = n.add('RGBToBW', {'Color': s.outputs[0]}).outputs[0]
        tone = n.m('MINIMUM', tone, n.step(bw, 2.0, 0.8))         # the sun is far brighter than any sky, so only its shadow falls below this
    dark = shadow or (kind_shade(color, kind) if kind else shadow_of(color)); lit_col, dark_col = glow or color, glow_shadow or dark
    if picture:
        img = n.add('TexImage'); img.image = picture if isinstance(picture, bpy.types.Image) else bpy.data.images.load(bpy.path.abspath(str(picture)), check_existing=True)
        if img.image.colorspace_settings.name != 'sRGB': img.image.colorspace_settings.name = 'sRGB'          # setting it again would empty a picture that is not on disk yet
        lit_col = lit_picture = img.outputs[0]; k = [min(1.0, d / max(c, 1e-3)) for c, d in zip(lin(color)[:3], lin(dark)[:3])]
        x = n.add('Mix', data_type='RGBA', blend_type='MULTIPLY'); x.inputs[0].default_value = 1; n.nt.links.new(lit_col, x.inputs[6]); x.inputs[7].default_value = (*k, 1); dark_col = x.outputs[2]
    for layer in layers:
        attribute, colour = layer[0], _capped(layer[1], ceiling); under = layer[2] if len(layer) > 2 else kind_shade(colour, kind) if kind else shadow_of(as_hex(colour))
        ragged = n.m('MULTIPLY', n.m('SUBTRACT', n.add('TexNoise', {'Vector': geo.outputs['Position'], 'Scale': 1.4, 'Detail': 3.0}).outputs[0], 0.5), 0.7)
        here = n.step(n.m('ADD', n.add('Attribute', attribute_name=attribute).outputs['Fac'], ragged), 0.5, 0.005)
        dark_col = n.mix(here, dark_col, under); lit_col = n.mix(here, lit_col, colour)
    col = n.mix(tone, dark_col, lit_col)
    lifted = _hex_of(min(d * (1 + lift), d + .75 * max(0.0, c - d)) for c, d in zip(_rgb(color), _rgb(dark))) if lift else ''      # always under the lit paint
    if lift: col = n.mix(n.m('MULTIPLY', n.step(n.v('DOT_PRODUCT', bent, view), 0.8, 0.012), n.m('SUBTRACT', 1.0, tone)), col, lifted)
    if deep: col = n.mix(n.step(lit, deep_at, soft), glow_deep or (deep if isinstance(deep, str) else shadow_of(dark, 0.82)), col)
    if fade: col = n.mix(n.m('MULTIPLY', n.add('MapRange', {'Value': n.add('SeparateXYZ', {'Vector': geo.outputs['Position']}).outputs['Z'], 'From Min': fade[1], 'From Max': fade[2]}, interpolation_type='SMOOTHSTEP').outputs[0], 1.0), col, fade[0]) if len(fade) == 3 else col
    if texture in ('hatch', 'dots'):
        win = n.add('TexCoord').outputs['Window']; r = bpy.context.scene.render
        k = 90 * texture_scale
        mp = n.add('Mapping', {'Vector': win, 'Scale': (k * r.resolution_x / r.resolution_y, k, 1), 'Rotation': (0, 0, 0.78)}).outputs[0]
        sep = n.add('SeparateXYZ', {'Vector': mp})
        depth = n.m('MULTIPLY', n.m('SUBTRACT', at, lit), 0.9)              # heavier marks the further from the light
        if texture == 'dots':
            f = [n.m('SUBTRACT', n.m('FRACT', sep.outputs[i]), 0.5) for i in range(2)]
            d = n.m('SQRT', n.m('ADD', n.m('MULTIPLY', f[0], f[0]), n.m('MULTIPLY', f[1], f[1])))
        else: d = n.m('ABSOLUTE', n.m('SUBTRACT', n.m('FRACT', sep.outputs[0]), 0.5))
        col = n.mix(n.m('MULTIPLY', n.step(n.m('SUBTRACT', depth, d), 0.0, 0.06), 0.8), col, shadow_of(dark, 0.72))
    if band:
        sep = n.add('SeparateXYZ', {'Vector': n.add('TexCoord').outputs['Object']}); ang = n.m('ARCTAN2', sep.outputs[0], sep.outputs[1])
        teeth = n.m('ADD', n.m('MULTIPLY', n.m('SINE', n.m('MULTIPLY', ang, 23.0)), 0.30), n.m('MULTIPLY', n.m('SINE', n.m('MULTIPLY', ang, 41.0)), 0.22))
        d = n.m('DIVIDE', n.m('ABSOLUTE', n.m('SUBTRACT', sep.outputs[2], band[0])), band[1])
        col = n.mix(n.m('MULTIPLY', n.step(n.m('SUBTRACT', n.m('ADD', 0.62, teeth), d), 0.0, 0.05), tone), col, band[2])
    if shine:
        half = n.v('NORMALIZE', n.v('ADD', L, view))
        spec = n.v('DOT_PRODUCT', normal, half)
        col = n.mix(n.m('MULTIPLY', n.step(spec, 1 - shine_size * shine_size * 0.5, 0.004 + soft * 0.1), shine), col, highlight or light_of(color, 0.8))
    if rim:
        edge = n.step(n.m('SUBTRACT', 1.0, n.v('DOT_PRODUCT', normal, view)), 1 - rim_width, 0.03)
        col = n.mix(n.m('MULTIPLY', n.m('MULTIPLY', edge, n.step(rim_lit, 0.0, 0.2)), rim), col, rim_color)
    if aim is not None:
        way = _driven(n, aim) if isinstance(aim, bpy.types.Object) else aim
        edge = n.step(n.m('SUBTRACT', 1.0, n.v('DOT_PRODUCT', normal, view)), 1 - rim_width, 0.03)
        col = n.mix(n.m('MULTIPLY', n.m('MULTIPLY', edge, n.step(n.v('DOT_PRODUCT', normal, way), (near + far) / 2, near - far)), rim_from_strength), col, rim_from_color or rim_color)
    if bumps:                                               # a .glb writer takes the first picture it meets for the glow. This names it: the paint, else the normal map.
        col = n.mix(1.0, lit_picture if picture else img_bumps, col)      # factor 1: what is drawn is col, and the mask is never the file's picture
    em, out = n.add('Emission', {'Color': col}), n.add('OutputMaterial')
    n.nt.links.new(em.outputs[0], out.inputs['Surface'])
    mat.diffuse_color = lin(glow or color)
    made = {'base': color, 'shadow': dark, 'deep': (deep if isinstance(deep, str) else shadow_of(dark, 0.82)) if deep else '', 'rim': rim_color if rim else '', 'band': band[2] if band else '', 'fade': fade[0] if fade else '', 'rim_from': (rim_from_color or rim_color) if aim is not None else '', 'normal_map': bumps.name if bumps else ''}
    made.update(kind=kind or '', lift=lifted)
    mat['cel'] = {**{k: v for k, v in made.items() if isinstance(v, str) and v}, 'at': float(at), 'soft': float(soft)}     # a file that leaves Blender holds none of this: leaving.note names them
    return mat


def flat(name, color, strength=1.0, light=False):
    """One colour with no shading. It is a Background node wired to the output: it renders exactly as an Emission node does, in Eevee and in
    Cycles, and it is the layout Blender exports as an unlit material with its colour. A file holds the colour and not the strength.
    light=True says the thing should shine: an Emission node, which a file keeps as emission with its strength, and which an engine blooms
    and exposes like a lamp. Which of the two is made depends on `light` alone, never on the strength."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if hasattr(mat, 'use_nodes') and not mat.use_nodes: mat.use_nodes = True
    n = _N(mat); out = n.add('OutputMaterial')
    one = n.add('Emission' if light else 'Background', {'Color': lin(color), 'Strength': strength})
    n.nt.links.new(one.outputs[0], out.inputs['Surface'])
    mat.diffuse_color = lin(color)
    return mat


def look(objects, path, glb=None):
    """The look of these objects as data beside their .glb: 'fish.look.json' for 'fish.glb'. It holds the colours, the shadow edge, the light,
    the outline widths and more, read from the materials themselves, for an engine to rebuild what the .glb does not hold. The fields, the
    shading formula and what is left out: references/look-file.md. Returns look.report(path): the checks of the file against the .glb."""
    import look as lk
    return lk.write(objects, path, glb)


# ------------------------------------------------------------------ lines
def _ink_material(color):
    if not isinstance(color, str): raise ValueError(f'color= of a line is "#rrggbb", not {color!r}')
    lin(color)                                              # a word that is no colour is refused before a material is made
    mat = bpy.data.materials.get('ink ' + color) or bpy.data.materials.new('ink ' + color)
    if hasattr(mat, 'use_nodes') and not mat.use_nodes: mat.use_nodes = True
    n = _N(mat)                                              # seen from its back it is invisible; that is the whole trick
    face, clear, em, mix, out = n.add('NewGeometry').outputs['Backfacing'], n.add('BsdfTransparent'), n.add('Emission', {'Color': lin(color)}), n.add('MixShader'), n.add('OutputMaterial')
    n.nt.links.new(face, mix.inputs[0]); n.nt.links.new(em.outputs[0], mix.inputs[1]); n.nt.links.new(clear.outputs[0], mix.inputs[2]); n.nt.links.new(mix.outputs[0], out.inputs['Surface'])
    mat.use_backface_culling = True
    mat.use_backface_culling_shadow = True; mat.surface_render_method = 'DITHERED'
    mat['cel_ink'] = color                                   # the mark that tells ink from paint, whatever either is named
    return mat


def _clamp(value):
    if not (isinstance(value, numbers.Real) and not isinstance(value, bool) and 0 <= value <= 1): raise ValueError(f'clamp is the share of a gap that the line may take, from 0 (off) to 1 (about .45 is usual), not {value!r}')
    return float(value)


GAP = 'ink gap'                                             # the vertex group that holds what clamp= leaves of the width at every point


def _sharers(obj):
    """The other objects of the scene on the same mesh."""
    return [o for o in bpy.context.scene.objects if o != obj and o.data == obj.data] if obj.data.users > 1 else []


def _stack(o): return [(m.type, m.show_viewport) for m in o.modifiers if m.name != 'ink'], [round(abs(x), 6) for x in o.matrix_world.to_scale()]


def _gapped(obj, width, clamp, group, d=None, joined=None):
    """The group that a line with clamp= is grown by: the share of the width that the room in front of each point leaves, times the
    share of `group` when one is given. Without clamp, `group` itself, and what an earlier clamp wrote is removed, unless another
    object on the same mesh still draws its line with it."""
    import cel_check
    mesh = obj.type == 'MESH'; old = obj.vertex_groups.get(GAP) if mesh else None
    if not clamp:
        others = _sharers(obj) if mesh else []
        if mesh: cel_check._forget_pose(obj)
        if old and not any(m.name == 'ink' and m.vertex_group == GAP for o in others for m in o.modifiers): obj.vertex_groups.remove(old)
        return group
    if not mesh: raise ValueError(f'{obj.name}: clamp= thins a line point by point, which takes a mesh; a {obj.type.lower()} takes an outline without it')
    if old: obj.vertex_groups.remove(old)
    others = _sharers(obj); bpy.context.view_layer.update()
    odd = [o.name for o in others if _stack(o) != _stack(obj)]
    if odd: raise ValueError(f'{obj.name}: {", ".join(odd[:4])} uses the same mesh at another scale or with other modifiers, and the clamp is kept on the mesh. Make the mesh its own first (obj.data = obj.data.copy())')
    left, spared = cel_check._room(obj, width, clamp, d)
    for o in others:                                        # one mesh, one set of weights: each point keeps the least share that any of them needs
        more, also = cel_check._room(o, width, clamp, d); left = [min(a, b) for a, b in zip(left, more)]; spared |= also
    said = []
    if others: said.append(note(f'{obj.name} shares its mesh with {", ".join(o.name for o in others[:4])}: they were all measured, and each point keeps the thinnest line that any of them needs'))
    if joined is not None: joined |= spared                 # several objects: said once, by ink()
    elif spared: said.append(_left_joined(spared))
    if said: finding.done(said, '', 'toon.ink')
    own = obj.vertex_groups.get(group) if group else None
    if own: left = [x * next((g.weight for g in v.groups if g.group == own.index), 0.0) for x, v in zip(left, obj.data.vertices)]
    new = obj.vertex_groups.new(name=GAP)
    for i, x in enumerate(left): new.add([i], x, 'REPLACE')
    return GAP


def _left_joined(spared):
    names = sorted({x for pair in spared for x in pair})
    return note(f'the clamp left alone what lies between joined pieces of one material ({", ".join(names[:6])}{f" and {len(names) - 6} more" if len(names) > 6 else ""}): there the line keeps its width',
                'Where that is a real gap (fingers made apart), give a piece its own material, or thin it with a vertex group')


def _edit_mode(obj):
    if getattr(obj, 'mode', 'OBJECT') == 'EDIT': raise ValueError(f'{obj.name}: leave edit mode first (bpy.ops.object.mode_set(mode="OBJECT")); a mesh in edit mode cannot be measured or outlined')


def _is_ink(mat):
    """Made by this file: its mark and its name agree. A file saved before the mark: the kit's name, 'ink #...', and wired as ink is. A name
    alone tells nothing ('ink blue' may be a paint), and neither does the wiring (a cape with a lining turns by Backfacing too)."""
    if not mat: return False
    mark = mat.get('cel_ink')
    if mark: return mat.name.split('.')[0] == 'ink ' + mark      # a copy under another name is a paint of yours
    try: return mat.name.startswith('ink #') and leaving.drawn(mat) == 'ink'
    except RecursionError: return False


def _paint_of(mat):
    """(the lit paint, its kind or None, why it had to be guessed or None) of a material, for a line tinted by it."""
    cel = mat.get('cel') if mat else None
    if cel and cel.get('base'): return cel['base'], cel.get('kind') or None, None
    if not mat: return '#808080', None, 'an empty material slot has no paint'
    nodes = leaving._graph(mat)
    if any(n.bl_idname == 'ShaderNodeShaderToRGB' for n in nodes):      # toon made by hand: what lights the ramp is not the paint
        ramps = [n for n in nodes if n.bl_idname == 'ShaderNodeValToRGB']
        if len(ramps) == 1 and any(l.to_node.bl_idname in ('ShaderNodeEmission', 'ShaderNodeBackground', 'ShaderNodeOutputMaterial') for l in ramps[0].outputs[0].links):
            return _hex_of(_rgb(max((e.color for e in ramps[0].color_ramp.elements), key=lambda c: _luma(c[:3])))), None, None
        return _hex_of(_rgb(mat.diffuse_color)), None, f'{mat.name} is shaded by hand, and its paint could only be guessed from its viewport colour'
    for n in nodes:
        sock = n.inputs.get('Base Color') or (n.inputs.get('Color') if n.bl_idname in ('ShaderNodeEmission', 'ShaderNodeBackground', 'ShaderNodeBsdfDiffuse') else None)
        if sock and not sock.is_linked: return _hex_of(_rgb(sock.default_value)), None, None
    return _hex_of(_rgb(mat.diffuse_color)), None, f'{mat.name} has no plain Base Color to read'


def _paint_slots(obj): return [i for i, s in enumerate(obj.material_slots) if not _is_ink(s.material)]


def _check_ink(obj, tint, color, taper=None):
    """Every refusal of a line, made before anything is taken off the object."""
    if not tint: _ink_material(color)
    if taper is not None:
        try: z0, z1 = taper; float(z1) - float(z0)
        except (TypeError, ValueError): raise ValueError(f'taper=(z0, z1), two heights in the object\'s own units, not {taper!r}') from None
    if not obj.data.materials or (tint and not _paint_slots(obj)): raise ValueError(f'{obj.name}: give it its colour before its line')
    if not tint: return
    mine = [obj.material_slots[i].material for i in _paint_slots(obj)]
    unlike = [o.name for o in _sharers(obj) if [o.material_slots[i].material for i in _paint_slots(o)] != mine]
    if unlike: raise ValueError(f'{obj.name}: {", ".join(unlike[:4])} uses the same mesh with other paints on its material slots, and a tinted line is kept on the mesh, '
                             'one colour a paint. Make the mesh its own first (obj.data = obj.data.copy()), or take a plain line')


def _paints_first(obj, paints):
    """Leave only the paints among the materials of the data, in their order; faces and slots held by the object follow them."""
    me = obj.data; n = len(me.materials)
    if paints == list(range(len(paints))):
        while len(me.materials) > len(paints): me.materials.pop(index=len(me.materials) - 1)
        return
    faces = getattr(me, 'polygons', None) or getattr(me, 'body_format', None) or getattr(me, 'splines', ())      # a text keeps them by letter
    index = [min(f.material_index, n - 1) for f in faces]
    held = {o: [(s.link, s.material) for s in o.material_slots] for o in bpy.data.objects if o.data == me}
    data = list(me.materials); me.materials.clear()
    for i in paints: me.materials.append(data[i])
    for o, slots in held.items():
        for new, old in enumerate(paints):
            link, mat = slots[old]
            if link == 'OBJECT': o.material_slots[new].link = 'OBJECT'; o.material_slots[new].material = mat
    for f, i in zip(faces, index): f.material_index = max(0, sum(p <= i for p in paints) - 1)      # a face on an ink slot goes to the paint before it


def _ink_slots(obj, color, tint):
    """Put the ink material, or with tint one for each paint, into the mesh. -> the slot of the ink for each slot of paint."""
    mats = obj.data.materials; paints = _paint_slots(obj); inks = len(obj.material_slots) - len(paints)
    if tint or inks > 1 or paints != list(range(len(paints))): _paints_first(obj, paints)      # a paint added after a line, or lines of other colours
    if not tint:
        mat = _ink_material(color)
        if mat.name not in mats: mats.append(mat)
        slots = [list(mats).index(mat)] * len(mats)
    else:
        n = len(mats); guessed = []
        for i in range(n):
            paint, kind, why = _paint_of(obj.material_slots[i].material)
            if why: guessed.append(note(f'{obj.name}: {why}: its line is a tint of {paint}', 'Make the material with toon.toon, or give it a plain colour, and call ink again'))
            mats.append(_ink_material(line_of(paint, kind)))
        if guessed: finding.done(guessed, '', 'toon.ink')
        slots = [n + i for i in range(n)] * 2
    lined = [o for o in _sharers(obj) if o.modifiers.get('ink')]      # one mesh, one set of ink: their lines follow the slots
    for o in lined: o.modifiers['ink'].material_offset = slots[0]
    for o in [obj, *lined]:
        if tint: o['ink_tint'] = True
        elif 'ink_tint' in o: del o['ink_tint']
    return slots


def ink(obj, width, color='#3a2a35', group=None, taper=None, clamp=0.0, _scene=None, tint=False):
    """The outline: a copy of the skin, turned inside out and grown a little, so only its rim shows. Even all round, and it moves with rigs.
    tint=True: color is not used; the line round each material is a dark tint of its own paint, warmer on skin (line_of). The tint is taken
    when the line is made: after changing a paint call ink again (cel_check.check says so). Objects on one mesh share one line.
    group: a vertex group that scales the width (0 no line). taper=(z0, z1) thins the line toward z1, in the object's own heights.
    For a line of the same thickness on screen at any distance, take width from px(). obj may be a list of objects: with clamp= the
    scene is then measured once for all of them, which is many times faster than one call for each.
    clamp: the share of a gap that the line may take, 0 off, about .45 usual. From each point the free distance along its normal, to the
    nearest surface that faces it and is not its own neighbourhood, is measured on the meshes as drawn (all visible ones, so a collar
    knows the neck); the line there is at most clamp times that. Elsewhere it keeps the width. It is measured once, as the scene stands,
    and stored in the vertex group 'ink gap': fingers spread afterwards keep their thin line, fingers closed afterwards can fill
    again. Measure it in the tightest pose, or call ink() again for each pose, and after moving or adding what the line should give room
    to; cel_check.check says when the shape is not the one measured. The width lives on the points of the stored mesh: a coarse one
    (a plain box) can only thin whole sides. Two lines meet in a gap: each takes its share, so keep it under .5."""
    clamp = _clamp(clamp)
    if isinstance(obj, (list, tuple)) or isinstance(obj, bpy.types.bpy_prop_collection):
        several = list(obj)
        for o in several: _edit_mode(o); _check_ink(o, tint, color, taper)      # every refusal before the first line comes off
        for o in several:                                   # old lines off first, then the scene is measured once for all of them
            if o.modifiers.get('ink'): o.modifiers.remove(o.modifiers['ink'])
            if o.type == 'MESH': _drop_shell(o)
        import cel_check
        d = cel_check._scene_for([o for o in several if o.type == 'MESH']) if clamp else None
        joined = set(); out = [ink(o, width, color, group, taper, clamp, (d, joined), tint) for o in several]
        if joined: finding.done([_left_joined(joined)], '', 'toon.ink')
        return out
    _edit_mode(obj); _check_ink(obj, tint, color, taper)
    old = obj.modifiers.get('ink')                          # off before the slots change: an earlier shell uses them
    if old: obj.modifiers.remove(old)
    if obj.type == 'MESH': _drop_shell(obj)
    slots = _ink_slots(obj, color, tint)
    if taper and obj.type == 'MESH':
        group = group or 'ink width'
        g = obj.vertex_groups.get(group) or obj.vertex_groups.new(name=group)
        for v in obj.data.vertices: g.add([v.index], max(0.05, min(1, 1 - 0.85 * (v.co.z - taper[0]) / ((taper[1] - taper[0]) or 1))), 'REPLACE')
    group = _gapped(obj, width, clamp, group, *(_scene or ()))
    m = obj.modifiers.new('ink', 'SOLIDIFY')
    m.thickness, m.offset, m.use_flip_normals, m.use_rim = -width, -1, True, False          # grown outward, inside out
    m.offset, m.thickness = 1, width
    m.material_offset = slots[0]
    m.use_quality_normals = True
    if group and obj.type == 'MESH': m.vertex_group = group
    return m


SHELL = 'ink_shell'                                         # a face attribute: 1 on the faces of an outline that ink_mesh put in the mesh


def _drop_shell(obj):
    """Take an outline made by ink_mesh out of the mesh again. Returns how many faces went."""
    me = obj.data
    if SHELL not in me.attributes: return 0
    bm = bmesh.new(); bm.from_mesh(me); mark = bm.faces.layers.int.get(SHELL); gone = [f for f in bm.faces if f[mark]]
    if gone: bmesh.ops.delete(bm, geom=gone, context='FACES'); bm.to_mesh(me)
    bm.free(); me.attributes.remove(me.attributes[SHELL]); me.update()
    for k in ('ink_mesh', 'ink_mesh_scale', 'ink_mesh_taper'):
        if k in obj: del obj[k]
    return len(gone)


def _gap(obj, stored=False):
    """How far an outline that ink_mesh put in a mesh stands off the surface: the median distance, in the object's own units, from the points of
    the shell to the nearest face of the skin, once the modifiers have run, or in the mesh as stored. None when the mesh holds no outline."""
    from mathutils.bvhtree import BVHTree
    ev = None if stored else obj.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = obj.data if stored else ev.to_mesh()
    try:
        slots = {i for i, m in enumerate(me.materials) if _is_ink(m)}
        shell = [p for p in me.polygons if p.material_index in slots]; skin = [p for p in me.polygons if p.material_index not in slots]
        if not shell or not skin: return None
        tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in skin])
        d = sorted(tree.find_nearest(me.vertices[i].co)[3] for i in {i for p in shell for i in p.vertices})
        return d[len(d) // 2]
    finally:
        if ev: ev.to_mesh_clear()


def ink_mesh(obj, width, color='#3a2a35', group=None, modifiers=False, clamp=0.0, tint=False):
    """The outline inside the mesh itself, for a file that leaves Blender. ink() is a modifier, and an exported file holds a modifier only when
    all modifiers are applied, which throws the shape keys away. This adds the shell to the mesh as real faces: a copy of every point, pushed
    out by `width` along its normal and turned inside out, with the ink material, the same vertex groups, and every shape key grown from its
    own shape. A .glb then holds one mesh in two parts that share one skin and one set of shape-key weights, so nothing has to be kept in step
    by the engine. The shell arrives one-sided: an engine that hides back faces shows only its rim.
    It replaces the ink() modifier and an earlier ink_mesh; width 0 only removes. group: a vertex group that scales the width, as in ink().
    Which mesh the width is for has to be said, because a modifier that reshapes the mesh afterwards (Subdivision, Bevel) reshapes the shell too:
    modifiers=False: as wide as asked on the mesh as stored. That is what a file holds when it is written without Apply Modifiers, the only
        way shape keys survive. In Blender's own picture the line is then thinner under such a modifier: cel_check.check measures it.
    modifiers=True: as wide as asked once the object's modifiers have run, for Blender's own picture and for a file written with Apply
        Modifiers. The shell is made wider in the stored mesh to make up for what the modifiers take; cel_check.leaving says what a file
        without them holds. Call it again after changing the modifiers.
    tint: as in ink().
    clamp: as in ink(), with the same vertex group; the shape keys grow by the shares measured on the shape as it stands.
    Run mesh_check before this, not after: the shell doubles the point count and is inside out on purpose. Returns the number of faces added."""
    clamp = _clamp(clamp)
    if obj.type != 'MESH': raise ValueError(f'{obj.name}: ink_mesh needs a mesh')
    _edit_mode(obj)
    if width: _check_ink(obj, tint, color)
    old = obj.modifiers.get('ink')
    if old: obj.modifiers.remove(old)
    _drop_shell(obj)
    if not width: return 0
    group = _gapped(obj, width, clamp, group)
    added = _shell(obj, width, color, group, tint); scale = 1.0
    if modifiers:
        bpy.context.view_layer.update(); base = _gap(obj, stored=True)
        for _ in range(5):                                  # widen the stored shell until the line the modifiers leave is the one asked for
            got = _gap(obj)
            if not got or not base or abs(got / base - 1) < 0.02: break
            scale *= base / got; _drop_shell(obj); added = _shell(obj, width * scale, color, group, tint); bpy.context.view_layer.update()
    obj['ink_mesh'] = float(width); obj['ink_mesh_scale'] = float(scale)
    g = obj.vertex_groups.get(group) if group else None
    w = [next((x.weight for x in v.groups if x.group == g.index), 0.0) for v in obj.data.vertices] if g else [1.0]
    obj['ink_mesh_taper'] = [min(w), max(w)]                  # the look file says when a line varies, and a mesh alone does not show it well
    return added


def _shell(obj, width, color, group, tint=False):
    me = obj.data; slots = _ink_slots(obj, color, tint)
    keys = me.shape_keys.key_blocks if me.shape_keys else None
    normals = {kb.name: kb.normals_vertex_get() for kb in keys} if keys else None      # each shape grows along its own normals, so a smile keeps an even line
    rest = [v.normal.copy() for v in me.vertices]           # one normal a point, shared by its faces: the shell cannot tear at a hard edge
    g = obj.vertex_groups.get(group) if group else None
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    mark = bm.faces.layers.int.new(SHELL); dl = bm.verts.layers.deform.active
    src = [v for v in bm.verts if v.link_faces]              # a loose point or edge has no surface to outline, and would stay behind when the shell is taken out
    w = [width * ((v[dl].get(g.index, 0.0) if dl else 0.0) if g else 1.0) for v in bm.verts]
    made = bmesh.ops.duplicate(bm, geom=src + [e for e in bm.edges if e.link_faces] + bm.faces[:]); twin = made['vert_map']
    faces = [f for f in made['geom'] if isinstance(f, bmesh.types.BMFace)]
    if keys:
        for kb in keys:
            sl = bm.verts.layers.shape[kb.name]; n = normals[kb.name]
            for v in src: twin[v][sl] = v[sl] + Vector(n[3 * v.index:3 * v.index + 3]) * w[v.index]
        first = bm.verts.layers.shape[keys[0].name]
        for v in src: twin[v].co = twin[v][first]         # the mesh's own points are the first shape
    else:
        for v in src: twin[v].co = v.co + rest[v.index] * w[v.index]
    bmesh.ops.reverse_faces(bm, faces=faces)
    for f in faces: f.material_index = slots[min(f.material_index, len(slots) - 1)]; f[mark] = 1
    bm.to_mesh(me); bm.free(); me.update()
    return len(faces)


def px(pixels, at, cam=None):
    """World width that shows as this many pixels at the point `at`. 2 to 3 px at 1080 lines is a clean anime line; 5 to 6 is a sticker."""
    sc = bpy.context.scene; cam = cam or sc.camera; r = sc.render
    w, h = r.resolution_x, r.resolution_y
    if cam.data.type == 'ORTHO': return pixels * cam.data.ortho_scale / max(w, h)
    at = at.matrix_world.translation if hasattr(at, 'matrix_world') else Vector(at)
    d = -(cam.matrix_world.inverted() @ at).z
    return pixels * d * cam.data.sensor_width / cam.data.lens / max(w, h)


def creases(obj, width, angle=40, color='#3a2a35', material_edges=True, lift=0.3, only=None):
    """Lines inside the form: along edges sharper than `angle` and where one material meets another. Drawn as thin tapered cords, so they thin
    out at their ends the way a pen does. only=function(edge middle) picks which to keep: fewer lines nearly always look better."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    was = [(m, m.show_viewport) for m in obj.modifiers if m.name == 'ink']
    for m, _ in was: m.show_viewport = False
    dg.update(); ev = obj.evaluated_get(dg); me = ev.to_mesh()
    bm = bmesh.new(); bm.from_mesh(me); ev.to_mesh_clear()
    for m, s in was: m.show_viewport = s
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=max(obj.dimensions) * 1e-5)
    bm.normal_update()
    pick = {e for e in bm.edges if len(e.link_faces) == 2 and (e.calc_face_angle(0) > math.radians(angle) or (material_edges and e.link_faces[0].material_index != e.link_faces[1].material_index))
            and (only is None or only((e.verts[0].co + e.verts[1].co) / 2))}
    cu = bpy.data.curves.new(obj.name + ' lines', 'CURVE'); cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = '3D', width / 2, 1, True
    while pick:                                             # chain loose edges into long strokes
        e = pick.pop(); chain = [e.verts[0], e.verts[1]]
        for end in (1, 0):
            while True:
                v, prev = (chain[-1], chain[-2]) if end else (chain[0], chain[1])
                best = None
                for x in v.link_edges:
                    if x in pick:
                        o = x.other_vert(v); c = (v.co - prev.co).normalized().dot((o.co - v.co).normalized()) if (o.co - v.co).length else -1
                        if c > 0.5 and (best is None or c > best[0]): best = (c, x, o)
                if not best: break
                pick.discard(best[1]); chain.append(best[2]) if end else chain.insert(0, best[2])
        closed = chain[0] is chain[-1] and len(chain) > 3
        if closed: chain.pop()
        sp = cu.splines.new('POLY'); sp.points.add(len(chain) - 1); sp.use_cyclic_u = closed
        L = len(chain)
        for i, v in enumerate(chain):
            sp.points[i].co = (*(v.co + v.normal * width * lift), 1)
            sp.points[i].radius = 1 if closed or L < 4 else max(0.15, min(1, 5 * i / (L - 1), 5 * (L - 1 - i) / (L - 1)))
    bm.free()
    o = bpy.data.objects.new(obj.name + ' lines', cu); bpy.context.scene.collection.objects.link(o)
    o.parent = obj; cu.materials.append(flat('line ' + color, color))
    return o


# ------------------------------------------------------------------ the shape of the shadows
def _far_outside(me):
    """Whether the UV map that a normal map would use runs over more than 20 pictures."""
    layer = next((l for l in me.uv_layers if l.active_render), None)
    return layer is not None and any(abs(c) > 20 for d in layer.data for c in d.uv)


def round_normals(obj, centre=None, amount=1.0, squash=(1, 1, 1), box=False, mask=None, chin=0.0, widths=(), smooth=0):
    """Shade the object as if it were a simple ball or egg, whatever its real bumps. Faces, hair and foliage need this: their own normals break
    the light into crumbs, and a clean single shadow edge is what reads as drawn. The normals are custom normals: they leave in a .glb.

    For a face, as on an egg (after the shading of aVersionOfReality's box and of anime-pilot; object space, the face looking to -Y):
    box=True takes the egg from the object's bounds, whatever the mesh. mask(point, normal) -> 0 keeps the mesh's own normal, 1 takes the egg's
    (figure: head.face_mask keeps back, ears and the underside of the chin). chin turns the lowest third downward, so that chin and jaw turn
    from a high light (0.4 is a start). widths: (height, factor) pairs, heights from 0 at the bottom of the object to 1 at its top: over 1 the
    shade at that height comes sooner from the sides, under 1 later. smooth: rounds of averaging each normal with its neighbours', over
    the whole mesh, masked or not: small waves in the shade's edge go (at the crown and sides too), cheek and nose stay (10 to 40 on a head
    of some 13,000 points)."""
    if isinstance(smooth, bool) or not isinstance(smooth, int) or smooth < 0: raise ValueError(f'round_normals: smooth={smooth!r} is a number of rounds, 0 or more')
    if isinstance(chin, bool) or not isinstance(chin, (int, float)): raise ValueError(f'round_normals: chin={chin!r} is a number, such as .4')
    if mask is not None and not callable(mask): raise ValueError(f'round_normals: mask={mask!r} is a function(point, normal), such as head.face_mask')
    if not isinstance(widths, (tuple, list)) or not all(isinstance(w, (tuple, list)) and len(w) == 2 and all(isinstance(v, (int, float)) for v in w) for w in widths): raise ValueError(f'round_normals: widths={widths!r} is a list of (height, factor) pairs')
    me = obj.data; co = [v.co for v in me.vertices]
    kept = me.attributes.get('skin normal')           # a point that a shape key will move elsewhere (the lids of eye_set) is shaded as the skin it was cut from
    own = lambda i, n: Vector(kept.data[i].vector) if kept and Vector(kept.data[i].vector).length > .5 else n
    low, high = (Vector(g(p[i] for p in co) for i in range(3)) for g in (min, max))
    if box:
        c = (low + high) / 2 if centre is None else Vector(centre); squash = tuple(max((high[i] - low[i]) / 2, 1e-9) * squash[i] for i in range(3))
    else: c = Vector(centre) if centre is not None else sum(co, Vector()) / len(co)
    steps = sorted(widths); out = []
    for i, v in enumerate(me.vertices):
        d = v.co - c; d = Vector((d.x / squash[0], d.y / squash[1], d.z / squash[2]))
        h = (v.co.z - low.z) / max(high.z - low.z, 1e-9)
        if steps:
            k = next((k for k, (at, _) in enumerate(steps) if h <= at), len(steps)); (a, f), (b, g) = steps[max(k - 1, 0)], steps[min(k, len(steps) - 1)]
            d.x *= f + (g - f) * max(0.0, min(1.0, (h - a) / (b - a))) if b > a else f
        d.normalize()
        if chin and h < 1 / 3: t = 1 - 3 * h; d.z -= chin * t * t * (3 - 2 * t); d.normalize()
        normal = own(i, v.normal)
        share = amount if mask is None else amount * max(0.0, min(1.0, mask(v.co, normal)))
        out.append(normal.lerp(d, share).normalized())
    near = [[] for _ in out]
    for a, b in (e.vertices for e in me.edges) if smooth else ():
        near[a].append(b); near[b].append(a)
    for _ in range(smooth):
        out = [(n + sum((out[j] for j in near[i]), Vector()) / len(near[i])).normalized() if near[i] else n for i, n in enumerate(out)]
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    if kept:                                          # held as they are: normals stored against the faces would turn over with the folding lids
        old = me.attributes.get('custom_normal')
        if old: me.attributes.remove(old)
        me.attributes.new('custom_normal', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', [c for n in out for c in n])
        me.update()
    else: me.normals_split_custom_set_from_vertices(out)
    return obj


def paint(obj, value, name='shade'):
    """Write the grey map that toon(paint=name) reads. value(point, normal) -> 0 always in shadow, 0.5 leave it to the light, 1 always lit."""
    a = obj.data.attributes.get(name) or obj.data.attributes.new(name, 'FLOAT', 'POINT')
    a.data.foreach_set('value', [value(v.co, v.normal) for v in obj.data.vertices])
    return obj


# ------------------------------------------------------------------ contact shade: the dark where one thing lies on another
# The method is Andrew DiZenzo's (anime-pilot, MIT): rays once, in the rest pose, into the map that toon(paint=) reads. The code is ours.
TALL = 1.7                                                  # the figure that the lengths below are for, in metres; another is measured and scaled to it
HEAD = .24                                                  # and its head, for fringe_shade
LAYERS = ('contact', 'fringe')                              # what is worked out, each kept apart from what was painted by hand
_LIFT, _THIN, _FULL = .0013, .004, .3         # rays start this far off; what stands less than this over a point casts nothing on it; full at this coverage
_NEAR = 4                                                   # how a hit counts by its distance: 1 - (distance / reach) ** this
_LINE = .45                                                  # covered more than this share is in shade: where it changes, the edge is drawn
_FADE = 1.6                                                  # the distance to the edge is kept up to this many edges of the mesh
_LEAST = 15e-4                                                # a shade, or a gap in one, of less than this area is not drawn, square metres
_HANG = .6                                                   # the width of what swings, materials of kind 'hair', unless power= says
_SELF = 3.0                                                 # a mesh shades itself only within this many reaches, walked along it: further round is another limb


def _many(given, what):
    """Mesh objects from one, a list (lists in it too, as figure.hair returns), a kit Head or Body, or a collection (its meshes)."""
    if given is None: return []
    if isinstance(given, bpy.types.Collection): given = [o for o in given.all_objects if o.type == 'MESH']
    elif not isinstance(given, (list, tuple, set, bpy.types.bpy_prop_collection)): given = [given]
    out = []
    for o in given:
        if isinstance(o, (list, tuple, bpy.types.Collection)): found = _many(o, what)
        else:
            thing = bpy.data.objects.get(o) if isinstance(o, str) else getattr(o, 'mesh', o)
            if getattr(thing, 'type', None) != 'MESH': raise ValueError(f'{what}: takes mesh objects or their names, not {getattr(o, "name", o)!r}')
            _edit_mode(thing); found = [thing]
        out += [x for x in found if x not in out]
    return out


class _Rest:
    """Every armature in its rest pose and every outline off, for as long as the rays are cast, and then all as it was."""
    def __enter__(self):
        self.rigs = [a for a in bpy.data.armatures if a.pose_position != 'REST']
        self.lines = [m for o in bpy.data.objects if o.type == 'MESH' for m in o.modifiers if m.type == 'SOLIDIFY' and m.use_flip_normals and m.show_viewport]
        for a in self.rigs: a.pose_position = 'REST'
        for m in self.lines: m.show_viewport = False
        bpy.context.view_layer.update()
        return bpy.context.evaluated_depsgraph_get()

    def __exit__(self, *_):
        for a in self.rigs: a.pose_position = 'POSE'
        for m in self.lines: m.show_viewport = True
        bpy.context.view_layer.update()


def _surface(obj, depsgraph):
    """(points, faces) in the world of an object as it is drawn, without an outline that ink_mesh put in it."""
    ev = obj.evaluated_get(depsgraph); me = ev.to_mesh(); M = obj.matrix_world
    try:
        shell = me.attributes.get(SHELL)
        faces = [tuple(p.vertices) for p in me.polygons if not (shell and shell.data[p.index].value)]
        return [M @ v.co for v in me.vertices], faces
    finally: ev.to_mesh_clear()


def _figure_height(meshes, depsgraph):
    """The height of what is dressed: of its rig when it has one, so that a few garments alone are measured like the whole figure."""
    rigs = {m.object for o in meshes for m in o.modifiers if m.type == 'ARMATURE' and m.object}
    rigs |= {o.parent for o in meshes if o.parent and o.parent.type == 'ARMATURE'}
    z = [(r.matrix_world @ p).z for r in rigs for b in r.data.bones if b.use_deform for p in (b.head_local, b.tail_local)]      # a control bone overhead is no part of the figure
    if not z: z = [p.z for o in meshes for p in _surface(o, depsgraph)[0]]
    return max(z) - min(z) if z else 0.0


def _hemisphere(count):
    """Directions evenly over the half ball round +Z, on a golden-angle spiral."""
    out = []
    for i in range(count):
        z = 1 - (i + .5) / count; r = math.sqrt(1 - z * z); a = i * 2.39996323
        out.append(Vector((r * math.cos(a), r * math.sin(a), z)))
    return out


def _above(d):
    """How much a ray counts, by the way it goes: light comes from above, so a hem darkens what is under it and barely what is over it."""
    return ((1 + d.z) / 2) ** 2 + .05


class _Mesh:
    """One object's surface as a graph, to tell what lies near along it from what only lies beside it. Points close to each other along the
    surface are walked as one patch, no wider than `patch`, or a fine mesh would take minutes."""
    def __init__(self, points, faces, patch):
        from mathutils.kdtree import KDTree
        self.points, self.faces = points, faces
        next_ = [set() for _ in points]
        for f in faces:
            for a, b in zip(f, f[1:] + f[:1]): next_[a].add(b); next_[b].add(a)
        self.near = KDTree(len(points)); [self.near.insert(p, i) for i, p in enumerate(points)]; self.near.balance()
        self.island = [-1] * len(points); self.patch = [-1] * len(points); seeds = []; self.walked = {}
        for i in range(len(points)):
            if self.island[i] < 0:
                todo = [i]; self.island[i] = i
                while todo:
                    for j in next_[todo.pop()]:
                        if self.island[j] < 0: self.island[j] = i; todo.append(j)
            if self.patch[i] < 0:
                todo = [i]; self.patch[i] = len(seeds)
                while todo:
                    for j in next_[todo.pop()]:
                        if self.patch[j] < 0 and (points[j] - points[i]).length < patch: self.patch[j] = len(seeds); todo.append(j)
                seeds.append(points[i])
        self.next = [{} for _ in seeds]
        for i, others in enumerate(next_):
            for j in others:
                a, b = self.patch[i], self.patch[j]
                if a != b: self.next[a][b] = (seeds[a] - seeds[b]).length

    def walk(self, point, far):
        """{patch: how far from the patch of this point along the surface}, up to far."""
        import heapq
        start = self.patch[point]
        if start not in self.walked:
            got = {start: 0.0}; todo = [(0.0, start)]
            while todo:
                d, i = heapq.heappop(todo)
                if d > got[i]: continue
                for j, step in self.next[i].items():
                    if d + step < got.get(j, far): got[j] = d + step; heapq.heappush(todo, (d + step, j))
            self.walked[start] = got
        return self.walked[start]


def _facing(mesh):
    """The normal of the surface at each point, from its faces. Custom normals (round_normals, cut=) bend vertex.normal to shade a thing as
    another shape, and rays cast round a bent one go back into the surface."""
    out = [Vector() for _ in mesh.vertices]
    for p in mesh.polygons:
        n = p.normal * p.area
        for i in p.vertices: out[i] += n
    return [n.normalized() for n in out]


def _stand(obj, points):
    """(where each point of the stored mesh is seen, in the world; None, or how far out to look for the surface from there). Under a Solidify
    modifier a point is seen on its outer side, which at a fold lies further out than the thickness says, so it is read from the mesh as drawn."""
    M = obj.matrix_world; N = M.to_3x3().inverted_safe().transposed(); mesh = obj.data.vertices; count = len(mesh)
    kinds = {m.type for m in obj.modifiers if m.show_viewport} - {'ARMATURE'}
    if not kinds and len(points) == count: return points, None
    if kinds == {'SOLIDIFY'} and len(points) == 2 * count:
        return [max((points[i], points[count + i]), key=(N @ n).normalized().dot) for i, n in enumerate(_facing(obj.data))], None
    out = sum(max(0.0, m.thickness * (m.offset + 1) / 2, m.thickness * (m.offset - 1) / 2) for m in obj.modifiers if m.type == 'SOLIDIFY' and m.show_viewport)
    return [M @ v.co for v in mesh], out * max(abs(x) for x in M.to_scale())


def _values(obj, name, if_none):
    a = obj.data.attributes.get(name)
    if a is None: return [if_none] * len(obj.data.vertices)
    if a.domain != 'POINT' or a.data_type != 'FLOAT': raise ValueError(f'{obj.name}: the attribute {name!r} is not a number on each point, so it is not the map that toon.paint writes')
    out = [0.0] * len(a.data); a.data.foreach_get('value', out)
    return out


def _keep(obj, name, values):
    a = obj.data.attributes.get(name) or obj.data.attributes.new(name, 'FLOAT', 'POINT')
    a.data.foreach_set('value', values)


def _lay(obj, name, layer, field):
    """Keep one worked-out layer, and all layers together as '<name> edge', which toon(paint=name) cuts at zero. The painted map is not
    touched; an object without one is given the neutral .5, or its material would draw it all in shade."""
    if name not in obj.data.attributes: _keep(obj, name, [.5] * len(obj.data.vertices))
    else: _values(obj, name, .5)                            # refuses an attribute of another kind
    _keep(obj, f'{name} {layer}', field)
    _keep(obj, name + ' edge', [max(x) for x in zip(*(_values(obj, f'{name} {l}', -1.0) for l in LAYERS))])
    obj.data.update()


def _swings(obj):
    return any(m.material and (m.material.get('cel') or {}).get('kind') == 'hair' for m in obj.material_slots)


def _drawn(mesh, at, normals, share, length, least):
    """The shade of one object as a drawing has it: for every point its distance to the edge of the shade, over the fade, positive inside. share(point, normal) says how covered a place is; where that passes _LINE runs the edge.
    The edge is found between the points by asking again, evened over `length` along itself, and every point is given its signed distance
    to it, so that the shader cuts one smooth line through the faces. Shades and gaps under the area `least` are dropped."""
    from mathutils.kdtree import KDTree
    from mathutils import geometry
    count = len(mesh.vertices)
    near = [[] for _ in range(count)]
    for a, b in (e.vertices for e in mesh.edges):
        if normals[a].dot(normals[b]) > 0: near[a].append(b); near[b].append(a)      # not round a hem: its lining is dark and unseen
    inside = [share(at[i], normals[i]) > _LINE for i in range(count)]
    area = [0.0] * count
    for f in mesh.polygons:
        c = [at[i] for i in f.vertices]
        size = sum(geometry.area_tri(c[0], c[i], c[i + 1]) for i in range(1, len(c) - 1))
        for i in f.vertices: area[i] += size / len(c)
    seen = [False] * count
    for i in range(count):
        if seen[i]: continue
        seen[i] = True; part = [i]
        for a in part:
            for b in near[a]:
                if not seen[b] and inside[b] == inside[i]: seen[b] = True; part.append(b)
        if sum(area[a] for a in part) < least and any(inside[b] != inside[i] for a in part for b in near[a]):
            other = not inside[i]
            for a in part: inside[a] = other
    nodes, point, normal, into, links = {}, [], [], [], []
    for a in range(count):
        for b in near[a]:
            if not (inside[a] and not inside[b]): continue
            low, high = 0.0, 1.0                                  # from the shaded end to the lit one
            for _ in range(5):
                m = (low + high) / 2
                if share(at[a].lerp(at[b], m), normals[a].lerp(normals[b], m).normalized()) > _LINE: low = m
                else: high = m
            nodes[frozenset((a, b))] = len(point)
            point.append(at[a].lerp(at[b], (low + high) / 2)); normal.append((normals[a] + normals[b]).normalized()); into.append(at[a] - at[b])
    linked = [[] for _ in point]
    for f in mesh.polygons:
        cross = [nodes[e] for e in (frozenset(k) for k in f.edge_keys) if e in nodes]
        for a, b in zip(cross[::2], cross[1::2]): links.append((a, b)); linked[a].append(b); linked[b].append(a)
    edges = sorted((at[a] - at[b]).length for a in range(count) for b in near[a])
    step = edges[len(edges) // 2] if edges else 1.0
    reach = max(length / 2, 1.8 * step) if length else 0.0   # the line has a point a face or so: a shorter stretch would even nothing
    for _ in range(2 if length else 0):                      # even the line along itself, each point with all within that far
        even = []
        for i, p in enumerate(point):
            if len(linked[i]) < 2: even.append(p); continue
            far = {i: 0.0}; todo = [i]
            for a in todo:
                for b in linked[a]:
                    d = far[a] + (point[a] - point[b]).length
                    if b not in far and d < reach: far[b] = d; todo.append(b)
            weight = {a: 1 - d / reach for a, d in far.items()}
            even.append(sum((point[a] * w for a, w in weight.items()), Vector()) / sum(weight.values()))
        point = even
    fade = _FADE * step
    samples = []                                             # (point on the line, which link)
    for n, (a, b) in enumerate(links):
        steps = 1 + int((point[a] - point[b]).length / (fade / 8))
        samples += [(point[a].lerp(point[b], i / steps), n) for i in range(steps + 1)]
    line = KDTree(len(samples)); [line.insert(p, i) for i, (p, _) in enumerate(samples)]; line.balance()
    out = []
    for i in range(count):
        best = None
        for _, j, d in line.find_range(at[i], fade) if samples else ():
            a, b = links[samples[j][1]]
            if (normal[a] + normal[b]).dot(normals[i]) <= 0: continue
            q, t = geometry.intersect_point_line(at[i], point[a], point[b]) if (point[a] - point[b]).length > 1e-9 else (point[a], 0.0)
            if not 0 <= t <= 1: q = point[a] if t < 0 else point[b]
            d = (at[i] - q).length
            if best is None or d < best[0]: best = (d, q, a, b)
        if best is None: out.append(1.0 if inside[i] else -1.0); continue
        d, q, a, b = best
        side = normals[i].cross(point[b] - point[a]).normalized()
        if side.dot(into[a] + into[b]) < 0: side = -side
        lean = side.dot(at[i] - q)
        # the side of the line speaks only for a point that the line passes next to: one with a neighbour on the other side. Any other point, and
        # one past the end of a line, keeps what it is itself: the nearest line can be the one on a hem's rim or lining, whose sides mean nothing here
        beside = abs(lean) > .7 * d and any(inside[j] != inside[i] for j in near[i])
        sign = (1 if lean > 0 else -1) if beside else (1 if inside[i] else -1)
        out.append(max(-1.0, min(1.0, sign * d / fade)))
    for _ in range(2 if length else 0):                      # even the distances too, near the line; far from it they stay at 1 and -1
        out = [(v + sum(out[j] for j in near[i]) / len(near[i])) / 2 if near[i] and abs(v) < 1 else v for i, v in enumerate(out)]
    return out


def _cut_near(obj, trees, far, longest, over):
    """Split the edges of obj that are longer than `longest` (world) where something that casts is within `far` and stands `over` or more above
    the surface, until none is left. What lies beneath, as a body under its clothes, splits nothing."""
    if obj.data.users > 1: raise ValueError(f'contact: {obj.name} shares its mesh with another object, so cut= would split that one too. Make the mesh its own first (obj.data = obj.data.copy())')
    if SHELL in obj.data.attributes: raise ValueError(f'contact: {obj.name} holds an outline from ink_mesh. Call contact(cut=) first and ink_mesh after it')
    M = obj.matrix_world; before = len(obj.data.polygons)
    own = [Vector() for _ in obj.data.vertices]             # the normals it is shaded with, carried onto the new points: recomputed on the split
    for loop, n in zip(obj.data.loops, obj.data.corner_normals): own[loop.vertex_index] += n.vector        # facets they make the light's edge wobble
    obj.data.attributes.new('cut normal', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', [x for n in own for x in n.normalized()])
    for _ in range(8):
        bm = bmesh.new(); bm.from_mesh(obj.data)
        pick = []
        bm.normal_update(); N = M.to_3x3().inverted_safe().transposed()
        for e in bm.edges:
            a, b = M @ e.verts[0].co, M @ e.verts[1].co
            if (a - b).length <= longest: continue
            m = (a + b) / 2; n = (N @ (e.verts[0].normal + e.verts[1].normal)).normalized()
            if any((q - m).dot(n) > over for t in trees for q, _, _, _ in t.find_nearest_range(m, far)): pick.append(e)
        if not pick: bm.free(); break
        bmesh.ops.subdivide_edges(bm, edges=pick, cuts=1, use_grid_fill=True); bm.to_mesh(obj.data); bm.free(); obj.data.update()
    carried = obj.data.attributes['cut normal']
    if len(obj.data.polygons) > before: obj.data.normals_split_custom_set_from_vertices([Vector(x.vector).normalized() for x in carried.data])
    obj.data.attributes.remove(obj.data.attributes['cut normal'])
    return len(obj.data.polygons) - before


def contact(objects, blockers=None, reach=.06, rays=48, power={}, skip=(), name='shade', smooth=2.5, height=None, cut=None):
    """The dark under a belt, a collar, a hem or a lock of hair, worked out once for toon(paint=name) to draw. The
    painted map is not touched, and the shade is the same under any sun. Call it after dressing, at any pose: it measures
    the rest pose. Calling it again gives the same.
    objects: what receives it. blockers: what casts it (left out: the objects). Hidden ones cast nothing. blockers=[] takes the shade off again.
    A list in a list and a kit Head or Body are taken as they are. "Above" is the world's Z: stand the figure up first.
    reach: how far a thing darkens, in metres on a figure of 1.7 m; on another it scales with the height (of its rig, else of what is given;
    or say height=). rays: per point. power: {object or name: 0 to 1}, the share of reach that a caster has, so the width of its shade; 0 casts
    nothing. Materials of kind 'hair' have .6 unless named, because what swings leaves its shade behind. skip: faces and trim: their own map is
    left as it is and they cast nothing (name one in power to let it cast). smooth: the length in cm over which the edge of the shade is
    evened into a calm line.
    What is kept at each point is its distance to that line, so the edge is drawn through the faces, not along them. cut: for a mesh whose edges
    are nearly as long as the reach, as on a figure of 3 heads or fewer: the longest edge wanted where something casts (metres on a figure of
    1.7 m, such as .03). contact says when it is needed. It splits those
    faces of the objects, for good, before it measures: shape keys and weights follow. Call it before ink_mesh. Returns the objects painted."""
    from mathutils.bvhtree import BVHTree
    objects, skip = _many(objects, 'contact'), _many(skip, 'contact: skip')
    blockers = list(objects) if blockers is None else _many(blockers, 'contact: blockers')
    if not (isinstance(reach, numbers.Real) and 0 < reach < 10): raise ValueError(f'contact: reach={reach!r} is a length in metres on a figure of 1.7 m, such as .06')
    if not (isinstance(rays, int) and rays >= 6): raise ValueError(f'contact: rays={rays!r} is the number of rays from each point, 6 or more')
    strength, named = {}, []
    for o, value in power.items():
        if not (isinstance(value, numbers.Real) and 0 <= value <= 1): raise ValueError(f'contact: power of {getattr(o, "name", o)} is from 0 (casts nothing) to 1, not {value!r}')
        for x in _many(o, 'contact: power'):
            strength[x.name] = float(value)
            if value: named.append(x)
    if blockers: blockers += [o for o in named if o not in blockers]      # named with a strength: it casts
    for o in skip: strength.setdefault(o.name, 0.0)
    for o in blockers:
        if _swings(o): strength.setdefault(o.name, _HANG)
    receivers = [o for o in objects if o not in skip]
    with _Rest() as depsgraph:
        tall = height or _figure_height(list({*objects, *blockers}), depsgraph)
        if not tall > 0: raise ValueError('contact: nothing to measure a height on; give height= in metres')
        k = tall / TALL; far = reach * k
        meshes = {o.name: _Mesh(*_surface(o, depsgraph), far / 4) for o in blockers if strength.get(o.name, 1.0) and not o.hide_render and o.visible_get()}
        for _ in range(4 if cut else 0):                    # a split moves a surface by a hair, which can bring one more edge in reach: until none does
            own = {n: BVHTree.FromPolygons(m.points, m.faces) for n, m in meshes.items()}
            if not sum([_cut_near(o, [t for n, t in own.items() if n != o.name], far, cut * k, _THIN * k) for o in receivers]): break
            bpy.context.view_layer.update(); depsgraph = bpy.context.evaluated_depsgraph_get()
            for o in blockers:
                if o.name in meshes and o in receivers: meshes[o.name] = _Mesh(*_surface(o, depsgraph), far / 4)
        points, faces, face_of = [], [], []
        for who, m in meshes.items():
            base = len(points); points += m.points; faces += [tuple(base + i for i in f) for f in m.faces]; face_of += [(who, f) for f in m.faces]
        tree = BVHTree.FromPolygons(points, faces) if faces else None
        spread = _hemisphere(rays); Z = Vector((0, 0, 1)); fields = {}
        for o in receivers:
            M = o.matrix_world; N = M.to_3x3().inverted_safe().transposed()
            P, F = _surface(o, depsgraph); own = meshes.get(o.name) or _Mesh(P, F, far / 4)
            stand, look = _stand(o, P); skin = None if look is None else BVHTree.FromPolygons(P, F)
            at = []
            for v, facing in zip(o.data.vertices, _facing(o.data)):
                p = stand[v.index]
                if skin:                                     # other modifiers have made other points: the outer surface over this one, else the nearest
                    n = (N @ facing).normalized()
                    seen = skin.ray_cast(p + n * (2 * look + _LIFT * k), -n, 2 * look + 2 * _LIFT * k)[0] if look else None
                    p = seen if seen is not None else skin.find_nearest(p)[0]
                at.append(p)

            def share(here, n):
                """How covered a place on o is, 0 to 1: rays over it, each blocker as far as its own reach."""
                if tree is None or tree.find_nearest(here, far + _LIFT * k)[0] is None: return 0.0
                start = here + n * _LIFT * k; turn = Z.rotation_difference(n); walked = None; total = hit = 0.0
                for r in spread:
                    d = turn @ r; w = _above(d); total += w
                    p, _, i, gone = tree.ray_cast(start, d, far)
                    while p is not None:
                        who, f = face_of[i]; own_far = far * strength.get(who, 1.0)
                        # no higher over the place than trim on a cloth, or than a body that shows through its clothes: no shade, the ray goes on
                        if (p - here).dot(n) >= _THIN * k and gone < own_far: break
                        p, _, i, more = tree.ray_cast(p + d * 1e-5, d, far - gone)
                        gone += more if p is not None else 0.0
                    if p is None: continue
                    s = 1 - (gone / own_far) ** _NEAR
                    if who == o.name:
                        j = own.near.find(here)[1]
                        if own.island[f[0]] == own.island[j]:
                            if walked is None: walked = own.walk(j, (_SELF + .5) * far)
                            s *= max(0.0, min(1.0, ((_SELF + .5) * far - min(walked.get(own.patch[j], math.inf) for j in f)) / far))
                    hit += w * s
                return min(1.0, hit / total / _FULL)

            normals = [(N @ facing).normalized() for facing in _facing(o.data)]
            field = _drawn(o.data, at, normals, share, smooth * .01 * k, _LEAST * k * k)
            fields[o.data] = [max(a, b) for a, b in zip(field, fields[o.data])] if o.data in fields else field      # one mesh on two objects holds one map
        for o in receivers: _lay(o, name, 'contact', fields[o.data])
        _shared(receivers, 'toon.contact')
        _empty(receivers, meshes, depsgraph, name, reach, k, tall, 'toon.contact')
        _coarse(receivers, far, 'toon.contact')
    _unread(receivers, name, 'toon.contact')
    for o in {*skip, *blockers}:                             # a material that reads a map its object lacks draws it all in shade
        if o not in receivers and _reads(o, name) and name not in o.data.attributes: _keep(o, name, [.5] * len(o.data.vertices))
    return receivers


def _reads(obj, name):
    return any(s.material and s.material.node_tree and any(n.bl_idname == 'ShaderNodeAttribute' and n.attribute_name == name for n in s.material.node_tree.nodes) for s in obj.material_slots)


def _shared(receivers, who):
    twice = sorted(o.name for o in receivers if sum(x.data == o.data for x in receivers) > 1)
    if twice: finding.done([note(f'{", ".join(twice[:4])} share one mesh, which holds one map: each is drawn with the shade of all of them', 'For its own shade give each its own mesh (obj.data = obj.data.copy())')], '', who)


def _coarse(receivers, far, who):
    """Say when a mesh has edges nearly as long as the reach: a shade then comes out in pieces."""
    wide = []
    for o in receivers:
        M = o.matrix_world; at = [M @ v.co for v in o.data.vertices]
        long = sorted((at[a] - at[b]).length for a, b in (e.vertices for e in o.data.edges))
        if long and long[len(long) // 2] > .75 * far: wide.append(o.name)
    if wide: finding.done([should(f'{", ".join(wide[:4])}{f" and {len(wide) - 4} more" if len(wide) > 4 else ""}: edges nearly as long as the shade reaches ({far * 1000:.0f} mm), so a shade comes out in pieces or is missing',
                                  'Give cut=.03, which splits the faces near what casts')], '', who)


def _empty(receivers, meshes, depsgraph, name, reach, k, tall, who):
    """Say when something stands over a receiver within reach and the receiver got no shade."""
    from mathutils.bvhtree import BVHTree
    bare = []
    for o in receivers:
        if any(x > 0 for x in _values(o, name + ' contact', -1.0)): continue
        skin = BVHTree.FromPolygons(*_surface(o, depsgraph))
        for other, m in meshes.items():                      # its points and the middles of its faces, measured with the reach as asked
            if other == o.name: continue
            spots = [*m.points, *(sum((m.points[i] for i in f), Vector()) / len(f) for f in m.faces)]
            hits = ((p, skin.find_nearest(p, reach * max(k, 1.0))) for p in spots)
            if any(q is not None and (p - q).dot(n) >= _THIN * min(k, 1.0) for p, (q, n, _, _) in hits): bare.append(o.name); break
    if bare: finding.done([note(f'{", ".join(sorted(bare)[:4])}{f" and {len(bare) - 4} more" if len(bare) > 4 else ""}: no shade, though something that casts stands over it. The height was taken as {tall:.2f} m, so a thing darkens {reach * k * 1000:.0f} mm',
                                'For a part of a figure give height= (1.7 for the full reach); for a mesh with large faces give cut=.03')], '', who)


def _unread(objects, name, who):
    deaf = [o.name for o in objects if not _reads(o, name)]
    old = [o.name for o in objects if _reads(o, name) and not _reads(o, name + ' edge')]
    if old: finding.done([should(f'{", ".join(old[:4])} has a material made before contact shade: it reads {name!r} and not the shade, so nothing changes in the picture', f"Make the material again with toon.toon(..., paint='{name}')")], '', who)
    if deaf: finding.done([note(f'{", ".join(deaf[:4])} has no material that reads {name!r}, so the shade written there is not drawn', f"Make its material with toon.toon(..., paint='{name}')")], '', who)


def carry_shade(objects, name='shade'):
    """Copy the map and the worked-out edge into a colour attribute '<name> colour', which is what an exported file can hold: a .glb keeps
    colour attributes and no plain number. Red is the painted map, green is over .5 inside contact or fringe shade.
    Export with export_vertex_color='NAME', export_vertex_color_name='<name> colour', export_all_vertex_colors=False, so that it is COLOR_0:
    Godot 4 reads no other, and in a default export COLOR_0 is a white filler, which an engine would read as shade all over. The engine's own
    step then takes lit = n.L + 2 * (COLOR.r - 0.5), and is in shade where COLOR.g > 0.5. export.scene cannot name the attribute: export
    the .glb with Blender's own call. For an .fbx give colors_type='LINEAR': the default turns the neutral .5 into .74. An object without the map is given the neutral .5.
    Call it after contact() and fringe_shade(), and again after painting or after taking the shade off."""
    objects = _many(objects, 'carry_shade')
    for o in objects:
        values, edge = _values(o, name, .5), _values(o, name + ' edge', -1.0)
        if o.data.color_attributes.get(name + ' colour') is None: o.data.color_attributes.new(name + ' colour', 'FLOAT_COLOR', 'POINT')
        o.data.color_attributes[name + ' colour'].data.foreach_set('color', [c for v, e in zip(values, edge) for c in (v, .5 + .5 * e, v, 1.0)])
        o.data['cel_carried'] = name + ' colour'            # leaving.carried says at export what a default export does to it
        o.data.update()
    return objects


def fringe_shade(face, hair, reach=.008, name='shade'):
    """The fringe's shadow on the face, as a drawing has it: a band under the hair as seen from the front (the face looks to -Y in its own
    axes), `reach` wide (metres on a head of .24 m, scaled to the face's: .008 is 3 % of the head's height), following the tips of the
    locks. It has the same smooth edge as contact() and leaves the paint alone; calling it again gives the same. The eyes, brows and mouth are
    not painted. Returns the number of points with shade."""
    from mathutils.bvhtree import BVHTree
    face = _many(face, 'fringe_shade: face')[0]; hair = _many(hair, 'fringe_shade: hair')
    if not (isinstance(reach, numbers.Real) and 0 <= reach < 1): raise ValueError(f'fringe_shade: reach={reach!r} is a length in metres, such as .004')
    with _Rest() as depsgraph:
        points, faces = [], []
        for o in hair:
            if o.hide_render or not o.visible_get(): continue
            P, F = _surface(o, depsgraph); base = len(points); points += P; faces += [tuple(base + i for i in f) for f in F]
        tree = BVHTree.FromPolygons(points, faces) if faces else None
        M = face.matrix_world; turn = M.to_3x3(); N = turn.inverted_safe().transposed()
        front, up, side = ((turn @ Vector(v)).normalized() for v in ((0, -1, 0), (0, 0, 1), (1, 0, 0)))
        P = _surface(face, depsgraph)[0]
        size = max(p.dot(up) for p in P) - min(p.dot(up) for p in P); k = size / HEAD
        drop = [up * reach * k * i / 4 for i in range(5)]
        at = [M @ v.co for v in face.data.vertices]
        normals = [(N @ facing).normalized() for facing in _facing(face.data)]

        def share(here, n):
            """1 where the hair, or the hair moved down by up to the band's width, is in front."""
            return 1.0 if tree and n.dot(front) > 0 and any(tree.ray_cast(here + d + front * _LIFT * k, front, size)[0] is not None for d in drop) else 0.0

        amounts = _drawn(face.data, at, normals, share, .008 * k, 2e-5 * k * k)
    _lay(face, name, 'fringe', amounts)
    _unread([face], name, 'toon.fringe_shade')
    return sum(a > 0 for a in amounts)


# ------------------------------------------------------------------ backgrounds
def sky(top='#4fa3e0', horizon='#d9f0f5', middle=None, low=0.42, high=0.80):
    """A painted sky across the picture, top to bottom of the frame, that stays put when the camera turns."""
    sc = bpy.context.scene; w = sc.world or bpy.data.worlds.new('World'); sc.world = w
    if hasattr(w, 'use_nodes') and not w.use_nodes: w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear(); N = nt.nodes.new
    co, sep, ramp, bg, out = N('ShaderNodeTexCoord'), N('ShaderNodeSeparateXYZ'), N('ShaderNodeValToRGB'), N('ShaderNodeBackground'), N('ShaderNodeOutputWorld')
    e = ramp.color_ramp.elements; ramp.color_ramp.interpolation = 'EASE'
    e[0].position, e[0].color, e[1].position, e[1].color = low, lin(horizon), high, lin(top)
    if middle: x = e.new((low + high) / 2); x.color = lin(middle)
    for a, b in ((co.outputs['Window'], sep.inputs[0]), (sep.outputs['Y'], ramp.inputs[0]), (ramp.outputs[0], bg.inputs[0]), (bg.outputs[0], out.inputs[0])): nt.links.new(a, b)


def cloud(name, at, size, color='#ffffff', shadow='#bcd3ea', seed=0, puffs=22, tall=0.62, haze=None, light=LIGHT):
    """A cumulus: a heap of balls, big in the middle and small at the rim, cut flat underneath. It is shaded half as one round mass and half
    as separate puffs, so the shadow is one clean shape with a cauliflower edge. haze: (colour) washes the base into the sky."""
    import random
    from mathutils import Matrix
    r = random.Random(seed); bm = bmesh.new()
    for i in range(puffs):
        x = r.uniform(-1, 1); h = (1 - x * x) ** 0.75 * tall
        z = r.uniform(0.0, 1.0) ** 0.8 * h
        k = 0.12 + 0.24 * (1 - abs(x)) * (1 - 0.55 * z / max(tall, .01)) + r.uniform(0, 0.07)
        bmesh.ops.create_icosphere(bm, subdivisions=4, radius=k, matrix=Matrix.Translation((x, r.uniform(-0.18, 0.18) - 0.10 * (1 - z / max(tall, .01)), z)))
    for v in bm.verts:
        if v.co.z < 0: v.co.z *= 0.10
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    o.location, o.scale = at, (size,) * 3
    round_normals(o, (0, 0.1, 0.12 * tall), 0.42)
    z0 = Vector(at).z
    me.materials.append(toon(name, color, shadow, at=0.16, soft=0.03, light=light, fade=(haze, z0 + size * tall * 0.75, z0 - size * 0.05) if haze else None))
    me.materials[-1]['cel_cloud'] = True                    # meant to be as white as the sky allows: cel_check leaves its white alone
    return o
