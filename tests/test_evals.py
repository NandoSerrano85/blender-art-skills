"""Each agent eval (evals/<skill>/<case>) has a kit in tests/eval_kits: the task done the skill's way, the task done the plain way a
beginner or an unaided agent would do it, and a check that reads only what was left on disk. Here the check must pass the first and
fail the second. That proves three things without paying for a model run: the task can be done with the skill, the check cannot be
passed by plain work, and the skill's scripts still do what the task needs.

To grade what a real agent run left behind:   python tests/eval_check.py mug-from-brief /path/to/the/run/folder
"""
import importlib, os, shutil

from harness import Skip, case, expect, have, main, metric, out

KITS = sorted(f[:-3] for f in os.listdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'eval_kits')) if f.endswith('.py') and f not in ('kit.py', '__init__.py'))


def _one(name):
    k = importlib.import_module('eval_kits.' + name)

    @case(f'{name.replace("_", "-")}: the skill\'s way passes the check and the plain way fails it', needs=getattr(k, 'NEEDS', ()), slow=getattr(k, 'SLOW', False))
    def _():
        good = out(f'eval_{name}_good'); plain = out(f'eval_{name}_plain')
        for d in (good, plain): shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        k.solution(good); faults = k.check(good); expect(not faults, 'the skill\'s own way fails the check: ' + '; '.join(map(str, faults[:4])))
        k.naive(plain); faults = k.check(plain); expect(faults, 'plain work passes the check, so the check proves nothing')
        metric(f'{name}: faults found in plain work', len(faults), better='higher')
        expect(k.check(out(f'eval_{name}_empty')), 'an empty folder passes the check')


for _name in KITS: _one(_name)

if __name__ == '__main__':
    import bpy  # noqa: the kits need Blender
    main()
