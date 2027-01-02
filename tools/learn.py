#!/usr/bin/env python3
"""Keep what the skills learn, and keep it small.

    python tools/learn.py status                         where each skill stands: lessons, failing tests, the numbers worth improving
    python tools/learn.py add blender-textures "Title" --saw "..." --cause "..." --do "..." --proof 'tests/test_textures.py "case name"'
                                                         a candidate lesson, written to lessons/inbox/ for review
    python tools/learn.py accept lessons/inbox/FILE.md   check it and move it to the top of the skill's references/lessons.md
    python tools/learn.py retire blender-textures "Title" --because "bake_set now does this by itself" --test 'tests/test_textures.py "case name"'
                                                         delete a lesson that code has made automatic. The test must exist and must have
                                                         passed in the last run; the reason and the test are logged in lessons/retired.md
    python tools/learn.py lint                           every lessons file is well formed, within its limits, and its proofs exist

A lesson is the weakest way to fix something. In order of strength: change the script so the fault cannot happen; teach the checker to
report it; add a line to SKILL.md; and only when none of those can be done yet, write a lesson. A lesson must carry a proof (a test case
that fails without the fix, or a measured number on the scorecard) and says when it can be closed. Each skill keeps at most 25 lessons in
190 lines: to add the 26th, retire one. Plain Python, no Blender needed.
"""
import argparse, datetime, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, 'skills'); INBOX = os.path.join(ROOT, 'lessons', 'inbox'); RETIRED = os.path.join(ROOT, 'lessons', 'retired.md')
RESULTS = os.path.join(ROOT, 'tests', 'out', 'results')     # one file per test file, written by the test runner
MAX_LESSONS, MAX_LINES, MAX_FIELD = 25, 190, 400
FIELDS = ('Saw', 'Cause', 'Do', 'Proof'); OPTIONAL = ('Close when',)
TESTS = {'blender-architecture': ['test_architecture'], 'blender-modeling': ['test_modeling'], 'blender-character-modeling': ['test_character'], 'blender-textures': ['test_textures', 'test_fetch'],
         'blender-lighting-render': ['test_lighting'], 'blender-cel-shading': ['test_cel'], 'blender-character-animation': ['test_animation', 'test_fbx_normals'], 'blender-art-director': ['test_director'], 'blender-nature': ['test_nature'], 'blender-environments': ['test_environments'], 'blender-presentation': ['test_presentation'], 'blender-export': ['test_export', 'test_export_keeps', 'test_export_scene', 'test_export_sees'], 'blender-particles': ['test_particles']}
HEAD = """# Lessons: {skill}

What real work with this skill has taught, newest first. Read it before starting. Each lesson says what was seen, why, what to do and the
proof. A lesson is deleted when a script or a check makes it automatic. At most 25. How to add one: "Learn and improve" in SKILL.md.
"""


def skills(): return sorted(d for d in os.listdir(SKILLS) if os.path.isfile(os.path.join(SKILLS, d, 'SKILL.md')))


def path_of(skill): return os.path.join(SKILLS, skill, 'references', 'lessons.md')


def parse(text):
    """-> (head, [lesson]) where a lesson is {'date', 'title', 'fields': {name: text}, 'lines': [...]}."""
    head, lessons, cur = [], [], None
    for line in text.splitlines():
        m = re.match(r'## (\d{4}-\d{2}-\d{2}) (.+)$', line)
        if m: cur = {'date': m[1], 'title': m[2].strip(), 'fields': {}, 'lines': [line]}; lessons.append(cur); continue
        if cur is None: head.append(line); continue
        cur['lines'].append(line); f = re.match(r'- ([A-Z][a-z]+(?: [a-z]+)?): (.+)$', line)
        if f: cur['fields'][f[1]] = f[2].strip()
    return '\n'.join(head).rstrip() + '\n', lessons


def render(skill, lessons):
    out = HEAD.format(skill=skill)
    for l in lessons:
        out += f'\n## {l["date"]} {l["title"]}\n' + ''.join(f'- {k}: {l["fields"][k]}\n' for k in FIELDS + OPTIONAL if k in l['fields'])
    return out


