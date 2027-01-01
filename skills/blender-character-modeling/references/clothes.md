# Clothes that move with the figure

For a figure that moves, use `garment.py`: cloth grown from the rigged skin (through `figure.garment`), cut along clean edges, hemmed, weighted like the skin beneath, and tried in poses.

```python
import garment as g                                                  # body: figure.retopo(b), bound with motion.bind_auto
shirt = g.tshirt(body);  legs = g.trousers(body, length=1)           # sized from the joints; collar, cuffs and waist have hems
band = g.from_body(body, where, offset, hem='hard', thickness=.006)  # your own place: where(p, skin) metres inside it; skin.share(p, g.ARM)
g.let_out(body, [legs, shirt])                                       # test in poses, fix at rest; list garments innermost first
g.clip_test(body, [legs, shirt])                                     # arms up, deep sit, stride, twist, or a clip's frame numbers
g.pin(buckle, legs)                                                  # rigid parts on one bone
g.hide_under(body, [legs, shirt])                                    # last: skin that no pose shows is deleted, so the .glb and .fbx agree
```

A Mask modifier is not written to a `.glb` (it is to an `.fbx`), so `hide_under` deletes faces, or pushes them 3 mm in with `how='push'`. Proved so far: a T-shirt and trousers on an adult, a child and a chibi. Not here yet: skirt, jacket, socks, shoes, cape, loose cloth.

`let_out` changes the garment's rest shape, so run it before `pin` and `hide_under`. `hide_under` changes the body: it is the last step.

## What clip_test counts

Skin that was under cloth at rest, has none over it in the pose and has cloth just beneath it. Not counted: skin past a collar or a cuff, within 1 cm of a garment's edge (at 1.7 m), or inside or pressed against other skin. A belt counts as covering while its outer side is out; give it more offset than what it is worn over.

## Numbers measured (bodies of the kit, light skin)

| Figure | Needs |
|---|---|
| Adult 7.5 heads, `age=` bodies from toddler to elder | the defaults: shirt 0.016 of the height off the skin, trousers 0.007 |
| Chibi 2.5 heads | 1.6 times that room, sleeves to 0.8 of the upper arm that go with the arm as one ring (both the default), and `let_out` |
| Chibi in a deep sit | 62° at the hip (`g.poses_of(body)`), not 95°: deeper, the shirt is folded between belly and thighs |
| A collar on a short neck | closes no higher than the shoulders beside it (1.5 cm higher made two points) |
| A hem under subdivision | creased it keeps 95 % of its thickness; uncreased 63 % (hard) to 83 % (soft) |
| `hide_under` on a fit that shows 429 cm² | `delete` leaves 115, `push` 154; about 36 % of the body's faces go |
