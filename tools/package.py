#!/usr/bin/env python3
"""Zip each skill into dist/<name>.skill, ready to add to the Claude apps.

    python tools/package.py           build; refuses when a shared file differs between skills
    python tools/package.py sync      write every shared file from its source skill to its copies, then build

Each skill is installed by itself, so a script two skills need has to sit in both. SHARED names the one source of each such file; the copies
are made from it and never edited. tests/test_static.py reads this table and fails on a copy that differs."""
import os, re, shutil, sys, zipfile

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); SKILLS = os.path.join(ROOT, 'skills')
# file: (the skill that owns it, the skills that carry a copy)
SHARED = {'finding.py': ('blender-art-director', ('blender-cel-shading', 'blender-character-animation', 'blender-character-modeling', 'blender-lighting-render', 'blender-modeling', 'blender-nature', 'blender-textures', 'blender-environments', 'blender-presentation', 'blender-export', 'blender-particles', 'blender-architecture')),
          'build.py': ('blender-modeling', ('blender-character-modeling',)),
          'mesh_check.py': ('blender-modeling', ('blender-character-modeling', 'blender-textures')),
          'quads.py': ('blender-modeling', ('blender-textures', 'blender-character-modeling')),
          'finish.py': ('blender-lighting-render', ('blender-cel-shading',)),
          'nodes.py': ('blender-textures', ('blender-nature', 'blender-environments')),
          'leaving.py': ('blender-cel-shading', ('blender-textures', 'blender-character-animation', 'blender-export')),
          'rig_check.py': ('blender-character-animation', ('blender-export',)),
          'look.py': ('blender-cel-shading', ('blender-character-animation', 'blender-export')),
          'studio.py': ('blender-lighting-render', ('blender-presentation',)),
          'joining.py': ('blender-character-animation', ('blender-presentation',)),
          'gamedata.py': ('blender-character-animation', ('blender-export',))}


def script(skill, name, skills=None): return os.path.join(skills or SKILLS, skill, 'scripts', name)


def differing(skills=None):
    """[(file, source skill, copy skill)] for every copy that is not word for word its source, or is not there. `skills`: another skills folder."""
    def text(p):
        with open(p, encoding='utf-8') as f: return f.read()
    return [(f, src, c) for f, (src, copies) in SHARED.items() for c in copies
            if not os.path.isfile(script(c, f, skills)) or text(script(src, f, skills)) != text(script(c, f, skills))]


def sync():
    for f, src, c in differing(): shutil.copyfile(script(src, f), script(c, f)); print(f'skills/{c}/scripts/{f}  <-  skills/{src}/scripts/{f}')


def build():
    dist = os.path.join(ROOT, 'dist'); os.makedirs(dist, exist_ok=True); bad = 0
    for f, src, c in differing(): print(f'{f} in {c} differs from its source in {src}: edit the source, then run  python tools/package.py sync'); bad += 1
    if bad: return bad
    for name in sorted(os.listdir(SKILLS)):
        folder = os.path.join(SKILLS, name); doc = os.path.join(folder, 'SKILL.md')
        if not os.path.isfile(doc): continue
        text = open(doc, encoding='utf-8').read(); m = re.match(r'---\nname: (.+)\ndescription: (.+)\n---\n', text)
        problems = [] if m and m[1] == name and len(m[2]) <= 1024 else ['name or description']
        problems += [p for p in re.findall(r'`((?:scripts|references)/[\w./-]+)`', text) if not os.path.exists(os.path.join(folder, p))]
        if problems: print(f'{name}: check {", ".join(problems)}'); bad += 1; continue
        with zipfile.ZipFile(os.path.join(dist, name + '.skill'), 'w', zipfile.ZIP_DEFLATED) as z:
            for d, dirs, files in os.walk(folder):
                dirs[:] = [x for x in dirs if x != '__pycache__']
                for f in sorted(files): z.write(os.path.join(d, f), os.path.relpath(os.path.join(d, f), SKILLS))
        print(f'dist/{name}.skill')
    return bad


if __name__ == '__main__':
    if sys.argv[1:] == ['sync']: sync()
    sys.exit(build() > 0)