def proof_problem(proof):
    """None when the proof points at something that exists in this repository."""
    if not os.path.isdir(os.path.join(ROOT, 'tests')): return None               # the skill is installed alone: nothing to check against
    m = re.match(r'(tests/test_\w+\.py) "(.+)"$', proof)
    if m:
        f = os.path.join(ROOT, m[1])
        if not os.path.exists(f): return f'{m[1]} does not exist'
        return None if m[2] in open(f, encoding='utf-8').read() else f'no case named "{m[2]}" in {m[1]}'
    m = re.match(r'metric "(.+)"$', proof)
    if m:
        names = [n for f in os.listdir(os.path.join(ROOT, 'tests')) if f.startswith('test_') for n in re.findall(r"metric\(f?'([^']+)'", open(os.path.join(ROOT, 'tests', f), encoding='utf-8').read())]
        hit = any(re.fullmatch(re.sub(r'\\\{[^}]*\\\}', '.+', re.escape(n)), m[1]) for n in names)       # a name built in a loop, such as '{part} bends', matches any part
        return None if hit else f'no test records a number called "{m[1]}"'
    m = re.match(r'(evals/[\w./-]+)$', proof)
    if m: return None if os.path.exists(os.path.join(ROOT, m[1])) else f'{m[1]} does not exist'
    return 'a proof is `tests/test_x.py "case name"`, `metric "name on the scorecard"` or `evals/skill/case`'


def problems(lesson):
    out = [f'no "{k}:" line' for k in FIELDS if not lesson['fields'].get(k)]
    out += [f'"{k}" is over {MAX_FIELD} characters: a lesson is a few lines, put the detail in the test' for k, v in lesson['fields'].items() if len(v) > MAX_FIELD]
    out += [f'unknown line "{k}:"' for k in lesson['fields'] if k not in FIELDS + OPTIONAL]
    try: datetime.date.fromisoformat(lesson['date'])
    except ValueError: out.append(f'{lesson["date"]} is not a date')
    if len(lesson['title']) > 70: out.append('the title is over 70 characters')
    if lesson['fields'].get('Proof'):
        p = proof_problem(lesson['fields']['Proof'])
        if p: out.append('proof: ' + p)
    return out


def lint(quiet=False):
    bad = []
    for s in skills():
        p = path_of(s)
        if not os.path.exists(p): bad.append(f'{s}: no references/lessons.md'); continue
        text = open(p, encoding='utf-8').read(); head, lessons = parse(text)
        if not head.startswith(f'# Lessons: {s}'): bad.append(f'{s}: the file must start with "# Lessons: {s}"')
        if len(lessons) > MAX_LESSONS: bad.append(f'{s}: {len(lessons)} lessons, the limit is {MAX_LESSONS}: retire the ones code has made automatic')
        if len(text.splitlines()) > MAX_LINES: bad.append(f'{s}: {len(text.splitlines())} lines, the limit is {MAX_LINES}')
        if [l['date'] for l in lessons] != sorted((l['date'] for l in lessons), reverse=True): bad.append(f'{s}: lessons are not newest first')
        titles = [l['title'].lower() for l in lessons]
        bad += [f'{s}: two lessons are called "{t}"' for t in sorted(set(titles)) if titles.count(t) > 1]
        for l in lessons: bad += [f'{s}: "{l["title"]}": {x}' for x in problems(l)]
        if f'`references/lessons.md`' not in open(os.path.join(SKILLS, s, 'SKILL.md'), encoding='utf-8').read(): bad.append(f'{s}: SKILL.md never points to references/lessons.md, so nobody will read it')
    if os.path.exists(RETIRED):
        for block in re.split(r'^## ', open(RETIRED, encoding='utf-8').read(), flags=re.M)[1:]:
            title = block.splitlines()[0]; t = re.search(r'^- Test: (.+)$', block, re.M)
            if not re.search(r'^- Retired: \d{4}-\d{2}-\d{2}, \S', block, re.M): bad.append(f'lessons/retired.md: "{title}" does not say when and why it was retired')
            if not t: bad.append(f'lessons/retired.md: "{title}" names no test that stands in its place')
            elif proof_problem(t[1]): bad.append(f'lessons/retired.md: "{title}": {proof_problem(t[1])}')
    if os.path.isdir(INBOX):
        for f in sorted(os.listdir(INBOX)):
            if f.endswith('.md'):
                _, ls = parse(open(os.path.join(INBOX, f), encoding='utf-8').read())
                if len(ls) != 1: bad.append(f'lessons/inbox/{f}: must hold exactly one lesson')
    if not quiet: [print('  -', b) for b in bad] or print(f'Lessons are in order: {sum(len(parse(open(path_of(s), encoding="utf-8").read())[1]) for s in skills())} across {len(skills())} skills.')
    return bad


