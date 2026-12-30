# Heads by sculpting

Try `face3d.Face` first (SKILL.md): it already has sockets, lids, nose, lips, teeth and ears, with rings of quads that can move. Use this page when that is not enough: realistic people, creatures, clay looks. Sculpting by hand is for a person with a mouse or, better, a tablet. An agent can do the first two stages with fused volumes (`build.blob`) and smooth displacement, and should say so rather than promise hand-sculpted detail.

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
