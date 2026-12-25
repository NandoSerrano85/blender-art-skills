"""A trial body laid out from measured proportions (ANSUR II means, both sexes, a little slimmer). Fractions of height. Front is -y."""
import sys, math; sys.path.insert(0, __import__('os').path.dirname(__file__))
from bend import *
from mathutils import Vector
build = f.build

def body2(H=1.7, heads=7.5, arms=38, name='body2', voxel=None):
    hd = H / heads; V = lambda x, y, z: Vector((x * H, y * H, z * H)); J = {}; balls = []
    J['neck'] = V(0, .012, .845); J['chest'] = V(0, .018, .70); J['waist'] = V(0, .012, .61); J['hips'] = V(0, .010, .545)
    aa = math.radians(arms); d = Vector((math.cos(aa), 0, -math.sin(aa)))
    for s, n in ((1, 'L'), (-1, 'R')):
        D = Vector((d.x * s, 0, d.z)); S = V(s * .103, .012, .800); J['clavicle.' + n] = V(s * .012, -.030, .815)
        J['shoulder.' + n] = S; J['elbow.' + n] = S + D * .170 * H + V(0, .008, 0); J['wrist.' + n] = J['elbow.' + n] + D * .150 * H + V(0, -.012, 0); J['hand.' + n] = J['wrist.' + n] + D * .108 * H
        J['hip.' + n] = V(s * .050, .006, .505); J['knee.' + n] = V(s * .046, -.004, .285); J['ankle.' + n] = V(s * .043, .012, .042); J['toe.' + n] = V(s * .050, -.082, .010)
    def limb(a, c, r0, r1, bulge=0, k=12, flat=(1, 1, 1), at=.33, side=Vector((0, 0, 0))):
        for i in range(k + 1):
            t = i / k; swell = math.exp(-((t - at) / .22) ** 2) * bulge; r = (r0 + (r1 - r0) * t) * (1 + swell); p = a.lerp(c, t) + side * swell * H
            balls.append((p, (r * flat[0] * H, r * flat[1] * H, r * flat[2] * H)))
    # trunk: level, half width, half depth, how far its middle lies back
    wide = f._curve([(.47, .070), (.51, .098), (.55, .092), (.61, .074), (.66, .080), (.74, .090), (.79, .086), (.83, .050), (.86, .034)])
    deep = f._curve([(.47, .050), (.51, .066), (.55, .060), (.61, .057), (.66, .058), (.74, .066), (.79, .056), (.83, .038), (.86, .033)])
    back = f._curve([(.47, .006), (.51, .014), (.55, .010), (.61, -.004), (.66, -.002), (.74, -.004), (.79, .008), (.83, .014), (.86, .012)])
    for i in range(34):
        z = .485 + (.86 - .485) * i / 33; X, Y = wide(z), deep(z)
        for u in (-1, -.5, 0, .5, 1): balls.append((V(u * X * .50, back(z) + (.006 if abs(u) == 1 else 0), z), (X * .50 * H, Y * (.80 if abs(u) == 1 else 1) * H, .022 * H)))
    limb(V(0, .004, .90), V(0, .014, .83), .031, .034, k=6)                                   # the neck leans forward
    for s, n in ((1, 'L'), (-1, 'R')):
        S, E, W, Hn = (J[k + '.' + n] for k in ('shoulder', 'elbow', 'wrist', 'hand')); D = (Hn - S).normalized()
        limb(V(s * .02, -.022, .815), S + V(s * .012, -.006, .012), .014, .016, k=6)       # collar bone
        limb(V(s * .035, .024, .838), S + V(-s * .022, .012, .022), .026, .028, k=5, flat=(1, 1, .8))   # the slope from neck to shoulder
        balls.append((S + V(s * .004, 0, .002), (.031 * H, .036 * H, .038 * H)))          # the cap of the shoulder
        limb(S, E, .029, .022, .10, at=.45, flat=(.92, 1.08, 1)); limb(E, W, .024, .0135, .14, at=.22, flat=(1.1, .88, 1))
        limb(W, W.lerp(Hn, .55), .017, .024, k=5, flat=(1, .50, 1)); limb(W.lerp(Hn, .5), Hn, .023, .014, k=6, flat=(1, .45, 1))
        limb(W.lerp(Hn, .10) + V(0, -.012, 0), W.lerp(Hn, .50) + V(0, -.030, -.004), .011, .008, k=5)        # the thumb
        Hp, K, A, T = (J[k + '.' + n] for k in ('hip', 'knee', 'ankle', 'toe'))
        balls.append((V(s * .052, .040, .515), (.050 * H, .042 * H, .052 * H)))           # the buttock
        limb(Hp + V(s * .012, 0, -.02), K, .056, .031, .06, 16, at=.30, side=V(s * .0, -.10, 0) * 0); limb(K, A, .029, .0205, .30, 16, at=.26, flat=(1, 1.05, 1), side=V(0, .012 / .34, 0))
        balls.append((K + V(0, -.012, .004), (.024 * H, .020 * H, .028 * H)))             # the knee cap
        limb(A + V(0, .016, -.022), A + V(0, -.010, -.018), .019, .021, k=4, flat=(1, 1, .9)); limb(A + V(0, -.01, -.020), T + V(0, -.004, 0), .022, .016, k=9, flat=(1.1, 1, .60))
        balls.append((T + V(s * .002, 0, 0), (.026 * H, .016 * H, .009 * H)))         # the ball and toes spread
    b = f.Body(); b.mesh = build.blob(name, balls, voxel or H * .0047, 14, None); b.joints, b.head_size, b.neck_top = J, hd, .87 * H
    return b

if __name__ == '__main__':
    import studio as st
    objs = []; mat = bpy.data.materials.new('clay'); mat.diffuse_color = (.75, .72, .68, 1); H = 1.7; hd = H / 7.5
    for k, (make, turn) in enumerate(((lambda: f.body(1.7, 7.5, name='old'), 0), (lambda: f.body(1.7, 7.5, name='old'), 90), (body2, 0), (body2, 40), (body2, 90), (body2, 180))):
        body = make(); bpy.ops.mesh.primitive_uv_sphere_add(radius=hd / 2, location=(0, -.012 * H, H - hd / 2)); head = bpy.context.object; head.scale = (.70, .86, 1); bpy.ops.object.shade_smooth()
        piv = bpy.data.objects.new(f'p{k}', None); bpy.context.collection.objects.link(piv)
        for o in (body.mesh, head):
            o.data.materials.clear(); o.data.materials.append(mat); objs.append(o); o.parent = piv
        piv.location.x = k * 1.15 + (.35 if k > 1 else 0); piv.rotation_euler.z = math.radians(turn)
    bpy.context.view_layer.update(); st.three_point(objs); st.sweep(objs)
    st.camera(objs, azimuth=0, elevation=2, size=(2200, 820)); st.render(__import__('os').path.join(__import__('os').path.dirname(__file__), 'anatomy_trial.png'), 'draft', size=(2200, 820), percent=100)
