# Topology for characters that move

**Why loops.** A mesh folds along its edges. Skin should fold where muscles make it fold, so edges run round the eye, round the mouth, from the nose wing to the corner of the mouth, and along the jaw.

**The face.** Begin with a ring of 10 to 16 quads round each eye, one of 16 to 20 round the mouth, then a mask that joins them over the nose bridge and under the chin. Extend back over the skull. Put the unavoidable five-way points where nothing bends: the cheekbone, the temple, beside the chin. Leave spare rings inside the lips and lids, so that they can close.

**Joints.** Three loops across each knee, elbow and finger: the middle one on the joint, the others on each side. On the inside of the bend the outer two sit closer. Shoulders and hips need the loops to run diagonally, from the armpit up over the shoulder and from the crotch to the hip bone. Bend them slightly in the rest pose: it tells the rig which way they fold.

**Rebuilding over a sculpt.** Make the new mesh as a strip of quads over the high one, with snapping to faces or a Shrinkwrap modifier with an offset of about a hundredth of the size. Do the eye, mouth and joint rings first, then connect them. QuadriFlow gives an even quad mesh by itself: good for props, statues and distant characters, not for a face that speaks. Then move the detail across: add Multiresolution to the new mesh and shrinkwrap level by level, or bake a normal map (`blender-textures`).

**How many.** Mobile and web 5,000 to 15,000 triangles, a game hero 30,000 to 80,000, film as many as needed. Spend them on face, hands and outline.

**Check.** Flat shading shows uneven planes. Subdivide once: pinches appear where the flow is wrong. Close the eye, open the mouth, sit the figure down. If the shape collapses, move a loop before you paint weights.
