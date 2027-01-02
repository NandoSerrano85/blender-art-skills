"""What can be checked without starting Blender: every skill is well formed, says only what its scripts can do, and can learn.

These are the cheapest tests and the ones most likely to catch a careless edit: a function renamed in a script but not in SKILL.md, a
pitfalls table that points at a check that is gone, two copies of a shared file that have drifted apart, a lessons file grown too long.
"""
SECONDS = 35
import ast, glob, json, os, re, sys

from harness import Skip, case, expect, main, metric, use

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SKILLS = os.path.join(ROOT, 'skills')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
NAMES = sorted(d for d in os.listdir(SKILLS) if os.path.isfile(os.path.join(SKILLS, d, 'SKILL.md')))
CHECK = {'blender-architecture': 'house_check', 'blender-modeling': 'mesh_check', 'blender-character-modeling': 'figure_check', 'blender-textures': 'material_check', 'blender-lighting-render': 'shot_check',
         'blender-cel-shading': 'cel_check', 'blender-character-animation': 'rig_check', 'blender-art-director': 'review', 'blender-nature': 'nature_check', 'blender-environments': 'environment_check', 'blender-presentation': 'show_check', 'blender-export': 'export', 'blender-particles': 'particle_check'}
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
import package                                              # the one table of files that two skills share, and which skill owns each
MAX_SKILL_LINES, MAX_PITFALL_LINES = 120, 130
HELPERS = {'blender-architecture': ('check',), 'blender-modeling': ('face_islands', 'triangles', 'as_rendered', 'as_drawn', 'crossing', 'untangle'), 'blender-character-modeling': ('other_side', 'check'), 'blender-cel-shading': ('shell_width',), 'blender-textures': ('kind_of', 'material_notes'), 'blender-character-animation': ('other_side', 'skins', 'weights', 'bends', 'triangles_kept', 'cut_for_fbx', 'out_of_edit'),
           'blender-art-director': ('load', 'save', 'fit', 'grey', 'shoot'), 'blender-nature': ('outline', 'crown'), 'blender-presentation': ('contrast',), 'blender-particles': ('pieces', 'look')}      # public functions of a check that report nothing themselves, or only call the ones that do


def read(*parts):
    with open(os.path.join(SKILLS, *parts), encoding='utf-8') as f: return f.read()


def scripts(skill):
    """{module: set of names defined at the top level, and Class.method names}."""
    out = {}; folder = os.path.join(SKILLS, skill, 'scripts')
    for f in sorted(os.listdir(folder)):
        if not f.endswith('.py'): continue
        tree = ast.parse(read(skill, 'scripts', f)); names = set()
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)): names.add(n.name)
            if isinstance(n, ast.ClassDef): names |= {m.name for m in n.body if isinstance(m, ast.FunctionDef)}
            if isinstance(n, ast.Assign): names |= {t.id for t in n.targets if isinstance(t, ast.Name)}
        out[f[:-3]] = names
    return out


def section(text, title):
    m = re.search(rf'^## {re.escape(title)}\n(.*?)(?=^## |\Z)', text, re.S | re.M); return m[1].strip() if m else None


@case('every skill has a name that matches its folder and a description an agent can load')
def _():
    for s in NAMES:
        m = re.match(r'---\nname: (.+)\ndescription: (.+)\n---\n', read(s, 'SKILL.md'))
        expect(m, f'{s}: SKILL.md must start with name and description')
        expect(m[1] == s, f'{s}: name is {m[1]}'); expect(len(m[2]) <= 1024, f'{s}: description is {len(m[2])} characters, the limit is 1024')
        expect('Use ' in m[2], f'{s}: the description must say when to use the skill')
    metric('longest description', max(len(re.match(r'---\nname: .+\ndescription: (.+)\n', read(s, 'SKILL.md'))[1]) for s in NAMES), better='lower', unit='characters')


@case('SKILL.md stays short: detail belongs in references')
def _():
    for s in NAMES:
        n = len(read(s, 'SKILL.md').splitlines()); expect(n <= MAX_SKILL_LINES, f'{s}: SKILL.md is {n} lines; move detail to references/ (limit {MAX_SKILL_LINES})')
    metric('SKILL.md lines, all skills', sum(len(read(s, 'SKILL.md').splitlines()) for s in NAMES), better='lower')


@case('every file a skill points to exists')
def _():
    for s in NAMES:
        docs = ['SKILL.md'] + ['references/' + f for f in sorted(os.listdir(os.path.join(SKILLS, s, 'references'))) if f.endswith('.md')]
        for d in docs:
            for p in re.findall(r'`((?:scripts|references)/[\w./-]+)`', read(s, d)):
                expect(os.path.exists(os.path.join(SKILLS, s, p)), f'{s}/{d} points to {p}, which is not there')
        for f in sorted(os.listdir(os.path.join(SKILLS, s, 'references'))):
            expect(f'references/{f}' in read(s, 'SKILL.md'), f'{s}: references/{f} is never mentioned in SKILL.md, so nobody will open it')


