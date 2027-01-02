# Four-legged skeletons and gaits (issue 8, phase 1)

Written 2 January 2027, before the code. Marks on every number: **[R]** read in the source itself, **[S]** seen in a search result or an older summary in this repo, page not opened, **[M]** measured here in Blender 5.3.1, **[C]** calculated from [R] or [M], **[H]** set by the author (house value).

Reach: only PubMed Central and GitHub open from this environment, and PubMed Central began to ask for a bot check after nine papers. Journal sites, theses and university repositories are closed. No textbook was opened.

## 1. Where the joints sit, and segment lengths

A leg has four long parts, top down. Front: shoulder blade, upper arm, forearm, forefoot. Hind: thigh, shank, hind foot (the pelvis carries it). The paw or hoof comes after.

| Share of the leg's length | Blade / thigh | Upper arm / shank | Forearm / foot | Forefoot, toes |
|---|---|---|---|---|
| Beagle, front [R 1] | 28 | 25 | 28 | 20 |
| Beagle, hind [R 1] | 36 | 34 | 30 (foot with toes) | |
| Cat, front, toes left out [C from R 2] | 24 | 34 | 31 | 11 |
| Horse rig, front: 5 bones + hoof [M 3] | 26 | 21 | 22 | 16, 8, 7 |
| Horse rig, hind [M 3] | 26 | 32 | 28 | 7, 8 |
| Wolf rig, front [M 3] | 21 | 27 | 28 | 14, 9 |
| Wolf rig, hind [M 3] | 31 | 34 | 24 | 11 |
| Cat rig, front [M 3] | 25 | 29 | 34 | 5, 6 |
| Cat rig, hind [M 3] | 28 | 31 | 33 | 8 |

They differ: the horse rig's upper arm is a fifth of the leg, the cat's a third. The rigs are an artist's work, not a skeleton. No fox table and no measured horse table was found. A body's own rig points win over every share here; the shares are for what a body does not say (above all the shoulder blade).

Stances: the whole foot on the ground (bear, person), the toes (dog, cat, fox), the hoof (horse, cow, deer) [S 4]. On toes and hoof the joint that looks like a backward knee is the ankle (hock); the knee sits high and points forward; the horse's front "knee" is the wrist [S 4].

## 2. Which way each joint bends, and how far

Standing, seen from the side: elbow points back, knee forward [R 5]; hock points back, wrist folds the paw back [S 4; M 3]. None is drawn straight, so that the fold has a direction.

Range as the angle between the two bones (180 straight, over 180 bent past straight). French Bulldog, 20 dogs, lying, goniometer [R 6]:

