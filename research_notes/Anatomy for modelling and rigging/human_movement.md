# Human movement for keyframe animators: gait, counter-motion, balance, timing and common faults

Access note for the report writer: this session's network blocked almost every reference host (physio-pedia.com, wikipedia.org, ncbi.nlm.nih.gov, ouhsc.edu, core.ac.uk, sfu.ca, archive.org, mocap.cs.cmu.edu and others). Only github.com and arxiv.org pages could be opened directly; those are marked **[opened]**. Every other source below was read through search-engine extracts of the page, not the page itself, so exact wording and table layout were not checked. Perry's, Whittle's, Winter's and Williams's books could not be opened at all. Where the search tool returned several papers together without saying which statement came from which, I link the most likely one; the PMC and PubMed links in the running, landing, gait-initiation and walking-speed bullets are the ones most exposed to this and should be spot-checked before a number is quoted with a named author. Anything I know from training but could not source this session is kept out of "Cited Findings" and listed under "Gaps" or "Inferences", labelled "background, unverified".

Conventions used throughout (clinical gait convention): angles are in degrees relative to anatomical standing neutral (0). Hip flexion (thigh forward) positive, extension negative. Knee flexion positive (the knee has no negative range). Ankle dorsiflexion (toes up) positive, plantarflexion (toes down) negative. Gait cycle percent runs from one heel strike (0 %) to the next heel strike of the same foot (100 %). "Step" is one foot to the other foot; "stride" is two steps.

---

## 1. The walking gait cycle in percent and the sagittal joint angle curves

### Takeaway
The brief's numbers hold up: stance about 60 %, swing about 40 %, toe-off at 60 to 62 %, knee about 5 degrees at contact, 15 to 20 in loading, near-straight through mid and terminal stance, 40 at toe-off and a 60 to 65 degree peak in early swing; ankle 0, then 5 plantarflexion, 10 dorsiflexion late stance, 15 to 20 plantarflexion at toe-off. The one real trap is the hip: sources quote either "20 flexion to 20 extension" (thigh relative to vertical, Rancho/Perry style) or "30 flexion to 10 extension" (thigh relative to a pelvis that is itself tipped forward about 10 degrees), and a rig needs to know which one it is being given.

### Cited Findings