def signatures(skill):
    """{module: {function: its ast.arguments}} for the functions at the top level, and {module: names it imports there}."""
    out, brought = {}, {}
    for mod in scripts(skill):
        body = ast.parse(read(skill, 'scripts', mod + '.py')).body
        out[mod] = {n.name: n.args for n in body if isinstance(n, ast.FunctionDef)}
        brought[mod] = {(a.asname or a.name).split('.')[0] for n in body if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    return out, brought


def arguments(code, at):
    """The call whose bracket opens at code[at], as an ast.Call, or None when what stands there is not Python."""
    depth = 0
    for i in range(at, len(code)):
        depth += (code[i] in '([{') - (code[i] in ')]}')
        if depth == 0:
            try: return ast.parse('f' + code[at:i + 1], mode='eval').body
            except SyntaxError: return None


def misused(call, want, whole=True):
    """-> what is wrong with the arguments of this call for a function with these parameters, or None. whole: it is code to be run; in a
    sentence `x.f()` or `x.f(cast=True)` names the function and what matters, so nothing is missed there."""
    positions = [a.arg for a in want.posonlyargs + want.args]; named = [k.arg for k in call.keywords if k.arg]
    unknown = [k for k in named if k not in positions[len(want.posonlyargs):] + [a.arg for a in want.kwonlyargs]]
    if unknown and not want.kwarg: return f'has no argument {", ".join(unknown)}'
    if len(call.args) > len(positions) and not want.vararg: return f'takes {len(positions)} arguments by position'
    open_ = any(isinstance(a, ast.Starred) or isinstance(a, ast.Constant) and a.value is Ellipsis for a in call.args) or any(k.arg is None for k in call.keywords)
    needed = positions[:len(positions) - len(want.defaults)][len(call.args):] + [a.arg for a, d in zip(want.kwonlyargs, want.kw_defaults) if d is None]
    missing = [n for n in needed if n not in named]
    if whole and missing and not open_: return f'is not given {", ".join(missing)}'


def documented_calls(s, text):
    """-> (how many calls were looked up, [(call, module, what is wrong)]). A module of this skill is looked up here; a module that only
    another skill has is looked up there, when the page names that skill. In a code block, a name that the block assigns is its own
    (scene = bpy.context.scene), unless the block imports it."""
    have = scripts(s); near = {}; takes = {}
    for other in [s] + [o for o in NAMES if o != s and o in text]:
        found, brought = signatures(other)
        for mod, names in scripts(other).items():
            if other != s and mod in have: continue
            near.setdefault(mod, set()).update(names | brought[mod])
            for fn, want in found[mod].items(): takes.setdefault((mod, fn), []).append(want)
    alias = {m: m for m in near}
    imports = lambda code: [(name, short or name) for line in re.findall(r'(?<![\w.])import ((?:\w+(?: as \w+)?)(?:[ \t]*,[ \t]*\w+(?: as \w+)?)*)', code)
                            for name, short in re.findall(r'(\w+)(?: as (\w+))?[ \t]*(?:,|$)', line)]
    for mod, short in imports(text.replace('`', '\n')):
        if mod in near: alias[short] = mod
    calls, wrong = 0, []
    blocks = re.findall(r'```python\n(.*?)```', text, re.S)
    for whole, code in [(True, c) for c in blocks] + [(False, c) for c in re.findall(r'`([^`\n]+)`', re.sub(r'```.*?```', '', text, flags=re.S))]:
        own = {n for found in re.findall(r'(?:^|;)[ \t]*((?:\w+[ \t]*,[ \t]*)*\w+)[ \t]*=(?!=)|\bfor (\w+(?:, ?\w+)*) in\b', code, re.M) for part in found for n in re.findall(r'\w+', part)}
        own -= {short for _, short in imports(code)}
        for m in re.finditer(r'(?<![\w.])(\w+)\.(\w+)(\()', code):
            a, fn = m[1], m[2]
            if a not in alias or a in own: continue
            calls += 1; mod = alias[a]
            if fn not in near[mod]: wrong.append((f'{a}.{fn}()', mod, f'{mod}.py has no {fn}')); continue
            call = arguments(code, m.start(3)); wants = takes.get((mod, fn))
            if call is not None and wants:
                faults = [misused(call, w, whole) for w in wants]
                if all(faults): wrong.append((f'{a}.{fn}()', mod, f'{fn} {faults[0]}'))
    return calls, wrong


@case('every function that SKILL.md or a reference calls is really in the scripts')
def _():
    calls = 0; faults = []
    for s in NAMES:
        for d in ['SKILL.md'] + ['references/' + f for f in sorted(os.listdir(os.path.join(SKILLS, s, 'references'))) if f.endswith('.md')]:
            n, wrong = documented_calls(s, read(s, d)); calls += n
            faults += [f'{s}/{d} calls {call}: {what}' for call, _, what in wrong]
    expect(not faults, '; '.join(faults))
    metric('documented calls checked against the scripts', calls, better='higher')


def found_in(s, page): return sorted(call for call, _, _ in documented_calls(s, page)[1])


@case('fault: a call into a neighbour skill that the page names is looked up there')
def _():
    page = 'Look: `review.nope()` of blender-art-director, then `review.blackout()`.\n```python\nimport studio as st\nst.gone(1)  # blender-lighting-render\n```\n'
    n, _ = documented_calls('blender-modeling', page)
    expect(n == 3 and found_in('blender-modeling', page) == ['review.nope()', 'st.gone()'], f'{n} {found_in("blender-modeling", page)}')
    expect(documented_calls('blender-modeling', 'A `review.nope()` of no named skill.') == (0, []), 'a skill that the page does not name is not guessed')


@case('fault: a name of the page itself is not taken for the module of a neighbour')
def _():
    page = 'blender-environments, blender-art-director\n```python\nimport bpy\nscene = bpy.context.scene\nscene.frame_set(1); hero = bpy.context.object\nfor air in []:\n    air.select_set(True)\nhero.select_set(True)\n```\n'
    expect(found_in('blender-nature', page) == [], f'{found_in("blender-nature", page)}')
    expect(found_in('blender-nature', 'blender-environments\n```python\nimport scene\nscene.nope()\n```\n') == ['scene.nope()'], 'an imported module is still looked up')


@case('fault: every alias on an import line is looked up')
def _():
    page = 'blender-art-director\n```python\nimport build as b, review as r\nb.box("a", (1, 1, 1)); r.nope()\nimport math, bpy, mesh_check as mc\nmc.gone()\n```\n'
    expect(found_in('blender-modeling', page) == ['mc.gone()', 'r.nope()'], f'{found_in("blender-modeling", page)}')


@case('fault: a wrong or a missing argument in a documented call is found')
def _():
    page = 'blender-art-director: `review.clay(scater=False)`, `review.clay(None, None, True, 10, 1, (), 7)`, `review.clay(scatter=False)`, and `review.mask()` names it\n```python\nimport review\nreview.mask()\nreview.mask(obj, ...)\n```\n'
    expect(found_in('blender-modeling', page) == ['review.clay()', 'review.clay()', 'review.mask()'], f'{documented_calls("blender-modeling", page)}')


@case('the lighting example sets its camera before its first lamp')
def _():
    code = re.search(r'```python\n(.*?)```', read('blender-lighting-render', 'SKILL.md'), re.S)[1]
    expect(0 <= code.find('s.camera(') < code.find('s.window('), 'the text says to set the camera first, and the example must do it')


@case('every script reads as Python, explains itself, and needs nothing from another skill')
def _():
    if not hasattr(sys, 'stdlib_module_names'): raise Skip('needs Python 3.10 or later to know the standard library')
    std = set(sys.stdlib_module_names) | {'bpy', 'bmesh', 'mathutils', 'numpy', 'PIL', 'bpy_extras', 'gpu', 'blf', 'imbuf', 'addon_utils', 'idprop', 'io_scene_fbx', 'aud'}     # aud: Blender's own audio library; io_scene_fbx: the FBX add-on that ships with Blender; rig_check.fbx_report says what to enable when it is off
    for s in NAMES:
        have = scripts(s)
        for mod in have:
            tree = ast.parse(read(s, 'scripts', mod + '.py')); expect(ast.get_docstring(tree), f'{s}/scripts/{mod}.py has no docstring at the top')
            for n in ast.walk(tree):
                for name in ([a.name for a in n.names] if isinstance(n, ast.Import) else [n.module] if isinstance(n, ast.ImportFrom) and n.module else []):
                    top = name.split('.')[0]; expect(top in std or top in have, f'{s}/scripts/{mod}.py imports {top}, which is neither in this skill nor part of Blender: a skill must work when installed alone')


@case('files shared by two skills are the same in both')
def _():
    expect(package.differing() == [], '; '.join(f'{f} in {c} differs from its source in {src}' for f, src, c in package.differing()) + ': edit the source, then run  python tools/package.py sync')
    for f, (src, copies) in package.SHARED.items(): expect(os.path.isfile(package.script(src, f)), f'{f}: its source skill {src} does not hold it')
    import shutil, tempfile                                 # the check itself: a copy that drifted by one character, and a copy that is gone, in a copy of the skills
    tmp = tempfile.mkdtemp(prefix='shared_')
    try:
        for f, (src, copies) in package.SHARED.items():
            for k in (src,) + copies: os.makedirs(os.path.dirname(package.script(k, f, tmp)), exist_ok=True); shutil.copyfile(package.script(k, f), package.script(k, f, tmp))
        expect(package.differing(tmp) == [], 'a faithful copy of the skills has no differing file')
        with open(package.script('blender-textures', 'leaving.py', tmp), 'a') as fh: fh.write('#')
        os.remove(package.script('blender-character-modeling', 'build.py', tmp))
        expect(sorted(package.differing(tmp)) == [('build.py', 'blender-modeling', 'blender-character-modeling'), ('leaving.py', 'blender-cel-shading', 'blender-textures')], f'one drifted copy and one missing copy must both be found: {package.differing(tmp)}')
    finally: shutil.rmtree(tmp, ignore_errors=True)


@case('the parts every skill shares are word for word the same')
def _():
    for title in ('Learn and improve',):
        texts = {s: section(read(s, 'SKILL.md'), title) for s in NAMES}
        for s, t in texts.items(): expect(t, f'{s}: SKILL.md has no "## {title}" section')
        expect(len(set(texts.values())) == 1, f'"## {title}" differs between skills: ' + ', '.join(s for s in NAMES if texts[s] != texts[NAMES[0]]))
    runs = {s: (section(read(s, 'SKILL.md'), 'Running the scripts') or '').split('\n\n')[:2] for s in NAMES}
    expect(all(r == runs[NAMES[0]] and r[0] for r in runs.values()), 'the first two paragraphs of "## Running the scripts" differ between skills')


@case('the page says how many face controls there are')
def _():
    tree = ast.parse(read('blender-character-modeling', 'scripts', 'figure.py'))
    n = next(len(a.value.keys) for a in tree.body if isinstance(a, ast.Assign) and getattr(a.targets[0], 'id', '') == 'CONTROLS')
    said = re.findall(r'`f\.CONTROLS`: (\d+)', read('blender-character-modeling', 'SKILL.md'))
    expect(said == [str(n)], f'the page says {said} face controls; figure.CONTROLS has {n}')


@case('every skill names its own check and its pitfalls in SKILL.md')
def _():
    for s in NAMES:
        text = read(s, 'SKILL.md'); mod = CHECK[s]
        expect(os.path.exists(os.path.join(SKILLS, s, 'scripts', mod + '.py')), f'{s}: scripts/{mod}.py is missing')
        short = [mod] + re.findall(rf'import {mod} as (\w+)', text)
        expect(any(re.search(rf'\b{a}\.\w+\(', text) for a in short), f'{s}: SKILL.md never shows a call to {mod}')
        for ref in ('references/pitfalls.md', 'references/lessons.md'): expect(f'`{ref}`' in text, f'{s}: SKILL.md never points to {ref}')


@case('every pitfalls table is well formed and names only checks that exist')
def _():
    rows = caught = 0
    for s in NAMES:
        text = read(s, 'references', 'pitfalls.md'); have = scripts(s); lines = text.splitlines()
        expect(lines[0].startswith('# Pitfalls: '), f'{s}: pitfalls.md must start with "# Pitfalls: "'); expect(len(lines) <= MAX_PITFALL_LINES, f'{s}: pitfalls.md is {len(lines)} lines (limit {MAX_PITFALL_LINES})')
        expect('## Version traps' in text, f'{s}: pitfalls.md has no "Version traps" section')
        head = None
        for l in lines:
            if not l.startswith('|'): head = None; continue
            cells = [c.strip() for c in re.split(r'(?<!\\)\|', l.strip().strip('|'))]
            if head is None: head = cells; continue
            if set(l) <= set('|-: '): continue
            expect(len(cells) == len(head), f'{s}: a row has {len(cells)} cells under a heading of {len(head)}: {l[:70]}'); rows += 1
            if 'Caught by' not in head: continue
            by = cells[head.index('Caught by')]; refs = re.findall(r'`(\w+)\.(\w+)`', by)
            expect(refs or 'eye' in by, f'{s}: "Caught by" must name a check or say eye: {l[:70]}')
            for mod, fn in refs:
                expect(mod in have and fn in have[mod], f'{s}: pitfalls.md says `{mod}.{fn}` catches it, and this skill has no such function: {l[:60]}')
            caught += bool(refs)
        expect(rows, f'{s}: pitfalls.md has no rows')
        tree = ast.parse(read(s, 'scripts', CHECK[s] + '.py')); public = [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and not n.name.startswith('_') and ast.get_docstring(n)]
        for fn in public:
            if fn in HELPERS.get(s, ()): continue
            expect(f'`{CHECK[s]}.{fn}`' in text, f'{s}: {CHECK[s]}.{fn} reports faults, and no row of pitfalls.md says what it catches')
    metric('pitfalls listed', rows, better='higher'); metric('share of pitfalls a check catches', round(caught / max(rows, 1), 3), better='higher')


@case('every lessons file is in order, within its limits, and each lesson has a proof that exists')
def _():
    import learn
    bad = learn.lint(quiet=True); expect(not bad, '; '.join(bad[:6]))
    metric('open lessons', sum(len(learn.parse(open(learn.path_of(s), encoding='utf-8').read())[1]) for s in NAMES))


@case('the lessons tool refuses a lesson without a real proof, and retires one only against a test that passed')
def _():
    import contextlib, io, shutil, tempfile, learn, argparse
    tmp = tempfile.mkdtemp(); keep = (learn.SKILLS, learn.INBOX, learn.RETIRED, learn.RESULTS)
    try:
        shutil.copytree(os.path.join(SKILLS, 'blender-modeling'), os.path.join(tmp, 'skills', 'blender-modeling'))
        learn.SKILLS = os.path.join(tmp, 'skills'); learn.INBOX = os.path.join(tmp, 'lessons', 'inbox'); learn.RETIRED = os.path.join(tmp, 'lessons', 'retired.md')
        learn.RESULTS = os.path.join(tmp, 'results'); os.makedirs(learn.RESULTS); budget = 'tests/test_modeling.py "the triangle budget is enforced"'
        def ran(status): json.dump({'cases': [{'name': 'the triangle budget is enforced', 'status': status}]}, open(os.path.join(learn.RESULTS, 'test_modeling.json'), 'w'))
        A = lambda **k: argparse.Namespace(**{'date': None, 'close_when': None, **k})
        with contextlib.redirect_stdout(io.StringIO()):
            try: learn.add(A(skill='blender-modeling', title='No proof', saw='a', cause='b', do='c', proof='trust me')); refused = False
            except SystemExit: refused = True
            expect(refused, 'a lesson whose proof names no test was written anyway')
            try: learn.add(A(skill='blender-modeling', title='Made-up test', saw='a', cause='b', do='c', proof='tests/test_modeling.py "no such case"')); refused = False
            except SystemExit: refused = True
            expect(refused, 'a lesson whose proof names a test case that does not exist was written anyway')
            typed = learn.arguments(['add', 'blender-modeling', 'A new lesson', '--saw', 'a', '--cause', 'b', '--do', 'c', '--proof', budget])      # as typed on the command line
            expect(typed.command == 'add' and typed.do == 'c', f'the add command is read as {typed.command!r} with --do {typed.do!r}')
            p = learn.add(typed)
            before = len(learn.parse(open(learn.path_of('blender-modeling')).read())[1]); learn.accept(argparse.Namespace(file=p))
            _, now = learn.parse(open(learn.path_of('blender-modeling')).read()); expect(len(now) == before + 1 and now[0]['title'] == 'A new lesson', 'the accepted lesson is not at the top of the file')
            expect(not os.path.exists(p), 'the candidate stayed in the inbox after it was accepted')
            R = lambda test: argparse.Namespace(skill='blender-modeling', title='A new lesson', because='the script does it now', test=test)
            for why, test, status in (('no test', None, None), ('a test that never ran', budget, None), ('a failing test', budget, 'fail')):
                if status: ran(status)
                try: learn.retire(R(test)); refused = False
                except SystemExit: refused = True
                expect(refused and len(learn.parse(open(learn.path_of('blender-modeling')).read())[1]) == before + 1, f'a lesson was retired with {why}')
            ran('pass'); learn.retire(R(budget))
            expect(len(learn.parse(open(learn.path_of('blender-modeling')).read())[1]) == before, 'retire did not remove the lesson')
            expect('the script does it now' in open(learn.RETIRED).read() and budget in open(learn.RETIRED).read(), 'the reason and the test were not logged')
            for i in range(learn.MAX_LESSONS - before):
                learn.accept(argparse.Namespace(file=learn.add(A(skill='blender-modeling', title=f'Filler {i}', saw='a', cause='b', do='c', proof='tests/test_modeling.py "the triangle budget is enforced"'))))
            try: learn.accept(argparse.Namespace(file=learn.add(A(skill='blender-modeling', title='One too many', saw='a', cause='b', do='c', proof='tests/test_modeling.py "the triangle budget is enforced"')))); refused = False
            except SystemExit: refused = True
            expect(refused, f'a lesson beyond the limit of {learn.MAX_LESSONS} was accepted')
    finally:
        learn.SKILLS, learn.INBOX, learn.RETIRED, learn.RESULTS = keep; shutil.rmtree(tmp, ignore_errors=True)


@case('Blender 4 is refused in words: every skill says 5.0 and later, and every script that uses Blender stops below it')
def _():
    for name in NAMES:
        text = open(os.path.join(SKILLS, name, 'SKILL.md'), encoding='utf-8').read()
        expect('Blender 5.0 and later' in text and '4.5 LTS' not in text, f'{name}/SKILL.md does not say which Blender it needs')
        for path in sorted(glob.glob(os.path.join(SKILLS, name, 'scripts', '*.py'))):
            t = open(path, encoding='utf-8').read(); script = os.path.basename(path)
            expect("= 'BLENDER_EEVEE_NEXT'" not in t, f'{name}/{script} still sets the Blender 4 name of Eevee')
            if not re.search(r'^import [^\n]*\bbpy\b', t, re.M): continue        # plain Python (the downloader), or a script that only uses a guarded one
            if script == 'doctor.py': expect('bpy.app.version < (5, 0)' in t and 'NOT SUPPORTED' in t, 'the doctor does not say that an older Blender is not supported'); continue
            expect(f"if bpy.app.version < (5, 0): raise RuntimeError(f'{script} needs Blender 5.0 or later" in t, f'{name}/{script} uses Blender and does not stop on one older than 5.0')
    ci = open(os.path.join(ROOT, '.github', 'workflows', 'tests.yml'), encoding='utf-8').read()
    expect("blender: '5.0'" in ci and "blender: '4" not in ci, 'CI does not test the oldest supported Blender, or still tests Blender 4')
    expect('python tests/guard_blender4.py' in ci and 'bpy==4.5.*' in ci, 'CI no longer starts the scripts under Blender 4 to see them refuse it')


@case('every script imports bpy before the modules that only bpy brings (bmesh, mathutils)')
def _():
    def early(text):                                        # the names met at the top of the file before bpy
        met = []
        for node in ast.parse(text).body:
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) else []
            for name in names:
                if name.split('.')[0] == 'bpy': return met
                if name.split('.')[0] in ('bmesh', 'mathutils', 'bpy_extras', 'gpu'): met.append(name)
        return []                                           # a file that never imports bpy at its top is not judged here
    expect(early('import bmesh, bpy') == ['bmesh'] and not early('import bpy, bmesh\nfrom mathutils import Vector'), 'the order is read')
    for f in sorted(glob.glob(os.path.join(SKILLS, '*', 'scripts', '*.py'))):
        met = early(open(f, encoding='utf-8').read()); expect(not met, f'{os.path.relpath(f, ROOT)} imports {met} before bpy: a fresh Python with the bpy module has no such module yet')


