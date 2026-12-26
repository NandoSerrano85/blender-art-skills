#!/usr/bin/env python3
"""Undo each fix, one at a time, and see that its test notices.   python tests/mutations.py   (or: python tests/mutations.py gltf)

A test that passes with the fix proves little by itself; the proof is that it fails without it. Each entry below names a fix, the line
that carries it, what the line looked like before (or the plainest way to break it), and the one test case that must then fail. The work
happens on a copy of the repository in a temporary folder, so nothing here is changed. Exits 1 if a broken skill still passes its test,
or if a fix's line can no longer be found (then the entry is out of date: bring it back in step with the code).

Add an entry with every fix. It is the cheapest answer to "does this test test anything?".
"""
import os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A, C, D, L, M, T = ('skills/blender-character-animation/scripts/', 'skills/blender-character-modeling/scripts/', 'skills/blender-art-director/scripts/',
                    'skills/blender-lighting-render/scripts/', 'skills/blender-modeling/scripts/', 'skills/blender-textures/scripts/')

# (what the fix was, [files that carry the line], the line as fixed, the line broken, test file, a piece of the test case's name)
FIXES = [
    ('a texture set named after a map type (Metal032) keeps its colour map', [T + 'pbr.py'],
     "for i in range(len(words) - 1, -1 if len(words) == 1 else 0, -1):", "for i in range(len(words)):",          # read from the front, as the first version did
     'test_textures', 'an asset called metal, rough or bumpy'),
    ('texture density counts the object\'s scale', [T + 'pbr.py'],
     "bm.from_mesh(obj.data); bm.transform(obj.matrix_world.to_3x3().to_4x4()); uv", "bm.from_mesh(obj.data); uv",
     'test_textures', 'texture density counts'),
    ('an unwrap squashed evenly in one direction is reported', [T + 'uv_bake.py'],
     "worst = max(r['stretch'], r['squash'])", "worst = r['stretch']",
     'test_textures', 'squashed evenly'),
    ('a boolean cut goes above an existing bevel', [M + 'build.py', C + 'build.py'],
     "if first is not None and first < len(obj.modifiers) - 1:", "if False:",
     'test_modeling', 'a cut on a rounded box'),
    ('exported clips start at time 0', [A + 'motion.py'],
     "export_anim_slide_to_zero=True", "export_anim_slide_to_zero=False",
     'test_animation', 'two named clips export'),
    ('an export leaves other characters\' clips behind', [A + 'motion.py'],
     "export_anim_single_armature=False", "export_anim_single_armature=True",
     'test_animation', 'exporting one character'),
    ('a loop that eases in and out is not called rough', [A + 'motion.py'],
     "abs(va - vb) > 2.5 * max(", "abs(va - vb) > 1.0 * max(",
     'test_animation', 'eases out of its first key'),
    ('the lessons tool keeps its command apart from the --do option', ['tools/learn.py'],
     "sub = ap.add_subparsers(dest='command', required=True)", "sub = ap.add_subparsers(dest='do', required=True)",
     'test_static', 'the lessons tool refuses a lesson'),
    ('the knee sits in the middle of a chibi leg', [C + 'figure.py'],
     "-.008, .185 + .100 * leg)", "-.008, .159 + .126 * leg)",
     'test_character', 'laid out on measured people'),
    ('the forearm is shorter than the upper arm', [C + 'figure.py'],
     "upper, hand = mix(.42, .397), mix(.196, .252)", "upper, hand = mix(.30, .30), mix(.196, .252)",
     'test_character', 'laid out on measured people'),
    ('the pelvis turns between the hip joints', [C + 'figure.py'],
     "J['hips'] = V(0, mix(0, .010), .317 + .198 * leg)", "J['hips'] = V(0, mix(0, .010), crotch + span * .16)",
     'test_character', 'laid out on measured people'),
    ('the heel gets rings of its own on the light skin', [C + 'figure.py'],
     "if d.angle(d2) > math.radians(50) and (P[i + 2] - c).length > 3.5 * rad(c):", "if False:",
     'test_character', 'a light skin laid over the body'),
    ('a figure thinner than a person is reported', [C + 'figure_check.py'],
     "off.update({k: min(0.0, m[k] / (.8 * g) - 1) for k, g in GIRTH.items()})", "off.update({k: 0.0 for k, g in GIRTH.items()})",
     'test_character', 'tubes joined at the ends'),
    ('a bone near the fifth fades out instead of being cut off', [A + 'motion.py'],
     "return a * V / np.maximum(V.sum(1, keepdims=True), 1e-9) + (1 - a) * four / four.sum(1, keepdims=True)", "return four / four.sum(1, keepdims=True)",
     'test_animation', 'every joint holds on every default build'),
    ('a dropped bone gives its share to its parent, not to all bones alike', [A + 'motion.py'],
     "V = keep + gain; four = np.zeros_like(W)", "V = keep; four = np.zeros_like(W)",
     'test_animation', 'every joint holds on every default build'),
    ('a tie of five bones is cut plainly instead of being scaled up from nothing', [A + 'motion.py'],
     "a = np.clip(V.sum(1, keepdims=True) / (.5 * four.sum(1, keepdims=True)), 0, 1)", "a = 1",
     'test_animation', 'four bones a point without a step'),
    ('a moved body is refused by the anatomy check, not measured wrongly', [C + 'figure_check.py'],
     "        if adrift: return none(", "        if False: return none(",
     'test_character', 'cannot measure is refused'),
    ('a body that ends at the neck is not given a height', [C + 'figure_check.py'],
     "if (top - J['shoulder.L'][2]) / H < .15:", "if False:",
     'test_character', 'cannot measure is refused'),
    ('the crown of a body without bones comes from its neck and head size', [C + 'figure_check.py'],
     "+ ([float(neck) + .98 * hd] if neck is not None and hd else []))", "+ ([float(P[:, 2].max()) + hd] if not bones and hd else []))",
     'test_character', 'laid out on measured people'),
    ('a lower leg as thick at the ankle as at the calf is reported', [C + 'figure_check.py'],
     "if m['calf over ankle'] < 1.1:", "if False:",
     'test_character', 'tubes joined at the ends'),
    ('a trunk as deep as it is wide is reported', [C + 'figure_check.py'],
     "if m['ribs breadth over depth'] < 1.15:", "if False:",
     'test_character', 'tubes joined at the ends'),
    ('a back that runs straight down to the seat is reported', [C + 'figure_check.py'],
     "if m['seat behind the waist'] < .007:", "if False:",
     'test_character', 'tubes joined at the ends'),
    ('a chest no deeper than the waist is reported', [C + 'figure_check.py'],
     "if m['chest depth'] < 1.02 * m['waist depth']:", "if False:",
     'test_character', 'tubes joined at the ends'),
    ('a foot under a tenth of the height is reported', [C + 'figure_check.py'],
     "if m['foot'] < .10:", "if False:",
     'test_character', 'tubes joined at the ends'),
    ('the adult ranges begin at six and a half heads', [C + 'figure_check.py'],
     "ADULT_FROM = 6.4 ", "ADULT_FROM = 6.9 ",
     'test_character', 'laid out on measured people'),
    ("the distance between the hip joints holds the men's measure", [C + 'figure_check.py'],
     "'hips apart': (.095, .12)}", "'hips apart': (.10, .12)}",
     'test_character', 'tubes joined at the ends'),
    ('the ankle stays in the foot when the limbs are thicker', [C + 'figure.py'],
     "mix(.022 + .0493 * limbs, .020 + .022 * limbs))", "mix(.022 + .0493, .020 + .022))",
     'test_character', 'laid out on measured people'),
    ('a row of the light skin runs over the seat', [C + 'figure.py'],
     "for z in ((hip + J['waist'].z - w) / 2, J['waist'].z - w,", "for z in (J['waist'].z - w,",
     'test_character', 'a light skin laid over the body'),
    ('a part far shorter than it is thick still gets a ring', [C + 'figure.py'],
     " or [min(max(start if i == 0 else o, 0), L)]", "",
     'test_character', 'a light skin laid over the body'),
    ('what a bone loses goes up its own chain, past a control bone that takes no weight', [A + 'motion.py'],
     "while p is not None and p.name not in index: p = p.parent", "if p is not None and p.name not in index: p = None",
     'test_animation', 'rigs that are not a person'),
    ('a rig of up to four bones is left as it is by the four-bone limit', [A + 'motion.py'],
     "if W.shape[1] <= 4: return W", "if not W.shape[1]: return W",
     'test_animation', 'rigs that are not a person'),
    ('weights carried to a finer skin are blended across the face they land on', [A + 'motion.py'],
     "W[v.index] = sum(w * S[i] for w, i in zip(poly_3d_calc([co[i] for i in corners], p), corners))", "W[v.index] = S[min(corners, key=lambda i: (co[i] - p).length)]",
     'test_character', 'a light skin laid over the body'),
    ('the bend test bends a bone by its name only when asked to', [A + 'rig_check.py'],
     "(natural and any(w in name.lower() for w in words))", "any(w in name.lower() for w in words)",
     'test_animation', 'which bones it bent by their names'),
    ('a kit body moved a little without its joints is refused, at any distance', [C + 'figure_check.py'],
     "if max(abs(T[i][j] - (i == j)) for i in range(4) for j in range(4)) > 1e-6 and gap > 1e-4 * size:", "if False:",
     'test_character', 'cannot measure is refused'),
    ('the floors on thickness are the means of the survey table', [C + 'figure_check.py'],
     "GIRTH = {k: sum(SURVEY[k]) / 2 for k in", "GIRTH = {k: min(SURVEY[k]) * .9 for k in",
     'test_character', 'still told from the new one'),
    ('every script that uses Blender stops on Blender 4', [A + 'rig_check.py'],
     "if bpy.app.version < (5, 0): raise RuntimeError(f'rig_check.py needs Blender 5.0 or later", "if False: raise RuntimeError(f'rig_check.py needs Blender 5.0 or later",
     'test_static', 'Blender 4 is refused in words'),
    ('finishing does not darken a 16-bit picture', [L + 'finish.py', 'skills/blender-cel-shading/scripts/finish.py'],
     "i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = 'Non-Color'", "i = bpy.data.images.load(p, check_existing=False)",
     'test_lighting', 'a 16-bit picture'),
    ('the review measures a 16-bit picture as saved', [D + 'review.py'],
     "img.colorspace_settings.name = 'Non-Color'", "pass",
     'test_director', '8-bit and 16-bit alike'),
    ('the bands of a soft gradient are not counted as flat tones', ['skills/blender-cel-shading/scripts/cel_check.py'],
     "np.abs(ci - cj).max() <= 8 and sj >= si / 2", "False",
     'test_cel', 'bands of a gradient'),
    ('a bone counts only where a straight line to it stays inside the body', [A + 'motion.py'],
     "tree.ray_cast(p + v * (eps / far), v, far - eps)[0] is not None", "False",
     'test_animation', 'only where it is in sight'),
    ('shoulders and hips: the blend is as wide as the bones lie deep', [A + 'motion.py'],
     "def bind_auto(mesh, rig, bones=None, reach=2.0, smooth=None, blend=1.3):", "def bind_auto(mesh, rig, bones=None, reach=2.0, smooth=12, blend=1.3):",
     'test_animation', 'survives bending every joint'),
    ('shoulders and hips: a bone reaches twice as far as the nearest one', [A + 'motion.py'],
     "def bind_auto(mesh, rig, bones=None, reach=2.0, smooth=None, blend=1.3):", "def bind_auto(mesh, rig, bones=None, reach=1.7, smooth=None, blend=1.3):",
     'test_animation', 'what the skill says of other builds'),
    ('the bend test names the bone where the edge stretches', [A + 'rig_check.py'],
     "if grow > out['stretch']: out['stretched'] = name", "out['stretched'] = out['worst']",
     'test_animation', 'what the skill says of other builds'),
    ('the legs of short, thick builds keep a gap', [C + 'figure.py'],
     "if abs(x) - r >= gap: return x, r", "return x, r",
     'test_character', 'bodies from chibi to adult'),
    ('three rings round each shoulder and hip of the light skin', [C + 'figure.py'],
     "T = [start, start + .75 * r, start + 1.5 * r] if i == 0 else [o]", "T = [start] if i == 0 else [o]",
     'test_character', 'a light skin laid over the body'),
    ('a garment keeps its gap after smoothing', [C + 'figure.py'],
     "short = [max(0.0, gap - above(p)) for p in P];", "short = [0.0 for p in P];",
     'test_character', 'a garment grown from the body stays outside'),
    ('a garment point still under a coarse skin goes back where it grew', [C + 'figure.py'],
     "if above(P[k]) < .5 * gap: P[k] = M @ me.vertices[i].co + (R @ me.vertices[i].normal).normalized() * gap", "pass",
     'test_character', 'a garment grown from the body stays outside'),
    ('the fit of a light skin is measured both ways', [C + 'figure_check.py'],
     "out = max((back.find_nearest(L @ v.co)[3] for v in light.data.vertices), default=0.0)", "out = 0.0",
     'test_character', 'a light skin that strays'),
    ('Poly Haven sizes are millimetres', [T + 'fetch_textures.py'],
     "f'{x / 1000:g} m'", "f'{x:g} m'",
     'test_fetch', 'real size in metres'),
    ('a damaged download is refused', [T + 'fetch_textures.py'],
     "if md5 and hashlib.md5(data).hexdigest() != md5:", "if False:",
     'test_fetch', 'arrives damaged'),
    ('ambientCG\'s preview picture is not kept as a map', [T + 'fetch_textures.py'],
     "if stem == id_.lower(): continue", "pass",
     'test_fetch', 'ambientcg zip'),
    ('a site that changes its answer stops with advice', [T + 'fetch_textures.py'],
     "except (KeyError, TypeError, AttributeError, IndexError, zipfile.BadZipFile) as e:\n        sys.exit(", "except ZeroDivisionError as e:\n        sys.exit(",
     'test_fetch', 'changes the shape of its answer'),
]