| Joint | Most folded | Most open |
|---|---|---|
| shoulder (against the blade's spine) | 51 | 160 |
| elbow | 50 | 174 |
| wrist | 32 | 204 |
| hip (against the pelvis) | 58 | 180 |
| knee | 58 | 173 |
| hock | 40 | 188 |

Standard deviations 6 to 20 degrees. Breeds differ; one table does not serve all [R 6]. Cat hip 33 to 165 [S 7]. Horse wrist folded about 26 to 40 and fetlock about 106 to 116 by two instruments [S 8], with the zero not stated, so **no horse table**. The dog's is held against legs on toes only; on a hoof or whole foot a wrong-way joint is a should fix and a range passed a note [H]. The Bulldog paper calls its ranges close to Labradors' but prints none, so they are not widened. Fetlock and toe have no usable number: [H].

## 3. The shoulder blade

No collarbone ties the front leg to the trunk; the rib cage hangs in muscle between the blades [S 9]. The blade turns and slides, is the main mover of a Beagle's front leg [S 9], and is functionally the front leg's "thigh" [R 1]. A pony's blade turned 23 to 28 degrees a stride [S 9]. So: one bone per side that hangs from the spine without touching it, and swings with its leg. The kit gives it half of the leg's swing, 25 degrees each way at most [H].

## 4. Walk and trot

| | Walk | Trot |
|---|---|---|
| Order | hind, then the front on the same side, then the other side: LH, LF, RH, RF [R 10, 11] | diagonal pairs together [R 10, 11] |
| A front foot lands after the hind of its side | a quarter cycle [R 10, 11] | half a cycle [R 11] |
| Share of the cycle a foot stands | over half [R 10, 12]; dogs 58 (paw going backward) [R 13], Beagle 60 [S 14] | under half [R 11]; Beagle 42 [S 14]; collected horse trot has 9 % in the air per half [R 11] |
| Kit | 60 [H, from the row above] | 44, on whole frames rounded down, at least one frame in the air after each pair [H] |

In the walk the hind paw comes down about on the print of the front paw of its side (Univ. of Minnesota, gaits page) [S]. Measured on the kit's two bodies: dog about 1 cm behind it or less, horse 5 cm ahead (stride 136 cm) [M]; on long bodies it lands short and on short ones past, and `gait` prints how far. No source read gives a size for the sideways shift of hips and chest over the standing legs: it is built small at house sizes, and can be turned off [H].

Speed goes with size through v² / (g × hip height). Horses change walk to trot at about .35 (Griffin 2004, as quoted in source 10) [S]. Worked from a horse study (1.06 and 2.32 m/s, head bobbing at 1.5 and 2.5 Hz, twice a stride) [R 15] and a hip height of 1.41 m [M 3]: v²/gh .08 and .39, stride 1.0 and 1.3 hip heights [C]. The two horses are not the same, so treat this as rough. Kit: walk .15 with a stride taken from the body (the hind foot lands where the front one stood, .9 to 1.7 hip heights; four hoofs .136, and 1.11 where the body's own is near it), trot .70 with 1.7, both shortened until no legs of a side cross [H].

## 5. Head and back

Horses walking and trotting, three animals [R 15] (height 165 cm):

| | Walk | Trot |
|---|---|---|
| Trunk pitch, end to end, degrees | 6 | 2 |
| Neck pitch in space, degrees | 10 | 4 |
| Head pitch in space, degrees | 9 | 5 |
| Rise and fall: withers, rump, ear, cm | 7, 10, 12 | 9, 9, 9 |

- Walk: head and neck nod as one piece, twice a stride, the head's pitch in step with its height; the nod helps lift each front leg into its swing [R 15].
- Trot: neck and back move as one, and little [R 15].
- The body is highest over the standing leg in the walk and lowest there in the trot [R 11].
- Dogs: no numbers found for back or head. The horse's are used for every animal [H].
- Tail: nothing found. The kit lets it follow the hips late [H].

## Sources

1. Schilling group, Beagle limb growth, BMC Vet Res 2013, https://pmc.ncbi.nlm.nih.gov/articles/PMC4124762 (values at 51 weeks)
2. Cat forelimb model, preprint (not reviewed), table of six cats, https://pmc.ncbi.nlm.nih.gov/articles/PMC11275737
3. Rigify metarigs shipped with Blender 5.3.1: `Animals/horse`, `wolf`, `cat`
4. Section 5 of `reports/Anatomy for modelling and rigging.md` (Berkeley vertebrate morphology; Line of Action)
5. Dog planar covariation, PLoS One 2015, https://pmc.ncbi.nlm.nih.gov/articles/PMC4517757
6. French Bulldog goniometry, Front Vet Sci 2019, https://pmc.ncbi.nlm.nih.gov/articles/PMC6923198
7. Jaeger et al., cat goniometry, AJVR 2007, https://pubmed.ncbi.nlm.nih.gov/17669021/
8. Horse goniometer comparison, Animals 2020, https://doi.org/10.3390/ani10122436
9. Section 5 of the report (Univ. of Minnesota anatomy; Andrada 2017; pony fluoroscopy)
10. Gait classification by pattern recognition, J R Soc Interface 2008, https://pmc.ncbi.nlm.nih.gov/articles/PMC2658658
11. Dressage horse trot, Animals 2019, https://pmc.ncbi.nlm.nih.gov/articles/PMC6826507
12. Gaits for robots and animals, Front Robot AI 2018, https://pmc.ncbi.nlm.nih.gov/articles/PMC7805771
13. As source 5
14. Four dog breeds by fluoroscopy, Sci Rep 2018, https://www.nature.com/articles/s41598-018-34310-0
15. Horse head, neck and trunk, J Exp Biol 2008, https://pmc.ncbi.nlm.nih.gov/articles/PMC2768006

Not found or not opened: Alexander and Jayes 1983 (stride against speed), Hildebrand, Jaegger 2002 (Labrador ranges), any measured horse segment table, any fox.
