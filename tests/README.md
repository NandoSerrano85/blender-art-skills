# What the tests prove, and what they do not

How to run them is in the main README. This page says how far to trust a green run.

## A failure and a number are different things

- **A failing case is a hard invariant.** Something is broken: a check stayed silent on a fault it claims to catch, a builder left a hole, a document names a function that is gone, a download landed outside its folder. These do not depend on the machine. Every one is asserted with `expect`, and the run exits 1.
- **A number on the scorecard is advisory.** It says how good, not whether. It never fails a run. It is compared with `tests/baseline.json`, and a move of more than 10 % is printed as better, worse or moved. Read it before accepting a new baseline; `--accept` refuses a run with failures.

A few cases hold a **floor** under an advisory number so that it cannot collapse unnoticed (camera centring). The floors are set well below today's values on purpose; they are named in the table below.

## Skips

A skipped case proved nothing. There are two kinds, and the scorecard lists each with its reason.

| Reason starts with | Meaning | With `--strict` |
|---|---|---|
| `needs ...` | This machine lacks a tool: a graphics context for Eevee, Pillow, the glTF exporter, Python 3.10, node with the Khronos glTF validator | The run fails |
| anything else | The case does not apply to this Blender version. No case has such a reason today | Never a failure |

CI runs with `--strict` on every supported Blender, so a case cannot quietly stop running there. The suite is spread over seven jobs for each version (`--share 1/7`, whole files) and the planted faults over eight, because it takes 90 to 190 minutes in all, one machine can be twice as slow as the next, and a job may take 60. Each test file says near its top about how many seconds it takes (`SECONDS = 120`); a run prints the real times, so correct the line when they differ much. A static test holds that the shares in the workflow make up the whole.

## Which numbers depend on the machine

The baseline was accepted on Linux, Blender 5.3.1, Eevee through a software Vulkan driver. Runs elsewhere, against that same baseline:

| Where | Result | Numbers that moved more than 10 % |
|---|---|---|
| macOS, Blender 5.3.1 program, Eevee on the graphics card (Metal) | all pass, 2 skipped (no Pillow) | none |
| Linux, Blender 5.2.6 LTS and 5.1.2, Eevee through a software Vulkan driver | all pass, none skipped | not compared |
| Linux, Blender 5.0.1 (the oldest supported), Eevee through a software Vulkan driver | all pass, none skipped | `Eevee against Cycles: difference in tone` 0.084 against 0.116 |
| Linux, Blender 5.0.1, another machine's software Vulkan driver (an independent review's run) | all pass, 8 skipped: "Eevee cannot draw on this machine" | not compared |
| CI, Blender 5.3.1, Eevee through software OpenGL | see the pull request's checks | |

