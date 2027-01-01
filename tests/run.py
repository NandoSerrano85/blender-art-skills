#!/usr/bin/env python3
"""Run every test file, each in its own process, and write a scorecard.

    python tests/run.py                         all files, with the Python that has bpy
    python tests/run.py textures animation      only the files whose name contains one of these words
    python tests/run.py --fast                  leave out the cases marked slow
    python tests/run.py --blender /path/to/blender     run the Blender files through a Blender program instead of the bpy module
    blender -b --factory-startup -P tests/run.py       the same, started from the Blender program itself: needs no other Python
    blender -b --factory-startup -P tests/run.py -- textures --fast          (arguments go after the two dashes)
    python tests/run.py --accept                keep this run's numbers as the new baseline (tests/baseline.json)
    python tests/run.py --share 1/2             the first of two shares of the files, of about the same length: CI runs them side by side
    python tests/run.py --strict                fail when a case is skipped because this machine lacks something (Eevee, Pillow)

Each file runs alone so that a crash in one (Eevee aborts the whole process when there is no graphics context) cannot take the others
with it. Before the Blender files start, a one-second probe finds out whether Eevee can draw here; if not, the cases that need it are
skipped and the summary says so. On a machine without a graphics card, point VK_ICD_FILENAMES at a software Vulkan driver (Mesa lavapipe).

Blender 5.0 and later are supported. The scorecard lists each skipped case with its reason. "needs ..." means this machine lacks a
tool: the case proved nothing here, and --strict turns that into a failure (use it in CI, where the tools are installed on purpose). Any
other reason means the case does not apply to this Blender version, and is never a failure; no case has such a reason today.

Results: tests/out/results.json and tests/out/scorecard.md. The scorecard lists every measured number beside the accepted baseline, so a
change to a skill shows as better, worse or the same - not only as pass or fail.
"""
import glob, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'out'); BASE = os.path.join(HERE, 'baseline.json')
PLAIN = {'test_static', 'test_fetch', 'test_learn'}             # these need no Blender
# About how long each file takes on CI, for --share only: a run prints the real times. A file that is not here counts as 100.
SECONDS = {'test_lighting': 620, 'test_animation': 1030, 'test_character': 325, 'test_cel': 190, 'test_nature': 160, 'test_textures': 150, 'test_export': 130, 'test_export_sees': 300, 'test_export_keeps': 120, 'test_export_scene': 130, 'test_director': 125, 'test_drawing': 60,
           'test_evals': 60, 'test_modeling': 45, 'test_viewers': 30, 'test_findings': 25, 'test_presentation': 90, 'test_intake': 12, 'test_static': 10, 'test_fetch': 1}
DRIFT = 0.10                                                    # a number that moves more than this against the baseline is pointed out

PROBE = """
import bpy
s = bpy.context.scene; s.render.engine = 'BLENDER_EEVEE'
s.render.resolution_x = s.render.resolution_y = 16; s.render.filepath = r'%s'; bpy.ops.render.render(write_still=True)
"""


def shared(files, text):
    """The files of one share, '1/2' being the first of two: the longest file first, each to the share that has the least so far."""
    m = re.fullmatch(r'(\d+)/(\d+)', text)
    if not m or not 1 <= int(m[1]) <= int(m[2]): sys.exit(f'--share takes a number out of a number, such as 1/2, not {text!r}')
    length = lambda f: SECONDS.get(os.path.splitext(os.path.basename(f))[0], 100); shares = [[] for _ in range(int(m[2]))]
    for f in sorted(files, key=lambda f: (-length(f), f)): min(shares, key=lambda s: sum(map(length, s))).append(f)
    return sorted(shares[int(m[1]) - 1])


