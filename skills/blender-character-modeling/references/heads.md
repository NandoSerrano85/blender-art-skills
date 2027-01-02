# Heads by sculpting

Use this when the drawn-face kit is not enough: realistic people, creatures, clay looks. Sculpting by hand is for a person with a mouse or, better, a tablet. An agent can do the first two stages with fused volumes (`build.blob`) and smooth displacement, and should say so rather than promise hand-sculpted detail.

**Order of work.** Each stage is finished over the whole head before the next, at the lowest resolution that can hold it.

1. **Ball to skull.** Symmetry on. Start with a ball, flatten its sides, pull the jaw down and forward from the front lower part. Compare front, side and three quarters.
2. **Attach.** Ears in the middle of the side view, level with brow to nose tip. The neck leaves the skull at the back and leans forward: it is not a post under the chin.
3. **Planes.** Brow ridge, eye sockets, nose wedge, cheekbones, the mound of the mouth. Build up with a clay brush, then smooth lightly. The planes must stay visible after smoothing.
4. **Raise the resolution** with a voxel remesh, once the planes are right. On a head one unit high about 0.025 is enough here.
5. **Eyes as separate balls,** then wrap the lids round them. The lids have thickness. The upper one covers the top of the iris.
6. **Mouth.** The line between the lips first, then the corners tucked in, then the lips, thickest near the middle.
7. **Pinch and crisp up** lids, lip edge, nostril. Break the symmetry a little.
8. **Skin detail** only for close-ups: pores and cracks from stamps, faint, and different on nose, cheek and lip.

**Measures for an adult.** Eyes at half height. Five eye widths across the head, one between the eyes. The bottom of the nose halfway between brow and chin; the mouth a third of the way from there to the chin. The head is nearly as deep as it is high. For a stylised one choose which of these to break, and keep the rest.

**Which resolution method.** Voxel remesh for early volumes: even, quick, destroys UVs and weights. Dynamic topology where only one area needs detail. Multiresolution when the clean base exists and must be kept for rigging.

## Anime eyes set into the head (`eye_set`)

