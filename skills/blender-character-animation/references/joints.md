# Joints, walk and jump: the numbers and where they come from

`joints.py` and `gait.py` hold these numbers once. Every one marked with a letter was read in the source of that letter at the end of this page; "house" means this repository chose it, and "derived" that it was worked out from a sourced number. What no source was opened for is listed as missing and has no rule.

## How far a joint goes

Degrees, from a person who stands with the arms hanging, palms to the thighs. From a third of the way between **mean** and **most**, `joints.check` and `motion.pose` say something; past **most**, `pose` refuses. The most is about three standard deviations over the mean, so a third is about one, which one person in six passes (derived). `meant=True` lets a pose through, for a contortionist, a cartoon, a broken arm: on its own frames and up to its own angle. It is kept for the whole joint as it stood at that key, from the key before it to the key after, also when the whole clip is moved in time or plays on a strip that begins late, repeats or runs slower. Keys squeezed or stretched in time by hand, and a clip read back from a file, have to be marked again.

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
| Trunk against pelvis | turn, each way | 30 | 50 | D, measured to the right only; most derived. Said, never refused: D has the rib cage alone |

The mean is that of women and men of 20 to 44, halved between them; the most is the largest value on anyone of 2 to 69 years in A (674 healthy people). Small children are more mobile than the means.

**Hinges.** Elbow and knee turn about one axis. A knee folds away from where the figure faces, or from where its own foot points when the legs are drawn turned out; anything between the two is the same knee. More than 15 degrees off its axis (house) is a should fix, since turning the upper bone about its own length first makes it an honest pose (`joints.raise_arm(elbow=, turn=)`). Only a knee folded across, where no turn of the hip could bring it (45 degrees and more, house), or a hinge folded backward is a must fix.

**The palm** is read off the thumb. On a rig without one its zero is not known, and the forearm is only noted.

**Who is asked.** A rig with upper arms, forearms, thighs and shins on both sides, by the names of this kit, Rigify's or Mixamo's, drawn standing. Up is where its trunk points at rest: the armature's own Z, or, where the trunk follows another axis (bones with Y up in an object that is turned and scaled, as FBX files often arrive), that one. `motion.pose` takes its angles and moves about the same upright axes; on a rig that is not read as a person, about the armature's own. No real Mixamo file was at hand: its layout is emulated, and a rig of this kit was sent through Blender's own FBX exporter and importer. A dinosaur, a horse or a rig drawn leaning is not judged; `joints.check` says so, and `pose` says it once for each rig that has arms and legs. A toe has to hang from the foot and a collarbone to carry the arm, whatever a bone is called.

**Missing, so without a rule:** the collarbone; the arm drawn back, across the body and turned about its length; the thigh to the side and turned; the shin turned about its length; the foot turned or rolled; wrist, fingers, toes; how far the whole trunk bows and bends to the side (F measured the lower back alone: about 21 degrees each way).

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
| Hips | 10 degrees of turn, 6.5 of tilt; 6 cm from side to side, which K gives for the centre of gravity and the kit gives the hips | K, M |
| Thigh | 30 ahead, 21 back; the trunk leans 3 ahead | N |
| Ankle | the foot folds up 9.5 degrees at most, late in the stance (the middle half of 70 people within about 3 either way) | T |
| Trunk | 15.6 degrees of turn from end to end; M does not say against what, and the kit takes it against the pelvis | M |
| Arms | 31 degrees of swing and 30 of elbow from end to end, each with the other side's leg | O, P |
| Cycle | 1.45 m in 1.03 s (117 steps a minute), feet 7.6 cm apart, toes out 6.5 degrees | K |
| Faster | stride and steps a minute grow in the same share, from 98 steps a minute on | V |
| Too fast | speed² / (g × leg) over 1: the body would leave the ground. People run from about 0.5 | U |

`walk` takes the knee curve and the feet, and works the height of the hips out of them. What that leaves, on an adult of 24 frames: in the swing the knee stays within 5 degrees of its curve (6 to 8 at 30 and 60 frames a second, 11 to 15 at 4.5 heads, up to 26 at 12 a second), in the first tenth of the cycle it is up to 10 over it, and the ankle folds 16 degrees where T measured 9.5. The hips stay near their highest for about 5 of the 12 frames of a step; a rounder arc, as animators draw it, was tried and took knee and ankle further from what was measured. Lengths follow the leg, times its square root, as a pendulum (derived). Under 98 steps a minute, where V does not hold, the same share goes on down to half the usual stride, and shorter steps keep that pace (house). A chibi must lift its large feet higher: its knee bends 88 degrees in the swing at 3.5 heads, 113 at 2.5, and its ankle folds up to 25.