Whether Eevee can draw without a graphics card depends on the driver build, not on the skills: on one machine Blender 5.0.1 drew through lavapipe (Mesa's software Vulkan) and on another it could not, while 5.3.1 drew on both; CI installs no Vulkan driver and both versions draw through Mesa's software OpenGL. If a run reports "Eevee cannot draw on this machine", the eight Eevee cases are skipped (and `--strict` then fails): try the other software driver before looking for a fault in the scripts.

Blender 4.5 LTS was supported and tested until 26 December 2026; the last suite to run on it (239 cases, the commit that rebuilt the body) passed. Two things the first strict runs with Eevee on both versions found, which no earlier run could have:

- **A check was weaker on Blender 4.5.** `cel_check.tones` took the bands of a soft gradient for flat tones, because Blender 4.5's Eevee dithers less. It reported 8 % of a softly shaded ball as "in between" on 4.5 and 19 % on 5.3, around a line of 15 %. A colour with a neighbour of comparable size within 8 levels now counts as in between (52 % and 49 %), and a test that paints its own pictures holds it on every machine.
- **A driver, not the skills, can stop a run.** Blender 5.3 on the CI runner's stock software Vulkan driver (lavapipe, Mesa 26.2.4 with LLVM 22) stops with a segmentation fault inside the driver's compiled shader code on one Eevee render with three area lights. The same render passes through OpenGL on that machine, through another build of the same driver, and on Metal. CI therefore installs no Vulkan driver. If a file "stopped without a result (exit -11)" on your machine, try another driver before suspecting the scene.

The numbers most likely to move, because a renderer makes them:

| Number | Made by | Why it could move |
|---|---|---|
| `Eevee against Cycles: difference in tone` | both renderers | Eevee's light model changed between 5.0 and 5.3 (5.0 measures what 4.5 did): seen to move |
| `flat colour: largest error`, `toon ball: share that is neither tone`, `soft ball: share between the tones`, `ink: widest error` | Eevee | anti-aliasing and dithering differ by version and driver |
| `<setup>: brightest tone on a grey ball`, `material sheet: brightness` | Cycles at low samples | noise; a new default view transform |
| `bake: normal map blue`, `bake: black share of the colour map` | Cycles bake | margin and sampling defaults |
| `glTF export: file size` | the exporter add-on | changes with the add-on's version |

Geometry numbers (triangles, weights, bend tests, UV stretch, foot drift) come from arithmetic on meshes and bones and should be the same everywhere.

## Where the thresholds come from

A check reports a fault when a measure crosses a line. Some lines are published; many are this repository's own choice, set by trying them on the kit's models and on deliberately broken ones. Treat the second kind as defaults to tune, not as standards.

| Check | Line | Source |
|---|---|---|
| `face_map.check`: a drawn shape against the picture; spots with two answers; the side of the face against the normals under a level sun | over 2 % of the face; over 0.2 %; over 25 % of the band where the map hands over | House: sound kit heads reach under 1 %, 0, and 3 % at most |
| `face_map`: share of the face that flips with the sun (tests, not checks) | in 2 degrees: under 22 % anywhere on the sphere, and from 50 to 79 up in half degrees on the standard head; in .1 degree under 4 %; in .02 degrees of a high sun behind under 2 % | House: measured 16 %, 20 %, 3.5 % and 0.4 %; a game day of 20 minutes turns the sun 2 degrees in about 7 s |
| `face_map`: nose and lip at noon, at every height of the sun (test) | nose at most .095 wide and .044 high, lip .064 by .032, in head heights | House: the nose measures .093 where the bar of the bridge still holds on to it, over its .055 while it stands alone |
| `cel_check.check`: a shade that is grey; white above the cap | saturation under 0.06, or under half the paint's where that is over 0.25; paint of saturation under 0.12 over `toon.CEILING` (0.97); grey by hand under a paint of saturation under 0.06 is a note | House, by eye on the shades and whites the kit makes |
| `house_check.scale`: a door leaf | under 1.8 m or 0.6 m wide is a must fix; under 1.95 or 0.7, or over 2.5 or 1.25, a should fix | House, round a person of 1.7 m |
| `house_check.scale`: floor to ceiling | under 2.1 m must fix, over 4.5 m should fix | House |
| `house_check.walls`: thickness | under 8 cm | House |
| `house_check.stairs`: rise, going, 2 rises and a going, pitch | must fix over 25 cm rise or under 18 cm going; should fix over 22.2, under 21.8, outside 55 to 70 cm, over 42 degrees | England's private stair, read in search summaries only (`research_notes/Architecture/note.md`); the must fix lines are house values |
| `house_check.texture`: brick, tile and board size | more than 25 % off | House |
| `cel_check.check`: an outline in the mesh against the width asked, once the modifiers have run | under 80 % or over 125 % | House: a sphere of 32 segments under two levels of Subdivision keeps 99 %, a cube keeps 49 % |
| `figure_check.anatomy`: the chest before the middle of the thigh, seen from the side | under 0.008 or over 0.040 of the height, from five heads up | House, round two free anime models (0.014, 0.020) and the kit (0.015 to 0.020); no published number for the outline was found |
| `figure_check.hair_outline`: half width at .9 of the head over that at .7; sharpest turn of the outline from the front within 15 degrees; rise over the crown across the middle half of the head | over 0.90; over 33 degrees; under 0.062 of the head | House: the kit's hair measures at most 0.86, 29 degrees and at least 0.065; boxed hair 1.03 to 1.06 and 51 to 54 degrees, the old flat lid 0.055 at most |
| kit figure: the front seen from the side, mid thigh to navel: how far it falls back going up; the largest change within a twentieth of the height; skin at the groin turned from a light above and in front; turn of the whole side shape between rows at the hip | under 0.0015 and under 0.0135 of the height; under 0.49 of it; under 14 degrees | House: with the trunk's shelf 0.017 and 0.019; skin at the groin 0.453, 0.526 with the ledge left; the side shape turns at most 11, 23 to 26 with a notch left |
| kit figure: weight between the ball of the foot and the heel; knee before the line from hip to ankle; head against the middle of the chest | 0.02 in front of the ball to 0.03 short of the heel; over 0.004; within 0.025 of the height | House; the kit measures 0.0086 to 0.012 for the knee and at most 0.019 for the head |
| kit hair: largest turn of the outline's upper half over 12 degrees of arc, seen from 0 to 180 degrees round | under 21 degrees | House: 25 with the locks' roots standing on the cap, 18 sunk into it |
| kit hair: angle of the outer normals from the shell round the hair, against the bare surface | under 0.8 of the bare | House; `calm=.4` |
| kit hair: gap under the upper layer behind, 5th percentile of its outer face | over .007 of the head, nothing through | House: nearer than that, two tones tear into splinters |
| `rig_check`: bones on one point | more than 4 | Published: the limit of glTF's first weight set and of most game engines |
| `sheet.check`: a point of the patch in the head or on it; floating | under 5 % of the patch's lift off the skin; over 4 times the lift | House: the patch is laid at one lift (.006 of the head's height), and the kit's heads stay between |
| `sheet.check`: a strip wider than a device takes (a note; a should fix) | 4096 pixels; 8192 | Common texture limits of phones |
| `rig_check.check`, rig faults: two bones of a chain rolled against each other; from where it is a bend the other way | over 30 degrees; over 150 | House: the kit's and Rigify's human chains stay under it |
| `rig_check.check`, rig faults: the hinge of a knee off both side axes; of an elbow, with `hand=True` | over 30 degrees; over 35 | House: the kit's knees stay under 9; its elbows stand 38 off, which is said as a note |
| `rig_check.check`, rig faults: a knee or elbow with no bend at rest (a note); the same under IK (a fault) | under 1 degree; under 0.3 | House; Blender's IK solved every tried limb bent by 0.2 degrees and more, and none by 0.05 |
| `rig_check.check`, rig faults: bent backward; bent out to the side | over 2 degrees; over 5 | House |
| `rig_check.check`, rig faults: a joint near the front or back of its limb | under 12 % of the thickness | House: the kit's joints are near the middle |
| `rig_check.check`, rig faults: bone inside the skin; on the skin; inside a closed part | under 60 % of the length; 0.6 % of the size; 11 of 14 rays meet skin | House |
| `rig_check.check`, rig faults: a bone far from an open or thin mesh (a note; a person's bones on a body are not asked this way) | a quarter of the bone's length; thin is twice the volume under 0.8 % of the size times the area | House |
| `rig_check.check`, rig faults: a bone that is not a person's has a part of its own in a mesh (a person's bones are always asked) | holds half or more of 35 % of the points it moves | House: a horse's and a greyhound's tail bones hold 6 and 23 % of the rump's points |
| `rig_check.check`, rig faults: a sided rig that is not read as a person gets a note | from 9 deforming bones; smaller ones only in the printed line | House |
| `rig_check.check`, rig faults: named for one side and sitting on the other; a part hard by its name | 3 % of the height over the middle; smaller than 35 % of the height | House |
| `material_check`: base colour of a non-metal | darker than 30 or brighter than 243 of 255 | Published guidance (Adobe gives 30 to 240, Unity 50 to 243); the outer pair is used |
| `material_check`: base colour of a metal | brightest channel under about 168 of 255 | Published guidance says 180 to 255 (Unity 186); set a little lower to spare dark iron |
| `material_check`: metallic | neither 0 nor 1 outside a mask | Published guidance for metal and roughness workflows |
| `rig_check.motion_notes`: turn between two keys | more than 125 degrees | The hard limit is 180 (the short way round flips); 125 is a house margin |
| `mesh_check.printable`: a wall, not a sharp edge | the two sides lean together by less than 15 degrees; must fix from 4 times wall x wall on | House: roofs, prisms and cones from 28 degrees up are sound and get a note; a fin and a blade of 3 degrees are found |
| `mesh_check.printable`: overhang, wall | 45 degrees; `WALLS`: 1.2 mm for filament, 0.6 for resin, 1.0 for nylon powder, 3.0 for binder jet | Common practice; makers and print services differ by a factor of two |
| `mesh_check.hero`: faces, share of quads | 5,000 to 25,000; under 95 % (down to 85 % when quads cover 97 % of the skin: rounded corners are tiny triangles) | The range asked for, close to what quad generators sell; one published pipeline asks 97 % quads. The 95 is house |
| `mesh_check.hero`: razor edges, painted-on borders | hard edges between flat faces longer than 1.5 times the size of the part in all; half of a border | House: a tip or a fold is shorter, the rim of a raw disc is six times. By length, because a raw box cut into a thousand faces is as raw as one of six |
| `quads.skin`, `compare`: a part not followed; what stands off | further than 1.5 % of the size or a whole quad, must fix from 3 %; over 2 % | House: tried on the five meshes of the research note for issue 23 |
| `quads.skin`: the best try is said to fall short; an opening is closed without asking | over 1 % of the size; up to 3 quads across and under 15 % of the size | House |
| `quads.skin`, `compare`: a thin part came back narrow | under three quarters of its width and 0.8 % of the size narrower; half is a must fix | House: a sword's blade against the fine ear tips of a creature |
| `mesh_check.corners`: a hard turn; one round a thin rim, a note only | from 80 degrees, over 0.3 times the size in length; a strip narrower than 4 % of the size, or than four edges and a quarter of the size | House: a normal map cannot carry a right angle; a garment's hem is meant to be square |
| `mesh_check.topology`: a pole on a crease or a joint; `middle`: open seam | 50 degrees; 1.3 times the distance from the joint to the nearest point; points within 0.6 % of the size of the plane | House |
| `uv_bake.flatness`: a normal map far from flat | over a quarter of it leans more than 30 degrees | House: a skin laid on its sculpt bakes far under it, a cube round a ball far over |
| `quads.fit`: missed, stray, wrong side of a wall | over 2 %, 4 %, 1 % of the points | House |
| `figure_check.face_shade`: a face part changing between lit and shade in one 5 degree step of the sun, beyond what it does without its edited normals | over 10 points; a should fix for `game`, a note with no target | Measured: sound heads, boxes included, reach 8.3 points, a fifth of the front flat gives 12 (`research_notes/Drawn game or film`) |
| `figure_check.face_shade`: normals turned from the surface | over 5 % of the largest piece more than 75 degrees off | Measured: every kit head 0 %, Blender's monkey in a full ball 13 %. The 75 is house |
| `figure_check.mouth_fan`: triangles at one point at the mouth | 15 or more | Measured: sound heads reach 9 triangulated, collapsed or remeshed and 14 under a planar Decimate. That a fan shows is the source's claim, seen in one render |
| `figure_check.pose`: arms under level | must fix over 60 degrees under level, over 10 above it, or across the body; should fix between 10 and 20 (neither T nor A), elbows bent or arms forward by more than 20 | House: VRM asks for a T, Unreal and Mixamo take an A, and none publishes an angle |
| `material_check.hero`: overlap; roughness; picture | over 1 % of the used picture; under 0.02 between low and high tenth, or a fifth of its usual value where that is less (a polished eye); under 2048 | The first and last were asked for; the middle is house |
| `material_check.worst_light`: a single part is asked too | from 20 % of the surface on | House: on a chest baked without light a panel with 7 % of the surface reads 2.2 times, by its stains |
| `uv_bake.baked_light`: light in a colour picture | over 35 % of the differences in brightness and over 1.25 times from side to side | House: the kit's clean materials reach 17 %, sunlit ones 72 to 95 %. Paint that fades from top to bottom is a known false alarm, and light without a direction is mostly missed, so it is never a must fix |
| `uv_bake.bake_set`: rays that find nothing | over 0.5 % (must fix over 10 %) | Measured: of 58 sound parts in the comparison the worst misses 0.18 % |
| `cel_check.hero`: patches of shadow on a face | more than 3 | House: one clean edge gives 2 |
| `rig_check.poses`: volume, stretch, crossed, girth | under 0.85, over 3.5, over 5 %, under 0.75 | House: they part the kit's sound bindings (3.04 with the arms overhead) from a plain one on the light body (4.1 to 5.3) |
| `uv_bake.report`: stretch, squash | above 2 | House |
| `uv_bake.unwrap`, `report`: share of the picture used | scraps join under 35 % (under 50 % with a hundred of them), a note under 35 %, a should fix under 15 % (a note when under a hundred islands already reach across the picture: their shapes are the cause) | The 15 % was asked for (issue 83), the rest is house |
| `uv_bake.report(size=)`: space between islands | under two pixels a should fix, under four a note | Two pixels of margin was asked for (issue 83); a note, because ordinary unwraps come that close |
| `uv_bake.unwrap`: what may join | islands under ten faces, every face within 40 degrees of the way the piece is laid, a rim of 400 edges at most | Ten was asked for (issue 83). House: 40 degrees stretches 1.3 times at most; the rim keeps it quick |
| `pbr.texel_density`: neighbours | more than 2 times apart | House |
| `show_check.turntable`: burnt out, small in the frame, steps | over 2 % of the subject white; under .35 of the frame; a step more than 2 % off | The first is `review.measure`'s line; the others are house |
| `show_check.move`: jolt, jerk, horizon | an end at over 35 % of the fastest speed; third difference over max(.25, 100 / n²) of it; over 0.5 degrees | House, set so that `show.ease` passes and a linear or stitched move does not |
| `show_check.film`: contrast of a title | must fix under 3 to 1, should fix under 4.5 | Published: WCAG 2 contrast ratios; the 5th percentile round the letters is house |
| `show_check.film`: reading time, shot length | 1.5 s or one second for 12 characters; a note under 1 s or over 12 s | House, see `research_notes/Presentation` |
| `rig_check.stress`: volume kept, edge growth, smallest face | under 0.85, over 2.5, under 0.2 | House, from bending the kit's figures and tubes |
| `rig_check.slide`: a planted foot | more than 5 mm a frame | House |
| `motion.check_loop(posed=True)`: jump at the join | over 2 % of what the bone moves in the loop, taken as at least 5 % of the rig's size, or over 1 % of the rig's size | House: the 2 % is the line for curves; the floor keeps a bone that hardly moves from being held to nothing, the ceiling keeps a wide swing from hiding a jump |
| `motion.foot_strip`: a planted foot | within 1 cm of the ground, more than 1 cm from where it first stood, for a figure of 1.7 m; in proportion for others | House: two frames at the limit of `slide` |
| `motion.moments`: a movement turns back | by 5 % of the pose's largest change, or 4 % of the rig's size for the whole; it leaves the ground at 5 % | House; it chooses pictures |
| `motion.moments`: the picture at the join | over 0.5 % of it differs while the skeleton closes; under 0.1 % while it jumps; nothing to see under 8 of 255 levels | House |
| `joints.LIMITS` (`motion.pose`, `joints.check`): how far a joint goes | a note from a third of the way between mean and most, a must fix past the most (the trunk: should fix) | Published: each number and its source in `references/joints.md` of the animation skill; neck and trunk: mean and three standard deviations |
| `joints.check`: a hinge off its axis | more than 15 degrees: should fix; a knee folded 45 to 135 degrees across: must fix | House |
| `fourlegs.notes`: an elbow or knee, a wrist, a hock past straight; elbow against the chest | 5, 28, 10 degrees; .10 of the hip height inside, .35 under | House |
| `fourlegs`: a short trunk; the walk's stride; legs of one side | trunk under .6 of the hip height walks .15 of a cycle apart; stride .9 to 1.7 hip heights, a horse's 1.11 between .98 and 1.2; any crossing in the side view is a should fix | House; the horse's stride is Clayton 1995, seen in a search only |
| `fourlegs.bind`: skin below the elbow and stifle | each point follows the bone it lies along; the blend at a joint reaches the leg's half thickness there to each side, a quarter of the shorter bone at most; the middle of a bone holds .95 or more | House, from the reviewer's rubber-hose greyhound |
| `joints.check` on an animal's leg on toes | past a dog's mean a note, two standard deviations further a must fix | About half of sound dogs pass a mean; means and deviations from one study of 20 dogs (`references/four-legs.md`) |
| `fourlegs.notes`: slide; footfall order; share of stance; a foot under the floor | 1 % of the hip height, 1.5 cm at most, .4 % at least, in one contact; .09 of a cycle; walk under 50 %, trot over 55 %; 2 % | House; the order itself is published (`research_notes/Four legs`) |
| `gait.walk_notes`: stance; both feet down; slide | 55 to 67 % of the cycle, under 16 frames wider by what one frame is worth over a sixteenth; 8 % or more; 2 % of the leg in one stance | House, around published values (60 %; 20 to 24 %) |
| `gait.walk`, `gait.walk_notes`: speed² / (g × leg) | a note from 0.5; over 1 refused, or a should fix | Published: where people begin to run, and where walking ends (source U of `references/joints.md`) |
| `gait.jump_notes`: time in the air; give of the knees; fall on the ground | 1.25 frames from `sqrt(8 h / g)`; 20 degrees; 1.1 g | Physics, and house below the 37 degrees measured in a stiff landing |
| `runs.run`: a limb short of its place, the point of the sword, short legs | over 0.6 % of the height short (1 cm for a person); under 1 % of the height off the ground; thigh and shin under 38 % of the height | House: the kit's default bodies from 5 to 8 heads have 40 % and more and raise none of the three; wide shoulders, thick limbs or wide hips can still leave a hand or foot short, and the note says so |
| `nature_check.branches`: a branch against its parent | over 1.05 times as thick; more than 5 mm outside it | House: no plant has either; the margin is for the corners of a thin tube |
| `nature_check.leaves`: twigs in the air | over 0.2 % of them more than 15 mm off any wood (30 mm in the wind) | House: 40 trees of ten species stay under it |
| `nature_check.habit`: sky through a crown, height | under 2 % or over 18 % (birch 50, palm 45); over 1.25 times the tallest that is published; width to height under 0.6 or over 1.6 of what it was grown at; scaled as an object to under 0.6 or over 1.7, or one way under 0.7 of the other; wider limits under 3 m | House, no source gives it for one tree: eight seeds of most species show 4 to 11 %, pine 3 to 6, birch 13 to 17, palm 22 to 26; under 8 m the limit rises, to 43 % for a sapling; woodland forms 4 to 9 |
| `nature_check.gusts`: one wind | over 40 degrees between two plants, a loop that does not fit in the longest, or a plant without wind beside others that have it | House |
| `nature_check.meadow`: a drawn meadow's surroundings | not Eevee; no sun of 50 or more, or two; a world over 1.6; a view transform other than Standard; over 5 cm of air under a rock | House: the paint turns from shade to light between 1.6 and 2.4 |
| `nature_check.packing`: florets | nearest neighbour under 0.75 of an even spacing | House: 137.508 degrees gives 0.94, 137.3 and 137.6 give 0.67 and 0.63 |
| `nature_check.repeats` | over 5 copies of a tree, 3 the same way round, cover from under 3 tufts | House |
| `nature_check.wind`: the frame after the loop | over 0.05 % of the plant's size away from the first | House: what the wind makes closes to a few thousandths of a millimetre |
| `environment_check.backdrop`: lost in haze | under 8 % of its contrast left, at its best seen point | House: with the default ridges 5000 m of visibility keeps all three, 2000 m loses the third |
| `environment_check.backdrop`: a coarse picture | one of its pixels over 2 pixels of the render | House: soft edges show from about there |
| `environment_check.backdrop`: a picture's light | over 50 degrees from the strongest sun, seen from above; a sun within about 9 degrees of overhead is not judged | House: a side light and a three-quarter light still agree, side and back do not |
| `environment_check.backdrop`: clip end, cut into the land | over 5 % of what the frame shows of it beyond the clip end; land on both sides of a picture's plane within its width, or between the near and far side of a ridge, or both nearer and farther than it | Geometry |
| `environment_check.backdrop`: a range that ends in the frame, a lifted picture | the crest of an end more than 1 % inside the picture; a picture's horizon over 2 degrees from eye level | House: a range made for the camera reaches about 17 degrees past each side |
| `scene.ridges`, `scene.picture`: how far beyond the ground | a fifth of the ground's reach, from 2 to 20 m | House |
| `environment_check.horizon` | any direction just under eye height that runs off the ground into sky | Geometry: the sea's horizon from 1.7 m is 4.7 km away, a modelled ground ends long before |
| `environment_check.footing` | a point of the lowest rim more than 3 % of the height above the ground (at least 1 cm, at most 5 cm); the ground higher than half the thing's height | House: what `scatter` places passes, a piece lifted 10 cm does not |
| `environment_check.repeats`, `unseen` | over 25 % with a twin close by, over 12 copies of one source, over 60 of two; over 60 % of 50 or more copies out of the picture | House |
| `environment_check.budget` | over the faces and instances asked; a note over 50 million | House |
| `environment_check.foreground`, `sizes` | ground cells over 60 px; a figure under 1.5 or over 1.95 m; a pattern under 5 mm or over 5 m | House; 1.7 m is the reference figure of the issue |
| `figure_check.anatomy`: joint heights, limb lengths, joint spacing | outside `ADULT`, from 6.5 heads up (6.4 as measured; the kit's own 6.5-head body is held to them) | Measured: ANSUR II, 4,082 men and 1,986 women, as shares of height; each range holds the men's and the women's mean. Three rows are derived, not measured: shoulder height (the joint taken 0.02 to 0.03 under the acromion), upper arm (acromion to elbow less that drop) and shoulder joints apart (no survey measures it; the range is wide for that reason) |
| `figure_check.anatomy`: breadths and depths | more than a fifth under `GIRTH`, from 5 heads up; no ceiling | The means are measured (ANSUR II); the fifth is house: it lets the kit's slim build pass and stops a stick. Thigh and calf are the thickest of several sections, mean of breadth and depth: the kit's thigh reads 0.101 this way and 0.093 on one section at mid thigh, which is the "20 % under" of the audit |
| `figure_check.anatomy`: any build | forearm over 1.05 of the upper arm; thigh to shin outside 0.75 to 1.3; foot under 0.10 of the height; shoulder joints under 1.3 times the hip joints; heel under 0.012 of the height; calf under 1.1 times the ankle; ribs under 1.15 times as wide as deep | House, set between measured people and the kit's chibi. The last two are what round tubes lack: the kit's bodies measure 1.14 to 1.72 and 1.28 to 1.90, tubes 1.0 |
| `figure_check.anatomy`: side view, from 5 heads up | seat under 0.007 of the height behind the small of the back; chest under 1.02 of the waist's depth | House: the kit's bodies measure 0.020 to 0.024, tubes 0 |
| `figure_check.anatomy`: refusal | a body from the kit whose object was moved, turned or scaled since it was built while its joints were not (any distance over a ten-thousandth of its height); on any other figure, a hip, shoulder, elbow or knee joint outside the skin, or an elbow or knee under 0.15 as far from one side of its limb as from the other; crown under 0.15 of the height above the shoulder joint | House. On a figure that carries no record of where it was built, or when points were moved inside the mesh, a shift under about 3 % of the height is not found and reads as joints slightly off |
| `figure_check.face(table='anime')`: heights, widths and sizes of a drawn face | the ranges in `figure_check.ANIME` | The numbers are anime-pilot's, for two characters from two artists; the room on each side is house. Only when asked for, and a note |
| `figure_check.face(table='anime')`: far eye | under 46 % of its width at 30 degrees | House: `Head()` keeps 67 %, the drawn test head 53 %, the two named heads 53 and 50 %, a round drawn face 40 % (`research_notes/Anime head from cuts`). The limit is provisional: a face reshaped with the view (issue 132) is the cure |
| `figure_check.face(table='anime')`: form between brows and mouth | under 0.5 % of the head's height | House: a slab of exponent 4 has 0.28 %, `Head()` 0.66 %, the drawn test head 1.23 % |
| `toon(normal_map=)`: refusal | a UV coordinate further than 20 from 0 | House: tiled maps stay under it, a map in millimetres runs to 240 |
| `figure_check.through`: garment under the skin | more than 2 % and deeper than 0.5 mm | House |
| `garment.clip_test`: skin showing through | over 0.6 cm² on a figure of 1.7 m (by the square of the height), deeper than 0.4 mm, further than 1 cm from a garment's edge, not inside or pressed against other skin | House: sound clothes on the kit's adult and child read 0; a shirt pulled 30 mm in reads thousands of cm² |
| `mesh_check.contact`: gap that counts as touching | 1 cm | House |
| `cel_check`: outline width; share between tones; bands of a gradient | under 0.6 or over 9 pixels; over 15 %; a neighbour half its size within 8 levels of 255 | House |
| `shot_check.pattern`: which pattern of portrait light | the shadows of nose and cheek on 48 by 48 points of the skin, lit from 30 % of full light; the triangle at least 0.12 by 0.08 face widths; butterfly within 15 degrees of the nose | Teaching pages by photographers, then measured on one dummy head: `research_notes/Portrait and daylight lighting` |
| `shot_check.portrait`: washed out, too near, flat nose | under 2 to 1, nose over 10 % larger than from 6.5 heads away, nose under 10 % of the width of the face; light sent back by the lit side under 0.07; skin under 12 % with no light from behind; other glow that gives over 0.3 watts per square metre is light | House, by eye and on the dummy; the distance rests on a model published in a medical journal |
| `shot_check.check`: air, lamps that show | contrast left at the subject under 5 % must, under 20 % should; under 40 % of the light of a lamp through scattering air; glow over 1.15 counts as a lamp, over 10 as flat white; under 5 % of the light at the subject is "lights nothing"; more than 3 flashes in a second, each a fifth of the best strength | 5 % is the contrast by which meteorology sets its optical range, 3 flashes the limit of WCAG 2.3.1 (its tenth is of what the screen shows, our fifth of what the lamp gives); the rest measured on small scenes, house |
| `shot_check`: leaning walls | over 1.5 degrees between uprights, over 2.5 m high, tilted under 25 degrees; upright edges are 12 % of all edge length or three times the height | House |
| `shot_check`: see-through layers | transparent bounces under twice the layers (note), under the layers (should fix); under the layers where a picture sets the alpha (note) | Measured: twenty clear cards are black at 20, a sixteenth at 24, right at 40 |
| `shot_check`: samples, shadow lights, sun strength | under 16 (128 for a final), more than 6, over 20 | House |
| `export.report`: budgets | web, three, usd: 100,000 triangles, 2,048 px, 10 MB for a prop, 300,000, 2,048 and 30 for a scene; godot, bevy, unity, unreal: 100,000, 4,096 and 50, and 1,500,000, 4,096 and 200 | House, see `research_notes/Export and hand-over`: no program sets these |
| `export.report`: size, scale | a longest side over 100 m for a prop (5 km for a scene) or under 5 mm; a node scale off 1 by 0.001; a measure off the expected one by 1 % | House |
| `test_export.py`: the file rendered beside the scene | mean difference under 0.025 of full range with sun and point lamp, under 0.06 where an area lamp became a spot; brightness within 15 % | House, set above what was measured: 96 x 64, 16 samples, Cycles |
| `review.measure`: burnt out, pure black, tonal range | over 2 %, over 5 %, under 0.45 | House; the review calls them prompts to look, not a score |
| `drawing.overlay`: a width against the drawing | over half a percent of the height (at least two pixels) is a should fix; over 10 % of the drawn width and 1 % of the height a must fix | House: the case it was made from had 13 to 46 % too wide |
| `drawing.overlay`: silhouettes agree | under 90 % | House: the rejected hero of issue 129 agreed 75.0 %; its pictures are not in the repository, so that figure was not repeated |
| `drawing.trace`: a thin upright line; a glow | a few pixels wide for 30 % of the height; over 15 % of the side edges without a step | House, on drawn figures |
| `drawing.trace`: figure against paper; noise | 8 % of full scale, at least 5 times the noise read at the edges | House, on drawn figures with noise, JPEG and gradients |
| `drawing.overlay`: heights not judged; lean | over a fifth of the height is a should fix (`hero.check`); a lean of over 2 % of the height is a should fix, and no side is named | House, on drawn figures |
| `drawing.trace`: a ground too dark | mean of the paper under 0.2 of full scale is a must fix | House: on 8 % grey the drawn figures agreed 90 to 94 % and one width was 48 mm out |
| `tests/run.py`: a number has moved | more than 10 % | House |
| `particle_check.counts`: a piece that is there; covered picture; too few in the picture | 0.35 of a pixel; over 25 %; dust 30, snow and rain 50, leaves 3 | House, set on the builders' own pictures and on broken ones |
| `particle_check.made_out`: pieces lost against what is behind them | under half of the asked pieces change a pixel by over 8 of 255 | House |

Floors held by a test under an advisory number: the subject within 8 % of the centre of the frame. Shoulders and hips used to have floors of their own (0.015 and 0.10 of a face kept); since `bind_auto` blends them wider they are held to the same line as every joint, a fifth.

## Does a test test anything?

`python tests/mutations.py` undoes each fix, one at a time, in a copy of the repository, and expects the test that guards it to fail. It prints how many are listed and how many are caught; all must be. It works on up to four at a time, each in a copy of its own (`-j 1` for one at a time), and writes no compiled Python, because two quick edits of the same length look alike to Python's cache and the second would run the first one's code. The verdict is read from the harness's summary line, not from the last line of output, since Blender's own messages can come out after it. An entry that has not ended after twenty minutes is stopped and counts as not caught: a line undone can make a loop that never ends. What a test started is stopped with it, also when the run itself is stopped. The run ends with the five slowest entries. CI runs the table on Blender 5.3 in five jobs (`--share 1/5` and so on). Add an entry with every fix. New entries go into a file of their own for your piece of work, `tests/faults/<skill>_<topic>.py`, never to the end of the table in `mutations.py`; `tests/faults/harness_fault_files.py` is the example, with the six fields of an entry, and a word, or a phrase in quotes, from the names of your entries (`python tests/mutations.py "fault file"`) runs them, with any other entry that has it. The short folder names (`K`, `RIG`) need no import there; a new skill's short name still goes to the head of `mutations.py`. The run takes the files in the order of their names, and stops at one that does not load or has no `FIXES`, and at two entries of one name. Two branches that are each green can break `main` together without a conflict (one name in two files), so run `python tests/run.py static` on the merged state before a merge.

`python tests/guard_blender4.py` is the one test that runs on Blender 4, on purpose: it starts every script that uses Blender under 4.5 and expects each to stop with the sentence that says which version it needs. CI runs it in a job of its own (`guard`). On Blender 5 that line can never run, so `test_static.py` can only read it.

## Which builds are held to the lines, and which are only tracked

The bend test's lines (a face keeps a fifth, no edge grows 2.5 times) are enforced, with no note allowed, on what the documents promise: the default bodies from 3.5 to 8 heads (ten builds), the lightest light skin, and the subdivided light skin with carried weights from five heads up. Everything else is tracked on the scorecard, where the baseline stops it getting worse by a tenth, some with a looser limit of their own, and is described in the README as holding less well:

| Build | Measured | Limit in the test | On `main` before the rebuild | Why it is not held to the line |
|---|---|---|---|---|
| Limbs a third thicker (`limbs=1.3`) | a face keeps 0.189 | 0.15 | 0.214 | The measured body's thigh is 13 % thicker than the old one's for the same length, so `limbs=1.3` is a thicker leg than it was; a limb half as thick as it is long folds at a full bend whatever the weights |
| Arms built 70 degrees down | an edge grows 3.21 times | must be reported, at the shoulder and nowhere else | 3.69 | The arm is modelled against the side of the body; the A-pose (38 degrees) is the default for this reason |
| Three heads | 0.147; 2.85 | must report a fold | 0.025; 4.71 | A chibi's limbs are nearly as thick as they are long |
| Chibi of 2.5 heads | 0.037 | must report a fold | 0.027 | The same |
| Subdivided light skin bound directly, collarbone | 2.53 at six heads, 2.86 at 7.5 | 2.8 and 3.1 | not measured: `main` has no collarbone | Bound over the lightest skin with `carry_weights` it holds (1.46); the direct numbers stay on the scorecard so that a fix in `bind_auto` shows |

The six-head default itself lost room against `main` (elbows, knees and trunk keep 0.247, was 0.326; creased edges in the fused skin 24, was 16) and is still inside every line. The cause is the same thicker limb.

## Exported files: what is checked, and by what

Four things are asked of a .glb, and each has its own tool.

| Question | Tool | In the suite |
|---|---|---|
| Does the file hold what was meant: skin, clips, shape keys, how each material arrives, lights, required extensions? | `rig_check.gltf_report`, which reads the file itself | Yes |
| Is the file sound glTF 2.0? | The Khronos glTF validator, through `tests/validate_gltf.js`: `npm install --no-save --prefix tests gltf-validator@2.0.0-dev.3.10` | Yes. One case in `test_animation.py` needs it and fails under `--strict` without it; the cel cases use it when it is there |
| How does a web viewer show it? | `node tests/view_gltf.js file.glb 1`: three.js in a headless browser, which prints what each mesh became and saves a picture. `--decoders` sets its Draco and meshopt decoders | Yes: `test_viewers.py`. Needs `three` and Playwright; CI installs both |
| Is the look file enough to draw the look? | `tests/look_three.js`: a shader written from the file's formula draws the `.glb` in three.js, and the picture is held against Blender's render away from its edges | Yes: `test_viewers.py`. Needs `three`, Playwright and Eevee |
| How does a game engine show it? | `tests/look_godot.gd`: Godot 4 imports the file as a game would, prints what each mesh became after the clips ran, and saves a picture when it has a screen | Yes: `test_viewers.py`, facts only (no screen). Needs Godot 4, named by `GODOT` or on the path; CI downloads 4.6 |

One validator warning is allowed: `NODE_SKINNED_MESH_NON_ROOT`, and only at a node of that file that has both a mesh and a skin. Blender writes a skinned mesh as a child of its armature, and every exported rig carries it. The same code at any other place, any other warning, and any error fails the case; a case in `test_animation.py` holds this with a file that carries `UNEXPECTED_PROPERTY`. The validator found one fault the read-back had missed (a picture on a mesh with no UV map is written with texture coordinate set -1), and `gltf_report` now names it.

What the two viewers showed on 28 and 29 December 2026, with files from Blender 5.0.1 and 5.3.1. The rows on materials, parts, shape keys, bones and compressed files are now cases in `test_viewers.py`; the pixel widths and the Subdivision rows were measured by hand:

| | three.js r188 | Godot 4.6 |
|---|---|---|
| Outline put in the mesh by `toon.ink_mesh` | A line, front faces only | A line, back faces culled. On a bent, fattened arm it is 6 pixels wide and the figure 138 across, the same as in Blender's own render at that scale |
| Skin and outline of one mesh | Two mesh objects under one node | One mesh with two surfaces |
| A shape-key clip | Drives both: the loader makes a track for each part | Drives both: the mesh has one value for each shape key |
| A bone clip on a skinned mesh with its outline | Both parts are skinned | The upper bone turns 80 degrees and the outline follows the bend |
| `toon.flat` colour | Unlit material with the colour | Unshaded material with the colour |
| One colour through an Emission node | Lit, a glow on black | Lit, a glow on black |
| Toon material | White glow on black | White glow on black |
| Draco files from Blender 5.0.1 and 5.3.1 | Refused; load whole once a decoder is set | Refused at import: the engine has no decoder |
| meshopt files from Blender 5.3.1 and from gltfpack | Refused; load whole once a decoder is set | Refused at import: the engine has no decoder |
| Cube with Subdivision left as a modifier | | The same bytes as the cube without it; the line is as asked |
| The same with Apply Modifiers | | The subdivided cube with a thinner line |

Not tried: Unity and Unreal.

Compression by Blender 5.3 needs the Blender program: the `bpy` module for 5.3 that these tests run on has no Draco or meshopt library, logs an error and writes the file uncompressed, and Blender 5.0 and 5.1 have no meshopt export. So four files were written once by the full Blender 5.3.1 build from blender.org (29 December 2026) and are kept in `tests/fixtures/blender531_*.glb`: the ball and the rigged arm of `test_viewers.py`, each with Draco and with meshopt. Cases in `test_animation.py` and `test_viewers.py` read them back, validate them, and open them in three.js and Godot. They found one fault: `gltf_report` stopped with an error on a meshopt file, because meshopt compresses the animation keys as well. The two older compression cases in `test_viewers.py` open a Draco file written on the spot, which only Blender 5.0 can do here; they say on the scorecard whether they did (1) or had nothing to open (0).

An .fbx is asked two of these. `rig_check.fbx_report` reads the file with the parser of Blender's own FBX add-on (bones, takes, pictures held inside the file, face sizes, the unit, any scale written on a node), and `test_viewers.py` imports one in Godot 4 and compares where every bone rests with where it stood in Blender, to the millimetre, on a rig set off from the origin. A case in `test_animation.py` writes a branching rig, turned and off the origin, and reads it back into Blender: every bone within a millimetre, for `export_fbx` and for Blender's default export alike. That is why opening the file again in Blender is not used as a proof of scale: it shows the bones, and it shows them right for both.

The add-on's parser is not a public interface. If a later Blender changes its shape, `fbx_report` raises one sentence that says so and names the version, and `export_fbx` still writes the file and hands back its notes with that sentence among them; a fault test stands in a parser of another shape to prove both. CI runs the real parser on 5.0, 5.1, 5.2 and the current release.

There is no FBX validator in the suite. Unreal, Unity and Maya were not run: nothing here says how they read these files, and the docstring of `export_fbx` and the skill page say the same.

The files of `blender-export` are read back by `export.report` (its glTF part is `rig_check.gltf_report`, its FBX part `rig_check.fbx_report`, and a text reader for `.usda`), checked with the Khronos validator, opened in three.js and, for glTF and FBX, imported again by Blender. `test_export_scene.py` measures trees of parents, normals, instances, movement and baking on the file opened again, and cut files. No case of either opens its files in Unity, Unreal or Bevy (one of `test_viewers.py` opens an export in Godot), and `.usda` is read only by the text reader: nothing here opens it with another USD library.

## Findings, exit codes and stamps

Every check answers in findings (`finding.py`, source in blender-art-director, a copy in each skill): text that carries a severity, the fix, the object and the check. A static rule refuses a note added as plain text in any of the eleven modules that report. When a check runs, `finding.about` refuses one, and so does everything that collects findings (`every`, `first`, `write`, `review.sheet`): a plain sentence used to be left out in silence there. The test kit (`harness.watch`) also looks at everything the scripts return while the suite runs, whichever way a list was filled, and fails the case on a plain note or on one that does not name its check. It needs Python 3.12, so it is off on Blender 5.0. The severity of each note is a judgement, not a measurement: must fix where the result is wrong whatever was meant or a later step fails, should fix where it only looks worse or may cause trouble, note where it is right in some work and wrong in other. Because a must fix stops a build, every one is on a list kept by hand, `tests/must_fix.txt`, and names its fix; a static test fails when the scripts and the list disagree. `test_findings.py` holds the sound scenes that once stopped a build (a mirrored shirt, a camera in a room, a landscape, a helper rig) and the faults beside them that must. `motion.check_loop` still answers yes or no and prints its lines without a severity.

Each script that runs as a command is started by `test_findings.py` the way `blender -P` starts it, without its own folder on the path. That is not how the suite imports them, and it is why `material_check.py` and `intake.py` could fail as commands for a while with every test green. The exit codes were also tried by hand in the Blender 5.0.1 and 5.3.1 programs, every command on sound and broken scenes: 1 for a must fix, 0 for none, 2 for a check that crashed or a file that could not be written. A script that cannot even start gives 0 unless Blender is given `--python-exit-code 2`. The stamp and the review sheets were also tried in both programs with a window, on a virtual screen that software draws. No real graphics card, macOS or Windows was tried.

The stamp names the driver once something was drawn, by a window or by an Eevee render; before that it says that it cannot be read. `motion.frames` puts a stamp in every frame, and a contact sheet, or `review.sheet(picture=...)`, passes on the one it finds. For pictures without one the foot says that it speaks of the scene, not of them, and the stamp inside has no `blender` or `engine` of its own: the scene stands apart, under `scene`, so that a script cannot take it for the picture's.

Three limits of what a check can know, and what holds the line instead:

- **A hole in a plain mesh is a note.** The mesh does not say whether it is a broken box or a sleeve. `mesh_check.check(objects, closed=True)`, or `-- --closed` on the command line, says that it is meant to be solid, and a hole is then a must fix.
- **The set of a scene is a guess.** `review.blackout`, `top_with_camera` and the sheet take the set to be what is far larger than the rest and runs along the top or bottom of the frame or down both sides, walls at a side or behind everything, a floor under everything and what lies flat on it; flat pieces of one material that touch are judged as one. The tests hold a floor, a backdrop, a room, a corner seen from outside, planks and a rug; other sets can be missed, and `ground=` says it by hand.
- **A lamp that something hides from the subject is a should fix.** `shot_check` follows straight lines and measures no brightness: a bulb in its shade is hidden too, and lights the room. `review.sheet` renders, so it can measure, and a black picture is a must fix there.
- **A negative scale is a must fix on Blender 5.0 only.** Applying it turns the faces inside out on 5.0.0 and 5.0.1, and does not on 5.1.0, 5.1.2, 5.2.6 and 5.3.1 (measured with `transform_apply` on a cube).

A review sheet got a line at its foot, so it is taller than before. The panels still start at the top left, each `cell` wide: code that cuts them out by position keeps working, code that expects an exact height does not.

## Files that arrive: the fixtures of `test_intake.py`

Three kinds, and who wrote each matters more than what is in it.

- **Written by other programs.** `tests/fixtures/outside/` holds files from Maya, the FBX SDK, 3ds Max, MilkShape 3D, LightWave and MeshLab's library, copied from the test models of the assimp project under its BSD licence; its `README.md` lists each file, where it came from and what it brings. They are not broken on purpose: they are what those programs write. Reading them is what found that a merge by distance removed one side of walls drawn twice, welded parts that only touch, that Recalculate Normals turned a floor over, that a UTF-16 OBJ opens as six faces without area, and that a point cloud lost its points.
- **Written by libraries that are not Blender, broken on purpose.** A USD shed from Pixar's own library and a PLY bracket from trimesh, by `tests/make_intake_outside.py` (plain Python; CI does not run it, the files are kept).
- **Written by Blender, broken on purpose.** `tests/fixtures/intake_*`: OBJ, STL, FBX, glTF and Alembic by Blender 5.3.1 (`tests/make_intake_fixtures.py`, which lists their faults in `FAULTS`), and `intake_old_36.blend` by Blender 3.6.23 (`tests/make_intake_old.py`), which the suite appends with Blender 5 to see what the conversions leave (Auto Smooth as a modifier, bone layers as collections, a "Legacy Slot", converted Principled values: the numbers quoted in the note are measured again by the case on each release).

The files are kept, not rebuilt on each run: rebuild them only to change them, and bring `FAULTS` and the cases along.

What the intake cases still do not cover: files from Houdini, SketchUp, ZBrush, Cinema 4D, a scanner's own software or an AI model generator; binary USD and `.usdz`; Alembic from anything but Blender; a rig or animation in an FBX from Maya or 3ds Max; names in a broken encoding; scans with millions of faces. The picture-size line (64 pixels a metre) is a house value. The agent eval for this work (`evals/blender-modeling/clean-imported-house`) has its two file graders held against a known good result by `test_evals.py`; its two graders that a model judges have not been run.

## One Blender 5 is not another

The skills support Blender 5.0 and later, and the releases differ among themselves. `python tests/version_probe.py` asks a Blender 74 questions about what it has (render settings, nodes, animation, file formats, the node groups it ships, add-ons) and prints the answers; `--json` saves them and `--compare` sets several releases side by side. Run on 29 December 2026 on 5.0.1, 5.1.2, 5.2.6 LTS and 5.3.1, eleven answers differ.

How to read the ranges: **from 5.2** means 5.2.6 and 5.3.1 have it and 5.0.1 and 5.1.2 do not, and it is expected to stay; **5.0 only** means later releases do not have it. Nothing newer than 5.3.1 has been measured, and patch releases other than these four have not been either.

| What | Range |
|---|---|
| An input of a Geometry Nodes modifier is kept at `modifier.properties.inputs.<identifier>.value` | from 5.2 |
| The same input kept at `modifier[identifier]` (from 5.2 a TypeError) | 5.0 and 5.1 only |
| The bundled hair groups' inputs `Resting Surface`, `Hair Surface`, `Attach to Surface`, and `Surface Source`, which must be `Object` for a surface given as an object | from 5.2 |
| The same groups' input `Surface Rest Position` | 5.0 and 5.1 only |
| glTF export with meshopt compression | from 5.2 |
| Thin Wall on the Principled BSDF | from 5.2 |
| AVIF pictures; the Normal Map node's `convention`; the Raycast shader node | from 5.1 |
| Dispersion inputs on the Principled BSDF; `scene.compositor_effects`; the Shadow Raycast node; `Miter Scale` on Curve to Tube | from 5.3 |
| `anim.convert_legacy_action` | 5.0 only |

**What the probe is and is not.** It is 74 questions someone thought to ask, not a difference of two APIs: a default that moved, an operator that now needs another context, or a property nobody asked about will not show in it. What catches those is the suite itself, which runs every function of every skill script on each release in CI; the probe explains a failure there and makes the next release quick to survey.

What holds the skills to this:

- **The suite on every minor release.** CI runs all of it, with `--strict`, on 5.0, 5.1, 5.2 LTS and the current release. A name that a release does not have is an AttributeError in the case that reaches it. This is the authority.
- **Names no Blender 5 has** are listed once, as `GONE` in `tests/version_probe.py`, each with what replaced it. `test_director.py` asks the running Blender whether each one is really gone, so the list cannot go stale on a new release. `test_static.py` reads every script under `skills/` as a syntax tree and fails on any of them. That static rule is an early warning, quicker than the suite and able to see code that no test reaches, and it is not proof. It sees an attribute, a keyword argument or an exact string with a name that is gone everywhere; and `scene.node_tree`, `action.fcurves`, `action.groups` and `bone.layers` where the thing can be seen to be a scene, an action or a bone: by its name, as a member of `bpy.data.scenes`, `actions` or `bones`, as a variable assigned from one in the same function, or as the variable of a loop over them. It does not see such a thing that arrives under another name as an argument, a return value, an element of a list or an attribute of an object, nor a name put together at run time. The docstring of `old_api` has the exact list, and the test holds five such blind spots as cases so that the list stays true.
- **The version-trap rows of the pitfalls pages** that name an API are asked of the running Blender by one case in `test_director.py`, with the range each row states. Rows it does not ask: MPFB as MakeHuman's successor (only that it is not in a stock Blender is checked), and advice about how a picture looks. The Filmic and AgX row carries a measurement from one scene and no more.
- **Node groups through a modifier** go through `build.bundled`, `group_input`, `set_input`, `get_input`, `input_path` and `ignored_inputs`. They take every name an input has had, refuse a name that fits two inputs, a value of the wrong kind and an unknown menu choice (Blender 5.0 stores an object in a material input and any number in a menu; 5.2 takes True for a number), and say which inputs are set and not read. `test_modeling.py` runs them on every release: wrong values, menus, keyframes, a driver, a copy, and the bundled hair group through a save and a reload. No builder in the skills drives a bundled group yet (issues 13 and 15 will); until then these tests are the only use.
- **Anything newer than 5.0** goes behind a check that the thing exists, with a test of the other side. Today: the hair groups' `Surface Source` (`set_input(..., optional=True)`; absent on 5.0 and 5.1) and `ignored_inputs` (answers None before 5.2).
- **Blender 4.5** is not supported, and CI proves the refusal by running it: the `guard` job installs Blender 4.5 as a Python module and starts each of the 25 scripts under it (`tests/guard_blender4.py`), expecting the sentence that names the version needed.

## Scripts that two skills share

Each skill is installed by itself, so a script two skills need sits in both. `tools/package.py` holds the table (`SHARED`): one source skill for each file, and the skills that carry a copy. Edit the source, then `python tools/package.py sync` writes the copies. `python tools/package.py` refuses to build while a copy differs, and `test_static.py` fails on the same table, with a drifted and a missing copy as its own proof.

## What no test here proves

- That an agent does better with the skills than without. `evals/` holds the tasks; `tests/test_evals.py` proves only that each task's check passes the skill's way and fails the plain way. The comparison itself needs model runs: `claude plugin eval .`.
- That an exported piece looks right in every engine. The files are read back and validated in the suite, and were opened by hand in three.js and in Godot 4.6; Unity and Unreal were not run, and a toon look has to be rebuilt in any engine.
- That a render looks good. The checks find faults that can be measured; taste still needs eyes, and the review sheet is the tool for that.
- That the texture sites will answer tomorrow as they did on 25 December 2026. `python skills/blender-textures/scripts/fetch_textures.py check` asks them.