@case('no script of any skill uses a name that no Blender 5 has (issue 37: the list is GONE in tests/version_probe.py)')
def _():
    import version_probe as vp
    for f in sorted(glob.glob(os.path.join(SKILLS, '*', 'scripts', '*.py'))):
        hits = vp.old_api(open(f, encoding='utf-8').read())
        expect(not hits, f'{os.path.relpath(f, ROOT)} uses an API from before Blender 5: ' + '; '.join(f'line {line}: {name} (use {why})' for line, name, why in hits))
    # the rule itself, on planted lines: each old way must be found, and the same names in prose or on another owner must not
    planted = {"scene.eevee.use_bloom = True": 'use_bloom', "nodes.new('ShaderNodeTexMusgrave')": 'ShaderNodeTexMusgrave', "tree = scene.node_tree": 'scene.node_tree',
               "for f in action.fcurves: pass": 'action.fcurves', "bpy.ops.object.shade_smooth(use_auto_smooth=True)": 'use_auto_smooth', "getattr(mat, 'shadow_method')": 'shadow_method',
               "sc.render.engine = 'BLENDER_EEVEE_NEXT'": 'BLENDER_EEVEE_NEXT', "strips = scene.sequence_editor.sequences": 'sequences', "bpy.ops.wm.collada_import(filepath=p)": 'collada_import',
               "brush.sculpt_tool = 'DRAW'": 'sculpt_tool', "n = tree.nodes.new(type='CompositorNodeComposite')": 'CompositorNodeComposite', "bone.layers[0] = True": 'bone.layers', "mesh.calc_normals_split()": 'calc_normals_split'}
    for line, name in planted.items(): expect([h[1] for h in vp.old_api(line)] == [name], f'{line!r} must be reported as {name}, the rule said {vp.old_api(line)}')
    for line in ('"""mesh.use_auto_smooth and scene.node_tree, named in a docstring"""', "# eevee.use_bloom in a comment", "print('action.fcurves is gone; so is use_bloom')", "tree = material.node_tree",
                 "curves = bag.fcurves", "layer = action.layers[0]", "strips = scene.sequence_editor.strips", "world.node_tree.nodes.clear()"):
        expect(vp.old_api(line) == [], f'{line!r} is not a use of an old API, yet the rule said {vp.old_api(line)}')
    # the same thing under another name: an alias, a member of a collection, a loop variable. Each is (source, line, what is reported)
    followed = [("s = bpy.context.scene\ntree = s.node_tree", 2, 'scene.node_tree'), ("b = a\na = context.scene\nb.node_tree", 3, 'scene.node_tree'),
                ("s, o = bpy.context.scene, bpy.context.object\ns.node_tree", 2, 'scene.node_tree'), ("if (s := bpy.context.scene): s.node_tree", 1, 'scene.node_tree'),
                ("tree = bpy.data.scenes[0].node_tree", 1, 'scene.node_tree'), ("def f(obj):\n    w = bpy.data.scenes.get('Scene')\n    return w.node_tree", 3, 'scene.node_tree'),
                ("t = (bpy.context.scene or other).node_tree", 1, 'scene.node_tree'), ("f = lambda: bpy.context.scene.node_tree", 1, 'scene.node_tree'),
                ("cur = obj.animation_data.action\ncur.fcurves", 2, 'action.fcurves'), ("a = bpy.data.actions.new('x')\na.fcurves.new('location')", 2, 'action.fcurves'),
                ("for a in bpy.data.actions:\n    n = len(a.fcurves)", 2, 'action.fcurves'), ("for a in bpy.data.actions.values(): a.groups", 1, 'action.groups'),
                ("x = [b.layers for b in arm.data.bones]", 1, 'bone.layers'), ("for i, b in enumerate(rig.data.bones): b.layers[i] = True", 1, 'bone.layers'),
                ("d = {'use_bloom': True}", 1, 'use_bloom'), ("class K:\n    def m(self):\n        s = self.scene\n        return s.node_tree", 4, 'scene.node_tree')]
    for src, line, name in followed: expect([h[:2] for h in vp.old_api(src)] == [(line, name)], f'{src!r} must be reported as {name} on line {line}, the rule said {vp.old_api(src)}')
    # and what must not be reported: another kind of thing, a name the function took as an argument or assigned itself, a plain variable
    clean = ["m = bpy.data.materials['x']\nm.node_tree", "bag = motion.of(obj)\nbag.fcurves", "for g in obj.vertex_groups: g.name", "use_bloom = 3", "layer = bpy.data.actions[0].layers[0]",
             "s = bpy.context.scene\ndef f(s):\n    return s.node_tree", "s = bpy.context.scene\ndef g():\n    s = bpy.data.worlds[0]\n    return s.node_tree",
             "def f():\n    a = bpy.data.actions[0]\n    return a\ndef g(a):\n    return a.groups", "def f():\n    s = bpy.context.scene\ndef g():\n    for s in bpy.data.materials: s.node_tree"]
    for src in clean: expect(vp.old_api(src) == [], f'{src!r} is not a use of an old API, yet the rule said {vp.old_api(src)}')
    # what the rule cannot see. Held here so that the limits written in old_api's docstring and in tests/README.md stay true: if one
    # of these starts being reported, the rule has grown and the documents must say so.
    unseen = ["def tree_of(x): return x.node_tree\ntree_of(bpy.context.scene)", "getattr(scene, 'node' + '_tree')", "things = [bpy.context.scene]\nthings[0].node_tree",
              "name = 'use_' + 'bloom'\nsetattr(eevee, name, True)", "class K:\n    def m(self): return self.thing.node_tree"]
    for src in unseen: expect(vp.old_api(src) == [], f'{src!r} is listed as a limit of the rule, yet it is now reported: update the limits in old_api and tests/README.md')
    asked = {n for n, *_ in vp.GONE}
    for n in ('use_bloom', 'use_ssr', 'shadow_method', 'ShaderNodeTexMusgrave', 'CompositorNodeComposite', 'node_tree', 'sequences', 'collada_import', 'use_auto_smooth', 'fcurves', 'sculpt_tool'):
        expect(n in asked, f'{n} is named by issue 37 and must stay in GONE')


