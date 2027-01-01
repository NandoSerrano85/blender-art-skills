# Dressing a child

Dress children plainly. Do not cut clothes by widths that suit an adult: a small child's hips are wider than its shoulder joints are apart, so a cut by width takes the outer thighs off the shorts. Tell arm from trunk by the distance to the arm's joints.

For a rigged child use `garment.tshirt` and `garment.trousers` (see "Clothes" in SKILL.md): they read the body's joints and weights. For a still, `b` is a body from `figure.body(age=...)`. This makes a shirt with short sleeves, and shorts; `sleeve` is how far down the upper arm the shirt goes.

```python
J = b.joints; H = max(max(h.z, t.z) for h, t, _ in b.bones.values())
def arm(p, sleeve=.45):                       # is p part of an arm, past `sleeve` of the upper arm?
    q = Vector((abs(p.x), p.y, p.z)); S, E, W, T = (J[k + '.L'] for k in ('shoulder', 'elbow', 'wrist', 'hand'))
    def off(a, c): t = max(0, min(1, (q - a).dot(c - a) / (c - a).length_squared)); return (q - a.lerp(c, t)).length, t
    d, t = off(S, E)
    return min(off(E, W)[0], off(W, T)[0]) < .045 * H or (d < .052 * H and t > sleeve and q.x > .9 * S.x)
neck = J['neck']; top = max(neck.z, J['shoulder.L'].z + .03 * H)        # over the shoulders, with a round neckline
def shirt_at(p): return J['hips'].z < p.z < top and not arm(p) and (p.z < neck.z - .012 * H or Vector((p.x, p.y - neck.y)).length > .042 * H)
shirt = f.garment(b.mesh, shirt_at, .0065 * H, name='shirt')
shorts = f.garment(b.mesh, lambda p: J['knee.L'].z + .4 * (J['hip.L'].z - J['knee.L'].z) < p.z < J['hip.L'].z + .045 * H and not arm(p, 0), .0085 * H, name='shorts')
```
