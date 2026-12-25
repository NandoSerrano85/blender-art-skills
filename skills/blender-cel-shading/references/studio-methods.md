# How studios make 3D read as drawn

Notes in our own words, mainly from talks by Arc System Works about Guilty Gear Xrd: [the GDC slides](https://www.ggxrd.com/Motomura_Junya_GuiltyGearXrd.pdf) and [a lecture on line control](https://www.docswell.com/s/ASW_Academy/5LVY67-GG-Toonline-Eng). Their aim was that no frame should betray the computer. Each choice below follows from it.

**Shading.** The light is compared with a threshold, and each vertex can carry its own offset to it. That is what `paint()` does. Shadow colour is a second colour per area, not a multiplication. No normal maps: they add exactly the kind of detail that a drawing leaves out.

**Normals.** Edited by hand or transferred from simpler shapes, above all on the face, so that the shadow falls in the few shapes an illustrator would use. `round_normals()` is the quick version.

**Light.** Each character has a light of its own, moved by the animator from shot to shot. Consistency across the scene matters less than a good shape on the character.

**Outline.** A second copy of the mesh, turned inside out and grown. Its width is controlled per vertex, from nothing to double: thicker on the shadow side, zero inside folds so they do not fill with ink. Width also follows distance and lens, so a close-up is not drowned and a far figure does not vanish: `px()`. At hard edges the shell needs smooth normals of its own, or it splits open at the corners. For hair the shell is pushed back in depth, so that inner strands are not all outlined.

**Outline from the picture itself** (finding edges in depth or normals after rendering) catches every crossing and costs little, but it is even and hard to direct. Many productions use both: the shell for characters, edge detection for scenery.

**Inner lines.** Drawn into the texture along straight strips of the unwrap, so they stay sharp at any distance. In a render, `creases()` gives the same result as geometry.

**Movement.** Every frame is posed; nothing is blended by the computer. Limbs are scaled for effect: a fist grows as it comes toward you. Parts of the model are nudged in each key pose to break its perfection. Hair and cloth are animated by hand, not simulated.

**What this costs.** The same model does not look right from every side. Studios adjust it for the shot. Do that too: when the camera is chosen, move what looks wrong from there and nowhere else.
