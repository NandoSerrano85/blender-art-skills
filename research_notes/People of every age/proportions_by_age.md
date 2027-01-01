# Proportions of people by age

Research note for issue 21, phase 1. No builder and no skill file is changed by it. All lengths are shares of standing height (**H**) unless said otherwise. Boys and girls, or men and women, are written `male / female`. The figures are meant for plain clothed mannequins.

## Read this first

- **Well supported:** leg and sitting height from 2 to 18 years (a US national survey [5], with Iran [8], China [9] and an old US study [23] beside it). **The groups differ:** wherever table 1a gives the survey's value it is for non-Hispanic white and Mexican-American children; Black children of the same survey have longer legs at every age (table 1a-2). height loss and rounding of the back in old age; adult values (from the anatomy notes of issue 6).
- **Weak:** head height between birth and adulthood. No page that could be opened here measures it for children of 1 to 10 years and says how. It is the most important number for a child figure, and what stands in its place below is a bracket calculated from two other measures.
- **Weak:** shoulder and hip breadth of children (one or two regional samples each, and they do not agree for shoulders).
- **Weak:** the eye line of children (one regional study, calculated from two means).
- **Not found:** anything separate for middle-aged proportions; body breadths of old people.
- **For `figure_check`:** two limits can be built, both as a `note`: a leg share at the crotch at **2 years**, and a head count at **1 to 2 years**. No age limit holds from 3 years on for legs, or from 3 for heads (section 4, which is written for the next phase).
- The largest survey sites are refused by this session's network (see "What could not be opened"), so several rows have one source where two were asked for.

**Marks used in the tables.** **M** measured and copied from the page. **C** calculated here from measured values (`ratios.py`). **R** stated by a review, with no sample of its own. **A** artist's rule. **O** observation from pictures. **P** my proposal, not a finding. The number in brackets is the source.

## 1. Ratios by age

### 1a. Head and limbs

| Age | Head height / H (heads tall) | Leg (H less sitting height: from the seat surface, **not** the hip joint). [5]: white and Mexican-American | Sitting height | Trunk with neck (sitting less head) | Arm |
|---|---|---|---|---|---|
| Infant, newborn | .25 (4) R[2,3] | .30 C from R[3] | .70 R[3] | .45 C | upper arm .17 / .16 C, rough[11] |
| Toddler, 2 y | .20–.22 / .19–.21 (4.6–5.1 / 4.8–5.2) C[7] | **.418 / .421** C[5] | .582 / .579 C[5]; 3 y .57 R[3] | – | – |
| Young child, 5 y | .17–.18 / .16–.17 (5.5–6.0 / 5.8–6.2) C[7] | **.458 / .460** C[5] | .542 / .540 C[5] | – | span .99 / .99 at 5.6 y C[10] |
| Older child, 8–9 y | .15–.16 / .14–.15 (6.3–6.7 / 6.5–6.9, age 8) C[7] | **.479 / .479** C[5] | .521 / .521 C[5]; 8.7 / 9.0 y Iran .519 / .538, 9 y China .545 / .546 C[8,9] | – | upper arm at 8 y .198 / .206 C[8] |
| Older child, 11–12 y | at 11.7 y **.139 / .132 (7.2 / 7.55)** M[6]: chin to top of head | .485 / .480 (11 y) C[5] | .515 / .520 C[5] | .379 / .385 C[6] | upper arm .203 / .208 C[8] |
| Teenager, 14–18 y | .128 / .125 (**7.8 / 8.0**; boys at 14.8, girls at 18.3) M[6], the same measure | .484 / .474 (15 y), .478 / .469 (18 y) C[5] | .516 / .526 (15 y) C[5] | .382 / .399 C[6] | upper arm at 14 y .207 / .209 C[8] |
| Adult | .143 to .125 (7 to 8) R[3,2] | crotch height .482 / .480 M[1]; by sitting height, at 18: .478 / .469 C[5] | about .52 C (1 less crotch) | about .39 C | upper arm .191 / .191, forearm .153 / .148, hand .110 / .111, span 1.033 / 1.019 M[1] |
| Middle age | no separate figure found | | | | |
| Elder | no separate figure found (height falls, table 1d) | | | | |

Notes on the rows:

- **Spread of the leg share.** [9] gives sitting height over leg length with its SD at each age; turned into the leg share (C) that is an SD of .012 to .019 at 6 to 11 years. [5] gives SDs of leg length in centimetres only, which mix tall with short children and do not give the spread of the share. Nothing opened gives it under 6 years. The adult spreads are in the anatomy notes [1]. The twins' sitting heights [6] have SDs of 3.3 to 4.5 cm.
- **The head bracket (C[7]).** [7] gives height, head girth and face width as a percentage of each child's value at 18. If head height grew like head girth, heads tall = N × height % / girth %; if it grew like face width, N × height % / width %, where N is the adult's head count at 18. Table 1a uses N = 8 (why: below). The true value is taken to lie between. Two assumptions: N, and that head height grows no slower than the girth and no faster than the face width. Neither is proven. Tried at birth (length 20 inches and head girth 13.5 inches [3], against the adult height and girth of [7]) the girth end gives about 3.6 heads at N = 7.5 where the reviews say 4, so treat the young end as uncertain by several tenths of a head.
- **A second way, by parts (C).** The same children's face length, nose root to chin, is in [22]. Taking it as measured, growing the rest of the head like the girth, and assuming an adult face of 11.3 to 12.3 / 10.7 to 11.3 cm (my range) gives, at N = 8, 4.6–4.9 / 4.8–5.0 heads at 1, 4.9–5.1 / 5.1–5.3 at 2, 5.7–6.0 / 6.0–6.2 at 5 and 6.4–6.7 / 6.7–6.9 at 8 (at N = 7.5 about 0.3 lower). That is the high end of the bracket and above it at 1 and 2: the face grows more in length than in width, so the young values of the bracket are more likely low than high.
- **N carries a lot.**

  | Age | 7 heads at 18 | 7.5 | 8 |
  |---|---|---|---|
  | 2 | 4.0–4.4 / 4.2–4.6 | 4.3–4.8 / 4.5–4.9 | 4.6–5.1 / 4.8–5.2 |
  | 8 | 5.5–5.8 / 5.7–6.0 | 5.9–6.3 / 6.1–6.5 | 6.3–6.7 / 6.5–6.9 |
  | 12 | 6.3–6.5 / 6.6–6.8 | 6.8–6.9 / 7.1–7.3 | 7.2–7.4 / 7.6–7.8 |