@case('every script of every skill is exercised by a test')
def _():
    tests = ''.join(open(os.path.join(ROOT, 'tests', f), encoding='utf-8').read() for f in sorted(os.listdir(os.path.join(ROOT, 'tests'))) if f.endswith('.py') and f != 'test_static.py')
    for s in NAMES:
        for mod in scripts(s): expect(re.search(rf'\b{mod}\b', tests), f'{s}/scripts/{mod}.py is not used by any test')


@case('every eval case is complete, and each has a check that can tell good work from plain work')
def _():
    ev = os.path.join(ROOT, 'evals'); kits = os.path.join(ROOT, 'tests', 'eval_kits'); n = 0
    types = {'llm', 'regex', 'file_exists', 'tool_used', 'tool_order', 'baseline'}
    front = {'schema_version', 'name', 'description', 'tags', 'plugins', 'runs', 'expected_outcome', 'model', 'max_turns', 'timeout_seconds', 'allowed_tools', 'disallowed_tools', 'append_system_prompt', 'env'}
    expect(os.path.exists(os.path.join(ROOT, '.claude-plugin', 'plugin.json')) and json.load(open(os.path.join(ROOT, '.claude-plugin', 'plugin.json'))).get('name'), 'no .claude-plugin/plugin.json with a name: `claude plugin eval .` needs one')
    for s in NAMES:
        folder = os.path.join(ev, s); cases = sorted(c for c in os.listdir(folder) if os.path.isdir(os.path.join(folder, c))) if os.path.isdir(folder) else []
        expect(cases, f'{s} has no eval case in evals/{s}/')
        for c in cases:
            at = os.path.join(folder, c); n += 1; where = f'evals/{s}/{c}'
            expect(re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', c), f'{where}: a case name is lower case words joined by hyphens')
            prompt = open(os.path.join(at, 'prompt.md'), encoding='utf-8').read(); m = re.match(r'---\n(.*?)\n---\n(.+)', prompt, re.S)
            expect(m, f'{where}/prompt.md needs front matter and a prompt'); keys = set(re.findall(r'^(\w+):', m[1], re.M))
            expect(keys <= front, f'{where}/prompt.md has keys the eval runner refuses: {sorted(keys - front)}')
            expect(not re.search(r'blender-[a-z-]+|SKILL\.md|_check\b', m[2]), f'{where}/prompt.md names a skill or its checker: a prompt is written as a person would ask')
            y = open(os.path.join(at, 'case.yaml'), encoding='utf-8').read()
            expect('schema_version: "1.1"' in y and f'name: {c}\n' in y and 'expected_outcome:' in y, f'{where}/case.yaml needs schema_version "1.1", name: {c} and expected_outcome')
            graders = sorted(os.listdir(os.path.join(at, 'graders'))); expect(len(graders) >= 2, f'{where} needs at least two graders')
            kinds = []
            for g in graders:
                expect(re.fullmatch(r'\d\d-[a-z0-9-]+\.md', g), f'{where}/graders/{g}: name graders NN-few-words.md')
                gm = re.match(r'---\n(.*?)\n---', open(os.path.join(at, 'graders', g), encoding='utf-8').read(), re.S); expect(gm, f'{where}/graders/{g} has no front matter')
                t = re.search(r'^type: (\w+)$', gm[1], re.M); expect(t and t[1] in types, f'{where}/graders/{g}: type must be one of {sorted(types)}'); kinds.append(t[1])
                f_ = re.search(r'^focus:\n((?:  .+\n?)+)', gm[1] + '\n', re.M)
                if f_:                                                      # a slip in here shows only in a billed run
                    keys_ = dict(re.findall(r'^  (\w+): (.+)$', f_[1], re.M))
                    if 'path' in keys_:
                        expect(keys_.get('source') == 'file', f'{where}/graders/{g}: focus with a path needs source: file')
                        named_ = [x for x in graders if re.search(r'^type: file_exists$', open(os.path.join(at, 'graders', x), encoding='utf-8').read(), re.M) and keys_['path'] in open(os.path.join(at, 'graders', x), encoding='utf-8').read()]
                        expect(named_, f'{where}/graders/{g}: focus reads {keys_["path"]}, and no file_exists grader asks for it')
                    else: expect(set(keys_) <= {'source'}, f'{where}/graders/{g}: focus has {sorted(keys_)}')
            expect(kinds.count('llm') <= 2, f'{where}: at most two graders that ask a model; count the rest from files')
            expect(any(k in ('regex', 'file_exists') for k in kinds), f'{where}: at least one grader must read a file, not ask a model')
            kit = os.path.join(kits, c.replace('-', '_') + '.py'); expect(os.path.exists(kit), f'{where} has no kit at tests/eval_kits/{c.replace("-", "_")}.py')
            defined = {x.name for x in ast.parse(open(kit, encoding='utf-8').read()).body if isinstance(x, ast.FunctionDef)}
            expect({'solution', 'naive', 'check'} <= defined, f'{os.path.relpath(kit, ROOT)} must define solution(folder), naive(folder) and check(folder)')
        tr = os.path.join(ev, 'triggers', s + '.json'); expect(os.path.exists(tr), f'no evals/triggers/{s}.json')
        q = json.load(open(tr, encoding='utf-8')); yes = [x for x in q if x['should_trigger']]; no = [x for x in q if not x['should_trigger']]
        expect(len(yes) >= 5 and len(no) >= 3, f'evals/triggers/{s}.json needs at least 5 requests that should load the skill and 3 that should not')
        expect(len({x['query'] for x in q}) == len(q) and all(s not in x['query'] for x in q), f'evals/triggers/{s}.json: queries must differ and must not name the skill')
    metric('eval cases', n, better='higher')


CHECKERS = ('mesh_check', 'material_check', 'rig_check', 'figure_check', 'cel_check', 'shot_check', 'uv_bake', 'intake', 'leaving', 'motion', 'review', 'quads', 'hero', 'nature_check', 'environment_check', 'show_check', 'look', 'joints', 'gait', 'drawing', 'garment', 'export', 'particle_check', 'gamedata', 'house_check', 'kit_check', 'game')


def plain_notes(text):
    """Lines where text without a severity is put in a list of notes, or returned as one. A name or a call is let through here: finding.about
    refuses whatever is not a finding when the check runs."""
    def plain(n): return isinstance(n, ast.JoinedStr) or isinstance(n, ast.Constant) and isinstance(n.value, str) or isinstance(n, ast.BinOp) and (plain(n.left) or plain(n.right)) or isinstance(n, ast.IfExp) and (plain(n.body) or plain(n.orelse))
    def notes(n): return isinstance(n, ast.Name) and n.id in ('notes', 'N', 'whole') or isinstance(n, ast.Subscript)     # r['notes'], and the notes at the end of a row: rows[-1][1]
    bad = []
    for n in ast.walk(ast.parse(text)):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == 'append' and notes(n.func.value) and any(plain(a) for a in n.args): bad.append(n.lineno)
        if isinstance(n, ast.AugAssign) and notes(n.target) and isinstance(n.value, ast.List) and any(plain(e) for e in n.value.elts): bad.append(n.lineno)
        if isinstance(n, ast.FunctionDef) and any(isinstance(x, ast.Name) and x.id == 'notes' for x in ast.walk(n)): bad += [r.lineno for r in ast.walk(n) if isinstance(r, ast.Return) and isinstance(r.value, ast.List) and any(plain(e) for e in r.value.elts)]
    return bad


@case('every note a check can give has a severity (issue 41: finding.must, should or note)')
def _():
    seen = 0
    for s in sorted(os.listdir(SKILLS)):
        for f in glob.glob(os.path.join(SKILLS, s, 'scripts', '*.py')):
            if os.path.basename(f)[:-3] not in CHECKERS: continue
            text = open(f, encoding='utf-8').read(); seen += 1; bad = plain_notes(text)
            expect(not bad, f'{s}/{os.path.basename(f)}: lines {bad} add a note as plain text. Say how bad it is: must(...), should(...) or note(...)')
    expect(seen >= len(CHECKERS), f'only {seen} files were read')
    for wrong in ("notes.append('x')", "notes.append(f'{a}: b' + c)", "r['notes'].append('x' if a else 'y')", "rows[-1][1].append(f'{a} is animated')", "N += ['x']", "def f():\n    notes = []\n    return ['x']"): expect(plain_notes(wrong), f'the rule misses: {wrong}')
    for right in ("notes.append(must('x'))", "notes.append(said.of(m.name))", "done.append('x')", "def f():\n    notes = []\n    return [must('x')]"): expect(not plain_notes(right), f'the rule faults: {right}')


def must_notes():
    """{(module, the start of the note)} of every must fix, and the ones that name no fix. {} stands for a value."""
    def words(n):
        if isinstance(n, ast.Constant): return str(n.value)
        if isinstance(n, ast.JoinedStr): return ''.join(v.value if isinstance(v, ast.Constant) else '{}' for v in n.values)
        if isinstance(n, ast.BinOp): return words(n.left) + words(n.right)
        if isinstance(n, ast.IfExp): return words(n.body)
        return '{}'
    out, bare = set(), []
    for f in glob.glob(os.path.join(SKILLS, '*', 'scripts', '*.py')):
        name = os.path.basename(f)[:-3]
        if name not in CHECKERS: continue
        for n in ast.walk(ast.parse(open(f, encoding='utf-8').read())):
            if not isinstance(n, ast.Call): continue
            ways = [n.func.body, n.func.orelse] if isinstance(n.func, ast.IfExp) else [n.func]         # (must if bad else should)(...) is a must fix too
            if not {getattr(w, 'id', None) or getattr(w, 'attr', None) for w in ways} & {'must', 'grade', 'sure'}: continue
            out.add(f'{name}: {words(n.args[0])[:70].strip()}')
            if len(n.args) < 2 and not any(k.arg == 'fix' for k in n.keywords): bare.append(f'{name}:{n.lineno}')
    return out, bare


@case('every must fix names its fix, and is on the list of what may stop a build (tests/must_fix.txt)')
def _():
    found, bare = must_notes(); expect(not bare, f'must fix, and no word on how: {bare}')
    listed = {l.strip() for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'must_fix.txt'), encoding='utf-8') if l.strip() and not l.startswith('#')}
    expect(found == listed, f'a must fix ends a command with exit code 1. New here, or raised to it: {sorted(found - listed)}. Gone, or lowered: {sorted(listed - found)}. If that is meant, change tests/must_fix.txt')