def add(a):
    if a.skill not in skills(): sys.exit(f'No skill called {a.skill}. There is: {", ".join(skills())}')
    l = {'date': a.date or datetime.date.today().isoformat(), 'title': a.title.strip(), 'fields': {'Saw': a.saw, 'Cause': a.cause, 'Do': a.do, 'Proof': a.proof}}
    if a.close_when: l['fields']['Close when'] = a.close_when
    bad = problems(l)
    if bad: sys.exit('Not written:\n' + '\n'.join('  - ' + b for b in bad))
    os.makedirs(INBOX, exist_ok=True); slug = re.sub(r'[^a-z0-9]+', '-', a.title.lower()).strip('-')[:40]
    p = os.path.join(INBOX, f'{l["date"]}-{a.skill}-{slug}.md')
    with open(p, 'w', encoding='utf-8') as f: f.write(f'skill: {a.skill}\n\n## {l["date"]} {l["title"]}\n' + ''.join(f'- {k}: {v}\n' for k, v in l['fields'].items()))
    print(f'Candidate written: {os.path.relpath(p, ROOT)}\nRead it once more, then: python tools/learn.py accept {os.path.relpath(p, ROOT)}')
    return p


def accept(a):
    text = open(a.file, encoding='utf-8').read(); m = re.match(r'skill: ([\w-]+)\n', text)
    if not m or m[1] not in skills(): sys.exit('The file must start with "skill: <name of a skill>".')
    skill = m[1]; _, new = parse(text)
    if len(new) != 1: sys.exit('The file must hold exactly one lesson.')
    bad = problems(new[0])
    if bad: sys.exit('Not accepted:\n' + '\n'.join('  - ' + b for b in bad))
    p = path_of(skill); _, old = parse(open(p, encoding='utf-8').read()) if os.path.exists(p) else ('', [])
    if any(l['title'].lower() == new[0]['title'].lower() for l in old): sys.exit(f'{skill} already has a lesson called "{new[0]["title"]}".')
    if len(old) >= MAX_LESSONS: sys.exit(f'{skill} already has {MAX_LESSONS} lessons. Retire one that code has made automatic, or merge two, then accept this one.')
    out = render(skill, sorted([new[0]] + old, key=lambda l: l['date'], reverse=True))
    if len(out.splitlines()) > MAX_LINES: sys.exit(f'With this lesson the file would be {len(out.splitlines())} lines; the limit is {MAX_LINES}. Shorten it or retire one.')
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f: f.write(out)
    os.remove(a.file); print(f'Accepted into skills/{skill}/references/lessons.md ({len(old) + 1} of {MAX_LESSONS}).')


def passed(test):
    """None when the test case named as `tests/test_x.py "case name"` exists and passed in the last run; else why not, as text."""
    m = re.match(r'tests/(test_\w+)\.py "(.+)"$', test or '')
    if not m: return 'name the test that shows the code now does this, as --test \'tests/test_x.py "case name"\''
    bad = proof_problem(test)
    if bad: return bad
    f = os.path.join(RESULTS, m[1] + '.json')
    if not os.path.exists(f): return f'no results for {m[1]} yet: run `python tests/run.py {m[1][5:]}` first'
    hit = [c for c in json.load(open(f))['cases'] if c['name'] == m[2]]
    if not hit: return f'"{m[2]}" did not run in the last run of {m[1]}'
    return None if hit[0]['status'] == 'pass' else f'"{m[2]}" did not pass in the last run ({hit[0]["status"]}): a lesson is retired only once a passing test stands in its place'