- **The two Latvian papers print different face widths:** [22] has 10.77 cm for boys at 1 and 11.67 at 5, [7] has 10.51 and 11.51. The high end of the bracket rests on [7]'s.
- **An open conflict.** A 2024 study of 1,307 children (Domljan, Iliev and Jurčević Lulić, *Applied Sciences* 14, 7185, https://doi.org/10.3390/app14167185) could not be opened. A search summary of it puts the 2-year-old about a head *above* this bracket, and agrees with it at 15. Its definition of head height is not known to me. Until it is read, the head row stays weak. Its numbers are not used.
- **How many were measured**, boys / girls ([7] and [22] agree but at 5, where [7] prints 166 boys and [22] 116): 183 / 192 at 1, 138 / 146 at 2, 166 or 116 / 136 at 5, 100 / 119 at 8, 81 / 100 at 12, **15 / 17 at 15**, 72 / 71 at 18. So the 15-year row rests on 32 people, and every percentage is of an 18-year group that is not the same set.
- **Artists' head counts** are already in this repository (`artistic_proportions.md`, section on children, A): about 4 to 4.5 at 1 year, about 5 to 6 at 5, 6 to 6.25 at 8, 6.5 to 7 at 12, from several art sources. At N = 7.5 they lie on the bracket; at N = 8 they sit at or below it. That note's leg ranges (37 to 40 % at 1, about 45 % at 5, 50 % from 8) come from a pubis ratio and drawing canons; its 50 % from 8 is above the white and Mexican-American and Asian values here and about where Black children are at 11 to 13 (.500 / .495). **For a phase 2 preset use this note's legs** (measured); for heads the two agree to about half a head up to 8 years, and at 12 the artists' 6.5 to 7 is up to a head under the measured 7.2 / 7.55 [6], so use the preset table's heads.
- **The twins' "face height" is the head height** [6]: its supplement (table S1) defines it as tip of chin to top of head with the teeth closed. At 11.7 it is 20.7 ± 1.09 / 20.0 ± 1.12 cm. It is the only measured head height here, and it is what `head=` means in `figure_check`.
- **Which adult head count.** The measured 7.2 / 7.55 at 11.7 agrees with the bracket for **8** heads at 18 (7.2–7.4 / 7.6–7.8) and not with 7.5 (6.8–6.9 / 7.1–7.3), and 7.8 at 14.8 and 8.0 at 18.3 say the same. So section 4 takes **8 heads at 18**. Against it: the reviews allow 1/7 [3], drawing canons and this kit use 7.5, and the 2024 study below gives about 7.5 at 15. It is one study. With 7.5 every child preset is about 6 % lower.
- **Upper arm** landmarks differ between sources: shoulder height less elbow height [8], acromion to radiale [1], not stated [11]. The kit measures joint to joint. Do not compare them closer than about .02.
- **Sources disagree** at 7 years: sitting height .557 / .559 in China [9], .529 / .528 in the US [5], .535 / .535 in Iran (at 6.9) [8]. Populations differ by about .03 of H, which is as large as the step from 5 to 9 years. Iran groups by school grade: its ages are means of 6.9 / 6.97, 8.7 / 9.0 and 11.0.
- **Newborn limbs** (C[11]): forearm .73 of the upper arm, lower leg .77 of the thigh.
- **Arm of children** [23] (white, 1930s–50s; shoulder tip to fingertip, M): .415 of stature on average over 2 to 16 years (SD .074 as printed). Of that arm about .40 is upper arm, .33 forearm and .27 hand, from its straight-line fits (C). Those fits disagree with its own age curves for hip-bone height at the young end, so treat the split as rough.
- **Foot length** / H (C[6]): .154 / .149 at 11.7; .151 at 14.8 (boys), .142 at 18.3 (girls).
- **The twins' sitting height** [6] has 1 cm added to the reading by its protocol, so its sitting and trunk rows may be about .006 of H high.

### 1a-2. Leg share by group

Stature less sitting height, over stature (C[5] unless said), boys / girls.

| Age | White and Mexican-American | Black | Other groups printed |
|---|---|---|---|
| 1 | not in [5] | not in [5] | white, 1930s–50s: .376 / .369 [23] |
| 2 | .418 / .421 | .429 / .437 | white, 1930s–50s: .392 / .388 [23] |
| 3 | .435 / .437 | .447 / .451 | [23]: .407 / .405 |
| 5 | .458 / .460 | .471 / .473 | [23]: .431 / .436 |
| 7 | .471 / .472 | .484 / .486 | China .443 / .441 [9]; Iran (6.9) .465 / .465 [8] |
| 9 | .479 / .479 | .493 / .493 | China .455 / .454 [9] |
| 11 | .485 / .480 | .500 / .495 | China .468 / .462 [9] |
| 13 | .486 / .478 | .501 / .493 | Iran .488 / .477 [8] |
| 15 | .484 / .474 | .499 / .489 | – |
| 18 | .478 / .469 | .493 / .484 | adult crotch height .482 / .480 [1] |

[23] disagrees with [5] by .03 at 2: it is older, one city, and children selected as healthy.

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
| 7 y (6.9) | – | – | about .61–.65 / .58–.62 C[8,7], weak |
| 8 y | .092 / .091 C[7] | 93 / 95 % against 87 / 90 % M[7] | – |
| 11 y | – | – | about .56–.58 / .55–.57 C[8,7], weak |
| 12 y | .083 / .081 C[7] | 95 / 98 % against 93 / 96 % M[7] | crown to eye .078 / .077 of H C[8] |
| Adult | .077 / .079 at 18 y C[7] | face : cranium 1 : 2.5 R[3] | .46 to .54 C[1] for 7 to 8 heads |

"1 : 8" and "1 : 2.5" come from a review that does not say whether it compares areas or volumes; use it only for the direction. The adult eye line is eye height standing (.935 / .933 of H [1]) turned into head heights, so it inherits the doubt about head height; it says "about half way".

**Eyes of children.** [8] measures eye height (inner corner of the eye) beside sitting height. Crown to eye, the difference of the two means, is .102 / .093 of H at 6.9, .093 / .082 at 8.7 / 9.0, .080 / .075 at 11, .078 / .077 at 12 and .070 / .076 at 14 (C). Times the head bracket at that age (N = 8; about .04 less at 7.5) gives the table. One population, and a difference of two means with a wide spread; the direction is measured: **a child's eyes sit lower in the head than an adult's.**

#### Head shape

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

If the loss comes from the spine, as the rounding of the back suggests, legs and head do not shrink: at .97 of the young height the leg share becomes .495 and an 8-head figure 7.8 heads (7.3 from 7.5) (C, on that assumption). Shortening everything alike would make a small adult.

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

Each age at a head count near the preset of the next table. Measured values: white and Mexican-American for legs.

| Age | Kit heads | Leg: kit / measured | Hips: kit / measured | Outer shoulders: kit / measured |
|---|---|---|---|---|
| 1 y | 4.6 | .396 / .37 [23] | .259 / – | .318 / – |
| 2 y | 5 | .421 / .42 | .239 / – | .295 / – |
| 5 y | 6 | .465 / .46 | .212 / bone only .167 | .267 / bone only .227 |
| 8–9 y | 6.5 | .475 / .48 | .212 / .17–.19 (seated) | .270 / .23 (doubtful) |
| 12 y | 7.5 | .479 / .48 | .214 / .19–.20 (seated) | .277 / .23 (doubtful) |
| Adult | 8 | .480 / .48 | .213 / .197, .217 | .277 / .291, .277 |

- **Leg share (seat level) is already right** within about .025 of white and Mexican-American children at these head counts (up to .04 short of Black children). The kit's own shortening of the legs with the head count happens to follow children.
- **Hips are too wide for a child**: about 15 to 25 % over the seat breadth at 8 years. But the kit's adult is already .214 against .197 in men, 9 % over, because one build serves both sexes, so only part of the gap is about age. A seat also spreads when sitting. One population.
- **Under about 5 heads the widths are the chibi's**, drawn to a convention: at 4.2 heads the hips are .28 of H. A newborn is wide too (table 1b), a 1- or 2-year-old was not measured.
- **Bone width of the shoulders is fine**: joints .201 apart at 5.5 heads against a biacromial .227 at 5.6 years is a ratio of .89; the adult build has .206 against .230.
- **At 2.5 to 3 heads the outer shoulders are 1.8 to 1.9 head widths**, against the stylised observation "no wider than the head".
- The arm cannot be compared: nothing measured matches joint to fingertip for a child. The 5.6-year arm span (.99 H) less the kit's joint spacing, halved, gives about .39, which is the kit's .406, but the span includes bone widths and this is a loose check.

### For the next phase: what to build (P)

This part is written to be enough on its own.

#### The preset table

| Age preset | Heads, male / female | Leg at the crotch (range of the groups) | Hips (what the number is) | Height against own adult | Back |
|---|---|---|---|---|---|
| infant (1 y) | 4.6 / 4.7 | .37 (one group) | no target (crests, bone, .16) | .43 / .45 [7] | straight |
| toddler (2 y) | 5.0 / 5.1 | .42 (.39–.44) | no target | .49 / .53 [7] | straight |
| young child (5 y) | 5.9 / 6.1 | .46 (.43–.47) | no target (bone .167 at 5.6) | .62 / .66 [7] | straight |
| older child (8 y) | 6.6 / 6.8 | .475 (.44–.49) | .173 / .184 (seated, 8.7–9; the boys' from a median) | .73 / .78 [7] | straight |
| child (12 y) | 7.3 / 7.6 | .48 (.46–.50) | .19 / .20 (seated) | .86 / .93 [7] | straight |
| teenager (15 y) | 7.8 / 7.9 | .48 / .475 (.47–.50) | .19 / .21 (seated at 14; [6] undefined) | .94 / .98 [5] (Latvia has .98 / .98 from 15 tall boys [7]) | straight |
| adult | 8 | .48 (.47–.49) | .197 / .217 | 1 | up to 30° |
| middle (50) | as adult | .48 | as adult | .99 | 30° |
| elder (75) | **7.8** | **.495** (loss from the trunk only) | as adult | .97 | 35°; stoop as an option, 45–55° |

- Heads: 8 at 18 (section 1a says why, and what speaks against). Young values are the high end of the bracket, which the count by parts supports; they are calculated, not measured. 12 and 15 agree with the measured twins.
- Legs are seat-level values used as crotch targets. Seat level and crotch are not one landmark: adults show .478 / .469 [5] against .482 / .480 [1] in different people. For children the difference is not measured; allow .005 to .01.
- Backs: my choice around [15]. The means behind the stoop are women's only (43° at 55–60, 52° at 76–80).
- `heads=` stays free to override, for stylised builds. The kit's adult default is 7.5; changing it is not proposed here.

#### The landmark to add to `figure_check`

**Crotch height** on the mesh: cast a ray straight up from the floor at x = 0, at the depth of the `hips` joint; the first skin met, over the height. `measure_body.py` does exactly this. `SURVEY` already holds adult crotch heights. Do **not** put age limits on `proportions`' `legs`, which is the hip joint, about .03 higher. Clothes with a low crotch and skirts must not be measured: body skin only. The check needs the age passed to it (an argument; never guessed from the head count).

#### The limits

| Limit | Age | Severity | Refuses | Keeps |
|---|---|---|---|---|
| Crotch height over height **at most .475** | 2 (a 2-year preset; not 3) | `note` | adult crotch heights .482 / .480 [1]; the kit's adult builds .479–.480 | seat level: white boys 100.0 %, white girls 99.9 %, Black boys 99.7 %, Black girls 99.0 %. If the crotch reads .01 higher: 99.7 / 99.3 / 98.6 / **95.6** % |
| Heads **at most 6.5**, only when `head=` (chin to crown) is given | 1 to 2 | `note` | 7.2 (measured at 11.7), 7.5, 8 | above 99.9 % of the Latvian boys and girls even at 8 heads at 18; 97.5 % of any group whose mean is up to 5.7 heads |

How these were calculated (`ratios.py`):

- The SD of the leg share at 2 is .0165 to .0179 **at most**, from the means and SDs of sitting height and leg length in [5], taking the two as uncorrelated. Any positive correlation makes it smaller (.013 to .014 at .4; Zhuzhou's three SDs per cell give anything from −.17 to .90 at 6 to 10, so it is not pinned down; the one negative cell would widen the SD by about 8 % and turn the lowest share below, 95.6 %, into about 94 %).
- `.475` does not refuse the white girls' 18-year mean at seat level (.469). It is set against adults measured at the crotch, which is the landmark of the check. An adult with legs shorter than average for an adult can pass: this is a fault finder, not a judge of age.
- The head limit rests on **calculated** means from one group of children (no head was measured under 11.7), and a spread borrowed from 11.7-year-olds. It is a `note` for that reason, and wide for it.
- `note`, not `should fix`: the crotch offset is unmeasured and the percentiles assume a normal spread. The percentiles of [5]'s separate charts (below) would replace the ceiling.

#### What the issue's fault test may ask for

- **Yes:** a figure checked as a **2-year-old** with the kit's adult legs (crotch .479) is reported; so is one checked as 1 or 2 years with an adult head count and `head=` given.
- **No:** adult legs at 3 years or older, or at 1 year. An adult head count from 3 years.
- Also a test that each preset builds its own table values. That tests the builder, and should be named so.
- A case the existing code misses: today's `proportions` gives no note for the 7.5-head build with a 4.7-head head (hip joint .510; its rule stops at 4 heads).

#### Where no check holds, and why

| What | Why |
|---|---|
| Leg share at 1 | one group only [23] (white, 1930s), a curve with no spread: no share of anyone can be stated |
| Leg share at 2.5 | at .475 it keeps 99.8 / 99.4 / 98.5 / 96.5 % (white boys, girls, Black boys, girls), but only 89.0 % of Black girls if the crotch reads .01 higher than seat level, which is not measured. The limit stops at 2, where that figure is 95.6 % |
| Leg share at 3 | at .475 only 91.5 % of Black girls are kept (86.0 / 78.5 % with the crotch .005 / .01 higher); a limit that keeps 95 % would pass the kit's adult |
| Leg share from 4 | by 5 an adult is within about 1 SD of the child mean, and among some groups' children |
| Heads from 3 | no head measured under 11.7; if the 2024 study is right the bracket is a head low, and by 5 a limit would call real children wrong |
| Hips | seated data; an adult man's .197 is 0.6 SD above the mean of girls of 6.9 |
| Child shoulders, eye line, trunk, arm | sources disagree, or no spread |
| Elder height loss | `figure_check` has no young adult of the same figure to compare with |

#### What else the builder must know

- `figure_check.anatomy` switches its adult rules by head count: a floor on thickness from adult soldiers, chest and seat rules from 4.9 heads (`BUILD_FROM`), joint ranges from 6.4 (`ADULT_FROM`). Run on today's `figure.body` at heads 4.6 to 8 it writes **no note** by default. With `adult=True` forced, builds under 6.6 heads are noted; `adult=False` turns the adult rules off. A child built thinner than the kit's, as narrower hips suggest, could meet the floor: none of it was tested on a child.
- **Not in the table, to settle before a builder of faces and hands (phase 3):** shoulder breadth at 1 to 4 years; neck; face layout apart from the eye line (face width and length are in [7] and [22]). Arm and hand (table 1a notes, [23]), foot ([6]), knee height ([6], [8], [23]) and chest and belly depth at 12 to 14 (the second paper of [8]) have sources and are not yet worked into targets.

## Phase 2: what was built, and how it looks

`figure.body(age=...)` builds the preset table, and `figure_check.by_age` holds the two limits (the leg limit at exactly 2 years, as above). The picture is made by `seven_ages.py` in this folder: the nine presets as plain clothed mannequins, and the elder once more with `stoop=45`.

![The ages side by side](seven_ages.png)

What was built beside the table, by eye and not measured (`AGES` in `figure.py`): narrower shoulders and a smaller shoulder cap, a fuller waist and a shorter neck for the young; a belly ahead of the chest at 1, 2 and 5 years; hips under 8 years; slimmer limbs in the teens and in old age; a shallower chest at 15; a fuller waist in middle and old age. From about 40 the arms and feet keep their grown length while the height falls. The crotch reads within .003 of the table on Blender 5.3.1.

### Arms

The arm from shoulder joint to fingertip, over the height, now never falls from 1 year to the adult: .418 at 1, .420 at 2, .436 at 5, .438 at 8, .440 from 12. The column `arm` does that. Edmond [24] measures acromion tip to elbow crease to wrist crease, without the hand, on clinic patients and their siblings, so it was used as a trend and not as targets: upper arm plus forearm over the preset's own height, against age 15, is about .95 at 1 and 2 years and 1.0 to 1.05 from 5 to 12.

### The back

`stoop=` is the curve of the outline of the back in degrees, from waist to neck, at the middle line (slope of the outline, steepest against flattest). On the elder's body the mesh reads 34.5, 39.6 and 44.8 at 35, 40 and 45 (Blender 5.3.1). At 30 the back is as the kit builds it and reads 20 to 22. This is the skin, not a clinical angle of the spine. Only the upper back bends, from the chest to the base of the neck.

Two limits of the kit:

- **45 is the most.** The sources' clear stoop is 45 to 55 degrees. Past 45 the skin creases at the neck.
- **Above 35 the light skin of `retopo` cuts through the bend** (0.22 head sizes at 40, 0.30 at 45), and `figure_check` says so. Use the dense skin for stills there.
- **From 40 the chest folds on a rig:** `rig_check.stress` finds a face that keeps 16 % of its area at 40 and 13 % at 45, under the floor of 20 % (25 % at 35).

### The check of a child

Both tables in `figure_check.py` are measurements of the presets themselves, at 1, 2, 3, 5, 8, 12, 15 and 18 years, with a straight line between them. **No child was measured for them.** They say whether a body is like the kit's own child of that age, not whether it is like a real one.

- **Floors.** Where a sound preset does not reach an adult floor, the floor is just under what the preset builds: hip joint height, shoulder joints apart, thigh thickness, chest depth against waist depth.
- **Comparison.** A note names what is far from the preset: legs 8 % shorter, arms 10 % shorter or longer, shoulder joints 17 % narrower or wider, hips 15 % narrower or 17 % wider, thighs 20 % thinner. The ranges are chosen, not measured.
- **A style of its own.** A head count more than 0.4 from the preset's gives one note, and no adult lengths are held.

Every tenth of a year from 1 to 18 was built with the age only, on Blender 5.3.1: the only notes are the meant ones, "no limit on the legs", between 1.5 and 3 years.

### Drawn values against the sources

Looked up after the build. Different landmarks and populations: read these as rough.

| What | The kit | A source |
|---|---|---|
| Shoulders at 5.6 y, over the height | outer width .239 | biacromial .227 [10] does not by itself support the narrowing of .92 |
| Shoulder height | preteen joint .803 | .820 to .827 at 12 to 14 [8], at the top of the shoulder, not the joint |
| Thigh girth at 5.6 y | .275 | .288 [10] |
| Upper-arm girth at 12 y | about .165 (kit adult .174) | .146 to .150 at 11.7 y [6] |

### What reads in the picture

Judged by the builder, not by a second reader:

- Infant, toddler and young child read as young children, by head size, leg length, a straight trunk and a belly.
- The older child reads as a child mostly by height and head size. At the same height as the adult the difference is mild. The preteen is milder still.
- Teenager, adult and middle age can hardly be told apart without a label. The middle-aged waist is fuller (.170 against .156 of the height, still under the soldiers' .185); the table's own difference is 1 % in height. The face would have to carry it (phases 3 and 4).
- The elder reads from the side and in three-quarter view, by the rounded upper back and the head carried forward. From the front it hardly shows. `stoop=45` reads clearly.

## 5. Not found, and where sources disagree

Not found: measured head height from 1 to 10 years (measured only from 11.7, [6]); nose and mouth heights of children; eyes under 6.9 years; any breadth at 1 to 4 years; a child's arm from joint to joint (shoulder tip to fingertip is in [23]); body breadths, sitting height or limb shares of old people; body proportions of 40 to 65 year olds; forward head and knee bend in old age; how fat and muscle change the outline with age.

Disagreements: adult head 1/7 [3] or 1/8 of height [2]; sitting height at 7 years .529 to .559 [5, 8, 9]; sitting height at 13 to 15 about .50 [3] or .499 to .526 [5]; legs at 2, .39 [23] against .42 to .44 [5]; face width in [7] against [22]; child shoulder width [8, 10] against the adult [1]; adult eye line .46 to .54 depending on which head count is taken; head height at 2 against the 2024 study (section 1a).

### What could not be opened

Refused by the session's network: `cdc.gov` (growth charts, NHANES reports), `who.int`, `www.ncbi.nlm.nih.gov` (Bookshelf), `math.nist.gov` (AnthroKids, the 1977 survey of US children, probably the best source for head height and breadths), `openlab.psu.edu`, `youthshape.us`, `mreed.umtri.umich.edu`, `deepblue.lib.umich.edu`, `doi.org` (with it a 2024 study of head length in children of 2 to 15), `draftingmanuals.tpub.com` and CRAN. A separate 2020 paper by the authors of [5] (https://pmc.ncbi.nlm.nih.gov/articles/PMC9030919/) has its own supplement with percentiles of sitting height over height at each age from 2, and says that separate charts by ancestry are required; the supplement did not download. **It is the first thing to get**: it would replace the ceiling on the SD in section 4. Some PubMed Central pages answered with a bot check and were left. The full text of the Dutch sitting-height references [12] is a scan behind a download page; only its abstract was read. [18] to [20] were read in part.

## How the numbers were read

[2], [4], [9], [10] and [12] were downloaded from PubMed Central as text and read here. The others were read through the session's page-fetch tool, which returns quoted rows for the first part of a long page and only its own summary of the rest. A second, separate fetch checked a sample (values from [3], [5], [6], [7], [8], [15] and [19]) against the quoted rows; none was wrong. A number that only appeared in a search summary is not used. The eye heights of [8] and the head length, head width and girth gains of [7] and [22] came from quoted rows in a later fetch.

The table of percentages of adult size in [7] lies in the summarised part. Its height and face-width columns agree to 0.1 with percentages calculated from the same page's tables of means, and its head girth column agrees with the page's table of yearly girth gains to 0.1 in boys and 0.6 in girls at 1, 2 and 5 years (`ratios.py` prints these).

After the second review the full texts of [5], [6], [7], [8] and [22], and the supplements of [6] and [23], were read from PubMed Central's open-access data set (`pmc-oa-opendata.s3.amazonaws.com`), which confirmed the face lengths, head sizes, definitions and the second group of [5].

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
| 23 | Weinberg and others 2017, 290 white US children followed at 3 months to 20 years, 1930s–1950s (with its supplement) | https://pmc.ncbi.nlm.nih.gov/articles/PMC5385114/ |
| 24 | Edmond and others 2019, arm lengths and girths of 377 US clinic patients and siblings, 0–17 (not split by sex; acromion to elbow crease to wrist crease) | https://pmc.ncbi.nlm.nih.gov/articles/PMC7543216/ |

## 6. The head by age (phase 3)

The values behind `figure.Head(age=...)`. Written before the builder. All lengths are in **head units**: the head is 1 from chin to crown, z from the chin, x from the middle line. Ages: infant 1 y, toddler 2, young child 5, older child 8, preteen 12, teenager 15, adult 18 to 40, middle age 50, elder 75; straight lines between.

### 6a. What has a source

| What | Value at 1, 2, 5, 8, 12, 15, adult | Source and strength |
|---|---|---|
| Head width over head height (ears excluded) | .75, .735, .74, .725, .705, .69, .69 | **1 to 8 y: calculated**, head width [22] over height, times the preset's heads (`ratios.py`: .74–.76, .73–.74, .72–.75, .72–.74); the head count is itself calculated (1a), so this is not a measurement of the ratio. **Measured** on the twins [6]: .70 / .72 at 11.7, .68 / .70 at 14.8 / 18.3. Adults [1]: .66 / .68 at 7.5 heads, .70 / .73 at 8. Middle and old age: no figure, the adult's |
| Head depth over head width | 1.29 | **Measured**, [22] ages 1 to 12; [1] adults 200 / 154 and 190 / 148 mm. Used at every age |
| Eye line, up from the chin | –, –, –, .40 (6.9 y: .35–.42), .435 (11 y: .42–.45), –, .48 (.46–.54) | Table 1c turned upside down: one population of children [8], a difference of two means, **weak**. Adults [1]. Values at 1, 2, 5 and 15 are **drawn by eye** along the measured direction (a child's eyes sit lower) |
| Face length, nose root to chin | about .45, .47, .50, .505, –, –, .52 | Calculated from [22] and [1] (`ratios.py`). **Not built as a control**: the kit has no nose root of its own; it agrees with eye lines that rise with age |
| Old age: direction only | larger eye sockets, less bone beside the nose and in front of the chin, sagging jaw line, deeper folds from nose to mouth, thinner lips, smaller eye openings, longer nose | Reviews and two small samples [16, 17, 19]. The **direction** is sourced; **every amount is drawn by eye** |
| Growing up: direction only | eyes large against the face, nose and mouth small, round face, high forehead, full cheeks | [4], an experiment on how cute faces look, and [3]. **Amounts drawn by eye** |

### 6b. The controls, age by age

`E` = drawn by eye, not measured. `S` = from the sources above (6a). Neutral is what `Head()` builds without `age` or `face`.

| Group | Control | Neutral | 1 | 2 | 5 | 8 | 12 | 15 | adult | 50 | 75 | Mark |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| upper skull | `width` (factor; head .770 wide at 1) | 1 | .974 | .955 | .961 | .942 | .916 | .896 | .896 | .896 | .896 | S |
| upper skull | `depth` (factor; head .881 deep at 1) | 1 | 1.098 | 1.076 | 1.083 | 1.062 | 1.032 | 1.01 | 1.01 | 1.01 | 1.01 | S |
| upper skull | `cranium` | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | E |
| upper skull | `forehead` | 0 | 1 | 0.8 | 0.5 | 0.2 | 0.1 | 0 | 0 | 0 | -0.2 | E |
| upper skull | `brow_ridge` | 0 | 0 | 0 | 0 | 0 | .1 | .2 | .45 | .5 | .55 | E |
| upper skull | `temple` (hollow) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.15 | 0.5 | 0.9 | E |
| eyes | `eye_z` | .40 | 0.345 | 0.378 | 0.388 | 0.4 | 0.42 | 0.455 | 0.47 | 0.47 | 0.47 | S at 8, 12, adult; else E |
| eyes | `eye_x` | .168 | .178 | .174 | .167 | .161 | .158 | .155 | .149 | .149 | .147 | E |
| eyes | `eye_width` | .165 | 0.18 | 0.175 | 0.168 | 0.16 | 0.155 | 0.15 | 0.13 | 0.13 | 0.126 | E |
| eyes | `eye_height` | .175 | 0.19 | 0.182 | 0.165 | 0.148 | 0.15 | 0.125 | 0.098 | 0.095 | 0.085 | E |
| eyes | `eye_tilt` (degrees) | 4 | 2 | 3 | 4 | 4 | 4 | 5 | 4 | -2 | -4 | E |
| eyes | `eye_depth` (socket) | 1 | .6 | .65 | .7 | .8 | .9 | 1.0 | 1.1 | 1.3 | 1.8 | E |
| eyes | `lid` (heavy upper lid) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.1 | 0.7 | 0.9 | E |
| eyes | `brow_height` | .16 | 0.165 | 0.16 | 0.16 | 0.155 | 0.155 | 0.15 | 0.14 | 0.14 | 0.155 | E |
| eyes | `brow_weight` | 1 | 0.5 | 0.55 | 0.7 | 0.85 | 0.95 | 1.15 | 1.5 | 1.15 | 0.6 | E |
| ears | `ear_z` | .36 | .33 | .34 | .35 | .36 | .38 | .39 | .40 | .40 | .39 | E |
| ears | `ear_size` | .17 | 0.16 | 0.165 | 0.172 | 0.175 | 0.172 | 0.17 | 0.17 | 0.19 | 0.215 | E |
| ears | `ear_out` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | .1 | E |
| nose | `nose` (size of the tip) | 1 | 0.2 | 0.45 | 0.55 | 0.75 | 0.8 | 0.85 | 0.9 | 0.95 | 1.05 | E |
| nose | `nose_z` (height of the tip) | .30 | 0.242 | 0.255 | 0.272 | 0.282 | 0.29 | 0.295 | 0.292 | 0.28 | 0.265 | E |
| nose | `bridge` | 1 | 0.1 | 0.2 | 0.4 | 0.65 | 0.6 | 1.3 | 1.8 | 1.85 | 1.9 | E |
| nose | `nose_width` | 1 | 0.7 | 0.75 | 0.85 | 0.9 | 0.95 | 1 | 1.2 | 1.3 | 1.4 | E |
| mouth | `mouth_z` | .165 | 0.122 | 0.142 | 0.15 | 0.158 | 0.165 | 0.168 | 0.182 | 0.175 | 0.168 | E |
| mouth | `mouth_width` | .075 | 0.055 | 0.058 | 0.068 | 0.078 | 0.08 | 0.083 | 0.095 | 0.095 | 0.095 | E |
| mouth | `mouth_curve` (up at the corners) | .5 | 0.6 | 0.6 | 0.55 | 0.55 | 0.5 | 0.45 | 0.3 | -0.15 | -0.35 | E |
| mouth | `lips` (fullness) | 1 | 0.8 | 0.9 | 1 | 1 | 1 | 1.1 | 0.9 | 0.6 | 0.3 | E |
| cheeks | `cheeks` (width of the lower face) | .5 | 1 | 0.75 | 0.65 | 0.5 | 0.45 | 0.35 | 0.2 | 0.25 | 0.25 | E |
| cheeks | `cheekbone` | 0 | 0 | 0 | 0 | 0 | .15 | .3 | .7 | .5 | .8 | E |
| cheeks | `cheek_fullness` | 0 | 1 | 0.55 | 0.4 | 0 | 0.15 | -0.1 | -0.3 | -0.5 | -0.8 | E |
| cheeks | `fold` (nose to mouth) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | E |
| jaw and chin | `jaw` (0 pointed, 1 square) | .35 | 0.5 | 0.42 | 0.33 | 0.32 | 0.25 | 0.5 | 0.8 | 0.75 | 0.65 | E |
| jaw and chin | `chin` (forward) | 0 | -0.2 | -0.2 | -0.15 | -0.1 | -0.05 | 0.3 | 0.6 | 0.55 | 0.6 | E |
| jaw and chin | `chin_round` (round from below) | 0 | 1 | 0.55 | 0.4 | 0 | 0 | 0 | 0 | 0 | 0 | E |
| jaw and chin | `jowl` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0.85 | 1 | E |

### 6c. What a check may say

- **A grown head wider than .74** of its height (`age` 15 and over): wider than the measured grown heads are on average (.66 to .73).
- **Eyes at .47 or higher** at ages 6.9 to 9: that is where grown people have them; the measured children have .35 to .42 (a difference of group means).
- **Eyes under .43** from 18 years: measured adults have .46 to .54.
- Nothing else. Every other value in 6b has no measurement behind its amount, and from 9 to 18 and under 6.9 years the eye line has none either.

**These are limits on means, and single people lie outside them.** In the twins [6], girls of 18.3 have a breadth of 14.6 ± 0.52 cm and a head height of 20.8 ± 1.03 cm: a ratio of about .70 with a spread of .03 to .04, so **about 11 to 19 % of those girls are over .74** (boys of 14.8: 3 to 9 %; a calculation for a correlation of 0 to .5 between the two and a normal spread, not a count). For that reason each is a note and never more. A realistic head of another build needs limits of its own.

### 6d. What was built, and how it looks

`figure.Head(age=...)` builds the table of 6b; `face_sheets.py` in this folder makes both pictures: heads at one size, bare so that only the face can tell the age, and and in cel shading with hair (grey for the elder) and without.

![The nine ages: front, three quarters, side, and cel shaded with hair and bare](face_ages.png)

![Every control at both ends](face_controls.png)

Judged by the builder in cel and clay. In the first review two readers without labels put nine shuffled heads of this table's predecessor, and of the reviewer's variant, in the right order. In the second, a reader given the three sheets of the merged values put all in the right order; the rows for 2, 12, 15 and 50 years changed after it and have not been read blind.

**The jaw from the side** has an angle and a neck under it on heads with `age=` or `face=` (drawn by eye); a plain head keeps the straight line it had.

- **Reads:** the infant and the toddler by a chin that is round from below, full cheeks, low large eyes and a very small nose and mouth; at 5 and 8 the lower face narrows and lengthens. The adult against the teenager by a square jaw line, small eyes, heavy brows and the bridge of the nose. Middle age and the elder by a drawn fold from nose to mouth, lids, a downturned mouth, and in the elder thin brows and a long nose.
- **Weak:** 1 against 2 years is slight, and 8 against 12. Adult against middle age with hair is close. The elder has no wrinkles beyond the fold, and hair is the user's choice (phase 4, and issue 18).
- **Of the kit's head, as it was before:** the ears are plain paddles, the nose from the front is one tick with a small patch of shade under a grown one, the crown is pointed, faint bands cross the forehead, and drawn anime eyes stay large at every age.
- **Controls that show little** in flat light, but in clay and from the side: `brow_ridge`, `eye_depth`, `bridge`, `lips`, `cheekbone`.
