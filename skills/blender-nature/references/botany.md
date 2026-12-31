# Why plants look as they do

What the builders rest on, for when you change a species or add one. **R**: read in a published source. **D**: worked out from those. **H**: a house value, set by looking at renders. The full note with every source is `reports/Botany for artists.md` in the repository.

## How a tree forks

- Two questions decide most of an outline. Does one leader run to the top (birch, poplar, spruce: `way='leader'`), or does the trunk dissolve into limbs (oak, beech, willow: `way='fill'`)? Do the branches rise, lie level or hang?
- Branches grow toward free space. The `fill` way puts points into the crown's volume and lets each pull the nearest branch end; a point that is reached is gone (R: space colonisation, Runions and others 2007). It runs twice here: a few far points make the big limbs, thousands of near ones the branches on them. In one go every limb leaves the same spot, like a broom (seen in our own first renders).
- That method cannot make weeping trees (R), so hanging twigs are a pass of their own (`hang=`).
- A tree that grew alone is broad and low; among others it is narrow on a long bare trunk (R: beech). That is `form='wood'`.

## How thick a branch is

- `parent^n = sum of child^n`. n = 2 means that the cut areas add up. Measured: 1.89 to 2.32 for four species (R). So no child is thicker than its parent, and two equal ones have 0.71 of it (D).
- Work it out from the ends down over the whole skeleton, then scale to the real trunk (D). A crooked trunk or a flare at the foot is extra (H).

## How leaves sit

- Opposite or alternate is a sure sign of a species: maple leaves stand in pairs, each pair a quarter turn on; oak, beech, cherry, birch, poplar and willow have one at a time (R).
- On an upright shoot they go round by 137.5 degrees. On a level or hanging twig they lie left and right in one plane (R, D), so a beech spray is flat.
- How many: leaf area over shaded ground (`lai`) times the crown's shadow, over the area of one leaf (D). Values here are 4 to 9 (H), 10 and 11 for the slender woodland forms, 24 for the poplar, whose shadow is tiny for its height, and 2 for the palm.
- Fewer leaves must each be larger by the root of the ratio, or the crown goes thin (D). That is what `detail` does.

## Species

Heights and leaves are R, the way of growing and the crown H. The builders start at a size that suits a picture, inside these ranges for most; maple, willow and spruce start below theirs (18, 14 and 28 m). `height=` takes any size, and `nature_check.habit` objects from a quarter over the tallest here.

| Species | Height, trunk | What the page says of the form | Leaf | Way of growing | Crown to try |
|---|---|---|---|---|---|
| English oak | to 20 m, girth to 4 m (1.3 m thick [D]) | "spreading and unevenly domed", "massive lower branches", a stout trunk | 10-12 x 7-8 cm, 3-6 rounded lobes each side, stalk 2-3 mm, alternate | limbs fill | as wide as high, first limb low, crooked |
| Beech, in the open | typically 20 m, to 1.5 m | "more massive with a broader crown and stouter trunk", low branches; smooth silver-grey bark | 5-10 x 3-7 cm, plain edge, alternate | limbs fill | broad egg, limbs rise, dense and fine |
| Beech, in a wood | over 30 m | "branches being high up on the trunk" | the same | limbs fill, high only | narrow, on a long clean trunk |
| Norway maple | 20-30 m, to 1.5 m | "broad, rounded crown" | 7-14 x 8-25 cm, five lobes, stalk 8-20 cm, **opposite** | limbs fill | round and even |
| Japanese cherry | 8-12 m | "short single trunk", dense crown; bark with level bands | 5-13 x 2.5-6.5 cm, alternate; flowers in clusters of 2-5, five petals | limbs fill | low vase, wider than high |
| Scots pine | to 35 m, 1 m | "long, bare and straight trunk topped by a rounded or flat-topped mass"; bark orange-red high up | needles 2.5-5 cm in pairs, blue-green | limbs fill, high only | crown in the top third, flat, in separate clumps |
| Silver birch | 15-25 m, under 0.4 m | slender trunk, twigs "slender and often pendulous"; white bark, dark and rugged at the foot of old trees | 3-7 cm, triangular, alternate | one leader | narrow and airy; branches rise, twigs hang |
| Lombardy poplar | 20-30 m (the species) | *fastigiate*: branches "more or less parallel to the main stem", very narrow | 5-8 x 6-8 cm, diamond to triangle | one leader | a column, a sixth as wide as high, leafy to the foot |
| Weeping willow | 20-25 m | branches and twigs "strongly pendulous" (the cultivar 'Pendula'; sizes are the species') | 4-16 x 0.5-2 cm, alternate | limbs fill, then hanging twigs as a separate pass | a dome with curtains to the ground |
| Norway spruce | 35-55 m, 1-1.5 m | branchlets "typically hang downwards" | needles 1.5-2.5 cm; all round the shoot [H] | one leader, in tiers | a cone; lower branches droop and lift at the tip |
| Coconut palm | to 30 m | no branches; smooth trunk, old leaves fall cleanly | fronds 4-6 m, leaflets 60-90 cm | none | a curved stem and one head of fronds in a golden spiral |


## Flowers

- A flat head is packed by `angle = n x 137.5, radius = c x sqrt(n)` (R: Vogel). A tenth of a degree off, and it falls into spokes.
- Petals stand in rings of three, four or five, not on that spiral (R).

| Plant | Height | Head | Parts | Leaves |
|---|---|---|---|---|
| Lawn daisy | stalk 2-10 cm, leafless | 2-3 cm | many white rays, yellow disc, two rows of green bracts | flat rosette, spoon-shaped, 2-5 cm |
| Ox-eye daisy | to 80 cm | 2-7.5 cm | 15-40 white rays of 1-2 cm | largest at the foot, smaller up the stem |
| Sunflower | about 3 m | 7.5-12.5 cm wild; the builder makes a garden one, 24 cm | rays round spiral florets | mostly alternate, heart-shaped, largest low |
| Tulip | garden kinds 15-75 cm | cup or star, mostly 6-8 cm | six nearly equal tepals in **two rings of three** | 2-6, 10-25 cm, strap-shaped, alternate, bluish, smaller upward |
| Common poppy | to 70 cm | 5-10 cm | four red petals that overlap, often a black spot at the base; one flower to a stem, hairs at right angles to it | |


## Wind

- The natural rhythm goes with trunk over height squared (R: Jackson and others 2019): a tall tree is slow, a small one quick. `wind.rhythm` uses 150 times that, between 0.12 and 1 swing a second (H).
- A bare tree swings about 1.18 times as fast as the same tree in leaf (R).

## Adding a species

Copy the nearest entry of `tree.SPECIES`, change height, `tallest` (the tallest that is published: the check needs it), trunk, width, `base`, `widest` and the leaf, and call `tree.grow` with it. Then look at it black on white beside a photograph of the real one, before you touch its colours. In a new session add the entry again before you check the tree; without it wind and export work, and the check says it cannot judge the outline. `low` and `high` say how full the outline is under and over its widest place (1 is a straight line, 2 a round one, more is square).