def command(path, blender, extra):
    if blender and os.path.splitext(os.path.basename(path))[0] not in PLAIN:    # Blender does not put a script's folder on the path, so say where harness.py is
        boot = f'import sys, runpy; sys.path.insert(0, {HERE!r}); runpy.run_path({path!r}, run_name="__main__")'
        return [blender, '-b', '--factory-startup', '--python-exit-code', '1', '--python-expr', boot, '--', *extra]
    return [sys.executable, path, *extra]


def eevee_works(blender):
    os.makedirs(OUT, exist_ok=True); script = os.path.join(OUT, 'probe_eevee.py'); shot = os.path.join(OUT, 'probe_eevee.png')
    if os.path.exists(shot): os.remove(shot)
    with open(script, 'w') as f: f.write(PROBE % shot)
    try: subprocess.run(command(script, blender, []), capture_output=True, timeout=240)
    except (subprocess.TimeoutExpired, OSError): return False
    return os.path.exists(shot)


def main():
    inside = 'bpy' in sys.modules                            # started as blender -P tests/run.py: use that same Blender for every file
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [] if inside else sys.argv[1:]
    blender = a[a.index('--blender') + 1] if '--blender' in a else (sys.modules['bpy'].app.binary_path or None) if inside else None
    odd = [x for x in a if x.startswith('-') and x not in ('--fast', '--blender', '--accept', '--strict', '--share', '-v')]
    if odd: sys.exit(f'not understood: {" ".join(odd)}. The options are at the top of tests/run.py')
    flags = [x for x in a if x in ('--fast',)]; verbose = '-v' in a; accept = '--accept' in a; strict = '--strict' in a
    words = [x for i, x in enumerate(a) if not x.startswith('-') and (i == 0 or a[i - 1] not in ('--blender', '--share'))]
    files = sorted(f for f in glob.glob(os.path.join(HERE, 'test_*.py')) if not words or any(w in os.path.basename(f) for w in words))
    if a.count('--share') > 1: sys.exit('--share is understood once: run the shares one after the other, or leave it out for all files')
    share = (a[a.index('--share') + 1:] + [''])[0] if '--share' in a else None
    if share is not None: files = shared(files, share)
    if not files: sys.exit('no test file to run' + (f': nothing matches {" ".join(words)}' if words else '') + (f' in share {share}' if share else ''))
    env = dict(os.environ)
    if any(os.path.splitext(os.path.basename(f))[0] not in PLAIN for f in files) and 'SKILLS_TEST_EEVEE' not in env:
        env['SKILLS_TEST_EEVEE'] = '1' if eevee_works(blender) else '0'
        if env['SKILLS_TEST_EEVEE'] == '0': print('Eevee cannot draw on this machine: its cases will be skipped (see the top of tests/run.py).')
    os.makedirs(os.path.join(OUT, 'logs'), exist_ok=True); everything = []; crashed = []; t0 = time.time()
    for f in files:
        name = os.path.splitext(os.path.basename(f))[0]; result = os.path.join(OUT, 'results', name + '.json')
        if os.path.exists(result): os.remove(result)
        t1 = time.time(); p = subprocess.run(command(f, blender, flags), capture_output=True, text=True, env=env, errors='replace')
        with open(os.path.join(OUT, 'logs', name + '.log'), 'w') as log: log.write(p.stdout + '\n--- stderr ---\n' + p.stderr)
        for line in p.stdout.splitlines():
            if verbose or (line.startswith('[test]') and (' pass ' not in line[:12])): print(line)
        print(f'       {name} took {time.time() - t1:.0f} s', flush=True)
        if os.path.exists(result): everything.append(json.load(open(result)))
        else:
            crashed.append(name); print(f'[test] {name}: stopped without a result (exit {p.returncode}); the end of its log:')
            print('\n'.join('    ' + l for l in (p.stdout + p.stderr).splitlines()[-12:]))
    cases = [(r['file'], c) for r in everything for c in r['cases']]
    n = {s: sum(c['status'] == s for _, c in cases) for s in ('pass', 'fail', 'skip')}
    base = json.load(open(BASE)) if os.path.exists(BASE) else {}
    now = {f'{f} / {c["name"]} / {k}': m for f, c in cases for k, m in c['metrics'].items()}
    card = scorecard(everything, now, base, n, time.time() - t0)
    with open(os.path.join(OUT, 'results.json'), 'w') as f: json.dump({'totals': n, 'crashed': crashed, 'files': everything}, f, indent=1)
    with open(os.path.join(OUT, 'scorecard.md'), 'w') as f: f.write(card)
    moved = [l for l in card.splitlines() if '| worse' in l or '| better' in l or '| moved' in l]
    if moved: print(f'{len(moved)} measured numbers moved against the baseline:'); print('\n'.join('  ' + l for l in moved[:20]))
    if accept:
        if n['fail'] or crashed: sys.exit('Not accepting a baseline from a failing run.')
        keep = dict(base) if words or share else {}             # a partial run only replaces the numbers it measured
        keep.update({k: {'value': m['value'], 'better': m['better'], 'unit': m['unit']} for k, m in now.items()})
        with open(BASE, 'w') as f: json.dump(dict(sorted(keep.items())), f, indent=1); f.write('\n')
        print(f'Baseline accepted: {len(keep)} numbers in tests/baseline.json')
    lacking = [(f, c) for f, c in cases if c['status'] == 'skip' and c['message'].startswith('needs ')]
    print(f'\n{n["pass"]} passed, {n["fail"]} failed, {n["skip"]} skipped in {len(files)} files, {time.time() - t0:.0f} s.' + (f' {len(crashed)} files crashed.' if crashed else '') + ' Scorecard: tests/out/scorecard.md')
    if lacking:
        why = sorted({c['message'] for _, c in lacking})
        print(f'{len(lacking)} cases proved nothing here because this machine lacks something ({", ".join(why)}).' + (' --strict: that is a failure.' if strict else ' Run with --strict to treat that as a failure.'))
    sys.exit(1 if n['fail'] or crashed or (strict and lacking) else 0)


