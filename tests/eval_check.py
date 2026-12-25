#!/usr/bin/env python3
"""Grade the folder an agent eval run left behind, with the case's own check.   python tests/eval_check.py <case> <folder>

    claude plugin eval . --case mug-from-brief --keep-temp ...        then        python tests/eval_check.py mug-from-brief <kept folder>

Prints each fault the check finds and exits 1 if there is any. Needs the Python that has bpy (or run it with blender -b -P ... -- case folder).
"""
import importlib, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    if len(a) != 2: sys.exit(__doc__)
    try: kit = importlib.import_module('eval_kits.' + a[0].replace('-', '_'))
    except ModuleNotFoundError as e:
        if e.name != 'eval_kits.' + a[0].replace('-', '_'): raise
        sys.exit(f'No kit for {a[0]}. There is: ' + ', '.join(sorted(f[:-3].replace('_', '-') for f in os.listdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'eval_kits')) if f.endswith('.py') and f not in ('kit.py', '__init__.py'))))
    faults = kit.check(os.path.abspath(a[1]))
    for f in faults: print('  -', f)
    print(f'{a[0]}: ' + (f'{len(faults)} faults' if faults else 'passes its check')); sys.exit(1 if faults else 0)