@case('the fault-test runner reads the harness\'s summary line, wherever Blender\'s own output lands around it')
def _():
    import mutations
    failed, passed = '[test] test_intake: 0 passed, 1 failed, 0 skipped on Blender 5.3.1', '[test] test_intake: 1 passed, 0 failed, 0 skipped on Blender 5.3.1'; late = "OBJ import of 'intake_house.obj' took 1.86 ms"
    for order in ((late, failed), (failed, late)): expect(mutations.verdict(1, '\n'.join(order), 'test_intake')[0], f'a failed test is caught in either order: {order}')      # the second is what CI printed for 31 entries of pull request 53
    for order in ((late, passed), (passed, late)): expect(not mutations.verdict(0, '\n'.join(order), 'test_intake')[0], f'a passing test is not: {order}')
    for text, code in (('', 1), ('Traceback: IndentationError', 1), (passed, 1), ('[test] test_intake: 0 passed, 0 failed, 0 skipped', 1), (failed.replace('test_intake', 'test_cel'), 1)):
        expect(not mutations.verdict(code, text, 'test_intake')[0], f'a crash, a run of nothing or another file\'s summary proves nothing: {text!r}')


# ------------------------------------------------------------------ the look file: its reader and validator need no Blender
def _look_pair(folder):
    """A sound .glb (its JSON alone) and the sound look file that belongs to it: a fish with a toon skin, an ink shell and a plain stone."""
    doc = {'asset': {'version': '2.0'}, 'nodes': [{'name': 'rig', 'children': [1]}, {'name': 'Fish', 'mesh': 0}, {'name': 'stone', 'mesh': 1}],
           'meshes': [{'primitives': [{'material': 0}, {'material': 1}]}, {'primitives': [{'material': 2}]}],
           'materials': [{'name': 'skin'}, {'name': 'ink #3a2a35'}, {'name': 'stone / ü 猫'}]}
    fish = ['rig', 'Fish']
    d = {'format': 'blender-art-skills/look', 'version': '1.0', 'for': 'fish.glb',
         'view': {'transform': 'Standard', 'look': 'None', 'display': 'sRGB', 'working_space': 'Linear Rec.709', 'exposure': 0, 'gamma': 1, 'curves': False, 'white_balance': False},
         'picture': {'width': 1200, 'height': 1500}, 'lights': {'toon light': {'towards': [-0.57735, 0.57735, 0.57735], 'follows': None}},
         'materials': [{'name': 'skin', 'kind': 'toon', 'parts': [{'node': fish, 'primitive': 0}], 'base': '#ffe0cc', 'shadow': '#f0a9a3', 'base_picture': False, 'at': 0.02, 'soft': 0.012, 'light': 'toon light',
                        'rim': {'colour': '#fff4dc', 'strength': 0.5, 'edge': 0.7, 'soft': 0.03}, 'not_carried': []},
                       {'name': 'ink #3a2a35', 'kind': 'ink', 'colour': '#3a2a35', 'parts': [{'node': fish, 'primitive': 1}]},
                       {'name': 'stone / ü 猫', 'kind': 'file', 'parts': [{'node': ['stone'], 'primitive': 0}]}],
         'outlines': [{'node': fish, 'colour': '#3a2a35', 'in_mesh': True, 'width_m': 0.012, 'width_px': 6.25, 'not_carried': []}], 'not_carried': [], 'findings': []}
    return d, doc


def _look_findings(d, doc, folder):
    """The findings of the validator on a pair written to disk: ['must fix: ...'], the notes of severity 'note' left out."""
    import look
    glb = os.path.join(folder, 'fish.glb'); path = os.path.join(folder, 'fish.look.json')
    with open(glb, 'w', encoding='utf-8') as f: json.dump(doc, f)
    with open(path, 'w', encoding='utf-8') as f: json.dump(d, f)
    return [f'{n.severity}: {n}' for n in look.report(path, glb)['notes'] if n.severity != 'note']


def _look_case(changes):
    """Each change is (what, how it breaks the sound pair, severity, words of the finding). The pair left alone must give no finding at all."""
    import copy, tempfile
    use('blender-cel-shading')
    with tempfile.TemporaryDirectory() as tmp:
        d, doc = _look_pair(tmp); got = _look_findings(d, doc, tmp); expect(not got, f'a sound look file is faulted: {got}')
        for what, break_, severity, words in changes:
            d2, doc2 = copy.deepcopy((d, doc)); break_(d2, doc2); got = _look_findings(d2, doc2, tmp)
            expect(any(g.startswith(severity) and all(w in g for w in words) for g in got), f'{what}: expected "{severity}" with {words}, got {got}')


@case('look file: a material of the .glb with no entry is a must fix, and so is an entry that cannot be told apart')
def _():
    def gone(d, doc): del d['materials'][2]
    def twice(d, doc): d['materials'].append(dict(d['materials'][0], parts=d['materials'][0]['parts']))
    def lost(d, doc): doc['materials'][0]['name'] = 'renamed'; doc['nodes'][1]['name'] = 'renamed too'; d['outlines'] = []
    _look_case([('no entry', gone, 'must fix', ('stone', 'no entry')), ('two entries for one material', twice, 'must fix', ('skin',)),
                ('both the material and its node renamed', lost, 'must fix', ('renamed',))])


@case('look file: a renamed or doubled material is found by the parts that use it, and swapped names are said')
def _():
    import copy, tempfile
    use('blender-cel-shading')
    import look
    with tempfile.TemporaryDirectory() as tmp:
        d, doc = _look_pair(tmp)
        for what, name in (('renamed', 'skin.001'), ('doubled', 'stone / ü 猫')):
            doc2 = copy.deepcopy(doc); doc2['materials'][0]['name'] = name
            got = _look_findings(d, doc2, tmp); expect(not got, f'{what}: the parts should still find the entry: {got}')
            found = look.match(d, doc2)
            expect(found[(('rig', 'Fish'), 0)]['name'] == 'skin' and found[(('stone',), 0)]['name'] == 'stone / ü 猫', f'{what}: wrong entries {[(k, v and v["name"]) for k, v in found.items()]}')
        order = copy.deepcopy(doc); order['materials'].reverse()
        for m in order['meshes']:
            for p in m['primitives']: p['material'] = 2 - p['material']
        expect(look.match(d, order) == look.match(d, doc), 'the order of the materials in the file must not matter')
        swapped = copy.deepcopy(doc); swapped['materials'][0]['name'], swapped['materials'][2]['name'] = swapped['materials'][2]['name'], swapped['materials'][0]['name']
        got = _look_findings(d, swapped, tmp); expect(any('names may be swapped' in g for g in got), f'swapped names were not said: {got}')


@case('look file: a colour, a width, a number or a field that is wrong or missing is named')
def _():
    def mat(k, v): return lambda d, doc: d['materials'][0].__setitem__(k, v)
    def line(k, v): return lambda d, doc: d['outlines'][0].__setitem__(k, v)
    def drop(k): return lambda d, doc: d['materials'][0].pop(k)
    def picture(d, doc):
        m = d['materials'][0]; del m['base'], m['shadow']; m.update(base_picture=True, shade_multiply=[0.5, 1.2, 0.2]); doc['materials'][0]['emissiveTexture'] = {'index': 0}
    _look_case([('a colour that is no colour', mat('base', '#ff00zz'), 'must fix', ('base', 'colour')), ('a colour as numbers', mat('shadow', [1.5, 0, 0]), 'must fix', ('shadow',)),
                ('a shade factor out of range', picture, 'must fix', ('shade_multiply',)),
                ('a width of zero', line('width_m', 0), 'must fix', ('width_m', 'over 0')), ('a width below zero', line('width_px', -2), 'must fix', ('width_px',)),
                ('at out of range', mat('at', 1.4), 'must fix', ('"at"',)), ('soft of zero', mat('soft', 0), 'must fix', ('"soft"', 'over 0')),
                ('a number that is not finite', mat('at', float('nan')), 'must fix', ('"at"',)),
                ('an exposure with no end', lambda d, doc: d['view'].__setitem__('exposure', float('inf')), 'must fix', ('exposure',)),
                ('a rim strength over 1', mat('rim', {'colour': '#ffffff', 'strength': 2, 'edge': .7, 'soft': .03}), 'must fix', ('rim', 'strength')),
                ('no shadow colour', drop('shadow'), 'must fix', ('no "shadow"',)), ('no edge', drop('at'), 'must fix', ('no "at"',)),
                ('a light that is not listed', mat('light', 'other'), 'must fix', ('other', 'not in lights')),
                ('a direction not of length 1', lambda d, doc: d['lights']['toon light'].__setitem__('towards', [1, 1, 1]), 'must fix', ('length 1',)),
                ('no picture size', lambda d, doc: d['picture'].pop('height'), 'must fix', ('no "height"',)),
                ('no outlines list', lambda d, doc: d.pop('outlines'), 'must fix', ('no "outlines"',)),
                ('an unknown word in not_carried', lambda d, doc: d.__setitem__('not_carried', ['hair band']), 'must fix', ('not_carried',)),
                ('a fade of no height', mat('fade', {'colour': '#ffffff', 'from': 1, 'to': 1}), 'must fix', ('same height',))])