Phase structure
- Stance is about 60 % of the cycle and swing about 40 %; loading response 0 to 10 % and pre-swing 50 to 60 % on one university teaching page (the search tool did not say which of two it was) — [OUHSC gait terms](https://ouhsc.edu/bserdac/dthompso/web/gait/terms.htm); [CalState Human Neuromechanics, Introduction to Human Gait](https://pressbooks.calstate.edu/humanneuromechanics/?p=48)
- Slightly different boundaries elsewhere: loading response 2 to 12 %, pre-swing 50 to 62 %, terminal swing 87 to 100 % — [AAPM&R, Biomechanics of normal gait](https://now.aapmr.org/biomechanics-normal-gait/)
- Another set: loading response 0 to 12 %, mid-stance 12 to 30 %, terminal stance 30 to 50 %, pre-swing 50 to 62 % (reported by search as being in the paper body; the abstract, which I opened, does not contain them) — [Semwal, arXiv 1710.06548](https://arxiv.org/abs/1710.06548)
- Swing starts at about 60 % of the cycle; toe-off listed at 60 % — [PMC555760 Table 3](https://pmc.ncbi.nlm.nih.gov/articles/PMC555760/table/T3); [Newcastle FRCS normal gait slides](https://lists.ncl.ac.uk/wws/d_read/orthnorth/Basic%20Science%202013/Normal%20gait%20-%20FRCS%20revision.pdf)
- Stance is divided into three ankle "rockers": heel rocker 0 to 20 % of stance, ankle rocker 20 to 80 % of stance, forefoot rocker 80 to 100 % of stance (percent of stance, not of the cycle) — [PMC2872085 Table 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC2872085/table/T2)
- The heel rocker helps weight transfer in the first double support and the forefoot rocker in the last double support — [PMC8790265](https://pmc.ncbi.nlm.nih.gov/articles/PMC8790265)

Joint angles phase by phase (Rancho Los Amigos observational framework, teaching slide deck; "hip" here is thigh relative to vertical)

| Phase | Hip | Knee | Ankle |
|---|---|---|---|
| Initial contact | 20 flexion | 5 flexion | 0 |
| Loading response | 20 flexion | 15 flexion | 5 plantarflexion |
| Mid-stance | 0 | 5 flexion | 5 dorsiflexion |
| Terminal stance | 20 extension ("apparent"; part comes from pelvic rotation) | 5 flexion | 10 dorsiflexion |
| Pre-swing | 10 extension ("apparent hyperextension") | 40 flexion | 15 plantarflexion |
| Initial swing | 15 flexion | 60 flexion | 5 plantarflexion |
| Mid-swing | 25 flexion | 25 flexion | 0 |
| Terminal swing | 20 flexion | 5 flexion | 0 |

— [Gait joint angles slide deck (SlideShare)](https://www.slideshare.net/slideshow/gait-joint-angles/62909465)

Cross-checks from other sources
- Hip: about 30 degrees flexion and 10 degrees extension from neutral are needed for normal walking; maximal extension of 10 to 15 degrees is reached right before toe-off — [Wikipedia, Lower-limb walking pattern](https://www.wikipedia.com/wiki/Lower-limb_walking_pattern)
- Hip: 10 degrees extension during 30 to 50 % of the cycle; the hip ends stance and begins swing near 0 — [PMC555760 Table 3](https://pmc.ncbi.nlm.nih.gov/articles/PMC555760/table/T3)
- Knee: 20 degrees flexion in stance, 40 and 60 degrees in swing — [PMC555760 Table 3](https://pmc.ncbi.nlm.nih.gov/articles/PMC555760/table/T3)
- Knee: maximum flexion in swing is about 60 degrees — [Wikipedia, Lower-limb walking pattern](https://www.wikipedia.com/wiki/Lower-limb_walking_pattern)
- Knee: up to 65 degrees during initial swing — [University of Missouri PM&R, Normal Gait](https://medicine.missouri.edu/sites/default/files/pm-r/Normal_Gait.pdf)
- Ankle: maximum 15 to 20 degrees plantarflexion right before push-off; 20 degrees plantarflexion at end of stance in the PMC table — [Wikipedia, Lower-limb walking pattern](https://www.wikipedia.com/wiki/Lower-limb_walking_pattern); [PMC555760 Table 3](https://pmc.ncbi.nlm.nih.gov/articles/PMC555760/table/T3)
- The pelvis sits at about 10 degrees of anterior tilt on average during gait in a study of 20 healthy adults aged 21 to 40 at self-selected speed; in the pelvic reference frame rotation had the largest range and tilt the smallest — [Chung et al. 2010, J NeuroEng Rehabil 7:9](https://jneuroengrehab.biomedcentral.com/track/pdf/10.1186/1743-0003-7-9)
- In a comparison textbook passage on running, walking is given as 60 degrees maximum swing knee flexion and only about 25 degrees of swing hip flexion (the search tool did not attribute this cleanly; most likely this chapter) — [Taylor & Francis chapter, running vs walking](https://www.taylorfrancis.com/books/e/9780203488300/chapters/10.4324/9780203488300-34)
- The authoritative table is Appendix A "Normative Joint Motion" of Perry and Burnfield, 2nd edition 2010; it was not retrievable — [Routledge listing](https://www.routledge.com/Gait-Analysis-Normal-and-Pathological-Function/Perry-Burnfield/p/book/9781003525592)

### Inferences
- **Why the hip is quoted two ways.** The Rancho deck's 20 flexion to 20 extension is thigh against vertical. Motion-lab plots give 30 flexion to 10 extension because they measure thigh against a pelvis that is tilted forward about 10 degrees (Chung 2010). 20 + 10 = 30 and 20 - 10 = 10, so the two agree. On a Blender rig the thigh bone is a child of the hips bone: if the hips bone is modelled level (no built-in anterior tilt), key the thigh with the thigh-to-vertical numbers (+20 to about -15 or -20) and let pelvic yaw supply the rest of the trailing-leg reach; if the pelvis is tilted in the rest pose, use +30 to -10.
- **Keyframe table for one leg, 24 frames per stride (12 per step, "on 12s", 24 fps).** Frame = percent x 0.24. Values are the sourced Rancho numbers, placed at the phase boundaries; knee and ankle are relative to their parent bone.

| Frame (0-based) | % | Event | Thigh vs vertical | Knee | Ankle | Foot on ground |
|---|---|---|---|---|---|---|
| 0 | 0 | heel strike | +20 | 5 | 0 | heel only, toes up |
| 2 to 3 | 10 to 12 | end of loading, other foot leaves | +15 to +20 | 15 to 20 | -5 | flat |
| 7 | 30 | end of mid-stance, other foot passing | 0 | 5 | +5 | flat |
| 12 | 50 | end of terminal stance, other heel strikes | -20 (hip joint about -10) | 5 | +10 | heel up, ball down |
| 14 to 15 | 60 to 62 | toe-off | -10 | 40 | -15 to -20 | toe tip leaves |
| 17 to 18 | 73 to 75 | end of initial swing, feet adjacent | +15 | 60 to 65 | -5 | in air |
| 21 | 87 | end of mid-swing, shin vertical | +25 | 25 | 0 | in air |
| 24 | 100 | next heel strike | +20 | 5 | 0 | heel |

- For other tempos multiply the percent by (frames per stride / 100). At a clinical preferred cadence of about 112 steps/min the stride is 1.07 s: stance about 0.64 s, swing about 0.43 s, each double support about 0.11 to 0.13 s (arithmetic from the percentages and the cadence in section 3).
- The knee makes **two** flexion waves per cycle: a small one (15 to 20 degrees, loading response) and a big one (60 to 65 degrees, early swing). A scripted walk with a single knee bend per cycle is the most common reason the stance leg looks like a stilt or the body fails to "take weight".
- Peak knee flexion (frame 17 to 18) comes **before** peak hip flexion (frame 21): the heel is lifted behind first, then the thigh swings through, then the shin unfolds. Keying both peaks on the passing frame makes a marching, piston-like leg.
- The knee is already at 40 degrees at toe-off although the hip is still extended: the knee starts bending in pre-swing while the toe is still on the ground. Keeping the trailing leg straight until the foot leaves is a fault.
- The ankle goes from +10 to about -15/-20 in roughly 10 to 12 % of the cycle (about 3 frames at 24 fps on 12s): the push-off is the fastest ankle motion in the cycle and should not be eased.

### Gaps
- Perry and Burnfield's Appendix A, Whittle and Winter could not be opened, so the exact percent at which each peak falls (for example peak swing knee flexion at about 70 to 75 %, peak stance knee flexion at about 12 to 15 %, peak plantarflexion just after toe-off at about 62 to 65 %) is background, unverified. The Rancho deck gives values per phase, not per percent.
- Rancho phase boundaries as usually taught (initial contact 0 to 2, loading response 2 to 12, mid-stance 12 to 31, terminal stance 31 to 50, pre-swing 50 to 62, initial swing 62 to 75, mid-swing 75 to 87, terminal swing 87 to 100) are background, unverified; the search confirmed only the pieces listed above and showed that sources differ by about 2 % at each boundary.
- Foot-to-floor angle at heel strike (about 20 to 25 degrees toes-up in textbooks) and minimum toe clearance in mid-swing (about 1 to 2 cm in the literature) are background, unverified; no source was returned.
- The published normative datasets named in the brief (Schwartz 2008, Bovi 2011, Fukuchi 2018) were not reachable; no search extract described them.
- Frontal and transverse hip/knee curves (hip adduction about 5 degrees in early stance, tibial rotation) were not researched.

---

## 2. Determinants of gait and trunk motion: pelvis, centre of mass, shoulders, arms, head

### Takeaway
The classic figures are confirmed as teaching values: pelvic rotation about 4 degrees each way (8 total), pelvic drop on the swing side about 4 to 5 degrees, vertical centre-of-mass travel about 5 cm (low in double support, high in mid-stance, two cycles per stride) and side-to-side travel about 6 cm total in one source (the brief's 4 to 5 cm was not confirmed). The 1953 explanation of **why** these motions exist has been refuted, but the motions themselves are real and are exactly what a stiff scripted walk is missing. Arm swing is small in the clinic (20 to 25 degrees total at the shoulder, 15 to 30 at the elbow), largely passive, and opposite to the legs; the thorax counter-rotates against the pelvis only at normal and faster speeds.

### Cited Findings

The six determinants and their numbers
- Saunders, Inman and Eberhart (1953, J Bone Joint Surg 35A:543-558) proposed six determinants that reduce centre-of-mass displacement: pelvic rotation (transverse plane), pelvic tilt/list (coronal plane), stance-phase knee flexion, foot and knee mechanisms, and hip adduction (lateral displacement of the pelvis) — [Lin, Gfoehler and Pandy 2014, J Biomech](https://www.doi.org/10.1016/j.jbiomech.2014.02.002)
- Pelvic rotation averages about 4 degrees to either side of the central axis, 8 degrees in total, and was credited with cutting vertical displacement by about 3/8 inch; pelvic tilt was credited with about 1/8 inch — [Determinants of gait slide deck (SlideShare)](https://www.slideshare.net/UmaMaheshwariJ3/determenent-of-gait2ppt)
- Forward rotation of the pelvis is on the swing-leg side, said to prevent an excessive drop of the centre of gravity in double support — [OUHSC, Pelvic rotation](https://ouhsc.edu/bserdac/dthompso/web/gait/knmatics/detrot.htm)
- Pelvic list is a controlled drop of the pelvis on the swing side during single-limb support; one kinesiology text gives a biphasic excursion of 4 degrees from the average position — [Gait phases, kinetics, kinematics (Scribd)](https://www.scribd.com/doc/299859555/Gait-Phases-Kinetics-Kinema-Tics)
- The centre of gravity follows a smooth sinusoid vertically with an amplitude of about 5 cm (2 inches) in a normal adult male, and a sinusoid sideways of about 6 cm in total; it is lowest in double support and highest in mid-stance; the greatest sideways excursion comes at the end of mid-stance — [OUHSC, Kinematic analyses of gait](https://ouhsc.edu/bserdac/dthompso/web/gait/knmatics/gait.htm)
- The centre-of-mass path seen from the front is a curved figure-of-eight — [PMC2270143](https://pmc.ncbi.nlm.nih.gov/articles/PMC2270143/figure/fig07)

Later critiques (why the theory is wrong but the motion is real)
- Pelvic list was found to have virtually no effect on the vertical excursion of the trunk; stance-phase knee flexion did not significantly reduce vertical displacement; pelvic rotation had little effect on smoothing the centre-of-mass path. "Upon receiving that scrutiny, it has not prevailed" — [Kuo and Donelan 2010, Phys Ther review](https://pmc.ncbi.nlm.nih.gov/articles/PMC2816028)
- Kerrigan et al. 2001, 30 able-bodied walkers: pelvic rotation accounted for only about 12 % of the reduction in vertical centre-of-mass displacement — [Quantification of pelvic rotation as a determinant of gait](https://acnpsearch.tweb-dev.unibo.it/singlejournalindex/79213285)
- Lin, Gfoehler and Pandy 2014: hip flexion, stance knee flexion and the ankle-foot interaction are the major determinants of centre-of-mass motion in the sagittal plane; pelvic rotation and pelvic list contribute little to vertical displacement at all walking speeds — [Lin et al. 2014](https://www.doi.org/10.1016/j.jbiomech.2014.02.002)
- Each of the first three determinants has only a minor effect on vertical displacement — [Sekiya, Jpn J Rehabil Med 45(10):668](https://www.jstage.jst.go.jp/article/jjrmc/45/10/45_10_668/_article/-char/en)
- The modern view is an inverted pendulum: metabolic cost does not depend on centre-of-mass displacement as such; muscles spend energy doing work and also producing force without work — [ASB symposium, Modern perspectives on the six determinants (SlideShare copy)](https://www.slideshare.net/wiamjarrar/normal-gait)

Thorax against pelvis
- At low walking speeds thorax and pelvis rotate nearly in phase; the relative phase moves toward anti-phase (counter-rotation) as speed rises — [Lamoth et al. 2002, PubMed 11840116](https://pubmed.ncbi.nlm.nih.gov/11840116/)
- Above about 3 km/h (0.83 m/s) transverse pelvic rotation lengthens the step, and the thorax counter-rotates, which limits whole-body angular momentum about the vertical and helps the arm swing — [Bruijn et al. 2008, PubMed 17669652](https://pubmed.ncbi.nlm.nih.gov/17669652)
- In women on a treadmill the time thorax and pelvis spent in phase fell by about 32 % as speed increased — [University of Groningen, thorax-lumbar-pelvis at three velocities](https://research.rug.nl/en/publications/interaction-between-thorax-lumbar-and-pelvis-movements-in-the-tra/)
- People with low back pain show a more rigid, less variable pelvis-thorax coordination, with no significant difference in the size of the rotations themselves — [Lamoth et al. 2002](https://pubmed.ncbi.nlm.nih.gov/11840116/)

Arm swing
- Shoulder flexion-extension range during typical gait is 20 to 25 degrees, shoulder axial rotation 12 to 14 degrees, shoulder ab/adduction 5 to 15 degrees; elbow flexion-extension 15 to 30 degrees, taking place in flexion (the elbow does not reach straight); wrist about 10 degrees; ranges grow with walking speed; normative arm data are scarce — [Gait and Posture 2018 arm-swing paper, Hasselt University copy](https://documentserver.uhasselt.be//bitstream/1942/26634/1/1-s2.0-S0966636218313006-main.pdf)
- Shoulder and elbow range, angular velocity and acceleration all rise with walking speed — [Applied Sciences 15(12):6593](https://mdpi.com/2076-3417/15/12/6593)
- A passive walking model with free-swinging arms, with no shoulder torque at all, produces human-like arm swing; in 10 people normal swing needed little shoulder torque; holding the arms still cost 12 % more metabolic energy and raised the vertical ground reaction moment by 63 %; swinging each arm **with** the same-side leg ("anti-normal") cost 26 % more — [Collins, Adamczyk and Kuo 2009, Proc R Soc B](https://pmc.ncbi.nlm.nih.gov/articles/PMC2817299)

Head
- Across walking, walking in place, running in place and hopping, head rotation in the sagittal (Frankfort) plane never exceeded 20 degrees, while vertical head translation ranged from 1 to 25 cm and 0.15 to 1.8 m/s across the tasks; residual head pitch compensates for the translation — [Pozzo, Berthoz and Lefort 1990, Exp Brain Res](https://www.doi.org/10.1007/BF00230842)
- Treadmill walking 0.6 to 2.2 m/s: up to 1.2 m/s there is little head pitch in space and head-on-trunk pitch cancels trunk pitch; above 1.2 m/s head pitch is coherent with and compensates for vertical head translation — [Hirasaki et al. 1999, Exp Brain Res](https://link.springer.com/doi/10.1007/s002210050781)
- Reviews note humans still make visible head pitch and yaw during walking compared with horses, so "stable" means rotation-limited, not rigid — [PMC4986613](https://pmc.ncbi.nlm.nih.gov/articles/PMC4986613)

Sex and age
- Women over 30 showed greater pelvic drop (49 %) and pelvic tilt (35 %) than younger women; men's sagittal pelvis and hip kinematics did not change with age (200 healthy adults, 19 to 60) — [Mullerpatan et al. 2025, Front Bioeng Biotechnol](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11757870/)

### Inferences
- **Keys for the trunk on a 24-frame stride** (derived from the cited numbers; R = right leg heel strike at frame 0):
  - Hips yaw: right side forward +4 at frame 0, left side forward (-4) at frame 12, passing through 0 near frames 6 to 7 and 18 to 19. One cycle per stride.
  - Hips roll (list): the side of the **swing** leg drops 4 to 5 degrees during single support; level at the two double supports. So right leg stance (frames 3 to 12): left hip low; left leg stance (15 to 24): right hip low. One cycle per stride. Seen from the front, the stance-side hip is the high one and juts sideways.
  - Hips height: lowest in the middle of each double support (about frames 1 to 2 and 13 to 14), highest at mid-stance (about frames 7 and 19); peak-to-peak about 5 cm on an adult, i.e. about 3 % of standing height (5 / 175 cm), **two** cycles per stride.
  - Hips sideways: toward the stance foot, peak at the end of mid-stance (about frames 7 and 19); about 3 cm each side of centre (6 cm total), one cycle per stride.
  - Chest yaw: opposite to the hips at normal speed (left shoulder forward when the right leg is forward), a few degrees; nearly in phase with the hips in a very slow walk or shuffle.
  - Upper arm: opposite to the same-side thigh. Clinical total range is only 20 to 25 degrees, so about +15 forward to -10 back is in range; elbow about 10 to 15 degrees bent at the back of the swing and 30 to 40 at the front (total elbow range 15 to 30). Which end of the swing has the larger elbow bend was not stated in the extracts; forward is the conventional teaching.
  - Head: counter-pitch slightly (nose down as the body rises) and do not copy the hip roll and yaw up the chain; the neck and head should cancel most of the chest rotation so the face keeps pointing along the line of travel.
- Vertical bob and side sway are out of step with each other: the body is at its **highest and most sideways at the same moment** (mid-stance over the support foot) and lowest and centred in double support. That is what draws the figure-of-eight.
- Why animators exaggerate: clinical pelvis and arm values are small enough (4 degrees, 5 cm, 20 degrees) that on a stylised or short-limbed character at screen size they read as "nothing moving". Doubling pelvic yaw and roll and arm swing is normal practice for readability and to show weight; it only goes wrong if the phase is wrong.
- Because arm swing is essentially a pendulum driven by the trunk (Collins 2009), the believable way to script it is as a delayed consequence of chest counter-rotation: shoulder first, elbow a couple of frames later, wrist later still. Keying the hand to hit its extreme on the same frame as the foot contact gives the "toy soldier" look.

### Gaps
- No extract gave a measured amplitude for thorax or shoulder-girdle rotation during normal walking, or the exact phase at which pelvic list peaks. Background, unverified: thorax about 3 to 5 degrees each way; pelvic list peaks just after the opposite toe-off (about 12 to 20 % of the cycle).
- The brief's lateral shift of "about 2 cm each way, 4 to 5 cm total" was not confirmed; the only figure found was about 6 cm total. Speed dependence of centre-of-mass travel (Orendurff 2004; Gard and Childress) could not be retrieved. Background, unverified: vertical travel grows with speed (roughly 3 cm slow to 5 cm fast) while sideways travel shrinks (roughly 7 cm slow to 4 cm fast).
- The 1953 paper itself, and the figure "5 degrees" for pelvic list, were not confirmed at a primary source; the nearest sourced figure is 4 degrees.
- No source split shoulder swing into forward and backward parts; the brief's "20 to 25 forward, less back" is larger than the 20 to 25 degree **total** range found. Meyns et al. 2013 was not retrieved.
- Head vertical travel specifically during walking (as opposed to the 1 to 25 cm span across four tasks) was not found.

---

## 3. Typical numbers: speed, cadence, step length, width, foot angle, frames per step

### Takeaway
Healthy adults choose about 1.2 to 1.4 m/s, 100 to 120 steps per minute and a step of about 0.6 to 0.8 m; step width is 7 to 12 cm and the feet turn out 6 to 7 degrees. At 24 fps that is 12 to 14 frames per step, so Williams's "12 frames a step" is a real but brisk walk, and a 16-frame step is a genuine stroll.

### Cited Findings

Speed
- Bohannon 1997: mean comfortable gait speed ranged from 127.2 cm/s (women in their 70s) to 146.2 cm/s (men in their 40s); men in their 20s about 139.3 cm/s. Mean maximum gait speed ranged from 174.9 cm/s (women in their 70s) to about 253 cm/s (men in their 20s). Maximum speed falls faster with age than comfortable speed (the copy found was garbled; check the journal) — [Bohannon 1997, Scribd copy](https://www.scribd.com/document/496336140/26-1-15)
- Bohannon and Andrews 2011 meta-analysis: 1.36 m/s for men 20 to 29 and 1.34 m/s for women 20 to 29 — [Walking speed: age and sex specific normative values (University of Toronto PT handout)](https://www.physicaltherapy.utoronto.ca/sites/default/files/assets/files/11walking-speed-age-and-sex-specific-normative-values-final.pdf)
- A 4-metre test study reported mean usual gait speed 1.12 m/s and mean maximum 1.61 m/s; women 80 to 85 were slowest at 0.95 m/s — [PMC6363908](https://pmc.ncbi.nlm.nih.gov/articles/PMC6363908)
- Japanese cohort of 2,547 older adults, daily-living walking: 1.37 m/s at 60 to 64 falling to 1.23 m/s at 80+; cadence stayed 115 to 118 steps/min; step length fell from about 69 to about 64 cm — [PMC7496516](https://pmc.ncbi.nlm.nih.gov/articles/PMC7496516/table/ggi13931-tbl-0002)
- By decade in another study: about 1.16 to 1.19 m/s through the 60s and 0.94 m/s at 70+; cadence 102 to 112 steps/min; step length 0.52 to 0.67 m — [PMC6660692](https://pmc.ncbi.nlm.nih.gov/articles/PMC6660692/table/Tab2)
- People generally walk below about 2.0 m/s and run above it — [PMC8629136](https://pmc.ncbi.nlm.nih.gov/articles/PMC8629136)

Cadence, step and stride
- Slow / preferred / fast walking in one dataset: cadence 95.7 / 111.9 / 126.5 steps/min and step length 0.59 / 0.71 / 0.84 m (table attribution by the search tool was loose; most likely this one) — [J NeuroEng Rehabil 6:9, Table 1](https://jneuroengrehab.biomedcentral.com/articles/10.1186/1743-0003-6-9/tables/1)
- Murray's classic data: mean step length 79 cm for men and 66 cm for women; cadence about 117 steps/min — [OUHSC, Stride analysis](https://ouhsc.edu/bserdac/dthompso/web/gait/KNMATICS/stride.htm)
- Self-selected step length about 0.75 m for men, slightly less for women because of shorter legs — [Wikipedia, Effect of gait parameters on energetic cost](https://www.wikipedia.org/wiki/Effect_of_gait_parameters_on_energetic_cost)
- Sex: women 1.11 m/s vs men 1.14 m/s; women's cadence higher (about 113 vs 110 steps/min); men's stride longer (about 1.23 vs 1.19 m) — [PMC3124580](https://pmc.ncbi.nlm.nih.gov/articles/PMC3124580/table/T2)
- After adjusting for height, women walk significantly faster and with a longer step than men — [PMC7522423](https://pmc.ncbi.nlm.nih.gov/articles/PMC7522423)
- 239 adults aged 19 to 90: preferred speed and stride length decline with age; cadence was not associated with age, height or weight — [PubMed 11292147](https://pubmed.ncbi.nlm.nih.gov/11292147/)
- Height-only rules of thumb (height x 0.45, height x 0.37, height minus 100 cm) predict step length poorly, R squared 0.18 or less; age, sex, weight and above all speed are needed — [Sci Rep 2023, s41598-023-35317-y](https://www.nature.com/articles/s41598-023-35317-y.pdf)
- A cadence near 140 steps/min marks the walk-to-run transition in adults; 136 to 161 steps/min across children and adolescents — [University of Alabama repository](https://ir.ua.edu/items/259f6614-7b4d-4d81-8708-0bdaf54b37c1/full)

Width and foot angle
- Walking base 8.1 cm for men and 7.1 cm for women; foot angle (line of progression to the line from heel centre through the second metatarsal head) about 7 degrees toe-out for men and 6 for women — [OUHSC, Stride analysis](https://ouhsc.edu/bserdac/dthompso/web/gait/KNMATICS/stride.htm)
- Step width about 10 to 12 cm at self-selected speed (a different measurement definition from "walking base") — [Wikipedia, Effect of gait parameters on energetic cost](https://www.wikipedia.org/wiki/Effect_of_gait_parameters_on_energetic_cost)

Mood
- Sad and depressed walkers: reduced walking speed, reduced arm swing, reduced vertical head movement, larger sideways sway of the upper body and a more slumped posture (14 inpatients vs matched controls, plus a mood-induction study) — [Michalak et al. 2009, Psychosom Med](https://typeset.io/pdf/embodiment-of-sadness-and-depression-gait-patterns-11q6y2qsvq.pdf)
- In daily life, higher walking speed and more vertical up-and-down movement predicted more positive mood afterwards — [Adolph et al. 2021, Cogn Ther Res](https://link.springer.com/article/10.1007/s10608-021-10215-7)

Animator's frame counts
- Williams starts a walk by setting a beat; 12 frames per step, two steps a second, is his baseline — [Notes on The Animator's Survival Kit, part 2](https://s184753.blogspot.com/2019/01/more-research-animators-survival-kit.html)
- A chart "adapted from" Williams, at 24 fps, runs from an 8-frame cycle (4 frames per step, very fast run) up to a 64-frame cycle (slow, dragging walk); the 40-frame cycle (20 per step) is an elderly or tired person — [Monmouth University, Movement: Walk Cycle](https://animation.monmouth.edu/instruct/?p=351)
- A normal walking gait takes one third to two thirds of a second per step: 8 to 16 frames at 24 fps, 10 to 20 frames at 30 fps; bigger characters walk slower and smaller ones faster — [SIGGRAPH Education HyperGraph, Learning to Walk](https://education.siggraph.org/static/HyperGraph/animation/character_animation/walking/learning_to_walk.htm)

### Inferences
- Frames per step = fps x 60 / cadence:

| Cadence (steps/min) | s per step | Frames at 24 fps | Frames at 30 fps | What it is |
|---|---|---|---|---|
| 90 | 0.667 | 16 | 20 | stroll; slow clinical walk |
| 96 | 0.627 | 15 | 19 | measured "slow" walk |
| 100 | 0.600 | 14.4 | 18 | lower end of normal |
| 112 | 0.536 | 13 | 16 | measured preferred walk |
| 120 | 0.500 | 12 | 15 | Williams's baseline; brisk; a march |
| 126 | 0.476 | 11.4 | 14 | measured "fast" walk |
| 140 | 0.429 | 10 | 13 | walk-to-run transition |
| 160 | 0.375 | 9 | 11 | easy jog |
| 180 | 0.333 | 8 | 10 | run |

- Speed = step length x cadence / 60. The measured triplets give 0.94 m/s (slow), 1.32 m/s (preferred) and 1.77 m/s (fast); both step length and cadence rise together, so a faster walk needs a longer stride **and** fewer frames, not just one of them.
- Root travel per frame for a non-sliding cycle = stride length / frames per stride. Example: 1.42 m stride (2 x 0.71) over 26 frames = 5.5 cm per frame at 24 fps (1.31 m/s).
- Step length of 0.71 m on a 1.70 m person is 0.42 of height, consistent with the brief's 0.41 to 0.45, but the 2023 study shows height alone explains under a fifth of the variance. For a rig, a safer rule is geometric (my arithmetic): legs at +20 and -20 degrees from vertical span 2 x sin(20) = 0.68 of leg length; 4 degrees of pelvic yaw adds only 1 to 2 cm; heel-rise of the trailing foot supplies the rest, so step length lands at about 0.7 to 0.8 of leg length (0.71 m on a 0.9 m leg is 0.79).
- Step width of 7 to 12 cm between heel centres is narrower than the hip joints (which sit roughly 17 to 20 cm apart on an adult, background, unverified): the legs angle inward and the feet land close to the line of travel. Feet planted directly under the hip joints make a wide, toddler-like or robotic walk.
- Character recipes implied by the data: older = shorter step, same cadence, lower speed (not slower cadence); sad = slower, less arm swing, less bob, more side sway, slumped; confident/happy = faster with more vertical bounce; female-coded = slightly higher cadence, shorter stride, more pelvic list.

### Gaps
- The exact "0.413 x height (women) / 0.415 x height (men)" step-length rule could not be traced to a source; it circulates in pedometer documentation, unverified.
- The origin of the commonly quoted "1.4 m/s preferred walking speed" was not confirmed; measured values found span 1.1 to 1.46 m/s.
- Williams's own timing list (background, unverified, recalled from the book: 4 frames = very fast run, 6 = run or very fast walk, 8 = slow run or cartoon walk, 12 = brisk business-like "natural" walk, 16 = strolling, 20 = elderly or tired, 24 = slow step, 32 = "show me the way to go home") was confirmed only through the Monmouth adaptation.

---

## 4. Running and jumping

### Takeaway
Running is defined by stance under 50 % of the cycle and two flight phases with no double support: stance falls from about 62 % in walking to about 31 to 39 % in running and 22 % in sprinting. The swing knee folds far more (90 to 125 degrees against 60), the hip flexes about 55 degrees, the trunk leans only about 5 to 10 degrees, and about three quarters of distance runners land on the heel. A jump is a countermovement, a hip-then-knee-then-ankle extension, and then pure ballistics: air time is fixed by height, t = sqrt(8h/g).

### Cited Findings

Running
- As speed increases stance shortens from 62 % of the cycle in walking to 31 % in running and 22 % in sprinting; sagittal joint motion increases with speed — [Mann and Hagy 1980, Am J Sports Med](https://pubmed.ncbi.nlm.nih.gov/7416353/)
- Novacheck 1998 (Gait and Posture 7:77-95): running replaces walking's double support with two periods of double float at the beginning and end of swing; toe-off occurs before 50 % of the cycle; toe-off at 39 % and 36 % in his data (the extract did not say which speed is which); less time is spent in stance as speed rises — [Novacheck 1998, CORE copy](https://core.ac.uk/download/357229176.pdf); [Scribd copy](https://www.scribd.com/doc/256300651/Biomechanics-of-Running)
- Swing is 62 % of the running cycle against 40 % in walking; the knee reaches about 40 degrees of flexion around toe-off and a maximum of about 125 degrees in mid-swing; the hip flexes to about 55 degrees in late swing; as speed rises the pelvis and trunk tilt forward and the centre of mass lowers; forward lean keeps the ground reaction force placed for forward acceleration — [Physiopedia, Running biomechanics](https://www.physio-pedia.com/Running_Biomechanics)
- A textbook comparison: maximum swing knee flexion 90 degrees in running (60 walking); swing hip flexion about 55 degrees (25 walking) (attribution by the search tool was loose) — [Taylor & Francis chapter](https://www.taylorfrancis.com/books/e/9780203488300/chapters/10.4324/9780203488300-34)
- A student treadmill study of jogging: maximum knee flexion 105 degrees on the level (94 on an incline); maximum forward trunk angle 9 degrees — [University of Michigan MVS 330 project](https://public.websites.umich.edu/~mvs330/w98/inclinedjog/results2.html)
- Elite half marathon at 15 km: rearfoot strike 74.9 %, midfoot 23.7 %, forefoot 1.4 %; contact time lengthened for slower finishers (r = 0.71) — [Hasegawa et al. 2007](https://pubmed.ncbi.nlm.nih.gov/17685722/)
- With rising speed stance time shortens while step length and flight time lengthen — [PMC8323463](https://pmc.ncbi.nlm.nih.gov/articles/PMC8323463)
- A general coaching target is 170 to 180 steps/min; a slow cadence goes with excessive vertical displacement (coaching article, not a study) — [USA Triathlon](https://www.usatriathlon.org/articles/training-tips/five-effective-tips-for-improved-running-efficiency)
- Vertical displacement of the centre of mass usually goes **down** as running speed goes up, and there is no agreed ideal value; wearables disagree on its absolute size by up to 26 % — [Suunto, Vertical oscillation in running](https://www.suunto.com/en-au/sports/News-Articles-container-page/vertical-oscillation-in-running/); [PMC5473370](https://pmc.ncbi.nlm.nih.gov/articles/PMC5473370)
- Evidence that trunk lean or less vertical oscillation improves economy is mixed — [Folland et al. 2017, Med Sci Sports Exerc](https://pubmed.ncbi.nlm.nih.gov/28263283/)

Jumping
- The countermovement jump has six phases readable on a force plate: weighing (quiet standing), unweighting, braking, propulsion, flight, landing; unweighting plus braking are the downward movement — [McMahon et al. 2018, Strength Cond J](https://eprints.chi.ac.uk/id/eprint/3266/)
- A shallower-than-preferred dip lowers jump height and raises peak force; a deep dip lengthened the jump by 38 % without harming force output — [PMC11208864](https://pmc.ncbi.nlm.nih.gov/articles/PMC11208864)
- Bobbert and van Ingen Schenau 1988 (10 skilled jumpers): segments reach peak vertical velocity in the order upper body, upper legs, lower legs, feet; muscle activation rises in the order semitendinosus, biceps femoris, gluteus maximus, vastus medialis, rectus femoris, soleus, gastrocnemius — [VU Amsterdam record](https://research.vu.nl/en/publications/coordination-in-vertical-jumping/)
- Peak joint moments progress in time from hip to knee to ankle (proximal to distal) — [PMC4950838](https://pmc.ncbi.nlm.nih.gov/articles/PMC4950838)
- Jump height can be calculated from flight time (take-off to landing) — [PMC11561012](https://pmc.ncbi.nlm.nih.gov/articles/PMC11561012)
- Men jump higher than women with higher power and velocity through the bottom of the dip and early push (14 men, 14 women) — [PMC5969005](https://pmc.ncbi.nlm.nih.gov/articles/PMC5969005)

Landing
- Soft landings use more knee travel than stiff ones: 55.4 +/- 8.8 degrees from contact to peak flexion against 36.8 +/- 11.1; peak vertical force is 1.63 body weights soft against 2.60 stiff; a "soft" landing from 59 cm is defined as peak knee flexion beyond 90 degrees; stiff landings start with a straighter knee at contact; most of the absorption is studied in the first 100 ms (attribution across these three papers by the search tool was loose) — [PMC4167636](https://pmc.ncbi.nlm.nih.gov/articles/PMC4167636); [PubMed 30539115](https://pubmed.ncbi.nlm.nih.gov/30539115/); [PMC3867085](https://pmc.ncbi.nlm.nih.gov/articles/PMC3867085)

### Inferences
- **Air time is not a free choice.** With h the rise of the centre of mass after the feet leave the ground and g = 9.81 m/s2: t = 2 x sqrt(2h/g) = sqrt(8h/g); take-off speed v = sqrt(2gh).

| Rise h | Air time | Frames at 24 fps | Frames at 30 fps | Take-off speed |
|---|---|---|---|---|
| 0.10 m | 0.29 s | 7 | 9 | 1.40 m/s |
| 0.20 m | 0.40 s | 10 | 12 | 1.98 m/s |
| 0.30 m | 0.49 s | 12 | 15 | 2.43 m/s |
| 0.40 m | 0.57 s | 14 | 17 | 2.80 m/s |
| 0.50 m | 0.64 s | 15 | 19 | 3.13 m/s |
| 0.60 m | 0.70 s | 17 | 21 | 3.43 m/s |
| 1.00 m | 0.90 s | 22 | 27 | 4.43 m/s |

- Height during flight as a fraction of the peak is 4s(1 - s), where s is the fraction of air time elapsed: 44 % of peak at one eighth of the time, 75 % at one quarter, 100 % at half. The body spends half the air time in the top quarter of the rise. Key the root height with these values (or set the F-curve handles to a parabola); Bezier ease-in/ease-out at the apex is close, but a linear rise or an eased take-off is wrong: the fastest vertical speed is on the very first and very last airborne frame.
- While airborne the centre of mass cannot be steered. Horizontal speed stays constant and the path is one parabola; limbs can tuck or reach but only around that path. Dropping 1 m takes 0.45 s (11 frames at 24 fps).
- The feet leave the ground with the legs already near full extension and the ankles plantarflexed, so the rise h starts from tiptoe height, not from standing height; a 40 cm jump lifts the pelvis about 40 cm above its tiptoe position.
- Order of keys for a jump: dip (hips back and down, trunk forward, arms swing back) roughly 0.3 to 0.5 s, then extension starting at the hips, knees a frame or two later, ankles last, arms swinging up ahead of the legs; land toes first with the knees already slightly bent, and take roughly 55 degrees of further knee flexion over about 0.1 to 0.25 s for a soft landing. The durations in this bullet are background, unverified; the order and the knee travel are sourced.
- Running on a 24 fps timeline: at 170 steps/min a stride is about 17 frames; with stance at 31 to 39 % that is 5 to 7 frames of foot contact per leg and two flights of 2 to 3 frames each. At sprint (22 % stance) contact is only 2 to 3 frames. If a "run" has a foot on the ground for half the cycle or more, it is a fast walk.
- In a run the body is **lowest at mid-stance and highest in mid-flight**, the reverse of walking where mid-stance is the high point (spring-mass against inverted pendulum; background, unverified, but it follows from the flight phase being ballistic).

### Gaps
- Novacheck's full text was unreachable, so which of 39 % and 36 % belongs to running and which to sprinting, and his joint curves, are unconfirmed (background, unverified: 39 % running, 36 % sprinting, about 22 % for elite sprinters).
- No source gave a number for vertical oscillation in centimetres (background, unverified: about 6 to 10 cm for recreational runners), ground contact time in ms (about 200 to 300 ms jogging, about 100 ms sprinting), or elbow angle (about 90 degrees is coaching convention). The 160 to 180 steps/min range is supported only by a coaching article.
- No typical values were found for countermovement depth, phase durations or the knee angle at the bottom of the dip, nor the per-joint timing offsets in ms from Bobbert 1988.
- Foot-strike order in landing from a jump (forefoot first) was not sourced.

---

## 5. Standing, balance, weight shift and idle motion

### Takeaway
In relaxed standing the line of gravity runs ear, shoulder tip, hip joint, just in front of the knee, and about 5 cm in front of the ankle, and it must fall inside the footprint. Before a foot can lift, the body spends about half a second moving its weight over the other foot. Idle life is small and slow: about 12 to 20 breaths and about 15 to 17 blinks a minute, and sway of well under 2 cm.

### Cited Findings

Line of gravity
- Classic plumb-line landmarks: lobe of the ear, tip of the acromion, middle of the greater trochanter, head of the fibula, lateral malleolus; good posture was often described as the line falling in front of the ankle joint — [Michigan State University thesis](https://d.lib.msu.edu/etd/18600/OBJ/download)
- The line passes slightly in front of the lateral malleolus and just in front of the fully extended knee, with the hip neutral — [Posture lecture slides (SlideShare)](https://pt.slideshare.net/Pkeriaka/posture-48080499)
- Measured in quiet standing: the line of gravity lies about 47 to 58 mm in front of the ankle joint centre and within about -5 to +2 mm of the hip joint; the ankle-to-line distance is tightly regulated — [Frontiers in Physiology 2019, PMC6593307](https://pmc.ncbi.nlm.nih.gov/articles/PMC6593307)

Sway
- Healthy people on a firm surface keep centre-of-pressure excursions within roughly the diameter of a dime, with wide variation between people — [PMC8645986](https://pmc.ncbi.nlm.nih.gov/articles/PMC8645986)
- 100 healthy young adults (mean age 22): centre-of-pressure sway velocity about 9.2 mm/s; sway is more front-to-back than side-to-side (directional indices about 0.70 vs 0.56); eyes closed raises front-to-back velocity from about 6.4 to about 8 mm/s in women; no sex difference — [Posturographic standards, PMC10170532](https://pmc.ncbi.nlm.nih.gov/articles/PMC10170532)

Weight shift before a step
- Before the first step the centre of pressure moves **backward and toward the leg that is about to swing**, which pushes the centre of mass **forward and toward the stance leg** — [PMC5013047](https://pmc.ncbi.nlm.nih.gov/articles/PMC5013047); [PMC4234748](https://pmc.ncbi.nlm.nih.gov/articles/PMC4234748)
- This anticipatory phase lasts from the first centre-of-pressure shift to heel-off: about 500 ms at natural speed and about 300 ms at maximal speed; ordinary postural adjustments lead a voluntary movement by no more than about 200 ms — [PMC8543010](https://pmc.ncbi.nlm.nih.gov/articles/PMC8543010)
- Sequence: both soleus muscles switch off, tibialis anterior switches on about 100 ms later; the centre of mass does not visibly move until about 300 ms after tibialis anterior starts — [PMC5015477](https://pmc.ncbi.nlm.nih.gov/articles/PMC5015477); [PMC6478808](https://pmc.ncbi.nlm.nih.gov/articles/PMC6478808)

Contrapposto
- The weight-bearing ("engaged") leg is straight or very slightly bent; the free leg is bent and relaxed — [Wikipedia, Contrapposto](https://wikipedia.com/wiki/Contraposto)
- The hip on the supporting side rises, the shoulder on that side drops, and the spine bends in a gentle S to counter the pelvic tilt — [Proko, How to use contrapposto](https://proko.com/826)
- For balance the pit of the neck must project down over the supporting foot; the supporting leg is never vertical, it always runs on a diagonal — [Life Drawing Academy, Contrapposto](https://lifedrawing.academy/drawing-lessons/contrapposto)
- Head, ribcage and pelvis can be treated as three axes tilted against each other in a zigzag — [Seattle Artist League, Angle angle angle, twist twist twist](https://www.seattleartistleague.com/2021/03/26/angle-angle-angle-twist-twist-twist/)

Breathing and blinking
- Healthy adults breathe 12 to 20 times a minute with a tidal volume of about 500 mL — [StatPearls, NBK537306](https://www.ncbi.nlm.nih.gov/books/NBK537306/)
- The quiet rhythm is about 2 seconds of inhalation and 3 seconds of exhalation — [Wikipedia, Respiratory rate](https://www.wikipedia.org/wiki/Breathing_rate)
- Blink rate in 150 normal subjects: 17 per minute at rest, 26 in conversation, 4.5 while reading — [Bentivoglio et al. 1997](https://pubmed.ncbi.nlm.nih.gov/9399231/)
- Typical adults blink about 14 to 17 times a minute; reported normal values range from 6 to 30 per minute; one small study found women 19 and men 11 per minute — [Cleveland Clinic](https://my.clevelandclinic.org/health/body/blinking); [PMC7182785](https://pmc.ncbi.nlm.nih.gov/articles/PMC7182785); [PubMed 18565090](https://pubmed.ncbi.nlm.nih.gov/18565090/)

### Inferences
- **Static balance test for any held pose:** project the centre of mass (close to the pelvis centre, a little in front of the second sacral vertebra in standing; background, unverified) straight down. It must land inside the support polygon: the outline around both feet for a two-footed stance, the single footprint for a one-legged stance. A dime is 17.9 mm across (background), so real sway stays inside a 2 cm circle; a scripted idle that drifts the hips by 5 cm looks drunk.
- **Neutral stand is not vertical bones.** With the line of gravity 5 cm in front of the ankle and through the hip, the whole body leans forward about 3 degrees from the ankle (5 cm over a roughly 90 to 100 cm ankle-to-hip height; my arithmetic) and the weight sits over the arch, not the heel.
- **Lifting a foot from a stand, as a keyed sequence at 24 fps:** frames 0 to 12 shift the hips sideways until the pelvis centre is over the support foot (about half the stance width, so about 4 to 10 cm) while the support-side hip rises and the chest tips back the other way; only then unload and lift the free foot. For starting to walk, add a small backward settle first (a frame or two), because the push comes from moving the pressure backward. Lifting a foot on frame 0 with the hips still centred is physically a fall.
- **Contrapposto as bone rotations** (magnitudes are my suggestion, not sourced): hips roll 5 to 10 degrees so the free-leg side is low; hips translate over the standing foot; spine and chest roll back 5 to 10 degrees the other way so the standing-side shoulder is low; neck and head roll back toward vertical; free knee bent 15 to 30 degrees with the foot lightly placed. Check that the pit of the neck is over the standing foot from the front view.
- **Idle animation budget:** breathing period 3 to 5 s (2 in, 3 out; never symmetrical and never a pure sine); 500 mL spread over the ribcage is a few millimetres of chest rise, so scale the chest about 1 to 2 % and lift the shoulders 2 to 5 mm on a life-size rig, more on a stylised one. Blink every 3.5 to 4 s on average at rest, more in conversation, far fewer when reading or concentrating; randomise intervals. Sway: under 1 cm at the hips, slow (periods of several seconds), more front-to-back than side-to-side.
- Use loop lengths that do not divide into each other (for example a 4.2 s breath, a 7 s sway, blinks at random) so the idle never visibly repeats.

### Gaps
- No source gave the millimetre amplitude of centre-of-pressure sway (only velocity and the dime comparison), nor chest-wall or shoulder displacement in quiet breathing, nor blink duration (background, unverified: a blink lasts roughly 0.1 to 0.4 s; closing is faster than opening).
- Nothing was found on how often people shift weight or fidget when standing for long periods, nor on eye-dart (saccade) rates at rest.
- The position of the line of gravity relative to the spine curves, and the location of the body's centre of mass as a percent of height, were left to the proportions researcher.
- Contrapposto angles are art-teaching convention; no measured degrees were found.

---

## 6. Reaching, lifting, turning and sitting: joint order and durations

### Takeaway
Voluntary movements are staggered, not simultaneous: posture prepares first, the eyes lead a turn, big proximal segments start and peak before distal ones, and the hand travels on a smooth bell-shaped speed curve whose duration grows with distance and required accuracy (Fitts's law). Standing up from a chair takes about 1.5 to 2.5 seconds and begins with the trunk leaning forward.

### Cited Findings

Sit to stand
- Four phases (Schenkman et al. 1990): I flexion-momentum (trunk leans forward to generate momentum, ends as the buttocks leave the seat); II momentum transfer (seat-off to maximum ankle dorsiflexion; forward momentum of the upper body becomes forward and upward momentum of the whole body); III extension (rise to full upright); IV stabilisation — [Schenkman et al. 1990](https://pubmed.ncbi.nlm.nih.gov/2217543/); [PMC5948784](https://pmc.ncbi.nlm.nih.gov/articles/PMC5948784)
- Average stand-up time is 1.51 to 2.42 s in healthy young adults and 1.56 to 2.54 s in healthy older adults depending on how it is measured; one protocol recorded 3.30 +/- 0.30 s — [BioMedical Engineering OnLine 8:27](https://link.springer.com/doi/10.1186/1475-925X-8-27); [PMC8276699](https://pmc.ncbi.nlm.nih.gov/articles/PMC8276699/table/T3)
- Weaker older adults stand up more slowly and use a larger trunk flexion and extension range — [PMC4122698](https://pmc.ncbi.nlm.nih.gov/articles/PMC4122698)

Turning to look
- Standing people turn to an eccentric target with combined eye, head, trunk and sometimes foot movement; leg muscle activity begins before the eyes start to rotate; the eye saccade runs out to near the limit of the orbit regardless of target distance; peak head velocity and its timing scale with target eccentricity because the acceleration phase lasts longer for farther targets — [Anastasopoulos et al. 2015, Exp Brain Res](https://link.springer.com/article/10.1007/s00221-015-4238-4)
- A head-free gaze shift typically begins with the eye, with relative eye and head timing depending on the task — [PMC6879951](https://pmc.ncbi.nlm.nih.gov/articles/PMC6879951)
- Large gaze shifts done in one sweep rather than several steps reach the target more than 200 ms sooner — [Exp Brain Res 2008](https://link.springer.com/doi/10.1007/s00221-008-1627-y)

Reaching and pointing
- Point-to-point hand movements have a single-peaked, bell-shaped speed profile that minimises jerk; peak speed is about 1.87 times mean speed (the search tool attributed this loosely; most likely this paper) — [Todorov and Jordan 1998, J Neurophysiol](https://homes.cs.washington.edu/%7Etodorov/papers/TodorovJNeurophys98.pdf)
- Fitts's law, Shannon form: MT = a + b x log2(A/W + 1), where A is movement distance and W target width; doubling the distance adds one bit and a fixed increment of time; movement time excludes reaction time. Information rates: 10.6 bits/s in Fitts's 1954 tapping, 13.5 bits/s for discrete movements — [MacKenzie 1992, Fitts' law as a research and design tool](https://www.yorku.ca/mack/hci1992.html)

Proximal-to-distal order and overlap
- In explosive leg extension the peak moments and segment velocities run hip, knee, ankle — [PMC4950838](https://pmc.ncbi.nlm.nih.gov/articles/PMC4950838)
- In a walk the forearm drags slightly behind the elbow and the hand slightly behind the forearm — [Wikipedia, Twelve basic principles of animation](https://en.wikipedia.com/wiki/Timing_(animation))
- Anticipatory postural activity precedes a voluntary movement by up to about 200 ms (up to 500 ms before a step) — [PMC8543010](https://pmc.ncbi.nlm.nih.gov/articles/PMC8543010)

### Inferences
- **Turn to look, as key offsets at 24 fps** (order sourced, frame gaps my suggestion): eyes dart first (2 to 3 frames, they finish before the head has moved far), head starts 1 to 3 frames later and overshoots slightly, chest 2 to 4 frames after the head, hips after that, feet step last if the turn is larger than about 45 to 60 degrees. During the head turn the eyes counter-rotate to stay on target, so the eyes arrive first and then drift back to centre in the head. A blink during a large head turn is common in animation practice.
- **Fitts's law in practice (rough, ignores the constant term a):** with 10 bits/s, time (seconds, after the movement starts) is about log2(distance/target width + 1) / 10. Hand to a 5 cm mug 40 cm away: log2(9) = 3.2 bits, about 0.3 s (8 frames). To a 1 cm button 40 cm away: 5.4 bits, about 0.5 s (13 frames). Far and precise is slow; near and sloppy is fast. Add a reaction/anticipation lead of a few frames.
- **Bell-shaped speed means** ease-in and ease-out of roughly equal length with the fastest travel in the middle, peak speed nearly double the average. Blender's default Bezier interpolation between two keys is a reasonable approximation of a minimum-jerk reach; linear interpolation is not. Precise reaches are asymmetric: a quick launch and a longer slow homing phase at the end.
- **Arcs:** every bone rotates about a joint, so its tip draws a circular arc; a hand moved by shoulder plus elbow draws a shallow curve, never a straight line unless two joints cooperate exactly. Straight-line hand paths come from IK targets keyed linearly; add a mid key displaced along the arc.
- **Sit to stand keys (about 2 s, 48 frames):** frames 0 to 14 feet draw back under the knees and the trunk pitches forward 30 to 45 degrees with the head leading (amount is background, unverified); about frame 14 to 16 seat-off with the shins tipping forward (ankle dorsiflexion peak) and the hips still behind the feet but the centre of mass now over them; frames 16 to 38 hips and knees extend together while the trunk comes upright; frames 38 to 48 small settle. Standing straight up without the forward lean puts the centre of mass behind the feet.
- **Lifting:** before a heavy lift the hips shift back and down so the combined centre of mass of body plus load stays over the feet; the heavier the object the more the body leans away from it once lifted. (Reasoning from the balance rule in section 5; not separately sourced.)

### Gaps
- No source gave the duration or peak speed of an ordinary head turn or a typical unconstrained reach (background, unverified: a 60 to 90 degree head turn takes roughly 0.3 to 0.6 s; a comfortable arm reach 0.4 to 0.8 s; simple visual reaction time about 0.2 s).
- Trunk flexion angle in sit-to-stand, and the timing split between the four phases, were not found.
- Proximal-to-distal sequencing in throwing (Putnam 1993) was not retrieved; only the jumping evidence is sourced.
- Lifting technique, carrying postures and stair gait were not researched.

---

## 7. How animation teaching maps onto biomechanics, and motion-capture reference sets

### Takeaway
The four-pose walk (contact, down, passing, up) is a compressed version of the clinical cycle, with the bob deliberately enlarged and, in Williams's layout, delayed by about two frames relative to measured centre-of-mass data; teachers disagree on whether passing or "up" is the high point and the clinic sides with passing. The 12 principles restate inertia, pendulum motion and joint rotation. For reference data, Mixamo, the Rokoko free pack and CMU allow commercial use; AMASS, Bandai Namco and LAFAN1 are non-commercial.

### Cited Findings

The walk recipe
- Williams's four positions are contact, down, passing and up; contact is the start and end of each step — [Notes on The Animator's Survival Kit](https://s184753.blogspot.com/2019/01/more-research-animators-survival-kit.html); [Pluralsight, 12 steps to a great walk cycle](https://www.pluralsight.com/blog/tutorials/12-steps-walk-cycle-animation)
- Layout on a 24-frame cycle following Williams: contacts on frames 1, 13 and 25; down poses on 4 and 16; passing exactly halfway between contacts (7 and 19); push-off/up on 10 and 22 — [Monmouth University, Movement: Walk Cycle](https://animation.monmouth.edu/instruct/?p=351)
- The down pose is the lowest position of the walk and shows weight by how far the hips drop — [Pluralsight](https://www.pluralsight.com/blog/tutorials/12-steps-walk-cycle-animation)
- The passing position is Williams's main lever for character: lowering it turns a normal walk toward a sneak — [Notes on The Animator's Survival Kit](https://s184753.blogspot.com/2019/01/more-research-animators-survival-kit.html)
- An alternative school puts a "recoil" pose a quarter of the way through the step (frame 5) as the lowest point, where the front knee bends to absorb the shock, and has the knee straighten to lift the body to its **highest** point at the passing position, where the body rests on one leg and the hips are pulled off centre; the knee should stay slightly bent — [SIGGRAPH Education HyperGraph, A walking exercise](https://education.siggraph.org/static/HyperGraph/animation/character_animation/walking/walking_excercise.htm); [SBCC animation notes, Walking](https://soma.sbcc.edu/users/ajarabo/Animation/walking.htm)
- Students notice the conflict: one side says "up" is higher because the standing leg is on its toe pushing the hips forward and up, the other that the body is highest when the leg is straight underneath at passing — [CG Cookie forum, Confused by the heights of the different positions](https://cgcookie.com/community/14433-confused-by-the-heights-of-the-different-positons)
- Be aware of opposite actions in the torso, head and arm swing; arms swing opposite the legs and their amplitude carries personality — [Rebusfarm, Walking animation fundamentals](https://rebusfarm.net/blog/walking-animation-fundamentals-how-to-create-natural-character-movement)

The principles as physics
- Slow in and slow out: real objects need time to accelerate and decelerate, so more frames sit at the start and end of a move; without it motion looks robotic — [Adobe, Principles of animation](https://www.adobe.com/creativecloud/animation/discover/principles-of-animation); [Wikipedia, Twelve basic principles](https://en.wikipedia.com/wiki/Timing_(animation))
- Follow-through and overlapping action: parts do not stop together; loose parts carry on after the body stops; the physical motivation given is inertia, "actions seldom come to an abrupt stop" — [University of Washington CSE 457, animation principles lecture](https://courses.cs.washington.edu/courses/cse457/03sp/lectures/animation-principles.pdf)
- Arcs: natural motion follows curved paths; arcs flatten as speed rises and broaden in turns — [Wikipedia, Twelve basic principles](https://en.wikipedia.com/wiki/Timing_(animation))
- Anticipation: every action has three parts, anticipation, action and reaction; the amount of anticipation together with timing changes the perceived speed and weight — [University of Washington CSE 457](https://courses.cs.washington.edu/courses/cse457/03sp/lectures/animation-principles.pdf)

Game cycles
- With root motion the root must not move relative to a planted foot during hard contact, a window of about 3 frames — [Unreal Engine forum, Anything I can do to stop foot sliding?](https://forums.unrealengine.com/t/anything-i-can-do-to-stop-foot-sliding/94496)
- For in-place cycles: author the walk travelling so that the feet do not slide, make its timing cover exactly the distance the engine will move at the target speed, then strip the root translation — [Unreal Engine forum, Favoured method of driving animations](https://forums.unrealengine.com/t/favoured-method-of-driving-animations/143727.md)
- The same motion on a skeleton with different proportions slides unless foot IK is set up — [Epic Games, Fix foot sliding with IK Retargeter](https://dev.epicgames.com/documentation/unreal-engine/fix-foot-sliding-with-ik-retargeter-in-unreal-engine)
- Beginners often move a looping in-place walk across the screen by keying its position, rather than matching travel to the stride — [School of Motion, common 2D character animation mistakes](https://www.schoolofmotion.com/blog/new-to-2d-character-animation-here-are-the-most-common-mistakes-and-how-to-avoid-them)

Motion-capture sets

| Set | Contents | Licence | Source |
|---|---|---|---|
| CMU Graphics Lab Motion Capture Database | 2,605 trials in 6 categories and 23 subcategories (locomotion, sports, interaction and more) | Described by secondary sources as free for research and commercial projects | [NIST listing](https://tsapps.nist.gov/bdbc/Search/Details/504); [CGPress](https://cgpress.org/archives/carnegie-mellon-university-motion-capture-database.html); [Papers with Code](https://paperswithcode.com/dataset/cmu-motion-capture) |
| AMASS | Unifies 15 optical mocap datasets (CMU among them) as SMPL body-model parameters via MoSh++: more than 40 hours, over 300 subjects, more than 11,000 motions | Non-commercial scientific research, education or artistic projects only; training models for commercial use is prohibited; commercial licence on request | [arXiv 1904.03278](https://arxiv.org/abs/1904.03278) **[opened]**; [AMASS licence](https://amass.is.tue.mpg.de/license.html) |
| Mixamo (Adobe) | Library of mocap-based animations plus an auto-rigger, bipedal humanoids only | Characters and animations royalty-free for personal, commercial and non-profit projects including films and games; raw files may not be redistributed; training AI models on the content is prohibited | [Adobe Mixamo FAQ](https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html); [Adobe community licensing FAQ](https://community.adobe.com/t5/mixamo-discussions/mixamo-faq-licensing-royalties-ownership-eula-and-tos/td-p/13234775) |
| Bandai Namco Research Motiondataset | Dataset-1: 17 content types (daily activities, fighting, dancing), 15 styles, 36,673 frames. Dataset-2: 10 content types, mainly locomotion and hand actions, 7 styles (such as active, tired, happy), 384,931 frames. Three professional actors, BVH, cleaned and proportion-aligned; ships Blender visualisation scripts | Data CC BY-NC 4.0; Blender scripts MIT | [GitHub repository](https://github.com/BandaiNamcoResearchInc/Bandai-Namco-Research-Motiondataset) **[opened]** |
| Ubisoft LAFAN1 | 77 sequences, 5 subjects, 496,672 frames at 30 fps (about 4.6 hours), BVH; walking (12 sequences), running (4), sprinting (2), obstacles (17), crawling/crouching (5), jumps (3), dancing (8), falling and getting up (6), fighting, pushing, aiming | CC BY-NC-ND 4.0 | [GitHub repository](https://github.com/ubisoft/ubisoft-laforge-animation-dataset) **[opened]** |
| Rokoko free mocap assets | 263 free character animation assets (an earlier 2020 free pack had 150 moves); the rest of the Motion Library is paid, about 3 or 6 US dollars per asset | Free assets usable in any animation, VFX, game or 3D project including commercial use | [Rokoko free mocap assets](https://www.rokoko.com/mocap/free-mocap-assets); [CG Channel 2020](https://www.cgchannel.com/2020/03/get-150-free-mocap-moves-from-rokokos-motion-library) |
| Motion-X | Aggregate of other sets | CC BY-NC-SA 4.0 and each sub-dataset keeps its own licence | [Motion-X licence](https://motion-x-dataset.github.io/static/license/Motion-X%20License.pdf) |

### Inferences
- **Mapping the four poses to the clinical cycle** (per step, right foot leading):

| Animator pose | Williams frame (of 12) | Clinical event | Clinical % of stride | Body height |
|---|---|---|---|---|
| Contact | 1 | initial contact; both feet down, legs at widest; pelvis yawed fully toward the front leg; arms at their extremes | 0 | middle, falling |
| Down / recoil | 4 (SIGGRAPH: frame 5, a quarter of the way through the step) | loading response: front knee flexes 15 to 20, foot slaps flat, back foot about to leave | about 5 to 12 | lowest (clinic: mid double support, about 5 %) |
| Passing | 7 | mid-stance: stance knee near straight, swing foot passing, pelvis drops on the swing side and shifts over the stance foot | about 25 to 30 | clinic: highest |
| Up / push-off | 10 | terminal stance: heel off, ankle dorsiflexed 10, body falling forward onto the next step | about 37 to 45 | Williams: highest; clinic: already descending |

- So measured centre-of-mass data agree with the "recoil lowest, passing highest" school. Williams's version (low at frame 4, high at frame 10) shifts the whole bob about two frames late and adds lift from the heel-rise. That is a deliberate stylisation: the late, sharp drop after contact reads as weight arriving on the leg, and the late high point gives a bouncy, optimistic "falling into the next step". For a realistic or game character put the high point on or just after passing and the low point one to two frames after contact; for a cartoon walk use Williams's placement. Either is acceptable; **high point on the contact pose is wrong in both systems**.
- Williams's 12-frame step equals 120 steps/min, which is at the top of the measured preferred range (96 to 126 with a mean near 112): his "natural" walk is biomechanically a brisk one, and 13 to 14 frames per step is closer to an average adult.
- Principles restated for scripting: slow in/out = finite acceleration (use Bezier or minimum-jerk curves, except at impacts and push-offs where velocity changes abruptly); arcs = bones rotate about joints; overlap and follow-through = passive pendulum dynamics of arms, head, hair and hands (offset child bones 1 to 3 frames after their parent); anticipation = the anticipatory postural adjustment and countermovement that physics requires before a step or jump; squash and stretch = the knee and hip flexion that absorbs and returns energy, not literal volume change on a realistic human.
- Looping checklist: first and last frame identical in pose (do not duplicate the frame at playback: play frames 0 to N-1); left and right halves offset by exactly half the cycle; cyclic F-curve extrapolation; root speed equal to stride length over cycle time; planted foot stationary in world space through stance.
- For checking a scripted walk against real data inside Blender, the Bandai Namco and LAFAN1 sets are the most convenient (BVH imports directly, and Bandai Namco ships Blender scripts), but both are non-commercial: use them as reference to look at, not as shipped animation. Mixamo and the Rokoko free pack are the ones that can ship.

### Gaps
- Williams's book, Eric Goldberg's "Character Animation Crash Course", Animation Mentor, AnimSchool, Alan Becker's tutorials and the GDC "Animation Bootcamp" talks could not be opened; nothing here quotes them directly. The description of Williams's "up" as the highest position, with the passing position raised because the leg is straight, is background, unverified, supported only by the Monmouth frame layout and forum discussion.
- CMU's own licence wording (background, unverified: "free for use in research projects; you may include this data in commercially-sold products, but you may not resell this data directly, even in converted form"), its subject count (about 144) and capture rate (120 Hz) could not be checked because mocap.cs.cmu.edu was blocked.
- Mixamo's current terms for edge cases (bundling clips inside an app, use with generative AI) are answered only in unofficial forum replies; Rokoko's current licence text was not read, and older coverage mentions a 3-year term on purchased assets.
- The 100STYLE locomotion dataset (background, unverified: 100 walking styles, CC BY 4.0) and the frame rate and skeleton of the Bandai Namco set were not confirmed.

---

## 8. Faults in scripted or beginner human animation, with corrections

### Takeaway
Most "robotic" walks fail in the same few ways: no vertical or sideways travel of the pelvis (or travel at the wrong phase), a pelvis and chest that do not rotate against each other, limbs that hit their extremes on the same frame, feet that slide or land flat, and poses whose centre of mass is not over the feet. Each has a numeric fix taken from the sections above.

### Cited Findings
- Floatiness, a missing connection between character and ground, is among the most cited beginner problems and is treated as a weight problem — [Motion Design School, 7 walk cycle mistakes](https://motiondesign.school/7-walk-cycles-mistakes/)
- Beginners keep the foot too flat on the ground or lift it too high in the contact and passing poses — [Motion Design School](https://motiondesign.school/7-walk-cycles-mistakes/)
- Foot sliding and knee popping are named as the common fixable faults; a floor guide to animate against is recommended for planting feet — [80.lv, Don't do this when animating walk cycles](https://80.lv/articles/dont-do-this-when-animating-walkcycles/?amp=1); [BlenderNation, How to fix bad walk cycles](https://www.blendernation.com/2026/05/28/how-to-fix-bad-walk-cycles/)
- Stiffness is fixed through timing, weight, hip rotation and overlap — [Rebusfarm, Walking animation fundamentals](https://rebusfarm.net/blog/walking-animation-fundamentals-how-to-create-natural-character-movement)
- Moving a looped in-place walk by keying its position, instead of matching travel to the steps — [School of Motion](https://www.schoolofmotion.com/blog/new-to-2d-character-animation-here-are-the-most-common-mistakes-and-how-to-avoid-them)
- Swinging the arm with the same-side leg is not just odd-looking but physically costly: 26 % more metabolic energy than normal swing; no swing at all costs 12 % more — [Collins, Adamczyk and Kuo 2009](https://pmc.ncbi.nlm.nih.gov/articles/PMC2817299)
- A rigid, less variable pelvis-thorax coupling is what the gait of people with low back pain looks like — [Lamoth et al. 2002](https://pubmed.ncbi.nlm.nih.gov/11840116/)
- Less arm swing, less vertical head movement, more side sway and a slumped trunk read as sad or depressed — [Michalak et al. 2009](https://typeset.io/pdf/embodiment-of-sadness-and-depression-gait-patterns-11q6y2qsvq.pdf)

### Inferences
The list below is my synthesis; the numbers in the corrections are the sourced values from sections 1 to 7 unless marked otherwise.

Pelvis and centre of mass
1. **No vertical bob (hips slide on a rail).** Add about 5 cm peak-to-peak on an adult (about 3 % of height), two cycles per stride.
2. **Bob at the wrong phase (high at contact, low at passing).** Low point 1 to 3 frames after each contact (double support / down pose); high point at or shortly after passing (mid-stance).
3. **One bob per stride instead of two.** Height repeats every step; sideways sway repeats every stride.
4. **No sideways weight shift.** Move the hips about 2 to 3 cm toward the stance foot, peaking with the high point.
5. **Pelvis does not yaw.** About 4 degrees each way clinically (double it for stylised characters); the hip of the forward leg is forward at each contact.
6. **Pelvis does not drop on the swing side, or drops on the wrong side.** Swing-side hip 4 to 5 degrees low during single support; the stance-side hip is the high one.
7. **Hips lead nothing.** In starts, stops and turns the pelvis should move first and the chest, head and arms follow; scripted motion often moves everything from the chest or moves all bones together.

Legs and feet
8. **Knee locked through the whole stance.** Flex 15 to 20 degrees just after contact, straighten to about 5 by mid-stance.
9. **Knee never straightens (permanent crouch / "Groucho" walk).** Reach about 5 degrees at heel strike and again through mid and terminal stance. On IK legs, make sure the hips are not keyed lower than the leg length allows.
10. **Knee pop.** An IK leg snapping from bent to fully straight in one frame; keep a minimum of 3 to 5 degrees of flexion, adjust hip height or foot roll rather than letting the chain reach full length.
11. **Single knee bend per cycle.** Two waves: small in loading, large (60 to 65) in early swing.
12. **Feet land flat.** Heel strike with the toes up and the ankle at 0; foot flat only by about 10 to 12 %.
13. **No heel-off or toe-off.** Heel rises from about 30 to 40 %, the ball stays planted, ankle swings from +10 to about -15/-20 and the knee is already at 40 before the toe leaves at 60 to 62 %.
14. **Trailing leg kept straight until it leaves the ground**, then bent in the air. Start the knee bend in pre-swing (50 to 60 %).
15. **Peak knee bend placed on the passing frame together with peak hip flexion.** Peak knee at about 73 %, peak hip at about 87 %; heel lifts behind first.
16. **Foot sliding.** Planted foot fixed in world space from contact to toe-off; root speed = stride length / cycle time; with IK keep the foot target constant during stance and use constant (linear) world motion for an in-place cycle's foot during stance, not eased.
17. **Toe drags through the floor or the foot is lifted absurdly high in swing.** Clearance of a walking foot is small (a centimetre or two; unverified); the ankle returns to 0 by mid-swing so the toes clear.
18. **Feet on parallel tracks under the hip sockets, pointing dead ahead.** Step width 7 to 12 cm between heel centres; toes out 6 to 7 degrees.
19. **Both feet off the ground in a walk, or a "run" with double support.** Walk: two double supports of about 10 to 12 % each. Run: stance under 40 % per foot and two flights.
20. **Stance and swing given equal time (50/50).** 60/40 in a walk; about 31 to 39 / 61 to 69 in a run.

Trunk, arms and head
21. **Torso rigid as one block.** Chest yaws opposite to the pelvis (at normal and fast speed), spine side-bends against the pelvic drop so the shoulders stay nearer level than the hips.
22. **Arms swing with the same-side leg.** Opposite arm and leg forward.
23. **Arm swing from the elbow only, or a ruler-straight arm.** Shoulder supplies the swing (20 to 25 degrees total clinically, more for style); elbow adds 15 to 30 degrees and never fully straightens; forearm lags the upper arm and the hand lags the forearm by 1 to 3 frames.
24. **Arm extremes exactly on the contact frame with no drag.** Let the hand reach its extreme 1 to 2 frames after the contact pose.
25. **Head bolted to the chest so it copies every hip and chest rotation and the full bob.** Counter-rotate neck and head so the gaze stays level and forward; allow a little vertical travel but cancel roll and yaw.
26. **Trunk bolt upright in a run, or leaning 30 degrees.** About 5 to 10 degrees of forward lean at steady speed, more only while accelerating.

Timing
27. **Everything starts and stops on the same frame.** Stagger: eyes, head, chest, hips in a turn; hips, knees, ankles in a push; parent before child by 1 to 3 frames; settle after stopping.
28. **Linear interpolation or identical easing everywhere.** Bell-shaped speed for reaches and turns; no ease at impacts (heel strike, landing) or at push-off and take-off.
29. **Left and right perfectly mirrored and all cycles the same length ("twinning").** Offset the two sides by exactly half a cycle for gait, but break symmetry in arm amplitude, head tilt and idle loops; real blink and breath rhythms are irregular.
30. **Speed changed by scaling time only.** Faster walking lengthens the step and raises cadence together (0.59 m at 96 steps/min, 0.71 at 112, 0.84 at 126) and enlarges arm swing and trunk counter-rotation.
31. **No anticipation.** Before a step from standing, about half a second of weight shift toward the stance foot; before a jump, a countermovement; before standing up, a forward trunk lean.

Balance and physics
32. **Centre of mass outside the feet in a held pose.** The pelvis centre must project inside the support polygon; on one leg, the pit of the neck sits over the standing foot.
33. **Foot lifted with the hips still centred.** Shift the hips over the support foot first.
34. **Standing with every bone vertical and weight on the heels.** Whole body leans about 3 degrees forward from the ankles; line of gravity about 5 cm in front of the ankle; in a relaxed stand, weight favours one leg.
35. **Jump air time chosen by feel.** Use t = sqrt(8h/g): 0.3 m is 0.49 s (12 frames at 24 fps), 0.5 m is 0.64 s (15 frames).
36. **Jump height curve eased at take-off and landing, or triangular.** Parabola: 75 % of the height by a quarter of the air time; fastest on the first and last airborne frames.
37. **Steering or accelerating in mid-air.** Horizontal speed of the centre of mass is constant in flight.
38. **Landing on straight legs with no absorption.** Contact with the knees already slightly bent, then about 55 degrees more knee flexion for a soft landing; a stiff landing (about 37 degrees) is 2.6 body weights against 1.6.
39. **Joints beyond their range.** Knee and elbow never go below 0 (no backward bend); in gait the hip joint extends only 10 to 20 degrees, the ankle works between about +10 and -20. Clamp scripted rotations to joint limits (ranges are covered by the medical joint-range researcher).
40. **Idle that is frozen, or sways like a metronome.** Breath 12 to 20 per minute with a 2:3 in-to-out ratio, blinks about 15 to 17 per minute at irregular intervals, sway under 2 cm with a slow irregular period.

### Gaps
- The dedicated tutorial pages (Motion Design School, 80.lv, School of Motion, Animation Mentor) were seen only as search extracts; none provided a ranked or numeric fault list, so the list above is assembled from the biomechanics rather than quoted from animation teachers.
- No source was found that quantifies how often each fault occurs or which viewers notice first; the ordering reflects my judgement of visual impact.
- Toe clearance, IK knee-pop thresholds and child-after-parent frame offsets are practice conventions, unverified.