def verdict(m, old):
    if old is None: return 'new'
    a, b = m['value'], old['value']; change = abs(a - b) / max(abs(b), 1e-9) if b else abs(a)
    if change <= DRIFT: return 'same'
    if m['better'] == 'lower': return 'better' if a < b else 'worse'
    if m['better'] == 'higher': return 'better' if a > b else 'worse'
    return 'moved'


def scorecard(everything, now, base, n, seconds):
    L = ['# Scorecard', '', f'{n["pass"]} passed, {n["fail"]} failed, {n["skip"]} skipped. ' + ', '.join(sorted({"Blender " + r["blender"] for r in everything if r["blender"]})) + f'. {seconds:.0f} s.', '']
    L += ['| File | Passed | Failed | Skipped | Seconds |', '|---|---|---|---|---|']
    for r in everything:
        c = r['cases']; L.append(f'| {r["file"]} | {sum(x["status"] == "pass" for x in c)} | {sum(x["status"] == "fail" for x in c)} | {sum(x["status"] == "skip" for x in c)} | {sum(x["seconds"] for x in c):.0f} |')
    bad = [(r['file'], c) for r in everything for c in r['cases'] if c['status'] != 'pass']
    if bad: L += ['', '## Not passing', ''] + [f'- **{c["status"]}** {f}: {c["name"]} - {c["message"]}' for f, c in bad]
    if now:
        L += ['', '## Measured', '', f'Against tests/baseline.json. "better" and "worse" mean a move of more than {DRIFT:.0%} in a direction that matters.', '', '| Number | Now | Baseline | |', '|---|---|---|---|']
        for k, m in sorted(now.items()):
            old = base.get(k); L.append(f'| {k} | {m["value"]:g}{" " + m["unit"] if m["unit"] else ""} | {"" if old is None else format(old["value"], "g")} | {verdict(m, old)} |')
    return '\n'.join(L) + '\n'


if __name__ == '__main__':
    main()
