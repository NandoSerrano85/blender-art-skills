"""Runs under Blender 4 on purpose: every script of the skills that uses Blender must stop there with one clear sentence.

    pip install "bpy==4.5.*"      (Python 3.11)
    python tests/guard_blender4.py

The suite itself runs on Blender 5 only, where this line can never execute, so tests/test_static.py checks it as text. This script is
the one place where it is executed. Exits 0 when every script refuses, 1 when one runs on or fails some other way.
"""
import glob, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    import bpy
    if bpy.app.version >= (5, 0):
        print(f'guard_blender4: this is Blender {bpy.app.version_string}. Run it with Blender 4 (pip install "bpy==4.5.*") to see the scripts refuse it.'); return 2
    bad = []; count = 0
    for path in sorted(glob.glob(os.path.join(ROOT, 'skills', '*', 'scripts', '*.py'))):
        text = open(path, encoding='utf-8').read(); name = os.path.basename(path)
        if not re.search(r'^import [^\n]*\bbpy\b', text, re.M) or name == 'doctor.py': continue      # the doctor reports instead of stopping
        count += 1; folder = os.path.dirname(path); others = [os.path.dirname(p) for p in glob.glob(os.path.join(ROOT, 'skills', '*', 'scripts', 'build.py'))]
        code = f'import sys; sys.path[:0] = {[folder] + others!r}; import runpy; runpy.run_path({path!r})'
        run = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True)
        said = f'{name} needs Blender 5.0 or later' in run.stderr and 'Blender 4 is not supported' in run.stderr
        print(('refuses   ' if said and run.returncode else 'RUNS ON   ') + os.path.relpath(path, ROOT))
        if not (said and run.returncode): bad.append((path, run.stderr.strip().splitlines()[-1:] or ['no error at all']))
    for path, last in bad: print(f'  {os.path.relpath(path, ROOT)}: {last[0]}')
    print(f'\n{count - len(bad)} of {count} scripts that use Blender stop on Blender {bpy.app.version_string} with the sentence that says which version they need.')
    return 1 if bad or not count else 0


if __name__ == '__main__':
    sys.exit(main())
