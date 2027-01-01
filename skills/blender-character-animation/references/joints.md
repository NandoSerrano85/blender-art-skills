# Joints, walk and jump: the numbers and where they come from

`joints.py` and `gait.py` hold these numbers once. Every one marked with a letter was read in the source of that letter at the end of this page; "house" means this repository chose it, and "derived" that it was worked out from a sourced number. What no source was opened for is listed as missing and has no rule.

## How far a joint goes

Degrees, from a person who stands with the arms hanging, palms to the thighs. **Mean** is where `joints.check` and `motion.pose` start to say something (from 2.5 degrees over it), **most** where `pose` refuses. `meant=True` lets a pose through: for a contortionist, a cartoon, a broken arm.

| Joint | Movement | Mean | Most | Source |
|---|---|---|---|---|
| Elbow | bend | 147 | 166 | A |
| Elbow | past straight | 3 | 22 | A |
| Forearm | palm down / palm up | 79 / 88 | 108 / 131 | A |
| Knee | bend | 140 | 164 | A |
| Knee | past straight | 1 | 19 | A |
| Hip | thigh forward / back | 132 / 18 | 159 / 42 | A |
| Ankle | foot up / pointed | 13 / 58 | 48 / 90 | A |
| Shoulder | raise the arm, forward or to the side | 170 | 192 | A, measured forward |
| Neck and head together | bow / tip back | 40 / 60 | 69 / 91 | B; most = mean and three standard deviations, derived |
| Neck and head together | turn / tilt, each way | 80 / 51 | 111 / 82 | C; most derived the same way |
| Trunk against pelvis | turn, each way | 30 | 50 | D; most derived |

The mean is that of women and men of 20 to 44, halved between them; the most is the largest value on anyone of 2 to 69 years in A (674 healthy people). Small children are more mobile than the means.

**Hinges.** Elbow and knee turn about one axis. More than 12 degrees off it (house) is a must fix at the knee. At the elbow it is a should fix: the same pose is honest when the upper arm is first turned about its own length, which `joints.raise_arm(elbow=, turn=)` does.

**Missing, so without a rule:** the arm straight back, across the body and turned about its length; the thigh to the side and turned; wrist, fingers, toes; how far the whole trunk bows and bends to the side (F measured the lower back alone: about 21 degrees each way).

## Joints that move together

| Movement | What happens | Source | In the kit |
|---|---|---|---|
| Arm up | The collarbone lifts 10 degrees by the time the arm is at 117 | G | `raise_arm`: nothing to 30 degrees, then 10 in 87 |
| Arm up | The shoulder blade hardly helps in the first 30 degrees, and gives half of the movement from 90 to 120 | H | The kit has no shoulder blade. Its share is in the upper arm |
| Bow | Lower back and hips share it: the back does more at first, the hips in the middle; on the way up the hips start | I | `bend`: the share in each quarter, feet on the ground, seat back so that the weight stays over the feet |
| Head turned | Half of it happens between the top two bones of the neck | E | `look`: half in the neck bone, half in the head |
| Head bowed, tipped back | The joint under the skull gives 22 % and 41 % | B | `look`: the same shares. Tilt: half, house |

## Blend widths

`bind_auto` softens the weights over a wider band at the hips (1.7 times), the shoulders (1.6) and the neck (1.5), less on short thick limbs, and not at all at elbow, knee and ankle, where a wider band measured worse. Smallest face kept (1 is untouched, the line is 0.2), before and after, Blender 5.0.1:

| Body | Hip | Neck | Collarbone |
|---|---|---|---|
| 8 heads | .33 > .37 | .47 > .47 | .58 > .58 |
| 7.5 heads | .36 > .40 | .35 > .38 | .58 > .59 |
| 6 heads | .32 > .41 | .25 > .50 | .57 > .56 |
| 4.5 heads | .27 > .34 | .61 > .68 | .41 > .43 |
| 3.5 heads | .33 > .33 | .62 > .66 | .24 > .26 |
| 3 heads | .24 > .24 | .56 > .60 | .24 > .29 |
| 2.5 heads | .04 > .10, still folds | .39 > .47 | .33 > .29 |
| 6 heads, thin | .45 > .47 | .48 > .43 | .57 > .58 |
| 6 heads, heavy | .22 > .33 | .46 > .56 | .57 > .56 |
| 7.5 heads, heavy | .19 > .33 | .33 > .35 | .61 > .62 |
| 6 heads, limbs a third thicker | .19 > .30 | .43 > .56 | .38 > .43 |
| 6 heads, arms built 70 degrees down | .33 > .41 | .24 > .50 | .57 > .56 |

