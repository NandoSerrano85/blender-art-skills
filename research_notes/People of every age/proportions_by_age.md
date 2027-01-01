# Proportions of people by age

Research note for issue 21, phase 1. No builder and no skill file is changed by it. All lengths are shares of standing height (**H**) unless said otherwise. Boys and girls, or men and women, are written `male / female`. The figures are meant for plain clothed mannequins.

## Read this first

- **Well supported:** leg and sitting height from 2 to 18 years (a US national survey, one cross-check from Iran and one from China); height loss and rounding of the back in old age; adult values (from the anatomy notes of issue 6).
- **Weak:** head height between birth and adulthood. No page that could be opened here measures it for children of 1 to 10 years and says how. It is the most important number for a child figure, and what stands in its place below is a bracket calculated from two other measures.
- **Weak:** shoulder and hip breadth of children (one or two regional samples each, and they do not agree for shoulders).
- **Weak:** the eye line of children (one regional study, calculated from two means).
- **Not found:** anything separate for middle-aged proportions; body breadths of old people.
- **For `figure_check`:** no age limit can be built from these numbers yet (section 4 shows why, one by one). The presets can be.
- The largest survey sites are refused by this session's network (see "What could not be opened"), so several rows have one source where two were asked for.

**Marks used in the tables.** **M** measured and copied from the page. **C** calculated here from measured values (`ratios.py`). **R** stated by a review, with no sample of its own. **A** artist's rule. **O** observation from pictures. **P** my proposal, not a finding. The number in brackets is the source.

## 1. Ratios by age

### 1a. Head and limbs

| Age | Head height / H (heads tall) | Leg (H less sitting height: from the seat surface, **not** the hip joint) | Sitting height | Trunk with neck (sitting less head) | Arm |
|---|---|---|---|---|---|
| Infant, newborn | .25 (4) R[2,3] | .30 C from R[3] | .70 R[3] | .45 C | upper arm .17 / .16 C, rough[11] |
| Toddler, 2 y | .21–.23 / .20–.22 (4.3–4.8 / 4.5–4.9) C[7] | **.418 / .421** C[5] | .582 / .579 C[5]; 3 y .57 R[3] | – | – |
| Young child, 5 y | .18–.20 / .17–.19 (5.1–5.6 / 5.4–5.8) C[7] | **.458 / .460** C[5] | .542 / .540 C[5] | – | span .99 / .99 at 5.6 y C[10] |
| Older child, 8–9 y | .16–.17 / .15–.16 (5.9–6.3 / 6.1–6.5, age 8) C[7] | **.479 / .479** C[5] | .521 / .521 C[5]; 8.7 / 9.0 y Iran .519 / .538, 9 y China .545 / .546 C[8,9] | – | upper arm at 8 y .198 / .206 C[8] |
| Older child, 11–12 y | at 11.7 y .139 / .132 (7.2 / 7.5) C[6], definition not stated | .485 / .480 (11 y) C[5] | .515 / .520 C[5] | .379 / .385 C[6] | upper arm .203 / .208 C[8] |
| Teenager, 14–18 y | .128 / .125 (7.8 / 8.0; boys at 14.8, girls at 18.3) C[6], same doubt | .484 / .474 (15 y), .478 / .469 (18 y) C[5] | .516 / .526 (15 y) C[5] | .382 / .399 C[6] | upper arm at 14 y .207 / .209 C[8] |
| Adult | .143 to .125 (7 to 8) R[3,2] | crotch height .482 / .480 M[1]; by sitting height, at 18: .478 / .469 C[5] | about .52 C (1 less crotch) | about .39 C | upper arm .191 / .191, forearm .153 / .148, hand .110 / .111, span 1.033 / 1.019 M[1] |
| Middle age | no separate figure found | | | | |
| Elder | no separate figure found (height falls, table 1d) | | | | |

Notes on the rows:

- **Spread of the leg share.** [9] gives sitting height over leg length with its SD at each age; turned into the leg share (C) that is an SD of .012 to .019 at 6 to 11 years. [5] gives SDs of leg length in centimetres only, which mix tall with short children and do not give the spread of the share. Nothing opened gives it under 6 years. The adult spreads are in the anatomy notes [1]. The twins' sitting heights [6] have SDs of 3.3 to 4.5 cm.
- **The head bracket (C[7]).** [7] gives height, head girth and face width as a percentage of each child's value at 18. If head height grew like head girth, heads tall = 7.5 × height % / girth %; if it grew like face width, 7.5 × height % / width %. The true value is taken to lie between. Two assumptions: 7.5 heads at 18, and that head height grows no slower than the girth and no faster than the face width. Neither is proven. Tried at birth (length 20 inches and head girth 13.5 inches [3], against the adult height and girth of [7]) the girth end gives about 3.6 heads where the reviews say 4, so treat the young end as uncertain by several tenths of a head.
- **A second way, by parts (C).** The same children's face length, nose root to chin, is in [22]. Taking it as measured, growing the rest of the head like the girth, and assuming an adult face of 11.3 to 12.3 / 10.7 to 11.3 cm (my range) gives 4.3–4.5 / 4.5–4.6 heads at 1, 4.6–4.8 / 4.8–4.9 at 2, 5.3–5.6 / 5.6–5.8 at 5 and 6.0–6.3 / 6.3–6.4 at 8. That is the high end of the bracket and a little above it at 1: the face grows more in length than in width, so the young values of the bracket are more likely low than high.
- **The assumption of 7.5 heads at 18 carries a lot.** With 7 or 8 instead:

  | Age | 7 heads at 18 | 7.5 | 8 |
  |---|---|---|---|
  | 2 | 4.0–4.4 / 4.2–4.6 | 4.3–4.8 / 4.5–4.9 | 4.6–5.1 / 4.8–5.2 |
  | 8 | 5.5–5.8 / 5.7–6.0 | 5.9–6.3 / 6.1–6.5 | 6.3–6.7 / 6.5–6.9 |
  | 12 | 6.3–6.5 / 6.6–6.8 | 6.8–6.9 / 7.1–7.3 | 7.2–7.4 / 7.6–7.8 |