@case('look file: what is held against the .glb: the ink part, the picture, the outline node, the view, a bare part, an unread entry')
def _():
    def picture(d, doc):
        m = d['materials'][0]; del m['base'], m['shadow']; m.update(base_picture=True, shade_multiply=[0.5, 0.4, 0.2])
    def no_ink(d, doc): doc['meshes'][0]['primitives'].pop(); del d['materials'][1]
    def twice(d, doc): doc['nodes'].append({'name': 'Fish', 'mesh': 1}); doc['nodes'][0]['children'].append(3); d['materials'][2]['parts'].append({'node': ['rig', 'Fish'], 'primitive': 0})
    def unread(d, doc): d['materials'][0] = {'name': 'skin', 'kind': 'unread', 'why': 'a ramp', 'parts': d['materials'][0]['parts']}
    _look_case([('an outline said to be in the mesh with no ink part', no_ink, 'must fix', ('no ink part',)),
                ('a picture material with no picture in the .glb', picture, 'must fix', ('no picture',)),
                ('an outline node that is not there', lambda d, doc: d['outlines'][0].__setitem__('node', ['rig', 'Eel']), 'must fix', ('not in the .glb',)),
                ('an outline node that is there twice', twice, 'must fix', ('twice',)),
                ('a light that follows a node that is not there', lambda d, doc: d['lights']['toon light'].__setitem__('follows', ['head']), 'must fix', ('follows',)),
                ('AgX', lambda d, doc: d['view'].__setitem__('transform', 'AgX'), 'should fix', ('AgX',)),
                ('a part with no material', lambda d, doc: doc['meshes'][1]['primitives'].append({}), 'should fix', ('no material',)),
                ('an unread material', unread, 'should fix', ('a ramp',)),
                ('an outline in another colour than its ink', lambda d, doc: d['outlines'][0].__setitem__('colour', '#000000'), 'should fix', ('#000000',))])


@case('look file: whatever stands in the look file or the .glb, the reader answers with findings and does not crash')
def _():
    import copy, tempfile
    use('blender-cel-shading')
    import look
    odd = [None, True, 5, -1, 0, 1.5, '', 'x', [], {}, [1], {'a': 1}, [[]], [{}], 10 ** 400, float('nan'), float('inf'), 'a' * 5000]
    def places(v, at=()):
        yield at
        for k, x in (v.items() if isinstance(v, dict) else enumerate(v) if isinstance(v, list) else ()): yield from places(x, at + (k,))
    def put(v, at, new):
        v = copy.deepcopy(v)
        if not at: return new
        x = v
        for k in at[:-1]: x = x[k]
        x[at[-1]] = new; return v
    with tempfile.TemporaryDirectory() as tmp:
        d, doc = _look_pair(tmp); glb, path = os.path.join(tmp, 'fish.glb'), os.path.join(tmp, 'fish.look.json'); bad = []; tries = 0
        def run(look_text, glb_doc, what, ours):
            with open(path, 'w', encoding='utf-8') as f: f.write(look_text)
            with open(glb, 'w', encoding='utf-8') as f: json.dump(glb_doc, f)
            try:
                r = look.report(path, glb); [f'{n}' for n in r['notes']]
                if ours and any('TypeError' in n or 'Error:' in n and 'cannot be held' in n for n in r['notes']): bad.append((what, 'fell to the last net', str(r['notes'][0])[:120]))
            except BaseException as e: bad.append((what, type(e).__name__, str(e)[:80]))
        for at in places(d):
            for v in odd: run(json.dumps(put(d, at, v)), doc, ('look', at, str(v)[:20]), True); tries += 1
        for at in places(doc):
            for v in odd: run(json.dumps(d), put(doc, at, v), ('glb', at, str(v)[:20]), False); tries += 1
        run('[' * 100000 + ']' * 100000, doc, 'very deep', True); run('1' * 10000, doc, 'a very long number', True)
        loop = copy.deepcopy(doc); loop['nodes'][1]['children'] = [0]; run(json.dumps(d), loop, 'nodes in a loop', False)
        expect(not bad, f'{len(bad)} of {tries}: {bad[:5]}')
        chain = copy.deepcopy(doc); start = len(chain['nodes'])
        chain['nodes'] += [{'name': f'n{i}', 'children': [start + i + 1]} for i in range(1500)] + [{'name': 'end'}]
        expect(len(look.node_paths(chain)[-1]) == 1501, 'a sound chain of 1500 nodes')
        got = _look_findings(d, chain, tmp); expect(not got, f'{got}')


@case('look file: for, follows, width_px, shells without a line, doubled entries, spare entries and later words')
def _():
    def gone(*at):
        def f(d, doc):
            x = d
            for k in at[:-1]: x = x[k]
            del x[at[-1]]
        return f
    def flat_line(d, doc): d['outlines'][0]['in_mesh'] = False
    def spare(d, doc): d['materials'].append({'name': 'ghost', 'kind': 'file', 'parts': []})
    def outline_why(d, doc): d['outlines'][0] = {'node': ['rig', 'Fish'], 'why': 'a ramp'}
    _look_case([('no "for"', gone('for'), 'must fix', ('no "for"',)), ('"for" a number', lambda d, doc: d.__setitem__('for', 3), 'must fix', ('"for"',)),
                ('the name of another .glb', lambda d, doc: d.__setitem__('for', 'eel.glb'), 'should fix', ('eel.glb',)),
                ('no "follows"', gone('lights', 'toon light', 'follows'), 'must fix', ('no "follows"',)), ('no "width_px"', gone('outlines', 0, 'width_px'), 'must fix', ('no "width_px"',)),
                ('a shell with no outline', lambda d, doc: d.__setitem__('outlines', []), 'should fix', ('ink shell', 'no outline')),
                ('a shell said to be drawn by the engine', flat_line, 'should fix', ('draw that line too',)),
                ('two outlines for one node', lambda d, doc: d['outlines'].append(dict(d['outlines'][0])), 'must fix', ('two outlines',)),
                ('an entry for a material the .glb lacks', spare, 'should fix', ('ghost',)),
                ('two entries of one name', lambda d, doc: d['materials'].append(dict(d['materials'][2], parts=[])), 'must fix', ('two entries are named',)),
                ('a material that did not arrive', lambda d, doc: d['materials'][2].__setitem__('why', 'procedural'), 'should fix', ('does not arrive', 'procedural')),
                ('an outline that could not be read', outline_why, 'should fix', ('could not be read', 'a ramp')),
                ('a new kind in 1.0', lambda d, doc: d['materials'][2].__setitem__('kind', 'glass'), 'must fix', ('glass',))])
    import copy, tempfile
    use('blender-cel-shading')
    import look
    with tempfile.TemporaryDirectory() as tmp:
        d, doc = _look_pair(tmp)
        later = copy.deepcopy(d); later['version'] = '1.3'; later['not_carried'] = ['glitter']; later['materials'][2]['kind'] = 'glass'
        got = _look_findings(later, doc, tmp); expect(not got, f'words added by a later 1.x must not stop a build: {got}')
        capitals = copy.deepcopy(d); capitals['materials'][0]['base'] = '#FFE0CC'; capitals['outlines'][0]['colour'] = '#3A2A35'
        got = _look_findings(capitals, doc, tmp); expect(not got, f'capitals are a colour too: {got}')
        line = copy.deepcopy(d); line['materials'][0]['base'] = '#ffe0cc\n'; got = _look_findings(line, doc, tmp); expect(any('base' in g for g in got), f'a colour with a line break passed: {got}')


@case('look file: curves, white balance and what the writer did not understand are reported')
def _():
    def view(key): return lambda d, doc: d['view'].__setitem__(key, True)
    _look_case([('a curve on the view', view('curves'), 'should fix', ('curves True',)), ('white balance', view('white_balance'), 'should fix', ('white_balance True',)),
                ('something not understood', lambda d, doc: d['findings'].append('view layer: Material Override is set to clay'), 'should fix', ('not understood', 'clay'))])


@case('look file: another format, another version and a file that is not JSON are refused; a later 1.x with new fields is read')
def _():
    import tempfile
    use('blender-cel-shading')
    import look
    with tempfile.TemporaryDirectory() as tmp:
        d, doc = _look_pair(tmp)
        later = dict(d, version='1.7', extra={'new': True}); got = _look_findings(later, doc, tmp); expect(not got, f'a later 1.x is read: {got}')
        for what, bad, word in (('version 2', dict(d, version='2.0'), 'version'), ('another format', dict(d, format='something'), 'not a look file'), ('a list', [1], 'not a look file')):
            got = _look_findings(bad, doc, tmp); expect(any(g.startswith('must fix') and word in g for g in got), f'{what}: {got}')
        path = os.path.join(tmp, 'broken.look.json')
        with open(path, 'w') as f: f.write('{"format": ')
        for p in (path, os.path.join(tmp, 'not there.look.json')):
            r = look.report(p); expect(len(r['notes']) == 1 and r['notes'][0].severity == 'must fix' and r['notes'][0].check == 'look.validate', f'{p}: {r["notes"]}')
        expect(look.beside('/a/fish.v2.glb') == '/a/fish.v2.look.json', look.beside('/a/fish.v2.glb'))


@case('a fault that never ends is stopped with all that it started, told with its last words, and the line is put back')
def _():
    import mutations, tempfile, time
    with tempfile.TemporaryDirectory() as copy:
        os.mkdir(os.path.join(copy, 'tests')); f = os.path.join(copy, 'tests', 'test_loop.py'); beat = os.path.join(copy, 'beat')
        child = f"import time\nwhile True:\n    open({beat!r}, 'a').write('x'); time.sleep(.05)"
        code = f"import subprocess, sys, time\nwait = 0\nprint('[test] FAIL first', flush=True)\nif wait: subprocess.run([sys.executable, '-c', {child!r}])\n"
        with open(f, 'w', encoding='utf-8') as out: out.write(code)
        start = time.time(); caught, line = mutations.one(('a loop', ['tests/test_loop.py'], 'wait = 0', 'wait = 1', 'test_loop', 'x'), copy, dict(os.environ), limit=3)
        expect(not caught and 'had not ended after 3 s' in line and 'FAIL first' in line and time.time() - start < 30, f'told and stopped: {line!r} after {time.time() - start:.0f} s')
        expect(open(f, encoding='utf-8').read() == code, 'the next entry finds the line as it was')
        size = os.path.getsize(beat); time.sleep(.5); expect(size and os.path.getsize(beat) == size, 'the program that the test had started is stopped too')
        left = code.replace('subprocess.run', 'subprocess.Popen')               # a test that has ended, while what it started holds its output
        with open(f, 'w', encoding='utf-8') as out: out.write(left)
        start = time.time(); caught, line = mutations.one(('a loop', ['tests/test_loop.py'], 'wait = 0', 'wait = 1', 'test_loop', 'x'), copy, dict(os.environ), limit=20)
        expect(not caught and time.time() - start < 15, f'not waited for: {line!r} after {time.time() - start:.0f} s')
        size = os.path.getsize(beat); time.sleep(.5); expect(os.path.getsize(beat) == size, 'what outlives its test is stopped')