## Computed gaits

`motion.gait` (scripts/paces.py) makes one cycle from a small table. A standing foot is placed first, going back at the ground's speed, and the leg is solved to it. In the air the thigh and the knee each run on a curve of their own; near the ground the ankle passes over to the standing leg's position, speed and acceleration. The idea of one table a pace is Andrew DiZenzo's (anime-pilot, MIT); code and numbers are ours. Lengths below are for a hip 0.87 m up; other legs get speed and time by the square root of their length. Angles are the adult's at 24 frames a second.

| What | Walk | Jog | Sprint | Source |
|---|---|---|---|---|
| Speed held, m/s | 1.40 (0.4 to 2.0) | 3.0 (2 to 4.6) | 7.0 (4 to 9) | walk: K; the ranges are house; a refusal names what this figure takes |
| Cycle, s | 1.05 | 0.72 | 0.62 | walk: K; jog: W; sprint: X |
| A foot is down | .60 | .39 | .21 | walk: K; jog: W, .40 at 3 m/s and .38 at 4 and 5; sprint: X gives .235 at 7 m/s, Y .30 with a cycle of 0.545 s |
| Knee at contact / most standing / at toe-off | 10 / 33 / 44 | 19 / 47 / 18 | 29 / 54 / 31 | walk: K, 6 / 20 / 40. jog: 7 / 36 / 12 (Y), 14 / 34 / 13 (Z). sprint: 15 / 32 / 20 at 7 m/s (Y) |
| Knee in the swing | 66 | 96 | 120 | walk: K, 64. jog: Z, 94. sprint: AA, 148 at 9.9 m/s |
| Thigh against the vertical | -19 to 38 | -27 to 44 | -31 to 64 | `gait.walk`: -21 to 28. sprint: AA, -29 to 70. jog: house |
| Hips | 4 cm up and down, 3 cm each way to the side, 5 degrees of drop | lowest over the foot, highest in the air | the same | walk: K, L, M; runs: house |
| Shoulders against hips, each way | 9 degrees | 13 | 18 | house |
| Arms at the shoulder | 10 ahead, 24 back | elbow near 90 | elbow near 95 | walk: O, P; runs: house |

At 60 a second the curves are read more often: the sprint's thigh is -40 to 68 and its knee 128 in the swing, the jog's knee at toe-off 29. The cycle is rounded to an even number of frames, so the adult's sprint lasts 0.58 s at 24 and 0.63 s at 60. For a walk at its own pace `gait.walk` is the closer one to measurement. Two numbers differ from the issue that asked for these paces. It gave a jog .23 of the cycle on the ground and a sprint .165: one author's choice for a drawn run with a long time in the air. Measured runners stand longer (W, X, Y). The sprint's .21 is a choice of the house, shorter than both measurements at 7 m/s, so that the foot lands nearer the hips; `stance=.23` or `.30` asks for theirs. The jog and sprint knees stand some 10 to 25 degrees deeper than measured. The paces are not made to be blended one into another: their stances differ (.60, .39, .21), and half of one and half of the next puts the soles up to 2 cm into the floor.

**Short legs.** Feet that are long for the leg (infant, toddler, chibi) take quicker and shorter steps, land and leave flatter, rise and fall less, sway more, draw the swinging hip up and bend the swinging foot up further than people do, so that the knee stays low and the long foot clears (house). Their jog also ends lower than the table says, where the standing ankle would bend past what one does. They are sound from about 3 heads up. Under that (2.5, 2) a knee pops and a landing snaps at some speeds, and `gait` says so. A chibi's sprint has 8 frames a cycle at 24 a second; use 60 where it is seen up close. A chibi's hands pass through its thighs, 4 to 8 cm, in `gait.walk` too.

**A run in a game** wants 60 frames a second. At 24, `gait` adds keys on half frames so that a sprinting foot sags only about 2 to 6 mm into the floor inside Blender, but an exported .glb or .fbx keeps whole frames only: there the adult's sprint sinks 16 mm. `gait` says this. `on_twos` on a figure that travels slides the standing foot by what it covers in the held frames.