The numbers and the build were measured on three free models made with VRoid Studio (CC0, https://opengameart.org/content/vroid-studio-cc0-models: Sendagaya Shino, AvatarSample G) and on the drawn standard head. No point of theirs is in the kit.

**Three cuts** (names of eyes, not of heads: `figure`'s head `CUTS['grown']` is another thing): `soft`, the standard, a tall iris; `almond`, a smaller one under a longer lid; `narrow`, a grown man's, its iris cut by the lids above and below, no lash points.

**Layers, from outside in.**
1. The skin has a hole. Rings of quads run round it; the rim turns in (ours: 3.4 mm to where it has turned, 5.2 mm on to the white's edge, on a 240 mm head), so that the lid has a thickness. The lid's thickness is the head's own faces, dark under the upper lid and shaded like the white further back: a second sheet laid inside them shows through in slivers from the side.
2. The white is a hollow bowl about a quarter of the eye's height behind the skin, its edge bent forward to the rim behind the skin.
3. The iris is a flat plate that follows the turn of the face, its outer edge about a centimetre further back than its inner one. Bands of colour, darkest at the top, and one large light up and to one side, a small one low on the other.
4. The upper lid's shadow lies over the top third of the white and the iris. It is half of what makes it an eye.
5. The upper lash is a band that stands proud of the lid, thickest over the outer third, ending in one point past the corner; the lower line is thin and on the outer half; a fold line lies above.

**Why not a ball.** An iris this tall would need a ball about twice as wide as the opening is high: the two would bulge out of a flat face or meet behind the nose, and from the side the iris would lie on a curve and point outward. So `look` slides the plate's iris, without turning it: turned, its far side went behind the white. A real ball stays right for a realistic head and for a small iris.

**Shares of the head's height, chin to crown, as measured on the models** (ours, soft cut: eye up .38, opening .18 wide and .16 high, iris .17 high, lash from corner to tip .20 because a longer one read as a wing). Middle of the eye up .37 to .41; middle of the iris from the middle line .17; opening .17 to .20 wide; iris .13 to .20 high (grown women and boys of games .14 to .16, narrow-eyed men .09 to .12); lash, corner to tip, .30.

**Keys add up.** Each shape key may be right alone and wrong with another: a lid key that moved the iris, plus a look, left a dark spike over the lash. So looking moves only the iris, lids move only lids, the lash and the white, and nothing is clipped to the opening: the skin hides it. `surprise` also shrinks the iris. Two look keys add up when a stick points at a corner, so the plate lies deep enough for the sum. `blink` with `happy` on one eye is refused by `figure.express`.

**In an engine**, where `figure.express` does not run, turn `angry` and `surprise` down as the lids shut, each eye on its own: weight × max(0, 1 − blink − happy). Unturned, the upper lid goes past the lower one and the shut eye tears open. Blender's key names are `angry.L`, `angry.R`, `surprise.L`, `surprise.R`; `figure.express` also takes the bare name for both.

**Anger is lid and brow.** `angry.L`/`.R` move the lids only; the brows have a key of their own, `brows angry`, for both. `f.express(parts, {'angry': 1})` sets all of them (give `'brows angry': 0` for calm brows); an engine sets `brows angry` beside the two lid keys.

**The lights** stand on the same side of both irises, the side the light comes from; mirrored lights read as slightly cross-eyed.

**Shading.** The lids' normals are those of the skin that was there, held fixed (`toon.round_normals` writes them so that they do not turn over when a lid folds). Fixed normals belong to the object, and no bone turns them: on a rig, parent the head and its parts to the head bone as objects (`rig_check` reports a weighted mesh with such normals). The kit's exporters leave the morph targets' normals out for such a head; with Blender's own exporter pass `export_morph_normal=False`.

**What goes wrong.** A flat sticker bent round the face; a wide flat iris with white above it (reads as shock); white standing in front of the skin; no lid shadow; a full ball for an eye this large, which shows at the corner. `figure_check.face` reports what is geometry: a covered or broken opening; white or iris in front of the skin; a part missing; an iris out of its opening, smaller than its cut or behind something; no white close behind the opening; a lash sunk, floating, short or its points astray; an iris or pupil covered, a pupil off its middle; a layer or the skin inside out; a mouth without inside or tongue; looking to a corner through the skin; a brow on the eye; eyes looking two ways; lids that do not meet; a key that is gone or does not do what its name says.

The sockets are cut into the head as it was built: `socket()` refuses a head that was moved, edited, weighted or given UV maps, because cutting would lose it (normals of its own too: shade after the eyes). Move the head and its parts together afterwards. An eye that does not fit is refused: `soft` on the standard head takes `eye_x` up to about .18. The face in clay and the sockets make the standard head take about three times as long to build as the bare cuts (2 s against 0.6).

**The face in clay.** The standard head (`from_cuts()` without rows, and `**CUTS['grown']`) is built with it: a small nose turned up a little, its rounded tip about 2.7 % of the head in front of the brow line, under a shallow hollow bridge; one small swell of the lips; a round chin; a jaw line from under the ear; cheeks that fall away outward. The outline seen from the front is that of the bare cuts. `from_cuts(plain=True)` gives the bare cuts with their soft forms, and so do rows of your own, a side line or a `form=`; `head.profile(line)` builds the skin again from the cuts and the line, without it. The young head keeps its plain cuts: with this face its cheek and jaw go lumpy. For another head from cuts, or another amount on a plain one, `eye_set.jaw_line(h, amount)` before `socket()`; `save_face` keeps the amount, and the cut of eye. A face saved without it loads as it was then, on the bare cuts; places the clay cannot take (nose and eyes at one height) give the bare cuts too, and a line says so. The heights of the clay move with `mouth_z`, `nose_z` and `eye_z`, and `head.point()` follows it. Under the eyes the depth only grows from the middle line outward (a cheek in front of the side of the nose reads as a gutter). From the chin up to the mouth the skin comes forward at every step, so chin to nose reads as one soft mound (a shelf there reads as a pouch beside the mouth), and under the chin it runs on into the jaw with no flat ledge. The depths are set by eye, on renders, and then pulled toward the mean of three free VRoid heads measured the same way; no point of theirs is used. `eye_set.neck(h)` is a plain neck behind it for a head without a body; it is a separate tube, not joined to `figure.body`.