def shares_wrong(ci):
    """What is wrong with the way the workflow spreads the suite and the fault table over its jobs: a list, empty when every part runs once."""
    import mutations, run
    ci = re.sub(r'\n\s*\n', '\n', re.sub(r'(?m)(^|\s)#.*$', '', ci)); wrong = []
    job = re.search(r'(?ms)^  blender:\n(.*?)(?=^ {0,2}\S|\Z)', ci); job = job[1] if job else ''
    steps = [dict(re.findall(r'(?m)^(?: {8})?([\w-]+): (.+?) *$', s)) for s in re.split(r'\n {6}- ', job)[1:]]
    for key, call in (('suite', 'python tests/run.py --strict --share ${{ matrix.suite }}'), ('faults', 'python tests/mutations.py --share ${{ matrix.faults }}')):
        if not any(s.get('run') == call and s.get('if') in (f'${{{{ matrix.{key} }}}}', f'matrix.{key}') for s in steps): wrong.append(f'no step has run: {call} with if: ${{{{ matrix.{key} }}}}')
    if not any(s.get('run', '').startswith('pip install "bpy==${{ matrix.blender }}.*"') for s in steps): wrong.append('no step installs the Blender of the row')
    for word in ('continue-on-error', 'exclude'):
        if re.search(rf'(?m)^[ -]*{word}:', job): wrong.append(f'a job or step may fail or be left out unseen ({word})')
    if re.search(r'(?m)^ {4}if:', job): wrong.append('the job has a condition: where it is false nothing runs, and nothing is red')
    if not re.search(r'(?m)^ {2}pull_request:[ ]*\n(?! {3})', ci): wrong.append('not every pull request starts a run')
    rows = [dict(m[::2] for m in re.findall(r"""(\w+): (['"])(.*?)\2""", r)) for r in re.findall(r'(?m)^ {10}- \{(.*)\} *$', job)]
    files = sorted(glob.glob(os.path.join(ROOT, 'tests', 'test_*.py'))); read = "rows are read as - {key: 'value', ...}, one to a line"
    for version in sorted({'5.0', '5.1', '5.2', '5.3'} | {r.get('blender', '?') for r in rows}):
        got = [f for r in rows if r.get('blender') == version and 'suite' in r for f in run.shared(files, r['suite'])]
        if sorted(got) != files: wrong.append(f'Blender {version}: {len(got)} of {len(files)} test files run ({read})')
    got = [e[0] for r in rows if 'faults' in r and r.get('blender') == '5.3' for e in mutations.shared(mutations.FIXES, r['faults'])]
    if sorted(got) != sorted(e[0] for e in mutations.FIXES): wrong.append(f'{len(got)} of {len(mutations.FIXES)} planted faults run on 5.3 ({read})')
    return wrong


@case('CI runs every test file on each Blender and every planted fault, each once, and the edits that lose one are noticed')
def _():
    ci = open(os.path.join(ROOT, '.github', 'workflows', 'tests.yml'), encoding='utf-8').read(); expect(not shares_wrong(ci), f'{shares_wrong(ci)}')
    def edited(old, new): expect(ci.count(old) == 1, f'the workflow has {old!r} once'); return shares_wrong(ci.replace(old, new))
    row = "- {blender: '5.3', python: '3.13', faults: '8/8'"; table = '- run: python tests/mutations.py --share ${{ matrix.faults }}'; suite = "- {blender: '5.0', python: '3.11', suite: '7/7'"; when = 'if: ${{ matrix.faults }}'; limit = '    timeout-minutes: 60'
    for old, new in ((row, '# ' + row), (row, row.replace('8/8', '2/8')), (row, row.replace('5.3', '5.0')), (suite, '# ' + suite), (suite, suite.replace('7/7', '1/7')), (row, "- {blender: '5.4', python: '3.13', suite: '1/7', part: 'x'}\n          " + row),
                     (table, '# ' + table), (table, table + ' gltf'), (table, table + ' || true'), (when, "if: matrix.part == 'faults'"), (when, '# ' + when), (when, 'if: false'), (limit, limit + '\n    continue-on-error: true'),
                     (limit, limit + '\n    if: false'), ('run.py --strict --share', 'run.py --share'), ('bpy==${{ matrix.blender }}.*', 'bpy==5.3.*'), ('  pull_request:\n', "  pull_request:\n    paths: ['skills/**']\n"), ('  pull_request:\n', '')):
        expect(edited(old, new), f'this edit loses tests, and nothing is said: {new!r}')
    for old, new in ((when, when + '\n        timeout-minutes: 30'), (table, '- name: the fault table\n        run: python tests/mutations.py --share ${{ matrix.faults }}'), (when, 'if: matrix.faults'), (row, row.replace("'", '"')),
                     ('    timeout-minutes: 15', '    timeout-minutes: 15\n    continue-on-error: true'), (f'{table}          # undo each fix in a copy: its test must fail\n        {when}', f'- {when}\n        run: {table[7:]}')):
        expect(not edited(old, new), f'this edit loses nothing: {new!r}: {edited(old, new)}')


def out_of_date(entries):
    """The entries of the fault table whose line is not found exactly once in each of their files."""
    texts = {f: open(os.path.join(ROOT, f), encoding='utf-8').read() for f in {f for e in entries for f in e[1]}}
    return [e[0] for e in entries if any(texts[f].count(e[2]) != 1 for f in e[1])]


@case('every entry of the planted table finds its line exactly once in each of its files, so that none goes out of date unseen')
def _():
    import mutations
    old = out_of_date(mutations.FIXES); expect(not old, f'point each at its line as it is now (tests/mutations.py or a file in tests/faults/): {old}')
    made = [('gone', ['tests/run.py'], 'no such line ' + 'anywhere', '', 'test_static', 'x'), ('twice', ['tests/run.py'], 'import', '', 'test_static', 'x'), ('once', ['tests/run.py'], 'def shared(', '', 'test_static', 'x')]
    expect(out_of_date(made) == ['gone', 'twice'], f'a line that is gone or stands twice is not noticed: {out_of_date(made)}')


def _fault_file(folder, name, text):
    with open(os.path.join(folder, name), 'w', encoding='utf-8') as f: f.write(text)


@case('the fault table takes every file in tests/faults/ in the order of their names, and a run from a copy finds them')
def _():
    import shutil, subprocess, tempfile
    with tempfile.TemporaryDirectory() as tmp:
        tests = os.path.join(tmp, 'tests'); faults = os.path.join(tests, 'faults'); kit = os.path.join(tmp, 'skills', 'blender-cel-shading', 'scripts')
        os.makedirs(faults); os.makedirs(kit); shutil.copy(os.path.join(ROOT, 'tests', 'mutations.py'), tests)
        _fault_file(kit, 'zzneedle.py', 'a = 1\nb = 1\nc = 1\nd = 1\n')
        _fault_file(tests, 'test_zz.py', 'import os\nhere = os.path.dirname(os.path.abspath(__file__))\nbad = "2" in open(os.path.join(here, "..", "skills", "blender-cel-shading", "scripts", "zzneedle.py")).read()\n'
                    'print(f"[test] test_zz: {int(not bad)} passed, {int(bad)} failed, 0 skipped on Blender 5.3.1")\nraise SystemExit(int(bad))\n')
        for v in 'cadb':                    # written out of order, each with the short name of a folder and no import
            _fault_file(faults, f'{v}.py', f'FIXES = [("zzneedle {v}", [K + "zzneedle.py"], "{v} = 1", "{v} = 2", "test_zz", "x")]\n')
        def run(*args):
            p = subprocess.run([sys.executable, os.path.join(tests, 'mutations.py'), '-j', '1', 'zzneedle', *args], capture_output=True, text=True, timeout=120)
            expect(p.returncode == 0, p.stdout[-400:] + p.stderr[-400:]); return re.findall(r'(?m)^caught +zzneedle (\w)', p.stdout), p.stdout
        names, said = run(); expect(names == ['a', 'b', 'c', 'd'] and '4 of 4 fixes' in said, said[-400:])
        names, said = run('--share', '2/2'); expect(names == ['b', 'd'], said[-400:])
        _fault_file(faults, 'e.py', 'FIXES = [\n')
        p = subprocess.run([sys.executable, os.path.join(tests, 'mutations.py'), 'zzneedle'], capture_output=True, text=True, timeout=120)
        expect(p.returncode == 1 and p.stderr.startswith('tests/faults/e.py does not load') and 'SyntaxError' in p.stderr and 'Traceback' not in p.stderr and not p.stdout, f'one sentence, no traceback: {p.stdout[-200:]}{p.stderr[-400:]}')