def retire(a):
    p = path_of(a.skill); _, old = parse(open(p, encoding='utf-8').read())
    hit = [l for l in old if l['title'].lower() == a.title.lower()]
    if not hit: sys.exit(f'No lesson called "{a.title}" in {a.skill}. There is: ' + '; '.join(l['title'] for l in old))
    why = passed(a.test)
    if why: sys.exit('Not retired: ' + why)
    with open(p, 'w', encoding='utf-8') as f: f.write(render(a.skill, [l for l in old if l is not hit[0]]))
    os.makedirs(os.path.dirname(RETIRED), exist_ok=True); first = not os.path.exists(RETIRED)
    with open(RETIRED, 'a', encoding='utf-8') as f:
        if first: f.write('# Retired lessons\n\nLessons that code or a check has made automatic, with the reason. Kept outside the skills so that they cost no reading.\n')
        f.write(f'\n## {hit[0]["date"]} {hit[0]["title"]} ({a.skill})\n- Retired: {datetime.date.today().isoformat()}, {a.because}\n- Test: {a.test}\n' + ''.join(f'- {k}: {v}\n' for k, v in hit[0]['fields'].items()))
    print(f'Retired "{hit[0]["title"]}" from {a.skill}; logged in lessons/retired.md.')


def status(a=None):
    results = os.path.join(ROOT, 'tests', 'out', 'results.json'); base = os.path.join(ROOT, 'tests', 'baseline.json')
    R = json.load(open(results)) if os.path.exists(results) else None; B = json.load(open(base)) if os.path.exists(base) else {}
    if R is None: print('No test results yet: run `python tests/run.py` first. Showing lessons and the accepted baseline only.\n')
    for s in skills():
        _, lessons = parse(open(path_of(s), encoding='utf-8').read()) if os.path.exists(path_of(s)) else ('', [])
        files = TESTS.get(s, []); cases = [(r['file'], c) for r in (R or {}).get('files', []) if r['file'] in files for c in r['cases']]
        n = {k: sum(c['status'] == k for _, c in cases) for k in ('pass', 'fail', 'skip')}
        print(f'{s}\n  lessons: {len(lessons)} of {MAX_LESSONS}' + ('   tests: not in this run' if R and not cases else f'   tests: {n["pass"]} pass, {n["fail"]} fail, {n["skip"]} skipped' if R else ''))
        for f, c in cases:
            if c['status'] == 'fail': print(f'  FAILING  {c["name"]}: {c["message"][:140]}')
        aims = {k: v for k, v in B.items() if k.split(' / ')[0] in files and v.get('better')}
        now = {f'{f} / {c["name"]} / {k}': m for f, c in cases for k, m in c['metrics'].items()}
        for k, v in sorted(aims.items()):
            cur = now.get(k, {}).get('value'); name = k.split(' / ')[-1]; move = ''
            if cur is not None and abs(cur - v['value']) > 0.1 * max(abs(v['value']), 1e-9): move = '   BETTER' if (cur < v['value']) == (v['better'] == 'lower') else '   WORSE'
            print(f'  aim {v["better"]:6}  {name}: {v["value"]:g}{" " + v["unit"] if v.get("unit") else ""}' + (f' -> now {cur:g}' if cur is not None and move else '') + move)
        for l in lessons: print(f'  open lesson  {l["date"]}  {l["title"]}' + (f'   (close when: {l["fields"]["Close when"][:90]})' if l['fields'].get('Close when') else ''))
        print()
    waiting = sorted(f for f in os.listdir(INBOX) if f.endswith('.md')) if os.path.isdir(INBOX) else []
    if waiting: print('Waiting in lessons/inbox/: ' + ', '.join(waiting))


def arguments(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest='command', required=True)
    sub.add_parser('status'); sub.add_parser('lint')            # the command is not kept under 'do': add has an option of that name, which overwrote it
    p = sub.add_parser('add'); p.add_argument('skill'); p.add_argument('title')
    for k in ('saw', 'cause', 'do', 'proof'): p.add_argument('--' + k, required=True)
    p.add_argument('--close-when'); p.add_argument('--date')
    p = sub.add_parser('accept'); p.add_argument('file')
    p = sub.add_parser('retire'); p.add_argument('skill'); p.add_argument('title'); p.add_argument('--because', required=True); p.add_argument('--test', required=True)
    return ap.parse_args(argv)


if __name__ == '__main__':
    a = arguments()
    if a.command == 'lint': sys.exit(1 if lint() else 0)
    {'status': status, 'add': add, 'accept': accept, 'retire': retire}[a.command](a)