The shoulder is shared between collarbone, upper arm and chest: with the arms overhead the worst edge grows 2.6 times instead of 2.9 at 6 heads, 2.3 instead of 2.6 at 7.5. `bind_auto(..., blend={'thigh.L': 2.6})` sets the blend of one bone by hand.

## Walk

One cycle is two steps. 0 is the heel of one foot landing.

| What | Number | Source |
|---|---|---|
| A foot stands | 60 % of the cycle; both stand 10 to 12 % of it, twice; the heel rises at 35 % | K |
| Knee | two bends: about 20 degrees as it takes the weight, 60 to 65 in the swing | K, its curve read off the graph |
| Hips | lowest while both feet are down, highest over the standing leg; 3 to 5 cm in all | K, L |
| Hips | 10 degrees of turn, 6.5 of tilt, 6 cm from side to side, all from end to end | K, M |
| Thigh | 30 ahead, 21 back; the trunk leans 3 ahead | N |
| Rib cage against pelvis | 15.6 degrees from end to end, against the legs | M |
| Arms | 31 degrees of swing and 30 of elbow from end to end, each with the other side's leg | O, P |
| Cycle | 1.45 m in 1.03 s (117 steps a minute), feet 7.6 cm apart, toes out 6.5 degrees | K |

`walk` keeps the knee curve and the feet, and works the height of the hips out of them. Lengths follow the leg, times its square root, as a pendulum (derived). A chibi must lift its large feet higher: its knee bends 100 degrees in the swing, 119 at 2.5 heads.

## Jump and landing

| What | Number | Source |
|---|---|---|
| Time in the air | `sqrt(8 h / g)` for a rise of h: 0.55 s for 37 cm | physics |
| Dip before it | the body sinks 36 cm, the push lasts 0.30 s, the jump is 37 cm high (10 men of 1.81 m) | Q |
| Landing | the knee is bent 15 degrees at the touch, then gives 55 more; 10 and 37 in a stiff landing | R |
| Balance | the centre of mass lies over the feet; the weight of each part of the body | S |

House: the swing of the arms in the jump, how far the trunk leans in the dip, how long dip and rising take, and how the foot rolls.

## Lines of the checks

`walk_notes`: a foot stands 55 to 67 %, both 8 % or more, two bends with the larger over 40 degrees, hips highest between 35 and 85 % of the step, slide under 2 % of the leg in one stance. `jump_notes`: air time within 1.25 frames of gravity, 20 degrees of give. The targets are sourced; the margins are house values. `balance` reports a centre of mass outside the outline of the feet.

## Sources, all opened

- **A** Normal joint range of motion, 674 people: archive.cdc.gov/www_cdc_gov/ncbddd/jointrom/index.html; the largest values: stacks.cdc.gov/view/cdc/153156
- **B** Neck, 122 adults: pmc.ncbi.nlm.nih.gov/articles/PMC9967952 | **C** Neck, 23 athletes: PMC13002324 | **D** Trunk turn, MRI: PMC10904216
- **E** Turn of the top of the neck, a review: PMC11881816 | **F** Side bend of the lower back, 82 people: PMC10867432
- **G** Collarbone, shoulder blade and arm: PMC12222106 | **H** Share of the shoulder blade (abstract): PMC3377910 | **I** Lower back and pelvis in a bow: PMC5639918
- **K** Gait course, University of Oklahoma: ouhsc.edu/bserdac/dthompso/web/gait/terms.htm and the pages of its knmatics folder; knee curve: ouhsc.edu/bserdac/dthompso/web/pk/kneegraf.htm
- **L** Rise and fall of the body: PMC11757870 | **M** Pelvis and trunk, 355 people: PMC6660692 | **N** Hip and lean, 334 older adults: PMC10730124
- **O** Arm swing: PMC12023011 | **P** Elbow in the swing: PMC10277704 | **Q** Jump: PMC11208864 | **R** Landing: PMC4167636 | **S** Weight of the body's parts (de Leva 1996, table 1 of PMC5298648)
