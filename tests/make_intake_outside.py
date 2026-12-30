"""Writes the broken fixtures that no Blender exporter touched:   pip install usd-core trimesh   then   python tests/make_intake_outside.py

    tests/fixtures/outside/pixar_shed.usda       written by Pixar's own USD library (usd-core)
    tests/fixtures/outside/trimesh_bracket.ply   written by trimesh

Plain Python, no Blender. The files are kept in the repository; run this only to change them, and bring FAULTS and the cases of
tests/test_intake.py along. The other files in tests/fixtures/outside came from other programs and are listed in its README.md."""
import os
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'fixtures', 'outside')

FAULTS = {
    'pixar_shed.usda': ['drawn in centimetres (metersPerUnit 0.01) with y up', 'every face of the shed is cut off from its neighbours (24 points for 8 corners)', 'one wall is wound the other way',
                        'two materials that are copies of each other (wood, wood_1)', 'a picture that is not there (planks.png)', 'a roof sheet of one layer, facing up, that is right as it is'],
    'trimesh_bracket.ply': ['drawn in millimetres: 80 across', 'every triangle is cut off from its neighbours', 'two triangles of one side are wound the other way'],
}

BOX = [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
SIDES = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]          # outward


def shed():
    from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf
    path = os.path.join(OUT, 'pixar_shed.usda'); stage = Usd.Stage.CreateNew(path)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y); UsdGeom.SetStageMetersPerUnit(stage, 0.01)
    root = UsdGeom.Xform.Define(stage, '/shed'); stage.SetDefaultPrim(root.GetPrim())
    def y_up(p, sx=150, sy=200, sz=220): return Gf.Vec3f(p[0] * sx, p[2] * sz, -p[1] * sy)                     # 3 m by 4 m by 2.2 m, in centimetres, y up
    pts, counts, idx = [], [], []
    for k, side in enumerate(SIDES):
        order = side[::-1] if k == 3 else side                                                                # one wall inside out
        idx += list(range(len(pts), len(pts) + 4)); counts.append(4); pts += [y_up(BOX[i]) for i in order]    # its own four points for every face
    walls = UsdGeom.Mesh.Define(stage, '/shed/walls'); walls.CreatePointsAttr(pts); walls.CreateFaceVertexCountsAttr(counts); walls.CreateFaceVertexIndicesAttr(idx); walls.CreateSubdivisionSchemeAttr('none')
    st = UsdGeom.PrimvarsAPI(walls).CreatePrimvar('st', Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.faceVarying); st.Set([Gf.Vec2f(*uv) for _ in SIDES for uv in ((0, 0), (1, 0), (1, 1), (0, 1))])
    roof = UsdGeom.Mesh.Define(stage, '/shed/roof'); r = [(-1.1, -1.1, 1.05), (1.1, -1.1, 1.05), (1.1, 1.1, 1.05), (-1.1, 1.1, 1.05)]
    roof.CreatePointsAttr([y_up(p) for p in r]); roof.CreateFaceVertexCountsAttr([4]); roof.CreateFaceVertexIndicesAttr([0, 1, 2, 3]); roof.CreateSubdivisionSchemeAttr('none')
    def material(name, picture=None):
        m = UsdShade.Material.Define(stage, f'/shed/looks/{name}'); s = UsdShade.Shader.Define(stage, f'/shed/looks/{name}/surface'); s.CreateIdAttr('UsdPreviewSurface')
        s.CreateInput('roughness', Sdf.ValueTypeNames.Float).Set(0.7); s.CreateInput('metallic', Sdf.ValueTypeNames.Float).Set(0.0)
        if picture:
            t = UsdShade.Shader.Define(stage, f'/shed/looks/{name}/picture'); t.CreateIdAttr('UsdUVTexture'); t.CreateInput('file', Sdf.ValueTypeNames.Asset).Set(picture)
            rd = UsdShade.Shader.Define(stage, f'/shed/looks/{name}/uv'); rd.CreateIdAttr('UsdPrimvarReader_float2'); rd.CreateInput('varname', Sdf.ValueTypeNames.Token).Set('st')
            t.CreateInput('st', Sdf.ValueTypeNames.Float2).ConnectToSource(rd.ConnectableAPI(), 'result'); s.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).ConnectToSource(t.ConnectableAPI(), 'rgb')
        else: s.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(0.45, 0.3, 0.18))
        m.CreateSurfaceOutput().ConnectToSource(s.ConnectableAPI(), 'surface'); return m
    wood, wood_1, planks = material('wood'), material('wood_1'), material('planks', './planks.png')
    for name, faces, m in (('front', [2, 3], wood), ('back', [4, 5], wood_1), ('ends', [0, 1], planks)):
        sub = UsdGeom.Subset.CreateGeomSubset(walls, name, UsdGeom.Tokens.face, faces, UsdShade.Tokens.materialBind); UsdShade.MaterialBindingAPI.Apply(sub.GetPrim()).Bind(m)
    UsdShade.MaterialBindingAPI.Apply(roof.GetPrim()).Bind(wood)
    stage.GetRootLayer().Save(); return path


def bracket():
    import numpy as np, trimesh
    b = trimesh.creation.box(extents=(80, 30, 12)); v = b.vertices[b.faces].reshape(-1, 3); f = np.arange(len(v)).reshape(-1, 3)      # millimetres; three points of its own for every triangle
    top = [i for i, t in enumerate(v.reshape(-1, 3, 3)) if np.allclose(t[:, 2], 6)]; f[top] = f[top][:, ::-1]                        # the two triangles of the top face, wound the other way
    path = os.path.join(OUT, 'trimesh_bracket.ply'); trimesh.Trimesh(vertices=v, faces=f, process=False).export(path, encoding='ascii'); return path


if __name__ == '__main__':
    for make in (shed, bracket): p = make(); print(os.path.relpath(p, HERE), os.path.getsize(p), 'bytes'); [print('   -', x) for x in FAULTS[os.path.basename(p)]]