- **An open conflict.** A 2024 study of 1,307 children (Domljan, Iliev and Jurčević Lulić, *Applied Sciences* 14, 7185, https://doi.org/10.3390/app14167185) could not be opened. A search summary of it puts the 2-year-old about a head *above* this bracket, and agrees with it at 15. Its definition of head height is not known to me. Until it is read, the head row stays weak. Its numbers are not used.
- **How many were measured** [7, 22], boys / girls: 183 / 192 at 1, 138 / 146 at 2, 116 / 136 at 5, 100 / 119 at 8, 81 / 100 at 12, **15 / 17 at 15**, 72 / 71 at 18. So the 15-year row rests on 32 people, and every percentage is of an 18-year group that is not the same set.
- **Artists' head counts** are already in this repository (`artistic_proportions.md`, section on children, A): about 4 to 4.5 at 1 year, about 5 to 6 at 5, 6 to 6.25 at 8, 6.5 to 7 at 12, from several art sources. They overlap the bracket. That note's leg ranges (37 to 40 % at 1, about 45 % at 5, 50 % from 8) come from a pubis ratio and drawing canons; its 50 % from 8 is higher than any measured value here. **For a phase 2 preset use this note's legs** (measured); the head counts of the two agree well enough that either gives the same figure to about half a head.
- **The twins' "face height"** [6] is 20.0 to 21.8 cm. That is far more than chin to nose bridge (12.3 cm in adult men [1]), so it is probably the whole head height, but the page does not define it.
- **Upper arm** landmarks differ between sources: shoulder height less elbow height [8], acromion to radiale [1], not stated [11]. The kit measures joint to joint. Do not compare them closer than about .02.
- **Sources disagree** at 7 years: sitting height .557 / .559 in China [9], .529 / .528 in the US [5], .535 / .535 in Iran (at 6.9) [8]. Populations differ by about .03 of H, which is as large as the step from 5 to 9 years. Iran groups by school grade: its ages are means of 6.9 / 6.97, 8.7 / 9.0 and 11.0.
- **Newborn limbs** (C[11]): forearm .73 of the upper arm, lower leg .77 of the thigh.

### 1b. Breadths

| Age | Shoulder breadth / H | Hip breadth / H | Shoulder / head breadth |
|---|---|---|---|
| Newborn | .31 / .31 C, widths[11] over length from another page[3] | .26 / .26 same | 1.67 / 1.67 C[11] (over biparietal breadth) |
| 5.6 y | biacromial (bone) .228 / .225 C[10] | bicristal (bone) .168 / .166 C[10] | – |
| 6.9 to 11 y | "maximum shoulder width" .228–.231 / .232–.236 C[8] | seat breadth, sitting, .173–.178 / .184–.188 C[8] | – |
| 1, 5, 10 y | – | between the crests of the pelvis (bone) about .16 (.15 at birth) C from R[3] | – |
| 12 to 14 y | .227–.230 / .227–.232 C[8] | .187–.189 / .195–.203 C[8] | – |
| 14.8 y boys / 18.3 y girls | .199 / .206 C[6], not defined | .179 / .207 C[6], not defined | 2.27 / 2.34 C[6] |
| Adult | bone .237 / .224; outer, over the muscles, .291 / .277 M[1] | .197 / .217; bone .157 / .168 M[1] | outer 3.31 / 3.04; bone 2.70 / 2.47 C[1] |
| Middle age, elder | not found | not found | – |

- The spread in [8] at 6.9 years is about .014 to .019 of H (1 SD) for both breadths.
- [8] has faults: its definitions of elbow and forearm breadth look swapped, and the mean seat breadth of grade 3 boys is misprinted (299.88 mm; the median beside it, 226 mm, is .173 of H).
- **These do not fit together for shoulders.** The "maximum" width of Iranian children [8] is about the *bone* width of the Kosovan 5-year-olds [10] and far under the adult outer width. Either the definitions differ or the adults of [1] (soldiers, muscular) are not what these children grow into. No check should rest on a child's shoulder width until a third source settles it.
- [10] also prints a "shoulder width" of 51 cm for the same children, which cannot be a breadth at that height. It is left out, and it lowers my trust in that page's other rows.

### 1c. Head and face

| Age | Face width / H | Face against skull | Eye line, down from the crown as a share of head height |
|---|---|---|---|
| Newborn | – | face : cranium 1 : 8 R[3] | not found |
| 1 y | .135 / .134 C[7] | head girth at 82 / 83 % of adult, face width 76 / 77 % M[7] | not found |
| 2 y | .121 / .120 C[7] | 86 / 88 % against 78 / 80 % M[7] | not found |
| 5 y | .103 / .102 C[7] | 90 / 92 % against 83 / 86 % M[7] | not found |
| 7 y (6.9) | – | – | about .57–.61 / .54–.58 C[8,7], weak |
| 8 y | .092 / .091 C[7] | 93 / 95 % against 87 / 90 % M[7] | – |
| 11 y | – | – | about .53–.54 / .51–.53 C[8,7], weak |
| 12 y | .083 / .081 C[7] | 95 / 98 % against 93 / 96 % M[7] | crown to eye .078 / .077 of H C[8] |
| Adult | .077 / .079 at 18 y C[7] | face : cranium 1 : 2.5 R[3] | .46 to .54 C[1] for 7 to 8 heads |

"1 : 8" and "1 : 2.5" come from a review that does not say whether it compares areas or volumes; use it only for the direction. The adult eye line is eye height standing (.935 / .933 of H [1]) turned into head heights, so it inherits the doubt about head height; it says "about half way".

**Eyes of children.** [8] measures eye height (inner corner of the eye) beside sitting height. Crown to eye, the difference of the two means, is .102 / .093 of H at 6.9, .093 / .082 at 8.7 / 9.0, .080 / .075 at 11, .078 / .077 at 12 and .070 / .076 at 14 (C). Times the head bracket at that age gives the table. One population, and a difference of two means with a wide spread; the direction is measured: **a child's eyes sit lower in the head than an adult's.**

### Head shape

| Age | Head length (brow to back) / H | Head width / H | Length / width |
|---|---|---|---|
| 1 y | .211 / .205 | .164 / .159 | 1.29 / 1.29 |
| 2 y | .192 / .188 | .147 / .144 | 1.31 / 1.30 |
| 5 y | .162 / .157 | .125 / .121 | 1.29 / 1.30 |
| 8 y | .141 / .138 | .110 / .107 | 1.29 / 1.29 |
| 12 y | .123 / .117 | .095 / .092 | 1.29 / 1.28 |

All C[22]. Seen from above, the proportion of the skull hardly changes after 1 year; what changes is its size against the body and the face under it.

### 1d. Old age: height and back

| Measure | Value | Kind |
|---|---|---|
| Height lost against the 60–64 group, Sweden | 70–74: 1.4 / 0.6 %; 75–79: 1.9 / 2.3 %; 80–84: 2.5 / 2.8 %; 85+: 3.7 / 4.5 % | C[13], cross-sectional: older cohorts also grew shorter |
| Height lost a year after 50, Geneva, the same people measured again | 0.11 / 0.17 cm | M[14] |
| Forward curve of the upper back | 20–29° up to about 30 years; grows after 40, faster in women; a study it cites: women 43° at 55–60, 52° at 76–80 | R[15] |
| Share of older adults with a clearly rounded back | about 20 to 40 % | R[15] |

Ten years at 0.11 / 0.17 cm is 0.6 / 1 % of height, which agrees in size with the Swedish steps. Not every old person stoops, so a rounded back is a choice for a character and not a property of age.

## 2. What changes in the face, head, body and skin

### Growing up

- The face is small and grows for longer than the skull does: [3] (R), and the percentages of [7] (M, table 1c): between 1 and 18, face width gains 23 to 24 points of its adult size and head girth 17 to 18.
- The face narrows against the body: .135 of H at 1, .08 grown (C[7]).
- The features that read as infant, as used in an experiment on how cute faces look [4]: round face, high forehead against face length, large eyes against face width, small nose and mouth. Raising them made the same infant photographs look cuter to adults (M). The review in that paper also lists chubby cheeks, short thick limbs and a plump body.
- The legs lengthen against the trunk until about puberty; in boys the trunk then catches up a little (sitting height .514 at 13, .522 at 18) C[5]. The sexes part at about 11 to 13 [5].
- Girls' seat breadth is already above boys' against height at 6 [8]; by the late teens the difference is clear [6].

### Middle age

- Women's faces change with age about twice as fast as men's on average, both before 50 and after 60, and up to three times as fast between 50 and 60 [16] (M, 88 Croatians scanned once, so ages are compared between people).
- Height loss begins about 40 to 50 [14]; the upper back starts to curve after 40 [15].
- Hair greys: average onset mid-thirties in people of European descent, late thirties in Asians, mid-forties in Africans [18] (R). The much quoted rule that half of people are half grey at 50 is repeated there; search results say a large later survey disputes it, but that survey was not opened.

### Old age

- **Bone** [17] (R): the eye sockets get wider and larger, mostly by the rim receding at the upper inner and lower outer side; the bone of the mid face, especially beside the nose, and of the jaw in front of the chin recedes.
- **Soft tissue** [16, 19]: sagging with a broken jaw line, deeper folds from nose to mouth, thinner lips, smaller visible eye openings, longer nose. [19] followed Swedes from 13 (30 people) to 62 (fewer): nose length grew about 10 mm and soft face height 13 mm, much of it while they were still growing. [16] quotes another study for ears growing 0.22 mm a year between 30 and 93 (not opened).
- **Skin** [20] (R, no numbers): wrinkles and fine lines, less firmness and elasticity, sagging, dryness, brown spots on skin that saw sun.
- **Posture and height:** table 1d. Knee bend and forward head were searched for and not found.
- **Weight and shape:** in the Swedish sample mean weight falls from 87 / 73 kg at 60–64 to 76 / 62 kg at 85+ [13] (M). That is not a shape measure.

## 3. Stylised figures: what makes a small figure read as a child

Kept apart from the measured tables. **None of this was measured on people.**

From the frames watched for the second pass on issue 21 (O; I did not open those videos):

- About 2.5 to 3.5 heads for a stylised young child.
- Shoulders no wider than the head.
- Eyes on or below the middle of the head and wide apart; a button nose; large, low ears; a mouth that is a groove.
- For a baby: no neck seen from the front, round belly in front of the chest, short thick limbs with a crease at each joint, no muscle.

Set beside the measured rows, what a small adult lacks is, in order of how sure the evidence is (P):

1. **Head size** against height. The largest difference at every age under about 8.
2. **Leg share**, but only under about 5 years. From about 8 it is the adult's (table 1a).
3. **Narrow shoulders and hips** against the head: 1.7 head breadths across the shoulders at birth [11] and 2.3 in the twins at 15 to 18 [6], against an adult's 3.0 to 3.3 outside or 2.5 to 2.7 by the bones [1]. The four are not one measure, and [6] does not define its own.
4. **Face small under a large skull**, set low, with a high forehead [3, 4].

Artists' head counts by age are collected in `artistic_proportions.md` of this repository (section on children); they are set beside the bracket in section 1a. The page [21] gives adult canons only.

## 4. What it means for our code

### What `figure.body` and `figure.Head` give today

Run on Blender 5.3.1 with `measure_body.py` in this folder, on the built meshes. Leg is 1 less the height of the first skin met going up between the legs. Shoulders are the widest part at shoulder height with the arms built 80 degrees down (an outer width); hips the widest part round the hip joints.

| heads | head | leg (seat level) | hip joint | shoulders, outer | shoulder joints apart | hips | arm, joint to tip | outer shoulders / head width | hips / head width |
|---|---|---|---|---|---|---|---|---|---|
| 2.5 | .400 | .250 | .312 | .550 | .356 | .447 | .338 | 1.79 | 1.45 |
| 3 | .333 | .290 | .345 | .481 | .317 | .390 | .380 | 1.87 | 1.52 |
| 4.2 | .238 | .367 | .405 | .346 | .242 | .283 | .424 | 1.89 | 1.54 |
| 4.6 | .217 | .396 | .430 | .318 | .227 | .259 | .419 | 1.90 | 1.55 |
| 5.5 | .182 | .448 | .477 | .273 | .201 | .219 | .406 | 1.95 | 1.56 |
| 6.2 | .161 | .470 | .499 | .266 | .196 | .214 | .406 | 2.14 | 1.72 |
| 7 | .143 | .480 | .510 | .274 | .203 | .212 | .417 | 2.49 | 1.93 |
| 7.5 | .133 | .479 | .510 | .277 | .206 | .214 | .429 | 2.70 | 2.08 |

**Two landmarks for the leg.** `leg` is where the skin first meets a ray going up between the legs, which is what the surveys' figures compare with. `figure_check.proportions` returns `legs` as the height of the **hip joint**, and `anatomy` works from the joint too; on the kit the joint is about .03 higher. A value from table 1a must not be set against `legs`.

The script prints every head count from 2.5 to 8.5 (at 2 heads the skin has gaps across the hips and the width comes out false, so it is left out). The head is `H / heads` by construction (the body has none). `Head()` is .770 as wide and .881 as deep as it is high; adult heads are about .66 to .68 as wide as high (C[1], with 7.5 heads), the twins' .68 to .70 [6]. Its default eyes are at z = .40 from the chin, so .60 down from the crown: lower than the adult's half way of table 1c, which is the drawn, young-looking placement. Nose .30, mouth .165, ears .36.

### How far that is from each age

Each age at the head count nearest the bracket in table 1a.

| Age | Kit heads | Leg: kit / measured | Hips: kit / measured | Outer shoulders: kit / measured |
|---|---|---|---|---|
| 1 y | 4.2 | .367 / not measured | .283 / – | .346 / – |
| 2 y | 4.6 | .396 / .42 | .259 / – | .318 / – |
| 5 y | 5.5 | .448 / .46 | .219 / bone only .167 | .273 / bone only .227 |
| 8–9 y | 6.2 | .470 / .48 | .214 / .17–.19 (seated) | .266 / .23 (doubtful) |
| 12 y | 7 | .480 / .48 | .212 / .19–.20 (seated) | .274 / .23 (doubtful) |
| Adult | 7.5 | .479 / .481 | .214 / .197, .217 | .277 / .291, .277 |

- **Leg share (seat level) is already right** within about .025 at these head counts. The kit's own shortening of the legs with the head count happens to follow children.
- **Hips are too wide for a child**: about 15 to 25 % over the seat breadth at 8 years. But the kit's adult is already .214 against .197 in men, 9 % over, because one build serves both sexes, so only part of the gap is about age. A seat also spreads when sitting. One population.
- **Under about 5 heads the widths are the chibi's**, drawn to a convention: at 4.2 heads the hips are .28 of H. A newborn is wide too (table 1b), a 1- or 2-year-old was not measured.
- **Bone width of the shoulders is fine**: joints .201 apart at 5.5 heads against a biacromial .227 at 5.6 years is a ratio of .89; the adult build has .206 against .230.
- **At 2.5 to 3 heads the outer shoulders are 1.8 to 1.9 head widths**, against the stylised observation "no wider than the head".
- The arm cannot be compared: nothing measured matches joint to fingertip for a child. The 5.6-year arm span (.99 H) less the kit's joint spacing, halved, gives about .39, which is the kit's .406, but the span includes bone widths and this is a loose check.

### Proposed table for phase 2 (P)

Targets for a builder. Leg is at seat level (crotch on the mesh), not the hip joint.

| Age preset | Heads, male / female | Leg | Hips (what the number is) | Height against own adult | Back | How well founded |
|---|---|---|---|---|---|---|
| infant (1 y) | 4.3 / 4.5 | .37 | no target (crests, bone, .16) | .43 / .45 [7] | straight | heads calculated; leg between a line from birth to 2 y (.36) and the artistic note's ratio (.38) |
| toddler (2 y) | 4.7 / 4.85 | .42 | no target | .49 / .53 | straight | leg measured, heads calculated |
| young child (5 y) | 5.4 / 5.7 | .46 | no target (bone .167 at 5.6) | .62 / .66 | straight | leg measured, heads calculated |
| older child (8 y) | 6.1 / 6.35 | .475 | .184 (girls, seated, 8.7–9) | .73 / .78 | straight | leg fair, hips weak |
| child (12 y) | 7.0 / 7.2 | .48 | .19 / .20 (seated) | .86 / .93 | straight | fair |
| teenager (15 y) | 7.5 / 7.4 | .48 / .475 | .19 / .21 (seated at 14; [6] undefined) | .98 / .98 | straight | weak for heads (32 people) |
| adult | 7.5 | .48 | .197 / .217 | 1 | up to 30° | good |
| middle (50) | as adult | .48 | as adult | .99 | 30° | shape not measured |
| elder (75) | as adult | .48 | as adult | .97 | 35°; stoop as an option, 45–55° | height fair; the back means behind the stoop are women's only (43° at 55–60, 52° at 76–80 [15]), none for men |

The back angles are my choice around the figures of [15]: over 40° is its clearly rounded back, which most old people do not have. `heads=` should stay free to override the preset, for stylised builds.

**Not in the table, to settle before a builder (phase 3):** shoulder breadth at 1 to 4 years; arm and hand length; neck length and thickness; foot length; the limb split after birth (knee heights are in [6] and [8], not worked out here); face layout apart from the eye line (face width and length are in [7] and [22]).

### Limits for `figure_check`: none passes yet (P)

A limit has to do three things: **refuse** an adult's proportion at that age, **keep** real children to a stated percentile, and be measured **where `figure_check` measures**. No candidate does all three.

| Candidate | Refuses an adult? | Keeps real children? | Same landmark as `figure_check`? | Verdict |
|---|---|---|---|---|
| Leg share, 2 y: at most .461 | yes: child mean .421, adult .469 (the lower sex at 18) [5] | 99 % **if** the SD at 2 were the .017 of 6–11 years [9]; it is not measured | no: the data are stature less sitting height, `legs` is the hip joint | not a check |
| Leg share, 3 y: at most .465 | yes: mean .437 | about 95 %, same borrowed SD | no | not a check |
| Leg share, 5 y and over | at 5 the adult is only 0.5 SD above the mean: a limit under it keeps at most 71 %; at 7 the adult is below girls' mean | no | no | not a check |
| Head count, bracket ± anything | 7.5 heads up to about 8 y; not at 10 to 12 (bracket 6.3–7.3) | no percentile: nobody's head height was measured here, and the bracket moves ±.4 with the adult assumption | `heads` comes from `head=` or the head bone; no source to match | not a check |
| Outer hips | no: adult men's .197 is 0.6 SD above the mean of girls of 6.9, so a limit under it reports over a quarter of them | no | no: seated breadth | not a check |
| Elder height loss | `figure_check` has no young adult of the same figure to compare with | group means only, no spread of one person's loss | not measured by it | not a check |

What would change this: a per-age SD of the leg share under 6 and a crotch measure in `figure_check` (the leg limit at 2 and 3 years); measured head height of children; standing outer breadths of children.

Phase 2 can still **test its own builder**: that a preset produces the values of the table above on the built mesh. That is a test of the code, not a judgement of a figure against people, and should be named so.

Two things phase 2 has to deal with, both read from the code:

- **The issue's fault test, "a child with adult legs must be reported", cannot be met honestly with these numbers** as a check on people. Nearest is a 2-year-old measured at the crotch with the borrowed SD. Whether that is enough is a decision for the issue. `proportions` already has a rule at 4 heads and under (hip joint over .46 is noted).
- `figure_check.anatomy` holds every figure from 4.9 heads (`BUILD_FROM`) to a floor on thickness taken from adult soldiers, and asks for a chest deeper than the waist and a seat behind it; from 6.4 heads (`ADULT_FROM`) to adult joint ranges. A child preset would be judged by these. The age has to reach the check, or it has to be told which rules do not apply. None of the thickness floor was tested on a child here.

## 5. Not found, and where sources disagree

Not found: measured head height from 1 to 10 years; nose and mouth heights of children; eyes under 6.9 years; any breadth at 1 to 4 years; a child's arm from joint to fingertip; body breadths, sitting height or limb shares of old people; body proportions of 40 to 65 year olds; forward head and knee bend in old age; how fat and muscle change the outline with age.

Disagreements: adult head 1/7 [3] or 1/8 of height [2]; sitting height at 7 years .529 to .559 [5, 8, 9]; sitting height at 13 to 15 about .50 [3] or .514 to .526 [5]; child shoulder width [8, 10] against the adult [1]; adult eye line .46 to .54 depending on which head count is taken; head height at 2 against the 2024 study (section 1a).

### What could not be opened

Refused by the session's network: `cdc.gov` (growth charts, NHANES reports), `who.int`, `www.ncbi.nlm.nih.gov` (Bookshelf), `math.nist.gov` (AnthroKids, the 1977 survey of US children, probably the best source for head height and breadths), `openlab.psu.edu`, `youthshape.us`, `mreed.umtri.umich.edu`, `deepblue.lib.umich.edu`, `doi.org` (with it a 2024 study of head length in children of 2 to 15), `draftingmanuals.tpub.com` and CRAN. The supplement of [5] (the same authors' 2020 charts, https://pmc.ncbi.nlm.nih.gov/articles/PMC9030919/) holds percentiles of sitting height over height at each age from 2; its download gave only a waiting page. **It is the first thing to get**: it would replace the borrowed SD in section 4. Some PubMed Central pages answered with a bot check and were left. The full text of the Dutch sitting-height references [12] is a scan behind a download page; only its abstract was read. [18] to [20] were read in part.

## How the numbers were read

[2], [4], [9], [10] and [12] were downloaded from PubMed Central as text and read here. The others were read through the session's page-fetch tool, which returns quoted rows for the first part of a long page and only its own summary of the rest. A second, separate fetch checked a sample (values from [3], [5], [6], [7], [8], [15] and [19]) against the quoted rows; none was wrong. A number that only appeared in a search summary is not used. The eye heights of [8] and the head length, head width and girth gains of [7] and [22] came from quoted rows in a later fetch.

The table of percentages of adult size in [7] lies in the summarised part. Its height and face-width columns agree to 0.1 with percentages calculated from the same page's tables of means, and its head girth column agrees with the page's table of yearly girth gains to 0.1 in boys and 0.6 in girls at 1, 2 and 5 years (`ratios.py` prints these). The face lengths of [22] were read from the summarised part and have no such check; only the second way of counting heads rests on them.

## Sources

| | Source, population, years | Address |
|---|---|---|
| 1 | ANSUR II, US Army, 4,082 men and 1,986 women, 2010–2012, as tabulated in this repository's anatomy notes | `research_notes/Anatomy for modelling and rigging/medical_anthropometry_and_joints.md` |
| 2 | Bogin and Varela-Silva 2010, review of leg length and body proportion | https://pmc.ncbi.nlm.nih.gov/articles/PMC2872302/ |
| 3 | Huelke 1998, review of the anatomy of infants and children for car safety; no sample or years | https://pmc.ncbi.nlm.nih.gov/articles/PMC3400202/ |
| 4 | Glocker and others 2009, experiment on infant faces; photographs of US infants published 1979 | https://pmc.ncbi.nlm.nih.gov/articles/PMC3260535/ |
| 5 | Hawkes and others 2020, sitting height and leg length, US children 2–18, NHANES III, 1988–1994 | https://pmc.ncbi.nlm.nih.gov/articles/PMC7452688/ |
| 6 | Silventoinen and others 2025, Minnesota twins born 1972–1984, 1512 at 11.7 years | https://pmc.ncbi.nlm.nih.gov/articles/PMC13021503/ |
| 7 | Grabcika and others 2026, 375 Latvian children followed from 1 to 18, 2005–2025 | https://pmc.ncbi.nlm.nih.gov/articles/PMC13796033/ |
| 8 | Hafezi and others 2010, 2,030 Iranian children 6–11, measured 2009; Mehrparvar and others 2015, 7,400 Iranians 12–14, measured 2010 | https://pmc.ncbi.nlm.nih.gov/articles/PMC3481697/ and https://pmc.ncbi.nlm.nih.gov/articles/PMC4618330/ |
| 9 | Tang and others 2024, 41,156 children of 6–12, Zhuzhou, China; year of measurement not noted by me | https://pmc.ncbi.nlm.nih.gov/articles/PMC10817081/ |
| 10 | Gllareva and others 2020, 92 children of 5–6, Prishtina, 2020 | https://pmc.ncbi.nlm.nih.gov/articles/PMC7503358/ |
| 11 | Pomeroy and others 2014, 1270 newborns, Brisbane, 1982–1983 | https://pmc.ncbi.nlm.nih.gov/articles/PMC4146506/ |
| 12 | Fredriks and others 2005, 14,500 Dutch children and young people, 0–21 (abstract only; no number used) | https://pmc.ncbi.nlm.nih.gov/articles/PMC1720514/ |
| 13 | Gavriilidou and others 2015, 3,142 Swedes of 60–99, 2007–2010 | https://pmc.ncbi.nlm.nih.gov/articles/PMC4559758/ |
| 14 | Schäppi and others 2022, Geneva adults measured twice, 2,112 people, first 1995–2003 | https://pmc.ncbi.nlm.nih.gov/articles/PMC9272122/ |
| 15 | Katzman and others 2010, review of the rounded back of old age | https://pmc.ncbi.nlm.nih.gov/articles/PMC2907357/ |
| 16 | Windhager and others 2019, 88 Croatian faces aged 26–90, 2013–2014 | https://pmc.ncbi.nlm.nih.gov/articles/PMC6771603/ |
| 17 | Mendelson and Wong 2012, review of the ageing facial skeleton | https://pmc.ncbi.nlm.nih.gov/articles/PMC3404279/ |
| 18 | Maymone and others 2021, review of hair ageing | https://pmc.ncbi.nlm.nih.gov/articles/PMC7869811/ |
| 19 | Al-Taai and others 2022, 30 Swedes at 13, fewer of them again at 62, born early 1950s | https://pmc.ncbi.nlm.nih.gov/articles/PMC9486882/ |
| 20 | Hussein and others 2024, review of skin ageing | https://pmc.ncbi.nlm.nih.gov/articles/PMC11845971/ |
| 21 | Wikipedia, "Artistic canons of body proportions" | https://en.wikipedia.org/wiki/Artistic_canons_of_body_proportions |
| 22 | Grabcika and others 2024, head and face of the same Latvian children, ages 1–15 | https://pmc.ncbi.nlm.nih.gov/articles/PMC11429820/ |