def main():
    words = [w.lower() for w in sys.argv[1:]]; todo = [f for f in FIXES if not words or any(w in (f[0] + f[4] + f[5]).lower() for w in words)]
    tmp = tempfile.mkdtemp(prefix='mutations_'); copy = os.path.join(tmp, 'repo'); bad = []
    shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns('.git', 'out', 'dist', '__pycache__', 'research_notes', 'reports', 'images'))
    env = dict(os.environ); env.setdefault('SKILLS_TEST_EEVEE', '0')
    try:
        for what, files, fixed, broken, test, piece in todo:
            texts = {f: open(os.path.join(copy, f), encoding='utf-8').read() for f in files}
            missing = [f for f, t in texts.items() if t.count(fixed) != 1]
            if missing: bad.append(what); print(f'OUT OF DATE  {what}: the fixed line is not found exactly once in {", ".join(missing)}'); continue
            for f, t in texts.items(): open(os.path.join(copy, f), 'w', encoding='utf-8').write(t.replace(fixed, broken))
            p = subprocess.run([sys.executable, os.path.join(copy, 'tests', test + '.py'), '-k', piece], capture_output=True, text=True, env=env)
            for f, t in texts.items(): open(os.path.join(copy, f), 'w', encoding='utf-8').write(t)
            last = (p.stdout.strip().splitlines() or ['no output'])[-1]; ran = ' 0 passed, 0 failed' not in last and 'passed' in last
            if p.returncode != 0 and ran and ' 0 failed' not in last: print(f'caught       {what}')
            else: bad.append(what); print(f'NOT CAUGHT   {what}: with the fix undone, {test} "{piece}" says: {last}')
    finally: shutil.rmtree(tmp, ignore_errors=True)
    print(f'\n{len(todo) - len(bad)} of {len(todo)} fixes are guarded by a test that fails without them.')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
