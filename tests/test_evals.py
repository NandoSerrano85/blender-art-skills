"""Each agent eval (evals/<skill>/<case>) has a kit in tests/eval_kits: the task done the skill's way, the task done the plain way a
beginner or an unaided agent would do it, and a check that reads only what was left on disk. Here the check must pass the first and
fail the second. That proves three things without paying for a model run: the task can be done with the skill, the check cannot be
passed by plain work, and the skill's scripts still do what the task needs. The graders that need no model (a file that must
exist) are held against the same known good result. The graders a model judges are not run here: only a real run shows how they
read a transcript.

To grade what a real agent run left behind:   python tests/eval_check.py mug-from-brief /path/to/the/run/folder
"""
SECONDS = 240
import importlib, os, shutil

from harness import Skip, case, expect, have, main, metric, out

KITS = sorted(f[:-3] for f in os.listdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'eval_kits')) if f.endswith('.py') and f not in ('kit.py', '__init__.py'))


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def graders(name):
    """The graders of the eval this kit stands for, as [(file, {key: value}, text)]."""
    found = [os.path.join(ROOT, 'evals', s, name.replace('_', '-'), 'graders') for s in os.listdir(os.path.join(ROOT, 'evals')) if os.path.isdir(os.path.join(ROOT, 'evals', s, name.replace('_', '-'), 'graders'))]
    out_ = []
    for g in sorted(os.listdir(found[0])) if found else ():
        text = open(os.path.join(found[0], g), encoding='utf-8').read(); head = text.split('---')[1] if text.startswith('---') else ''
        out_.append((g, dict((line.split(':', 1)[0].strip(), line.split(':', 1)[1].strip()) for line in head.splitlines() if ':' in line), text.split('---', 2)[-1].strip()))
    return out_


def _one(name):
    k = importlib.import_module('eval_kits.' + name)

    @case(f'{name.replace("_", "-")}: the skill\'s way passes the check and the plain way fails it', needs=getattr(k, 'NEEDS', ()), slow=getattr(k, 'SLOW', False))
    def _():
        good = out(f'eval_{name}_good'); plain = out(f'eval_{name}_plain')
        for d in (good, plain): shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        k.solution(good); faults = k.check(good); expect(not faults, 'the skill\'s own way fails the check: ' + '; '.join(map(str, faults[:4])))
        gs = graders(name); expect(gs, f'no graders found for {name}')            # the graders that need no model, held against the known good result
        for g, head, _ in gs:
            if head.get('type') == 'file_exists': expect(os.path.exists(os.path.join(good, head['path'])), f'grader {g} asks for {head["path"]}, which the skill\'s own way does not leave behind')
        k.naive(plain); faults = k.check(plain); expect(faults, 'plain work passes the check, so the check proves nothing')
        metric(f'{name}: faults found in plain work', len(faults), better='higher')
        expect(k.check(out(f'eval_{name}_empty')), 'an empty folder passes the check')


for _name in KITS: _one(_name)

if __name__ == '__main__':
    import bpy  # noqa: the kits need Blender
    main()
