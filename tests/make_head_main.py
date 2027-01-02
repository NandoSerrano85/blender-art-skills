"""Writes tests/fixtures/head_main.json: points, faces and normals of heads built by figure.py of main before from_cuts came (commit
a136666). Run with the scripts folder of that commit:  python tests/make_head_main.py <that skill's scripts folder>
tests/test_cuts.py holds today's figure.py to it. A change to these heads that is meant must write the file anew and say so."""
import hashlib, json, os, sys
BUILDS = [{}, {'jaw': .8, 'cheeks': .2, 'nose': .4}, {'age': 'infant'}, {'age': 8}, {'age': 'adult'}, {'age': 'elder'}, {'face': {'eye_z': .42, 'cheekbone': .6}, 'size': 1.0, 'at': (0, .2, 1)}]


def measure(h):
    me = h.mesh.data; me.update()
    P = [tuple(v.co) for v in me.vertices]; N = [tuple(v.normal) for v in me.vertices]
    faces = [tuple(p.vertices) for p in me.polygons]
    return {'points': len(P), 'faces': hashlib.sha256(repr(faces).encode()).hexdigest(),
            'sums': [sum(p[i] for p in P) for i in range(3)] + [sum(abs(p[i]) for p in P) for i in range(3)] + [sum(abs(n[i]) for n in N) for i in range(3)],
            'some': [list(P[i]) + list(N[i]) for i in range(0, len(P), 89)]}


if __name__ == '__main__':
    sys.path.insert(0, sys.argv[1])
    import bpy, figure as f
    out = []
    for build in BUILDS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        out.append({'build': build, **measure(f.Head(**build))})
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures', 'head_main.json'), 'w') as fh: json.dump(out, fh, separators=(',', ':'))
