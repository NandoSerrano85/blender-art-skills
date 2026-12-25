#!/usr/bin/env python3
"""Zip each skill into dist/<name>.skill, ready to add to the Claude apps.   python tools/package.py"""
import os, re, sys, zipfile

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); skills = os.path.join(root, 'skills'); dist = os.path.join(root, 'dist'); os.makedirs(dist, exist_ok=True); bad = 0
for name in sorted(os.listdir(skills)):
    folder = os.path.join(skills, name); doc = os.path.join(folder, 'SKILL.md')
    if not os.path.isfile(doc): continue
    text = open(doc, encoding='utf-8').read(); m = re.match(r'---\nname: (.+)\ndescription: (.+)\n---\n', text)
    problems = [] if m and m[1] == name and len(m[2]) <= 1024 else ['name or description']
    problems += [p for p in re.findall(r'`((?:scripts|references)/[\w./-]+)`', text) if not os.path.exists(os.path.join(folder, p))]
    if problems: print(f'{name}: check {", ".join(problems)}'); bad += 1; continue
    with zipfile.ZipFile(os.path.join(dist, name + '.skill'), 'w', zipfile.ZIP_DEFLATED) as z:
        for d, dirs, files in os.walk(folder):
            dirs[:] = [x for x in dirs if x != '__pycache__']
            for f in sorted(files): z.write(os.path.join(d, f), os.path.relpath(os.path.join(d, f), skills))
    print(f'dist/{name}.skill')
sys.exit(bad > 0)