@case('a fault file that cannot be taken whole stops the table with its name, and two faults of one name with both places')
def _():
    import mutations, shutil, tempfile
    one_of = lambda what: f'FIXES = [({what!r}, ["f.py"], "a", "b", "test_x", "y")]\n'
    old = [('old', ['f.py'], 'a', 'b', 'test_x', 'y')]
    def told(files, *words, before=old):
        with tempfile.TemporaryDirectory() as folder:
            for name, text in files.items(): _fault_file(folder, name, text)
            try: got = mutations.table(before, folder, {})
            except ValueError as e: expect(all(w in str(e) for w in words), f'{files}: says {e}'); return
            except SystemExit: expect(False, f'{files}: ends the run')
            expect(not words, f'{files}: taken as {[e[0] for e in got]}'); return got
    got = told({'a.py': one_of('new')}); expect([e[0] for e in got] == ['old', 'new'], f'the old table stands first: {got}')
    told({'a.py': 'FIXES = (("new", ["f.py"], "a", "b", "test_x", "y"),)\n'}, 'tests/faults/a.py', 'no FIXES')
    for text in ('', 'x = 1\n', 'FIXES = []\n', 'FIXES = ()\n'): told({'a.py': one_of('new'), 'b.py': text}, 'tests/faults/b.py', 'no FIXES')
    for text in ('FIXES = [\n', 'FIXES = [NO_SUCH_NAME]\n', 'import no_such_module\n', 'raise SystemExit(0)\n'): told({'b.py': text}, 'tests/faults/b.py', 'does not load', 'line 1')
    for name in ('b.txt', 'b.py.orig', 'b.PY', '.b.py.swp'): told({name: one_of('new')}, f'tests/faults/{name}', 'not a .py file')
    with tempfile.TemporaryDirectory() as folder:
        os.mkdir(os.path.join(folder, 'sub'))
        try: mutations.table(old, folder, {}); expect(False, 'a folder is passed over')
        except ValueError as e: expect('tests/faults/sub is not a .py file' in str(e), str(e))
    for text in ('FIXES = [("short", ["f.py"])]\n', 'FIXES = [("no file", [], "a", "b", "test_x", "y")]\n', 'FIXES = [("bare", "f.py", "a", "b", "test_x", "y")]\n', 'FIXES = [("seven", ["f.py"], "a", "b", "test_x", "y", "z")]\n'):
        told({'b.py': text}, 'tests/faults/b.py, entry 1')
    told({'a.py': one_of('new'), 'b.py': one_of('new')}, "'new'", 'tests/faults/a.py, entry 1', 'tests/faults/b.py, entry 1')
    told({'a.py': one_of('new'), 'b.py': one_of('old')}, "'old'", 'tests/mutations.py, entry 1', 'tests/faults/b.py, entry 1')
    told({'a.py': 'FIXES = [("two", ["f.py"], "a", "b", "test_x", "y")] * 2\n'}, "'two'", 'tests/faults/a.py, entry 1', 'tests/faults/a.py, entry 2')
    told({}, "'old'", 'tests/mutations.py, entry 1', 'tests/mutations.py, entry 2', before=old * 2)
    with tempfile.TemporaryDirectory() as folder:
        os.mkdir(os.path.join(folder, '__pycache__')); _fault_file(folder, '.DS_Store', 'x')
        expect(mutations.table(old, folder, {}) == old, 'what Python and macOS leave behind is not a fault file')
    names = {'RIG': ['skills/x/a.py', 'skills/y/a.py']}
    change = 'RIG += ["skills/z/a.py"]\nFIXES = [({!r}, RIG[:], "a", "b", "test_x", "y")]\n'
    with tempfile.TemporaryDirectory() as folder:
        for name in ('a', 'b'): _fault_file(folder, name + '.py', change.format(name))
        got = mutations.table(old, folder, names)
        expect([len(e[1]) for e in got[1:]] == [3, 3] and len(names['RIG']) == 2, f'what one file changes, no one else sees: {got}, {names}')
    made = {'K': 'skills/k/', 'RIG': ['skills/a.py'], 'PAIR': ('skills/a.py', 'skills/b.py'), 'NONE': [], 'MIXED': ['skills/a.py', 'tests/b.py'], 'TESTS': 'tests/', 'low': 'skills/', 'LIMIT': 3}
    expect(sorted(mutations.folders(made)) == ['K', 'PAIR', 'RIG'], f'{sorted(mutations.folders(made))}')
    twelve = {'A', 'C', 'D', 'E', 'K', 'L', 'M', 'N', 'P', 'T', 'RIG', 'LEAVING'}      # a skill's new short name need not be added here
    expect(twelve <= set(mutations.FOLDERS) and 'ROOT' not in mutations.FOLDERS, f'every folder name is handed over: {sorted(mutations.FOLDERS)}')


@case('every test file says how long it takes, so that CI can spread the files evenly')
def _():
    import run
    files = glob.glob(os.path.join(ROOT, 'tests', 'test_*.py'))
    silent = [os.path.basename(f) for f in files if not re.search(r'(?m)^SECONDS = \d+$', open(f, encoding='utf-8').read())]
    expect(not silent, f'a line SECONDS = (the seconds it takes on CI, tests/run.py prints them) is missing in {silent}')
    parts = [sum(map(run.length, run.shared(files, f'{i}/7'))) for i in range(1, 8)]
    expect(sum(parts) == sum(map(run.length, files)) and max(parts) < 1800, f'no share takes more than half an hour, for a slow machine doubles it and the limit is an hour: {parts}')
    near = os.path.join(ROOT, 'tests', 'test_static.py'); expect(run.length(near) == SECONDS, 'the line of the file itself counts'); expect(run.length('no such file') == run.SECONDS, 'a file that is not there counts as the usual length')


@case('the numbers of one share are accepted beside those of the other')
def _():
    import run, subprocess, tempfile
    with tempfile.TemporaryDirectory() as tmp:
        for name in ('test_static', 'test_fetch'):          # names that need no Blender; each stand-in writes a result with one number
            result = {'file': name, 'blender': '', 'cases': [{'name': 'x', 'status': 'pass', 'message': '', 'seconds': 0, 'metrics': {'n': {'value': 2, 'better': 'lower', 'unit': ''}}}]}
            with open(os.path.join(tmp, name + '.py'), 'w', encoding='utf-8') as f: f.write(f'import json, os\nos.makedirs({tmp!r} + "/out/results", exist_ok=True)\njson.dump({result!r}, open({tmp!r} + "/out/results/{name}.json", "w"))')
        base = os.path.join(tmp, 'baseline.json')
        with open(base, 'w', encoding='utf-8') as f: json.dump({f'{n} / x / n': {'value': 1, 'better': 'lower', 'unit': ''} for n in ('test_static', 'test_fetch')}, f)
        def accept(*args):
            go = f'import sys; sys.path.insert(0, {os.path.dirname(run.__file__)!r}); import run; run.HERE = {tmp!r}; run.OUT = {tmp!r} + "/out"; run.BASE = {base!r}; sys.argv = ["run.py", "--accept", *{args!r}]; run.main()'
            p = subprocess.run([sys.executable, '-c', go], capture_output=True, text=True, timeout=60); expect(p.returncode == 0, p.stdout[-300:] + p.stderr[-300:])
            return sorted(v['value'] for v in json.load(open(base, encoding='utf-8')).values())
        expect(accept('--share', '1/2') == [1, 2], 'one share replaces its own number and keeps the other'); expect(accept() == [2, 2], 'a whole run replaces all')


@case('the status tells a skill whose tests did not run from one that has none passing')
def _():
    import contextlib, io, learn, tempfile
    keep = learn.ROOT; said = io.StringIO()
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, 'tests', 'out'))
        with open(os.path.join(tmp, 'tests', 'out', 'results.json'), 'w', encoding='utf-8') as f: json.dump({'files': [{'file': 'test_cel', 'cases': [{'name': 'x', 'status': 'pass', 'message': '', 'metrics': {}}]}]}, f)
        learn.ROOT = tmp
        try:
            with contextlib.redirect_stdout(said): learn.status()
        finally: learn.ROOT = keep
    part = {s.splitlines()[0]: s for s in said.getvalue().split('\n\n') if s.strip()}
    expect('1 pass' in part['blender-cel-shading'] and 'not in this run' in part['blender-modeling'], said.getvalue()[:400])


@case('a run of the fault table that is stopped leaves no test and no copy behind')
def _():
    import mutations, signal, subprocess, tempfile, time
    for name in ('SIGINT', 'SIGTERM', 'SIGHUP'):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, 'repo', 'tests')); os.mkdir(os.path.join(tmp, 'copies')); beat = os.path.join(tmp, 'beat')
            with open(os.path.join(tmp, 'repo', 'tests', 'test_loop.py'), 'w', encoding='utf-8') as f: f.write(f'import time\ngo = 1\nwhile True:\n    open({beat!r}, "a").write("x"); time.sleep(.05)')
            go = (f'import sys; sys.path.insert(0, {os.path.dirname(mutations.__file__)!r}); import mutations; mutations.ROOT = {os.path.join(tmp, "repo")!r}; '
                  'mutations.FIXES = [("a loop", ["tests/test_loop.py"], "go = 1", "go = 2", "test_loop", "x")]; sys.argv = ["mutations.py"]; mutations.main()')
            p = subprocess.Popen([sys.executable, '-c', go], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=dict(os.environ, TMPDIR=os.path.join(tmp, 'copies')), preexec_fn=lambda: [signal.signal(getattr(signal, n), signal.SIG_DFL) for n in ('SIGTERM', 'SIGHUP')])
            try:
                t = time.time()
                while not os.path.exists(beat) and time.time() - t < 30: time.sleep(.05)
                expect(os.path.exists(beat), 'the stand-in test runs'); p.send_signal(getattr(signal, name)); expect(p.wait(30) != 0, f'{name}: the run ends as one that failed')
            finally: p.kill(); p.wait()
            size = os.path.getsize(beat); time.sleep(.4); left = os.listdir(os.path.join(tmp, 'copies'))
            if os.path.getsize(beat) != size: subprocess.run(['pkill', '-f', os.path.join(tmp, 'copies')])      # do not leave it running behind a failed case
            expect(os.path.getsize(beat) == size, f'{name}: the test is still running'); expect(not left, f'{name}: left behind: {left}')


@case('the runners refuse a share, an option or a word that would run nothing')
def _():
    import mutations, run, subprocess
    for wrong in ('0/3', '4/3', '1/0', '3', '', 'a/b'):
        for module in (mutations, run):
            try: module.shared(['a'], wrong)
            except SystemExit: continue
            expect(False, f'{module.__name__} --share {wrong!r} is refused')
    for args in (['--share=1/3'], ['--Share', '1/3'], ['--share', '1/3', '--share', '2/3'], ['no such word'], ['a fault that never ends', '--share', '3/3']):
        p = subprocess.run([sys.executable, os.path.join(ROOT, 'tests', 'mutations.py'), *args], capture_output=True, text=True, timeout=60)
        expect(p.returncode == 1 and 'of 0' not in p.stdout, f'{args}: exit {p.returncode}, {p.stdout[-200:]}{p.stderr[-200:]}')
    for args, word in ((['--share=1/2'], 'not understood'), (['--share'], 'takes a number'), (['--strict', '--fats'], 'not understood'), (['--share', '1/2', '--share', '2/2'], 'understood once'), (['--share', '2/2'], 'in share 2/2')):
        p = subprocess.run([sys.executable, os.path.join(ROOT, 'tests', 'run.py'), 'no_file', *args], capture_output=True, text=True, timeout=60)
        expect(p.returncode == 1 and word in p.stderr, f'run.py {args}: {p.stderr[-200:]}')


if __name__ == '__main__':
    main()
