# A tree is read by its outline, its outline comes from how it grows

What a modeller has to know to make a plant read as its species: how trees fork, how thick a branch may be, how leaves sit on a twig, how a flower head is packed, and what the wind does to all of it. This is the research note for `blender-nature` (issue #13). It covers trees, flowers and ground cover; rocks, cliffs, terrain, snow and wet ground are a later part.

**The short answer.** Two questions decide most of an outline: does one leader run to the top or does the trunk dissolve into limbs, and do the branches rise, lie level or hang. Leaves decide the texture of the outline, not its shape. A builder therefore needs two ways of growing (one leader with side branches; limbs that fill a crown), one rule for thickness that runs over the whole tree, and a table of species in real metres.

## How far to trust this

| Mark | Meaning |
|---|---|
| **[R]** | Read in the source itself, in this session: papers on PubMed Central and arXiv, chapters and papers on algorithmicbotany.org, Wikipedia species pages |
| **[D]** | Worked out here from figures marked [R]; the sum is shown |
| **[H]** | House value: my choice of a starting point. It has to be tried in Blender before it becomes a default |

Three cautions. The species pages are an encyclopedia, not measurements: they give ranges for grown trees, often without saying how many were measured. The sites on winter outlines (Woodland Trust and others) and the paper by Weber and Penn on parametric trees could not be opened here, so nothing rests on them. And no source opened gives branch angles for a named species: every angle below is [H], set to match a description in words.

## 1. How a tree forks

**One leader or many.** Crowns come in two main habits: *excurrent*, a leader with side branches, which gives a cone; and *decurrent*, where the trunk dissolves into limbs, which gives a round head [R: [Crown](https://en.wikipedia.org/wiki/Crown_(botany))]. A simulation gets both from one control: how strongly the main stem is favoured over its side branches. Taking that favour away late in life gives a mature, spreading tree [R: [Palubicki et al. 2009](https://www.algorithmicbotany.org/papers/selforg.sig2009.pdf)].

**Who makes the axis.** *Monopodial*: one bud goes on making the stem. *Sympodial*: the end bud dies or flowers and a side bud takes over, and the axis is a chain of short lengths [R: [Barthélémy and Caraglio 2007](https://pmc.ncbi.nlm.nih.gov/articles/PMC2802949/)]. Silver birch is sympodial [R: [Betula pendula](https://en.wikipedia.org/wiki/Betula_pendula)]. The chain can kink, or line up so straight that it passes for one stem [R: Barthélémy and Caraglio]. So the kink is a setting for each species, near zero for the trunk of a birch [D].

**Upright and level axes.** *Orthotropic* axes stand and carry their leaves and branches all round. *Plagiotropic* axes lie level and carry leaves (in two ranks) and branches in one plane [R: Barthélémy and Caraglio]. This is why a spray of beech or fir is flat and a leader is not: side shoots on a level branch must be laid in a plane, not in a spiral [D].

**In storeys or all along.** Most trees grow in bursts, so that alone does not make a conifer. What makes tiers is *where* on each burst the side branches sit: near its end, with the longest at the top (the paper's drawing is a fir, *Abies*), in the middle, or at the foot. Steady growth spreads them along the stem or leaves them scattered [R: Barthélémy and Caraglio].

**Why an old tree has several trunks in its crown.** Most trees repeat their own plan late in life, or after damage: a branch turns up and grows like a small tree of its own. This is called *reiteration*, and in many species it happens by itself at a certain age [R: Barthélémy and Caraglio]. A young tree of any species is simpler than an old one [D].

**Room.** Branches grow toward free space. *Space colonisation* turns this into a method: fill the crown's volume with points, let each point pull the nearest branch end, delete the points that are reached. It makes both habits. Few points with a large *kill distance* (how near a branch must come to delete a point) give a sparse crown of smooth limbs; a small *radius of influence* gives wiggly, gnarled ones. A narrow volume gives a clear trunk and a wide one limbs that fork a lot. More points near the surface put the density where the light is [R: [Runions et al. 2007](https://www.algorithmicbotany.org/papers/colonization.egwnp2007.pdf)]. It suits limbs that fill a crown. Its authors could not make strongly weeping trees with it [R], so hanging twigs have to be a pass of their own. A spruce in regular tiers is easier to state as a rule [D].

## 2. How thick a branch is

At a fork, `d_parent^n = sum of d_child^n`. Leonardo's n is 2: the cut areas add up.

| Source | n |
|---|---|
| Range quoted for "a large number of species" [R: [Eloy 2011](https://arxiv.org/pdf/1105.2591)] | 1.8 to 2.3, and few measurements exist |
| *Schinus molle* [R: [Statistical hydraulic model, 2020](https://arxiv.org/pdf/2009.10310)] | 2.10 ± 0.08 |
| *Eucalyptus camaldulensis* [R: same] | 2.32 ± 0.10 |
| *Quercus rugosa*, an oak [R: same] | 2.25 ± 0.06 |
| *Prunus serotina*, a cherry; young trees [R: same] | 1.89 ± 0.07 |
| Used in tree simulations [R: Palubicki et al.] | 2 to 3 |

What follows [D]:
- **No child is thicker than its parent.** For any n above 0 the sum is at least its largest part.
- Two equal children at n = 2 are each 0.71 of the parent; at n = 2.3, 0.74. A thin side branch hardly thins the stem: a child of 0.3 leaves the leader at 0.95.
- Thickness should be worked out **from the tips down over the finished skeleton**, as Runions and Palubicki do, not guessed at each fork. Then the trunk is as thick as its crown demands.
- The rule covers wood above the foot. The flare at the root is extra [H].
- A tree has far more twigs than a model. The end of a modelled branch must therefore stand for the twigs that are left out, and be thicker than a real twig [D]. With n = 2 and a thousand equal ends a trunk of 1.3 m gives ends of 4 cm; so scale the result until the trunk has its real diameter, and taper the last lengths by hand to a twig.
- The four exponents of the 2020 paper were measured at each tree's first fork only [R]; what twigs do is not known from it.
- A stem does not get thinner when it sheds its lower branches [R: Palubicki et al.]: the bare trunk of a pine keeps its width.

## 3. How leaves sit

| Arrangement | What it is | Who | Turn from one to the next |
|---|---|---|---|
| Alternate, in two ranks | left, right, in one plane | grasses, "nearly always" [R: [Poaceae](https://en.wikipedia.org/wiki/Poaceae)]; elm and lime [R: [Okabe 2012](https://arxiv.org/pdf/1212.3112)]; level shoots in general [R: Barthélémy and Caraglio] | 180° |
| Alternate, spiral | one at each node, round the stem | oak 2/5, poplar 3/8, willow 5/13 (or 3/8), cherry 2/5 [R: Okabe] | 144°, 135°, 138.5° [D] |
| Opposite, crossed (*decussate*) | pairs, each pair a quarter turn on | Norway maple is opposite [R: [Acer platanoides](https://en.wikipedia.org/wiki/Acer_platanoides)] | 180° in the pair, 90° to the next |
| In bundles | two needles from one sheath | Scots pine [R: [Pinus sylvestris](https://en.wikipedia.org/wiki/Pinus_sylvestris)] | |

**The fractions are weaker than they look.** Okabe says the fraction is not a fixed character of a species: one plant changes from one to another, and the tables go back to the nineteenth century [R]. Beech is given as 1/3 there and on Wikipedia [R: [Phyllotaxis](https://en.wikipedia.org/wiki/Phyllotaxis)]. So: alternate against opposite is a sure sign and must be right; 2/5 against 3/8 can be seen by nobody, and one angle, 137.5°, does for upright spiral shoots [D]. On level and hanging side twigs the leaves go left and right in one plane, whatever the table says of the species [D, from the rule for level axes]: a beech spray built as a spiral is wrong.

**Size and count.** Leaf area over ground area (LAI) runs from 0 to over 10, the top being dense conifer forest [R: [Leaf area index](https://en.wikipedia.org/wiki/Leaf_area_index)]; light falls off exponentially with it [R: same page, marked there as in need of a source]. That tells how many leaves a crown needs: `count = LAI x crown shadow / area of one leaf` [D]. With LAI 4 [H] and leaves of 11 by 7.5 cm (about 0.6 of the rectangle, 50 cm²) an oak 12 m wide has 113 m² x 4 / 0.005 m² = about 90,000 leaves, and one 20 m wide about 250,000. A model with fewer must make each larger by the root of the ratio, or it is a thin crown: with 10,000 leaves on the smaller tree each would be 3 times too long, on the larger 5 times, and that shows. This is the real reason why low-count trees look like toys [D].

## 4. Why an oak reads as an oak

Heights and leaves are [R] from the species' page. The last two columns turn the words into numbers and are [H].

| Species | Height, trunk | What the page says of the form | Leaf | Way of growing | Crown to try |
|---|---|---|---|---|---|
| [English oak](https://en.wikipedia.org/wiki/Quercus_robur) | to 20 m, girth to 4 m (1.3 m thick [D]) | "spreading and unevenly domed", "massive lower branches", a stout trunk | 10-12 x 7-8 cm, 3-6 rounded lobes each side, stalk 2-3 mm, alternate | limbs fill | as wide as high, first limb low, crooked |
| [Beech](https://en.wikipedia.org/wiki/Fagus_sylvatica), in the open | typically 20 m, to 1.5 m | "more massive with a broader crown and stouter trunk", low branches; smooth silver-grey bark | 5-10 x 3-7 cm, plain edge, alternate | limbs fill | broad egg, limbs rise, dense and fine |
| Beech, in a wood | over 30 m | "branches being high up on the trunk" | the same | limbs fill, high only | narrow, on a long clean trunk |
| [Norway maple](https://en.wikipedia.org/wiki/Acer_platanoides) | 20-30 m, to 1.5 m | "broad, rounded crown" | 7-14 x 8-25 cm, five lobes, stalk 8-20 cm, **opposite** | limbs fill | round and even |
| [Japanese cherry](https://en.wikipedia.org/wiki/Prunus_serrulata) | 8-12 m | "short single trunk", dense crown; bark with level bands | 5-13 x 2.5-6.5 cm, alternate; flowers in clusters of 2-5, five petals | limbs fill | low vase, wider than high |
| [Scots pine](https://en.wikipedia.org/wiki/Pinus_sylvestris) | to 35 m, 1 m | "long, bare and straight trunk topped by a rounded or flat-topped mass"; bark orange-red high up | needles 2.5-5 cm in pairs, blue-green | limbs fill, high only | crown in the top third, flat, in separate clumps |
| [Silver birch](https://en.wikipedia.org/wiki/Betula_pendula) | 15-25 m, under 0.4 m | slender trunk, twigs "slender and often pendulous"; white bark, dark and rugged at the foot of old trees | 3-7 cm, triangular, alternate | one leader | narrow and airy; branches rise, twigs hang |
| [Lombardy poplar](https://en.wikipedia.org/wiki/Populus_nigra) | 20-30 m (the species) | *fastigiate*: branches "more or less parallel to the main stem", very narrow | 5-8 x 6-8 cm, diamond to triangle | one leader | a column, a sixth as wide as high, leafy to the foot |
| [Weeping willow](https://en.wikipedia.org/wiki/Salix_babylonica) | 20-25 m | branches and twigs "strongly pendulous" (the cultivar 'Pendula'; sizes are the species') | 4-16 x 0.5-2 cm, alternate | limbs fill, then hanging twigs as a separate pass | a dome with curtains to the ground |
| [Norway spruce](https://en.wikipedia.org/wiki/Picea_abies) | 35-55 m, 1-1.5 m | branchlets "typically hang downwards" | needles 1.5-2.5 cm; all round the shoot [H] | one leader, in tiers | a cone; lower branches droop and lift at the tip |
| [Coconut palm](https://en.wikipedia.org/wiki/Cocos_nucifera) | to 30 m | no branches; smooth trunk, old leaves fall cleanly | fronds 4-6 m, leaflets 60-90 cm | none | a curved stem and one head of fronds in a golden spiral |

Five signs, in the order in which they are seen at the size of a thumbnail [H]: height against width; where the crown starts; its widest level; whether the edge is closed, clumped or hanging; whether the trunk can be followed to the top.

## 5. Flowers and small plants

**The golden angle.** Vogel's rule for a flat head: `angle = n x 137.5°, radius = c x sqrt(n)` [R: [ABOP chapter 4](https://www.algorithmicbotany.org/papers/abop/abop-ch4.pdf)]. The same page shows heads at 137.3° and 137.6° falling apart into spokes: the angle must be right to a tenth of a degree. On a stem or a cone the turn is constant and the height rises by a fixed step; the turn need not be so exact there (a pineapple has 138.1°, a spruce cone may lie between 135.9° and 138.1°) [R]. A daisy's disc shows 21 and 34 spirals [R], sunflowers typically 34 and 55 [R: [Helianthus annuus](https://en.wikipedia.org/wiki/Helianthus_annuus)].

**Petals are usually not on that spiral.** They stand in rings, most often of five or three; four or two are "not uncommon" [R: [Merosity](https://en.wikipedia.org/wiki/Merosity)]. So `petals at the golden angle`, as the issue asks for, holds for the florets of a daisy head and for a leafy stem, and is wrong for a tulip or a poppy [D].

| Plant | Height | Head | Parts | Leaves |
|---|---|---|---|---|
| [Lawn daisy](https://en.wikipedia.org/wiki/Bellis_perennis) | stalk 2-10 cm, leafless | 2-3 cm | many white rays, yellow disc, two rows of green bracts | flat rosette, spoon-shaped, 2-5 cm |
| [Ox-eye daisy](https://en.wikipedia.org/wiki/Leucanthemum_vulgare) | to 80 cm | 2-7.5 cm | 15-40 white rays of 1-2 cm | largest at the foot, smaller up the stem |
| [Sunflower](https://en.wikipedia.org/wiki/Helianthus_annuus) | about 3 m | 7.5-12.5 cm | rays round spiral florets | mostly alternate, heart-shaped, largest low |
| [Tulip](https://en.wikipedia.org/wiki/Tulip) | garden kinds 15-75 cm | cup or star, mostly 6-8 cm | six nearly equal tepals in **two rings of three** | 2-6, 10-25 cm, strap-shaped, alternate, bluish, smaller upward |
| [Common poppy](https://en.wikipedia.org/wiki/Papaver_rhoeas) | to 70 cm | 5-10 cm | four red petals that overlap, often a black spot at the base; one flower to a stem, hairs at right angles to it | |

**Ground cover**

| Plant | What to build |
|---|---|
| Grass [R: [Poaceae](https://en.wikipedia.org/wiki/Poaceae), [Poa pratensis](https://en.wikipedia.org/wiki/Poa_pratensis)] | Leaves in two ranks, growing from the base; new shoots (*tillers*) from the foot make a tuft in some, such as [ryegrass](https://en.wikipedia.org/wiki/Lolium_perenne); meadow grass creeps and makes a mat. Its blade is to 20 cm long, **3-5 mm wide**, with a boat-shaped tip, on a plant of 30-70 cm. A blade is thus 40 to 70 times as long as wide [D] |
| White clover [R: [Trifolium repens](https://en.wikipedia.org/wiki/Trifolium_repens)] | Three leaflets on a long stalk, with light or dark marks; heads 1.5-2 cm on 7 cm stalks; creeping mats |
| Ivy [R: [Hedera helix](https://en.wikipedia.org/wiki/Hedera_helix)] | Alternate leaves, 5-10 cm, stalk 1.5-2 cm. Creeping and climbing shoots carry five-lobed leaves; plain leaves belong to flowering shoots in the sun |
| Haircap moss [R: [Polytrichum commune](https://en.wikipedia.org/wiki/Polytrichum_commune)] | Unbranched stems of 5-10 cm in tufts, leaves 6-8 mm, bent back when wet and upright when dry; all round the stem [H] |

## 6. Wind

- The natural sway of a tree goes with `trunk diameter / height²`: well for conifers and trees in the open, poorly for forest broadleaves [R: [Jackson et al. 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC6597771/)]. **Tall trees are slow, small ones quick** [D]. One simulated sycamore sways at 0.26 Hz, about 4 s a sway [R]; its size is not given beside the figure.
- Tall and slender trees swing more like one pendulum. Broadleaved trees may have more than one rhythm at once [R]; height and trunk explain only 26 % of how far one rhythm rules.
- Damping: 8.6 ± 2.2 % in leaf, 3.9 ± 1.3 % bare, on four trees [R]. A push dies to a twentieth in about 5 swings in leaf and 12 bare [D].
- **A bare tree swings about 1.18 times as fast as the same tree in leaf** (1.18 ± 0.12) [R, results]. The discussion words this the wrong way round ("leaves caused an 18% increase"), and the summary says that leaves lower the damping while the measurements above say that they double it. The measurements are used here, not the wording.
- For a loop [D]: three layers (trunk, limb, leaf), each a whole number of swings in the loop, limbs out of step with each other. Amounts and the leaf's rate are [H].

## 7. What this means for the builders

1. Two ways of growing, `fill` (space colonisation in a crown volume, with a pull up or down that is slight; hanging twigs are added afterwards) and `leader` (a stem with side branches by rule), a palm apart. One skeleton format for all three.
2. Thickness from the tips down with one exponent, 2 to 2.3, then scaled so the trunk has its real diameter, with the last lengths tapered to a twig. A check holds every child under its parent, measured on the mesh.
3. Leaf count from leaf area and crown width; a smaller count makes larger leaves, and the builder says how much too large.
4. Alternate, opposite or bundle by species; in two ranks and flat on level and hanging twigs.
5. Rings for petals, the golden angle for florets and for spiral stems.
6. Every plant in metres at the size in the tables.
7. The test for a species is its outline: a set of numbers on the picture (height to width, start of the crown, widest level, share of sky seen through it), and eyes.

## 8. What was measured afterwards, in Blender

- **Leaves.** 90,000 leaves as instances build in under a second and render at 400 pixels and 16 samples in 5 s with 0.6 GB, on 5.0.1 and 5.3.1 alike (4 processor cores). The real number of leaves is the default.
- **Limbs.** One pass of space colonisation lets all limbs leave one spot, like a broom. Two passes, first toward the middles of the clumps, give the heavy, separate limbs of an oak.
- **LAI.** With 4 the crowns looked thin from the side. 4 to 7 reads as summer for broad crowns; a poplar needs 24, because its shadow is tiny for its height, and a spruce 9.
- **Sky through a crown**, seen level from the side, three seeds of each species: 4 to 10 % for most, up to 15 % for a pine, 13 to 18 % for a birch and about 24 % for a palm. Woodland forms were first grown with the leaves of open trees and showed 20 %; they now have more and show 7 to 17 %.
- **The golden angle.** Among 480 florets, neighbours are 0.94 of an even spacing apart at 137.508 degrees, 0.67 at 137.3 and 0.63 at 137.6. At 137.4 the measure still calls it even: a head needs the exact angle, and the check only finds what is clearly off.
- **The tutorials on the issue.** Six branches to a whorl was kept for the spruce. Fifteen blades to a clump looked thin; 22 to 26 are used, and four or five variants. The bark settings (scale 4, detail 15, roughness 0.6) were not used: each bark is built from its own pattern, stretched along the trunk.
- Still by eye only: every angle, the crown shapes and the amounts of wind.

## Not covered

Bark by species beyond its colour, roots, buds, autumn colour, fruit, shrubs, ferns, water plants, cacti. Rocks, terrain, snow and wet ground wait for their own note.
