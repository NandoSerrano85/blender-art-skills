"""Writes tests/fixtures/head_cuts.json: points of the two named heads (figure.CUTS) as they were chosen, so that no later change of the
kit moves them unseen. Run it again only when a head is meant to change: python3 tests/make_head_cuts.py"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.join(HERE, '..', 'skills')
EVERY = 53      # every 53rd point of the skin: some 260 a head, no ring or column left out for long


def measure(h):
    v = h.mesh.data.vertices
    return {'count': len(v), 'points': [[round(c, 6) for c in v[i].co] for i in range(0, len(v), EVERY)],
            'face': {k: round(x, 6) for k, x in h.face.items() if k.startswith(('eye_', 'nose_', 'mouth_', 'brow_', 'ear_'))}}


if __name__ == '__main__':
    sys.path[:0] = [os.path.join(SKILLS, s, 'scripts') for s in ('blender-character-modeling', 'blender-modeling', 'blender-cel-shading', 'blender-art-director')]
    import bpy, figure as f
    out = {}
    for name, given in f.CUTS.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        out[name] = measure(f.Head.from_cuts(**given))
    with open(os.path.join(HERE, 'fixtures', 'head_cuts.json'), 'w') as fh: json.dump(out, fh, separators=(',', ':'))