**What `gait_notes` measures** on the foot's bones and the kit's sole, not the skin (a skinned heel rolls 4 to 8 mm more as it lands): slide (line .012 of the leg in a frame, .02 in a contact), sole under the floor (.012) and over it (.02), and the change of the ankle's speed across a landing (.8 of the speed of travel; under 14 frames a cycle only noted). That last line is wide: a landing that stops dead is about 1, so a small snap passes. It does not look at arms, head or trunk.

## Jump and landing

| What | Number | Source |
|---|---|---|
| Time in the air | `sqrt(8 h / g)` for a rise of h: 0.55 s for 37 cm | physics |
| Dip before it | the body sinks 36 cm, the push lasts 0.30 s, the jump is 37 cm high (10 men of 1.81 m; the kit scales it to the figure: at 1.7 m it sinks 34 cm and jumps 35) | Q |
| Let go | the force on the ground falls to 43 % of the weight, so the body falls at 0.57 g and never faster | Q |
| Landing | the knee is bent 15 degrees at the touch, then gives 55 more; 10 and 37 in a stiff landing | R |
| Balance | the centre of mass lies over the feet; the weight of each part of the body | S |

The feet leave and land on whole frames, and the height is set to fit: `jump` returns it. House: the swing of the arms in the jump, how far the trunk leans in the dip, heels that lift so that the ankle folds 24 degrees at most, how long dip and rising take, and when the foot rolls: the heels come up over the last three frames before take-off, 35 degrees at the end, and the toes touch before the heels.

## Lines of the checks

`walk_notes`: a foot stands 55 to 67 %, both 8 % or more, two bends with the larger over 40 degrees, hips highest between 35 and 85 % of the step, slide under 2 % of the leg in one stance, speed² / (g × leg) under 1, and a note from 0.5. A cycle of under 16 frames may stand longer or shorter by what one frame is worth, and under 12 `walk` says that they are too few. A figure that is moved through the room walks on ground that stands still. Several cycles are judged one by one; a foot has landed when it was up for two fifths of its longest swing. `jump_notes`: air time within 1.25 frames of gravity, 20 degrees of give, no fall over 1.1 g on the ground. The targets are sourced; the margins are house values. `balance` reports a centre of mass outside the outline of what touches the ground: feet, and any other part of the skin that is as low. A skeleton without a skin that is not on its feet gets no verdict.

## Sources, all opened

- **A** Normal joint range of motion, 674 people: archive.cdc.gov/www_cdc_gov/ncbddd/jointrom/index.html; the largest values: stacks.cdc.gov/view/cdc/153156
- **B** Neck, 122 adults: pmc.ncbi.nlm.nih.gov/articles/PMC9967952 | **C** Neck, 23 athletes: PMC13002324, a narrow sample: young, 103 kg and 184 cm on average, so older or smaller people may differ | **D** Trunk turn, MRI: PMC10904216
- **E** Turn of the top of the neck, a review: PMC11881816 | **F** Side bend of the lower back, 82 people: PMC10867432
- **G** Collarbone, shoulder blade and arm: PMC12222106 | **H** Share of the shoulder blade (abstract): PMC3377910 | **I** Lower back and pelvis in a bow: PMC5639918
- **K** Gait course, University of Oklahoma: ouhsc.edu/bserdac/dthompso/web/gait/terms.htm and the pages of its knmatics folder; knee curve: ouhsc.edu/bserdac/dthompso/web/pk/kneegraf.htm
- **L** Rise and fall of the body: PMC11757870 | **M** Pelvis and trunk, 355 people: PMC6660692 | **N** Hip and lean, 334 older adults: PMC10730124
- **O** Arm swing: PMC12023011 | **P** Elbow in the swing: PMC10277704 | **Q** Jump: PMC11208864 | **R** Landing: PMC4167636 | **S** Weight of the body's parts (de Leva 1996, table 1 of PMC5298648)
- **T** Ankle in the walk, 70 people: PMC11296718 | **U** Where walking ends: PMC1617162 | **V** Stride against steps a minute: PMC5430280
- **W** Running at 2 to 5 m/s, times of stride, stance and flight (Hamner and Delp 2013, table 1): PMC3979434 | **X** Contact and flight times of fast runners (Burns and others 2021, table 2): PMC8131362; its trend carried from 14 km/h to 7 m/s gives .235 and 0.62 s
- **Y** Knee at contact, in stance and at toe-off, time on the ground and steps a second, 3 to 8.5 m/s, 18 men on a treadmill: PMC12014234 | **Z** Joint angles at about 3.6 m/s, 22 runners: PMC12488529 | **AA** Sprinting at 9.9 m/s, 79 men: PMC7739839
