# Modelling the body: the forms a human base mesh needs, the order to build them, and the faults that make a figure read as "off"

*How these notes were made.* This cloud session could run web searches but could not open most web pages (only arXiv, PubMed Central, PyPI and raw GitHub files were reachable). Art-teaching sources (Proko, Anatomy for Sculptors, Creative Bloq, Polycount, Blender manual and Blender Studio) are therefore quoted from search-result extracts, not from the full pages; each such item is still linked. To make up for the missing numbers, the MakeHuman/MPFB2 base mesh (CC0), which ships inside the `anny` Python package on PyPI, was downloaded and measured directly with a script. Those items are marked **[measured]**. Method: MakeHuman's macro targets were applied for an average young adult male and female (and child, baby and old variants), the mesh was cut with horizontal planes through its edges, and joint positions were read from MakeHuman's joint helper cubes. "%H" means percent of standing height. "Forward of the ankle" means horizontal distance in front (+) or behind (−) the ankle joint centre, seen from the side. The MakeHuman mesh is one artist-made average body in a rest pose (arms about 41° out, elbows bent, legs slightly apart), not scan statistics, so treat its numbers as a sane reference, not as population data. Where a search extract merged several pages, the link given is the most likely page and the item is marked "approximate attribution"; check the page before quoting it.

## 1. The big masses and the side-view silhouette in numbers

### Takeaway
A standing body is three rigid masses (head, ribcage, pelvis) stacked on an S-shaped line, not a vertical tube: the chest front sits about 7 to 8 %H in front of the ankle, the upper back and the buttocks about 6 to 7.5 %H behind it, with a lumbar hollow 2 to 4.5 %H shallower between them, and the neck leaning about 20° forward. The joint centres (ear, shoulder, hip, knee, ankle) stay within about ±2 %H of one vertical line while the surface swings well in front of and behind it.

### Cited Findings
**The masses**
- Three main masses decide the balance of the body: the head, the rib cage and the pelvis. — [Creative Bloq, Draw accurate bones and muscle](https://creativebloq.com/how-to/draw-accurate-bones-and-muscle)
- Scott Eaton (3D World tips): with a simple mass conception of the skull, rib cage and pelvis a figure can be sketched quickly to show balance and proportion; the next step is learning the bony points at the surface. — [Scribd copy of 3D World anatomy tips (unofficial upload)](https://www.scribd.com/doc/244404053/3dWorld-Anatomy-Tips-Eaton)
- Rib cage size: about the same depth as the head, one and a half head heights tall, and one and a quarter wide. On a male figure the pelvis is roughly the same width as the rib cage and about as tall as the head. — [Creative Bloq, 10 anatomy tips for 3D artists](https://creativebloq.com/10-anatomy-tips-3d-artists-3113091)
- The rib cage is an egg with planes, narrower at the top than at the bottom; its top plane slants forward, and in side view it meets the neck at an angle. — [Proko, Anatomy of the Rib Cage](https://www.proko.com/course-lesson/anatomy-of-the-rib-cage/)
- Hale's cranial-unit system as taught by Proko: pelvis width equals rib cage width (male); the two greater trochanters are about two cranial units apart; a female pelvis is 2 units wide; each clavicle is 1 unit long; the humerus is 2 units long; one unit down from the chin level brings you to the pit of the neck. — [Proko, Human Proportions – Cranial Units](https://www.proko.com/course-lesson/human-proportions-cranial-units)
- The rib cage is a solid unit that tilts and rotates but does not bend; the pelvis is "more like a bowl that's tilted forward", and if that tilt is missing the leg sockets end up in the wrong place. — search extract; candidate source [PoseMy.Art, figure drawing mistakes](https://posemy.art/blog/figure-drawing-mistakes/) (the extract mixed several low-quality pages, so the attribution is uncertain)
- The pelvis moves opposite to the tilt of the rib cage, and in side view the head is suspended over a body shaped like a large "S". — [Michael Hampton, Figure Drawing: Design and Invention (archive.org text)](https://archive.org/download/michael-hampton-figure-drawing-design-an/Michael_Hampton_Figure_Drawing_Design_an_text.pdf)

**Spine curves and pelvis tilt (medical ranges, standing, symptom-free adults)**
- Lumbar lordosis (L1 to S1) means run about 48° to 62° across studies; thoracic kyphosis about 36° to 49°; sacral slope (tilt of the top of the sacrum from horizontal) about 35° to 41°; pelvic tilt about 9° to 15°. Variation between healthy people is wide. — [PMC7154373, normal range of thoracolumbar sagittal alignment (table)](https://pmc.ncbi.nlm.nih.gov/articles/PMC7154373/table/t4)

**Line of gravity**
- The line of gravity passes between the mastoid processes, in front of the shoulder joints, through or behind the hip joints, and in front of the knee and ankle joints. — [Dartmouth Basic Human Anatomy, chapter 18: Posture and locomotion](https://humananatomy.host.dartmouth.edu/BHA/public_html/part_3/chapter_18.html)
- A posture-screening guide lists the side-view plumb-line checkpoints as ear canal, mid-shoulder, hip, knee and ankle. — [PostureScreen, plumb line posture](https://posturascreen.com/blog/plumb-line-posture)
- A sculptor's crash course: in an erect pose the pelvis, shoulder and knee lie roughly on one vertical; the hip-knee-ankle line is staggered (hip joint to front of knee, back of knee to ankle). — [Arnav Prashant, Human anatomy crash course for sculptors](https://arnavprashant.medium.com/human-anatomy-crash-course-for-sculptors-ae00c81e9831)

**[measured] MakeHuman average adult, side view** — [MakeHuman/MPFB2 CC0 base mesh as shipped in the `anny` package](https://pypi.org/project/anny/)
- Male (173 cm, 7.46 heads tall), joint centres, height / forward of ankle joint: head joint 91.3 / +1.9; ear about +1.3; neck base 85.8 / −0.2; shoulder joint 79.7 / +0.2; hip joint 53.1 / −1.3; knee joint 29.2 / +0.7; ankle joint 4.1 / 0. Female (159 cm, 7.59 heads): head 91.2 / +0.7; neck 84.6 / −2.0; shoulder 79.4 / −0.6; hip 51.2 / −0.8; knee 28.0 / +1.1; ankle 4.3 / 0.
- Male surface landmarks, height %H and position forward of the ankle joint %H: nose tip 92 / +8.5; back of skull 94–96 / −3.8; front of neck under the chin 86 / +4.3; pit of neck and upper chest 82–84 / +3.6; chest most forward 73 / +7.5; abdomen 60–66 / +6.7 to +7.0; upper back most rearward 76 / −6.0; lumbar hollow 62.5 / −4.0; buttock most rearward 52 / −6.6; front of thigh 42–44 / +6.0; back of thigh 34 / −2.9; front of knee 30 / +3.9; back of calf 22–24 / −4.5; front of shin 10–16 / +1.8; back of heel 2 / −3.6; toe tip about +11.4.
- Female, same landmarks: chest most forward 72–73 / +8.0 (includes breast); upper back 78–80 / −5.9; lumbar hollow 63–64 / −3.1; buttock 52 / −7.6; front of thigh 40–42 / +6.6; front of knee 28–30 / +5.0; back of calf 20 / −4.3.
- Trunk depth (front to back), male: 13.2 %H at the chest (74 %H), 10.8 at the waist (63.5 %H), 13.0 at the buttocks (52–54 %H). Female: 12.8, 10.3, 13.4.
- The trunk is about one and a half times wider than deep at every level. Male width × depth: chest 19.7 × 13.2 (ratio 1.49), waist 15.3 × 10.8 (1.42), pelvis at 52 %H 19.1 × 12.9 (1.48).
- Head depth 12.6 %H against chest depth 13.2 %H in the male, which agrees with the Creative Bloq rule that the rib cage is about as deep as the head.
- Neck: the line from neck joint to head joint leans 20° (male) and 22° (female) forward of vertical. Neck width is 6.4 %H (male) and 5.6 %H (female) against head widths of 9.9 and 10.2 %H, so about 0.65 and 0.55 of the head width.

**Side-profile table [measured]**, adult male then adult female, arms removed; front edge / back edge in %H forward of the ankle joint, then depth and full width in %H — [same mesh](https://pypi.org/project/anny/)

| Height %H | Male front | Male back | Male depth | Male width | Female front | Female back | Female depth | Female width |
|---|---|---|---|---|---|---|---|---|
| 92 (nose) | +8.5 | −3.1 | 11.6 | 9.5 | +7.4 | −4.0 | 11.4 | 9.8 |
| 88 (chin) | +7.8 | −2.0 | 9.8 | 6.4 | +6.5 | −2.5 | 9.0 | 5.6 |
| 86 (neck) | +4.3 | −2.4 | 6.7 | 8.1 | +2.7 | −3.0 | 5.7 | 6.0 |
| 84 | +3.7 | −3.4 | 7.1 | 14.8 | +2.1 | −4.0 | 6.1 | 10.4 |
| 82 | +3.6 | −5.0 | 8.6 | 17.2 | +2.8 | −5.1 | 7.9 | 15.6 |
| 80 (shoulder joint) | +4.6 | −5.7 | 10.3 | 19.0 | +4.2 | −5.9 | 10.1 | 19.3 |
| 76 | +6.7 | −6.0 | 12.7 | 19.3 | +6.4 | −5.6 | 12.1 | 18.7 |
| 74 | +7.4 | −5.8 | 13.2 | 19.5 | +7.6 | −5.2 | 12.8 | 17.8 |
| 72 | +7.5 | −5.4 | 12.9 | 18.6 | +7.9 | −4.5 | 12.4 | 16.5 |
| 68 | +7.0 | −4.8 | 11.8 | 16.4 | +7.3 | −3.4 | 10.7 | 15.2 |
| 64 (waist) | +6.8 | −4.2 | 11.0 | 15.3 | +7.0 | −3.1 | 10.2 | 14.7 |
| 60 | +6.9 | −4.2 | 11.1 | 15.9 | +7.0 | −3.7 | 10.7 | 17.2 |
| 56 | +6.7 | −5.9 | 12.6 | 17.2 | +6.7 | −5.9 | 12.5 | 19.0 |
| 52 (hip joint) | +6.3 | −6.6 | 12.9 | 19.1 | +5.7 | −7.6 | 13.4 | 21.2 |
| 50 | +5.7 | −6.2 | 11.9 | 20.2 | +5.5 | −7.5 | 13.0 | 22.3 |
| 44 (upper thigh) | +6.0 | −4.2 | 10.2 | n/a | +6.4 | −3.8 | 10.2 | n/a |
| 36 | +5.0 | −3.1 | 8.1 | n/a | +6.1 | −2.8 | 8.9 | n/a |
| 30 (knee) | +3.9 | −3.1 | 6.9 | n/a | +5.2 | −2.0 | 7.2 | n/a |
| 22 (calf) | +2.3 | −4.5 | 6.9 | n/a | +2.8 | −4.1 | 6.9 | n/a |
| 12 | +1.8 | −3.1 | 4.9 | n/a | +1.9 | −3.1 | 5.0 | n/a |
| 6 (above ankle) | +2.4 | −2.9 | 5.3 | n/a | +2.1 | −2.2 | 4.2 | n/a |

(Widths below the crotch are left out because the legs are apart in the rest pose.)

### Inferences
- For a 175 cm figure the male numbers mean: chest front about 13 cm ahead of the ankle joint, upper back about 10.5 cm behind, lumbar hollow 7 cm behind, buttocks 11.5 cm behind, calf 8 cm behind, heel 6 cm behind, toes 20 cm ahead. The buttocks reach slightly further back than the upper back (by about 0.6 %H in the male mesh, 1.7 %H in the female).
- The front of the trunk is not vertical either: from the pit of the neck (+3.6 at 82–84 %H) to the chest peak (+7.5 at 73 %H) the surface runs forward about 4 %H over 9 to 10 %H of height, roughly 22° off vertical. The back surface of the chest runs forward about 2 %H over 13 %H going down (about 8°). Taken together the rib cage egg leans back at the top by something like 10° to 20°. This is an estimate from skin contours of one mesh, not a published figure.
- A workable procedural recipe: place the ankle, knee, hip and shoulder joint centres on (nearly) one vertical; put the rib cage egg so its front bulges about 7.5 %H ahead and its back about 6 %H behind that line at 73–76 %H; put the pelvis block so the buttocks reach about 6.5 to 7.5 %H behind at hip-joint height; pinch the back in to about −3 to −4 %H at 62–64 %H; lean the neck 20° forward so the ear sits 1 to 2 %H ahead of the ankle line.
- The joint-centre alignment in the mesh (hip slightly behind, knee slightly ahead of the ankle line) matches the medical description of the gravity line (behind the hip joints, in front of the knee joints) in direction, though the mesh was posed by artists and not measured from people.

### Gaps
- No art-teaching source gave the tilt of the rib cage or of the pelvis block in degrees; Anatomy for Sculptors pages that likely show this (torso block-outs, "Thorax and Pelvis bony landmarks") are image-based and could not be opened.
- The medical angles (sacral slope, kyphosis, lordosis) are for bones on X-rays; how they map to the tilt of an artist's "pelvis box" was not found.
- The measured silhouette comes from one synthetic average body; no scan-based table of side-view contour offsets by height was found.

## 2. The shoulder girdle

### Takeaway
Arms do not come out of the trunk: they hang from a separate yoke (clavicles in front, scapulae behind) that sits on top of the narrow upper rib cage "like shoulder pads", with the shoulder joint centre about 6 %H below the base of the neck and about 11 %H out from the midline. Shoulder width is mostly muscle: the joint centres span about 19 to 22 %H, and the deltoids add roughly 3 %H on each side.

### Cited Findings
- The clavicle and scapula together sit on the rib cage like shoulder pads. The acromion looks like an extension of the clavicle but is the far end of the spine of the scapula; it is a flat rectangular platform that steps down from the clavicle. — [Proko, Anatomy of the Shoulder Bones](https://proko.com/course-lesson/anatomy-of-the-shoulder-bones)
- Proko critiques of student work flag a clavicle drawn flat and a stiff-looking girdle; the girdle has a lot of mobility. — [Proko, Anatomy Critiques – The Shoulder Bones](https://proko.com/course-lesson/anatomy-critiques-the-shoulder-bones)
- Each clavicle is about one cranial unit long (Hale system). — [Proko, Human Proportions – Cranial Units](https://www.proko.com/course-lesson/human-proportions-cranial-units)
- The clavicle is a slender, double-curved (S-shaped) bone: convex forward at the inner end, concave at the outer end. — [TeachMeAnatomy, The Clavicle](https://teachmeanatomy.info/upper-limb/bones/clavicle/)
- The trapezius attaches along the back edge of the outer third of the clavicle and the front fibres of the deltoid to its outer third, so the neck-to-shoulder slope and the shoulder cap both meet at the outer clavicle. — [Wikipedia, Clavicle](https://en.wikipedia.com/wiki/Clavicle); [Anatomy.app, Clavicle](https://anatomy.app/encyclopedia/clavicle)
- Resting scapula: about 35° of internal rotation (turned toward the front) and 10° of forward tilt; the scapular plane lies about 30° to 40° in front of the frontal plane. — [Physiopedia, Functional Anatomy of the Shoulder](https://www.physio-pedia.com/Functional_Anatomy_of_the_Shoulder)
- Skeletal shoulder width is proportionally the same in women and men; men look broader mainly because of greater muscle bulk. — [Human Kinetics, skeletal differences between women and men](https://us.humankinetics.com/blogs/excerpt/see-the-skeletal-differences-between-women-and-men)
- Drawing rule of thumb: male shoulders about 2 head lengths wide, female about 1.5 to 1.75. — [Fiveable, proportions of the human body study guide](https://app.fiveable.me/drawing-foundations/unit-10/proportions-human-body/study-guide/bVYcw96jRRpCUZJk) (approximate attribution)
- Loomis makes the shoulders 2⅓ heads wide in his ideal figure. — [CityTech OpenLab, "Ideal" Proportions](https://openlab.citytech.cuny.edu/woolley-comd1231fa17/?p=439)
- Anthropometry defines biacromial breadth as the distance between the acromion landmarks at the shoulder tips and bideltoid breadth as the maximum horizontal distance across the upper arms at the deltoids; both are in the public ANSUR II files. — [PMC4698842, dimension definitions table](https://pmc.ncbi.nlm.nih.gov/articles/PMC4698842/table/T8)
- **[measured]** MakeHuman adult: shoulder joint centre at 79.7 %H (male) and 79.4 %H (female), which is 6.1 and 5.2 %H below the neck joint and about 7 %H below the chin; lateral offset 10.8 %H (male) and 9.7 %H (female), so the joint centres span 21.6 and 19.3 %H. The inner (sternal) end of the clavicle sits at 81.5 %H, 1.3 %H from the midline. — [MakeHuman/MPFB2 CC0 base mesh](https://pypi.org/project/anny/)
- **[measured]** The rib cage alone is narrower than the shoulder joints: widest rib cage below the armpit is 19.7 %H (male, at 74.5 %H) and 18.5 %H (female), and the trunk narrows fast above the shoulder joints: 17.2 %H wide at 82 %H, 14.8 at 84 %H, 8.1 at 86 %H (male). — [same mesh](https://pypi.org/project/anny/)
- **[measured]** Upper-arm outer radius near the shoulder is about 3.1 %H (male) and 2.9 %H (female), giving an arms-down width across the deltoids of about 27.8 %H (male, about 2.1 head heights) and 25.0 %H (female, about 1.9 head heights). — [same mesh](https://pypi.org/project/anny/)
- **[measured]** The top-of-shoulder line between 5 and 8 %H from the midline drops about 1.6 %H (male) and 1.3 %H (female), a slope of roughly 28° and 23° below horizontal. The arms are raised 41° in this rest pose, so the relaxed slope may differ. — [same mesh](https://pypi.org/project/anny/)

### Inferences
- A procedural build should add the girdle as its own parts: a clavicle bar from the pit of the neck outward and slightly back, a scapula pad on the back of the rib cage turned about 30° toward the front, a trapezius wedge from the side of the neck to the outer clavicle, and a deltoid cap over the joint. The arm volume then starts inside the cap, outside the rib cage egg.
- Because the scapula rests turned 30° to 40° forward, the relaxed arm hangs slightly in front of the trunk's side plane and the shoulder cap points a little forward, not straight sideways.
- The armpit should appear by itself if the chest (pectoral) volume and the back (latissimus) volume are separate masses that both run to the upper arm and are not filled in between; a fused blob there reads as a web.
- The female figure in the mesh (1.9 heads across the deltoids) is wider than the 1.5 to 1.75 head drawing rule; drawing rules use an idealised narrow female shoulder, so decide which you want.

### Gaps
- No retrievable artist source described the armpit as a hollow between pectoral and latissimus, the deltoid as a cap with its insertion partway down the humerus, or the trapezius slope angle. These are standard teaching points but stay unsourced here.
- Mean biacromial and bideltoid breadths from ANSUR II were not retrieved (the search found the data files but no table of means).
- A backward angle of the clavicle in degrees was not found.

## 3. Limb forms: taper, offsets, bony joints

### Takeaway
Limbs are chains of tapered, offset masses with boxes at the joints: the thigh mass sits in front of the hip-to-knee line and the calf mass behind the knee-to-ankle line, the leg narrows from about 10 %H at the top of the thigh to about 3 %H above the ankle, the upper arm is deeper than wide, the forearm is widest about a fifth of the way below the elbow, and the wrist is a flat section turned across the elbow's axis when the palm faces down.

### Cited Findings
**Arm**
- The upper arm is wider seen from the side than from the front, and the forearm is the reverse, which gives a back-and-forth between wide and narrow; the forearm reads like an upside-down bowling pin. — [Amara transcript, "Anatomy Quick Tips: Arms"](https://amara.org/subtitles/1M24UT8ZjT2f/en/3/download/Anatomy%20Quick%20Tips%20Arms.en.dfxp)
- The upper part of the forearm is fuller and rounder, while the wrist is slimmer and more squared-off because the muscles thin into tendons. — [Ephraim Rubenstein, Drawing Solutions: Drawing the Arm](https://ephraimrubenstein.com/writing/drawing-solutions-drawing-the-arm/)
- Pronation and supination change the cross-sections of the forearm and also the form above the elbow; in pronation the radius and ulna cross, and the elbow rotates outward during forced pronation. — [Anatomy for Sculptors, Bony landmarks of the arm](https://anatomy4sculptors.com/blog/bony-landmarks-of-the-arm/); [Anatomy for Sculptors on X](https://x.com/A4Sculptors/status/1907432950779556116)
- There is always a step-down from the back of the arm, over the wrist, to the hand. — [Chest of Books, Masses of the wrist (author not named on the page)](https://chestofbooks.com/arts/drawing/Anatomy/Masses-The-Wrist-Anatomy-Masses-Movements.html)
- Carrying angle of the elbow: commonly given as about 5° to 15°. — [MedlinePlus, Elbow carrying angle](https://medlineplus.gov/ency/article/002316.htm)
- A radiographic study of 178 people measured carrying angles of 15° (SD 5) in males and 17° (SD 5) in females and lists earlier reports of 10–15° for males and 15–20° for females, 11° and 13°, and 6.8° and 12.7°. — [PMC3355210, Elbow radiographic anatomy: normative data](https://pmc.ncbi.nlm.nih.gov/articles/PMC3355210)
- An older study of 422 patients found the carrying angle increases with age and found no real difference between males and females. — [PubMed 954311](https://pubmed.ncbi.nlm.nih.gov/954311/)
- **[measured]** Male arm sections, cut square to the bone; first number is the size along the elbow's hinge axis (the line through the two elbow bumps), second is the size across it (biceps-to-triceps direction), in %H: upper arm at 25 % of its length 5.6 × 6.5, at 50 % 5.0 × 5.8, at 90 % 4.6 × 5.3; forearm at 10 % 4.7 × 4.9, at 20 % 4.9 × 4.7 (widest along the hinge), at 50 % 4.2 × 3.9, at 75 % 3.2 × 3.3, at the wrist 2.2 × 3.1. The upper arm is about 15 % deeper than wide all along its length. — [MakeHuman/MPFB2 CC0 base mesh](https://pypi.org/project/anny/)
- **[measured]** In the mesh's palm-down rest pose the long axis of the wrist section is turned 86° (male) to 89° (female) from the elbow hinge axis, and the wrist is 1.4 times wider than thick. The wrist's thin dimension (2.2 %H) is 45 % of the forearm's widest (4.9 %H). — [same mesh](https://pypi.org/project/anny/)

**Leg**
- The femur curves forward, which leaves room for the hamstrings and calf when the knee bends; the tibia makes an S-curve along the shin; a useful first line for the lower leg is a C-shaped rhythm from the inside of the knee to the inner ankle. — [Proko, How to Draw Legs – Bone Anatomy for Artists](https://proko.com/course-lesson/how-to-draw-legs-bone-anatomy-for-artists/notes)
- Draw the thigh with a curve on the front and a straighter back. — [Proko, Big Simple Structures – The Legs Part 3](https://www.proko.com/course-lesson/big-simple-structures-the-legs-part-3)
- The femur does not run along the axis of the thigh: it slants obliquely downward and inward. — [Ephraim Rubenstein, Drawing the Leg (PDF)](https://ephraimrubenstein.com/wp-content/uploads/DrawingLegRotOCR.pdf)
- The calf has two heads, one a bit higher and bigger; the inner calf sits lower than the outer, giving a staggered rhythm (a high outer peak, a low inner peak). — [Creative Bloq, How to draw legs](https://www.creativebloq.com/how-to/draw-legs)
- One drawing page says the inner ankle bone is clearly higher than the outer one, but the same page also says the ankle bones are horizontal, so it is not a reliable source for this point. — [Clip Studio Tips, Mastering Leg and Foot](https://tips.clip-studio.com/en-us/articles/6735)
- When the knee flexes, the end of the femur rolls over the top of the tibia on a non-fixed axis and the patella glides downward. — [Anatomy for Sculptors on X](https://x.com/A4Sculptors/status/1861787384318251382)
- Q-angle: a study of 500 young adults measured 14.1° in men and 17.4° in women; its introduction gives a normal range of 12° to 20°, or 8–10° for men and up to 15° for women in other work, with more than 20° regarded as excessive. — [PMC6564690, Q angle in a young Arab population](https://pmc.ncbi.nlm.nih.gov/articles/PMC6564690)
- Another study of 69 subjects found a mean difference of only 2.3° between men's and women's Q-angles and suggested height explains it. — [PubMed 16260666](https://pubmed.ncbi.nlm.nih.gov/16260666/)
- **[measured]** One male leg, width (side to side) × depth (front to back) in %H by height: 44 %H (top of thigh) 10.0 × 10.2; 40 %H 9.3 × 9.4; 36 %H 7.7 × 8.1; 32 %H (above the knee) 6.9 × 7.3; 29 %H (knee joint) 6.3 × 7.0; 24 %H 6.8 × 7.1; 22 %H (widest calf) 6.9 × 6.9; 16 %H 5.8 × 5.7; 12 %H 4.4 × 4.9; 8 %H 3.2 × 4.8; 6.5 %H (narrowest) 3.1 × 5.1. Female: 10.7 × 10.2 at 44 %H; 7.1 × 7.7 at 32 %H; 6.7 × 6.5 at 24 %H; 4.3 × 5.0 at 12 %H; 2.9 × 4.2 at 6 %H. — [MakeHuman/MPFB2 CC0 base mesh](https://pypi.org/project/anny/)
- **[measured]** Width ratio thigh top : knee : calf : ankle is about 1 : 0.63 : 0.69 : 0.31 (male). The narrowest point of the lower leg is at about 6.5 %H, above the ankle joint centre (4.1 %H), and there the leg is 1.65 times deeper than wide. — [same mesh](https://pypi.org/project/anny/)
- **[measured]** Measured from the straight line between knee and ankle joint centres, the male calf at 23 %H reaches 5.1 %H behind the line but only 1.9 %H in front of it, so about 73 % of the depth is behind the line; it reaches 4.0 %H to the outside and 3.0 %H to the inside. At 42 %H the thigh reaches about 6.4 %H in front of the hip-to-knee line and 3.4 %H behind it, so about 65 % of its depth is in front. — [same mesh](https://pypi.org/project/anny/)
- **[measured]** Joint centres: the hip-to-knee line leans forward about 5° and the knee-to-ankle line leans back about 1.5° to 3° in side view; hip to knee is 24.1 %H and knee to ankle 25.2 %H (male), so the knee joint centre sits almost exactly halfway (49 %) between hip joint and ankle joint. — [same mesh](https://pypi.org/project/anny/)
- **[measured]** In the male mesh the outer calf bulge peaks at 23.5 %H and the inner at 21.0 %H (outer higher, as artists teach); in the female mesh the order is reversed (19.5 and 23.0 %H), so the mesh does not model this consistently. — [same mesh](https://pypi.org/project/anny/)

### Inferences
- The "zigzag" of the leg in side view is mostly a matter of where the soft mass sits, not of the joint line: the joints stay within 2 %H of a vertical, while the thigh bulges forward and the calf backward. Building limbs as capsules centred on the bone line is exactly what removes it. Offsetting the thigh volume about 1.5 %H forward and the calf volume about 1.6 %H backward of the joint line reproduces the measured split.
- In front view the same applies sideways: the leg's volumes should step from the outer hip, in to the knee, then out again at the calf and in to the ankle. The rest pose of the mesh has the legs spread (ankles further apart than hips), so the inward slant of the thigh in a standing pose could not be read from it; use the Q-angle (about 14° to 17° between the thigh's pull line and the kneecap tendon) and the femur slant as the guide.
- A halfway knee is correct for joint centres. What makes "knee at half the leg" look wrong is equal thickness above and below it and the lack of a kneecap box; the visible knee mass also extends below the joint centre.
- For a script: give each limb segment at least three radii (start, belly, end) and two section shapes (elliptical, with the long axis switching from front-back at the upper arm to side-to-side at the upper forearm, and turned again at the wrist when the palm faces down).
- The carrying angle (5° to 17°) only shows when the elbow is straight and the palm faces forward; in an A-pose with palms down and elbows slightly bent it is hidden, so it matters more for the rig's forearm axis than for the rest-pose silhouette.

### Gaps
- Anatomy for Sculptors' own cross-section drawings (arm in pronation and supination, knee forms) are images and could not be read; no source gave section ratios for the arm in numbers, so the only numbers are from the MakeHuman mesh.
- No reliable source was retrieved for the ankle bones (inner higher and further forward, outer lower and further back); the mesh did not resolve it either.
- Bridgman's description of the arm masses set at right angles to each other was searched for and not retrieved.

## 4. Hands and feet as simple forms

### Takeaway
A hand is a box (palm) plus a wedge (thumb base) plus fingers, about as long as the face and three quarters of the foot; a foot is a wedge with a heel block, about as long as the forearm, with the ankle joint over the back quarter of its length, not the middle.

### Cited Findings
- The palm is about the same length as the middle finger, and the whole hand is about as long as the face. The other fingertips fall on an arc from the middle finger. — [Tuts+, Human Anatomy Fundamentals: How to Draw Hands](https://design.tutsplus.com/tutorials/human-anatomy-fundamentals-how-to-draw-hands--cms-21440)
- The palm has distinct top, bottom and side planes: think of the metacarpus as a box plus a triangle for the metacarpal of the thumb. — [Proko, How to Draw Hand Bones](https://proko.com/course-lesson/how-to-draw-hand-bones-anatomy-for-artists/notes)
- One source places the thumb's arc peaking at the middle knuckle of the index finger; another says the third knuckle falls halfway between the fingertip and the second knuckle. — [Creative Bloq, How to sketch and draw hands](https://creativebloq.com/how-to/quickly-sketch-hands) (attribution among the hand tutorials in the search extract is approximate)
- Foot construction: the heel is a big block with a half cylinder on top that the shin bones rest on to make a hinge; a twisting rounded form completes the arch; a simple start is a doorstop-shaped wedge, wider at the front than at the back, with a rounded block at the lower back corner for the heel. — [Creative Bloq, How to draw feet](https://creativebloq.com/how-to/draw-feet); [Proko, How to Draw Feet](https://www.proko.com/course-lesson/how-to-draw-feet/notes)
- The foot has a tall inner arch for flexibility and a flatter outer arch for stability, and it does not sit flat: there is an arch between the toe pads and the heel pad. — [Proko, How to Draw Feet with Structure](https://www.proko.com/course-lesson/how-to-draw-feet-with-structure-foot-bone-anatomy) (approximate attribution among the foot tutorials returned)
- **[measured]** Hand length (wrist joint to middle fingertip): 11.4 %H in the male mesh (0.85 head heights) and 10.2 %H in the female (0.78). Hand length is 0.76 to 0.77 of foot length. — [MakeHuman/MPFB2 CC0 base mesh](https://pypi.org/project/anny/)
- **[measured]** Foot length: 15.0 %H (male, 1.12 head heights) and 13.2 %H (female, 1.00); it equals 0.97 to 1.00 of the elbow-to-wrist distance. Foot width is 5.6 %H, so width to length is 0.37 (male) and 0.42 (female). — [same mesh](https://pypi.org/project/anny/)
- **[measured]** The ankle joint centre sits 24 % (male) and 19 % (female) of the foot's length from the back of the heel and about 4.1 to 4.3 %H above the ground; the heel projects 3.6 %H (male) and 2.5 %H (female) behind the joint. — [same mesh](https://pypi.org/project/anny/)

### Inferences
- Minimum hand for a base body: a flattened palm box about half the hand's length, a wedge on the thumb side that starts at the wrist (the thumb grows from the wrist corner, not from the side of the palm like a fifth finger), four fingers whose tips form an arc with the middle one longest, and a step down from the back of the forearm onto the hand.
- Minimum foot: a wedge high at the ankle and low at the toes, a separate rounded heel behind the ankle, a hollow on the inner side for the arch, toes as one flattened slab. Place the shin over the back quarter of the wedge.
- The female foot in the MakeHuman mesh (13.2 %H) looks small against the usual "foot is about 15 % of height" expectation; the male value is the safer default.

### Gaps
- The "hand is chin to hairline" and "foot equals forearm" rules were not found stated in a retrievable artist source; the mesh measurements agree with both.
- Finger segment ratios could not be read reliably from the MakeHuman joint helpers; no sourced phalanx ratios were retrieved.

## 5. Sex and age differences that change the silhouette

### Takeaway
The female silhouette differs mainly in width relationships and heights, not in bone "shoulder width": hips wider than the rib cage, a narrower and higher waist, a shorter-looking torso above it, more backward projection of the buttocks, a thinner neck and thinner wrists and ankles. Children differ by head share (about 4.5 heads at one year, 6.5 around ten) with no waist and a lower mid-point.

### Cited Findings
- The female pelvis is wider and shallower than the male, with a wider, more oval inlet and a wider angle under the pubic bone; pelvis shape is what makes male and female body proportions differ. The front hip points (ASIS) are a useful landmark for proportions and for the tilt, rotation and alignment of the pelvis. — [Anatomy for Sculptors, Butt bones and body proportions](https://anatomy4sculptors.com/blog/butt-bones-and-body-proportions/)
- The Q-angle tends to be wider in females. — [Anatomy for Sculptors, Butt bones and body proportions](https://anatomy4sculptors.com/blog/butt-bones-and-body-proportions/); measured as 17.4° against 14.1° in [PMC6564690](https://pmc.ncbi.nlm.nih.gov/articles/PMC6564690)
- The male pelvis is tilted backwards and the female pelvis forward; the wider female pelvis gives a strong angle from the top of the femur to the knee. — [MediBang Paint, Differences between male and female skeletons](https://medibangpaint.com/en/use/2021/03/differences-between-male-and-female-skeletons)
- Wider hips come from a wider pelvic ring that spreads the hip sockets; the femurs are often more angled, giving a slight X shape. Skeletal shoulder width is proportionally the same; muscle makes the male look wider. — [Human Kinetics, skeletal differences between women and men](https://us.humankinetics.com/blogs/excerpt/see-the-skeletal-differences-between-women-and-men)
- Standing spine and pelvis angles (kyphosis, lordosis, pelvic parameters) did not differ significantly between young men and women in one radiographic study. — [PMC7154373](https://pmc.ncbi.nlm.nih.gov/articles/PMC7154373/table/t1)
- Tuts+ (Joumana Medlej): the male and female differences are mainly a matter of width in certain parts of the body; the torso looks longer on a male figure; a woman has to hold her arms away from her body (because of the hips). — [Tuts+, Human Anatomy Fundamentals: Advanced Body Proportions](https://design.tutsplus.com/articles/human-anatomy-fundamentals-advanced-body-proportions--vector-19869)
- The female silhouette is an hourglass and the male more of a trapezoid; the male elbow sits closer to the navel, so his elbows look higher relative to the waist. — [Scribd, figure drawing fundamentals handout](https://www.scribd.com/document/486546797/01-Drawing-Fundamentals-Figure-Drawing-p1)
- On a female there are 1.5 heads between the two greater trochanters; male hips are slightly narrower. — [Proko transcript (Japanese wiki mirror)](https://w.atwiki.jp/proko_translation/pages/65.html)
- Head-to-height by age: about 4 head lengths at birth, about 6 at age five, about 7½ in the adult. — [Florida Center for Instructional Technology, Relation of Head to Height by Age](https://etc.usf.edu/clipart/52100/52139/52139_head.htm)
- A child's body is about 5 heads tall; other guides give 5 to 6 heads for ages two to five and 6 to 6.5 for six to twelve. — [Clip Studio, Learn Anatomy to Improve Drawing the Human Body](https://www.clipstudio.net/how-to/archives/161109)
- Very short adult figures start to show childlike proportions; a petite adult is a scaled-down adult only up to a point. — [Tuts+, Advanced Body Proportions](https://design.tutsplus.com/articles/human-anatomy-fundamentals-advanced-body-proportions--vector-19869)
- Pelvic tilt is greater in adults aged 61 to 80 than in younger groups. — [PMC7154373](https://pmc.ncbi.nlm.nih.gov/articles/PMC7154373/table/t4)
- **[measured]** MakeHuman average adults, male against female, in %H: shoulder joint span 21.6 / 19.3; estimated width across the deltoids 27.8 / 25.0; widest rib cage 19.7 / 18.5; narrowest waist 15.3 at 63.5 %H / 14.6 at 64.8 %H; hip width at 50 %H 20.2 / 22.3; hip joint height 53.1 / 51.2; crotch 47.0 / 44.8; knee joint 29.2 / 28.0; neck width 6.4 / 5.6; narrowest ankle width 3.1 / 2.9; wrist 2.2 × 3.1 / 2.0 × 2.8. — [MakeHuman/MPFB2 CC0 base mesh](https://pypi.org/project/anny/)
- **[measured]** Ratios, male / female: shoulder joint span to hip width 1.07 / 0.87; deltoid width to hip width 1.38 / 1.12; waist to hip 0.76 / 0.65; rib cage to waist 1.29 / 1.27; waist-to-hip-joint distance 10.4 / 13.6 %H; buttock behind the lumbar hollow 2.6 / 4.6 %H; lumbar hollow in front of the upper back 2.0 / 2.9 %H. — [same mesh](https://pypi.org/project/anny/)
- **[measured]** MakeHuman age variants: "child" male (136 cm) is 6.6 heads tall, crotch at 44.5 %H, rib cage to waist 1.15; "baby" male (60 cm) is 4.5 heads tall, head width 20.1 %H (wider than the shoulder joint span of 19.4), crotch at 36 %H, knee joint at 22.5 %H, no waist (rib cage to waist 1.00), trunk nearly round (19.5 wide × 16.2 deep), hand 0.54 and foot 0.65 head heights, upper arm 6.3 × 7.1 %H against the adult's 5.0 × 5.8; "old" male (170 cm) is 7.0 heads tall. — [same mesh](https://pypi.org/project/anny/)

### Inferences
- For a parametric body, "female" can be driven by a handful of controls: hip width up about 10 %, shoulder joints in about 10 %, rib cage smaller by about 6 %, waist minimum moved up about 1.3 %H and narrowed, hip joints and crotch lowered about 2 %H, buttock projection up about 1 %H, neck and wrists thinner by about 10 %.
- Fat placement (hips, thighs, buttocks, breasts in the female; abdomen in the male) explains much of the measured depth difference, but no source for fat distribution was retrieved, so this stays an inference from the profile numbers.
- The sex difference in pelvis tilt is taught by art sources (MediBang) but was not confirmed by the radiographic study, which found no significant difference; treat a stronger female lumbar curve as a stylistic convention and a result of soft tissue, not a firm skeletal fact.
- For children the main levers are head share, a mid-point above the crotch (legs shorter), no waist, round trunk section, thicker limbs relative to length, and small hands and feet relative to the head.

### Gaps
- No retrievable source for neck thickness by sex, fat-pad placement, or rib cage shape differences with numbers.
- Loomis's age chart (heads by age) could not be retrieved; the values given are from other sources that do not fully agree.
- The ages that MakeHuman's "baby", "child", "young" and "old" targets stand for were not confirmed from MakeHuman documentation; only the resulting heights are reported.

## 6. Stylisation: what anime and chibi bodies keep

### Takeaway
Sources agree that stylised bodies succeed when the large structure is kept and only detail is removed, and that chibi figures run 2 to 3 heads tall with the head, eyes and hair enlarged and the hands, feet and torso simplified; specific guidance on which body landmarks to keep in a 3D anime base mesh was not found, so the list below is inference.

### Cited Findings
- When artists fixate on muscles and bones without considering the overall structure they end up with chaotic forms. — [FlippedNormals, Improving character sculpting in ZBrush: a simplified approach](https://blog.flippednormals.com/improving-character-sculpting-in-zbrush-a-simplified-approach/)
- A chibi body runs from three heads down to two, with the head taking half or a third of the height. The general rule is to exaggerate the head, eyes and hair, deform (simplify) the feet, hands and torso, and omit the nose and fingers. — [Clip Studio Tips, General guide to drawing chibis](https://tips.clip-studio.com/en-us/articles/4863)
- A two-head chibi looks very different from a four-head one because the body rules change with the head count. — [Clip Studio Tips](https://tips.clip-studio.com/en-us/articles/4953)
- About 2 heads suits the gag-style chibi; 2.5 to 3 heads suits figures and game characters that still need to read in poses and outfits. — [Pixune, What is chibi art style](https://pixune.com/blog/chibi-art-style/)
- A typical anime character is about seven to eight heads tall; anime keeps long limbs and fine detail while chibi drops both. — [Adobe, What is chibi?](https://www.adobe.com/uk/products/firefly/discover/chibi.html)
- One chibi tutorial builds the head from a sphere and notes that a longer torso reads as cuter and more doll-like. — [Clip Studio, Easy steps to creating chibi characters](https://www.clipstudio.net/how-to-draw/archives/155423)
- A stylised head base mesh sold for anime work advertises keeping "the anatomy of a real female head accurate under the stylization". — [CGTrader listing](https://www.cgtrader.com/3d-models/character/woman/stylized-female-01-head-base-mesh)
- A stylised-character workflow: block out with simple shapes such as spheres and cylinders, combine and DynaMesh once the block-out is finished, then retopologise in Maya. — [80 Level, Old man stylized 3D character](https://80.lv/articles/old-man-stylized-3d-character-made-with-blender-zbrush)

### Inferences
- What should survive stylisation, in order of importance for reading as human: (1) separate rib cage and pelvis masses with a waist between them, even if both are smooth; (2) the side-view S (chest forward, buttocks back, neck leaning forward); (3) shoulders as a yoke wider than the rib cage with a slope from the neck; (4) limb taper with a clear narrow wrist and ankle; (5) a bend point with some corner at knee and elbow; (6) the clavicle line and pit of the neck as the one bony detail on the front of the torso; (7) thigh-forward and calf-back offsets, which can be exaggerated.
- What can go: muscle separation, rib and abdominal detail, kneecap detail, finger joints, toes, ankle bones.
- A chibi keeps: the head as the dominant mass, a short trunk that still has a hint of chest and hip (a bean, not a ball), limbs as short tapers that end small, and the head-forward neck. MakeHuman's baby proportions (4.5 heads, no waist, round trunk, crotch at 36 %H, thick limbs) are a useful real-world anchor for where the proportions come from, then pushed further to 2–3 heads.
- The proportions change, the checks do not: the width order (shoulders, waist, hips), the profile order (chest forward, hollow, buttock back) and the taper order (thigh, knee, calf, ankle) can all still be tested on a stylised body.

### Gaps
- No studio or teacher source was retrieved that lists the landmarks kept in anime or stylised base meshes; Blender Studio's stylised course pages and Anatomy for Sculptors' stylisation material could not be opened.
- No measurements of real anime-style base meshes (for example VRoid or commercial packs) were made.

## 7. Workflow, order of work, and rest pose

### Takeaway
Professionals fix proportions and primary forms with simple separate volumes first, merge them, add secondary forms, and only then retopologise and detail; detail never rescues a bad block-out. For the rest pose the working consensus is a relaxed A-pose (arms about 45° down, elbows and knees slightly bent) for better shoulder deformation, with a T-pose kept only where motion-capture tools need it.

### Cited Findings
**Order of forms**
- Primary form is the largest basic shapes of the character; secondary forms are muscle forms and folds of flesh; tertiary details are pores, fine wrinkles and scales. Primary and secondary forms are the most important, and tertiary forms cannot make a bad sculpture good. — [Scott Spencer, ZBrush Character Creation, chapter 4 (O'Reilly)](https://www.oreilly.com/library/view/zbrush-character-creation/9780470249963/ch04.html)
- The most common mistake of new sculptors is to jump into details before the primary forms are fully defined. — [CG Cookie, Top tips for beginner clay sculptors](https://cgcookie.com/articles/top-tips-for-beginner-clay-sculptors) (approximate attribution; a Packt ZBrush book section on beginner mistakes was returned alongside)
- "High-res skin pores, tertiary wrinkles, and micro-details will never save broken primary forms." — [Blender Artists, My 3 year Blender sculpting progress](https://blenderartists.org/t/my-3-year-blender-sculpting-progress/1649003) (approximate attribution)
- Start with the rib cage and pelvis as simple 3D forms, decide each one's tilt and rotation, then place the major joints. — [PoseMy.Art, Anatomical landmarks for drawing](https://posemy.art/blog/anatomical-landmarks-for-drawing/)
- Anatomy for Sculptors' book uses a "block out simple-to-complex" method, and its site speaks of first- and second-level block-outs. — [Anatomy for Sculptors, Understanding the Human Figure – book content](https://anatomy4sculptors.com/blog/understanding-the-human-figure-book/)
- FlippedNormals' "Fundamental Anatomy for Sculptors" course blocks in and sculpts an arm and torso and includes a lesson on common anatomy mistakes. — [FlippedNormals product page](https://flippednormals.com/products/fundamental-anatomy-for-sculptors.oembed)
- A Polycount reviewer: at the base stage, proportions and the big simple shapes matter more than fine anatomy; recurring critique of weak base meshes is that forms are "not defined enough" and look "too rectangular or too square". — [Polycount discussion](https://polycount.com/discussion/comment/2618768) (approximate attribution: one of several Polycount critique threads returned together)

**Block-out tools**
- Blender Studio's stylised character course (Julien Kaspar) builds "a primitive base mesh to sculpt the entire body on", starting from many simple objects such as spheres so that body parts can be adjusted separately; a later chapter does a fast, rough retopology. — [Blender Studio, Stylized Character Workflow](https://studio.blender.org/training/stylized-character-workflow/)
- Blender's Skin modifier is described in the manual as a fast way to make base meshes for sculpting or smooth organic shapes with arbitrary topology: it ignores faces and builds a surface around vertices and edges using a per-vertex radius. Root vertices set limb rotation and become root bones; Create Armature makes one bone per edge and adds weight groups; Mark Loose and Clear Loose control how tightly the surface follows branch points (where three or more edges meet). — [Blender manual, Skin Modifier](https://docs.blender.org/manual/en/4.2/modeling/modifiers/generate/skin.html)
- Metaballs fuse into one continuous object when close together and are "a fun, artist-friendly tool for quickly blocking out shapes"; the result can be converted to a mesh and symmetrised for use as a sculpting base. — [Packt, Sculpting the Blender Way: using metaballs](https://subscription.packtpub.com/book/game_development/9781801073875/4/ch04lvl1sec36/using-metaballs-to-build-blob-like-3d-forms)
- Blender's voxel remesher puts the mesh in a 3D grid and rebuilds the surface from the grid, giving uniform topology and no inner, self-intersecting geometry; smaller voxel size keeps finer detail at the cost of denser topology; remeshing works on the original mesh data only and ignores modifiers, shape keys and rigging. The quad remesher is not a replacement because it does not clean up intersecting geometry. — [Blender manual, Sculpt remesh settings](https://docs.blender.org/manual/en/dev/sculpt_paint/sculpting/tool_settings/remesh.html); [Blender manual, Retopology](https://docs.blender.org/manual/en/dev/modeling/meshes/retopology.html)
- ZBrush: ZSpheres are converted to a sculptable mesh with Adaptive Skin; tutorials recommend a simple armature and low density (1–2) for a lean base, then subdividing. — [Maxon ZBrush help, Adaptive Skin](https://help.maxon.net/zbr/en-us/Content/html/reference-guide/tool/zsphere/adaptive-skin/adaptive-skin.html); [Novedge, ZSphere rapid blocking](https://novedge.com/blogs/design-news/zbrush-tip-zsphere-rapid-blocking-for-sculpt-ready-bases)
- For UVs you want the retopologised mesh resolution as low as possible; base meshes built mainly of even quads sculpt well and are quick to reuse during retopology. — [Blender Studio stylised course comments](https://studio.blender.org/training/stylized-character-workflow/); [Polycount, brand new base mesh](https://polycount.com/discussion/153170/brand-new-base-mesh) (approximate attribution for the quad remark)
- Blender Studio's Human Base Meshes are made to be used with the Multiresolution modifier. — [Blender wiki, Human Base Meshes bundle](https://wiki.blender.org/features/asset_system/asset_bundles/human_base_meshes/)

**Rest pose**
- Polycount thread "Is T-pose obsolete?": a relaxed pose gives better deformations "because the mesh starts in a mid state" and need not travel as far to reach extreme poses; one poster's pre-sculpt rig uses arms relaxed to 45° (T-pose is 90°, arms at the side 0°) with slightly bent elbows and knees; hands slightly draped at about 50 % between positions help texturing, and UVs are not constantly stretched; sculpting muscles and cloth in a T-pose is hard. — [Polycount, Is T pose obsolete](https://polycount.com/discussion/102051/is-t-pose-obsolete)
- The same thread: retargeting tools still favour the T-pose (HumanIK in Maya and MotionBuilder wants a T-pose for characterisation); the workaround is to bind in the pose with the best deformation and then repose to T for motion capture. — [Polycount, Is T pose obsolete](https://polycount.com/discussion/102051/is-t-pose-obsolete)
- Depending on the model, poses such as the A-pose may be more suitable for vertex deformation around the shoulders. — [Wikipedia, T-pose](https://en.wikipedia.org/wiki/T-pose)
- A T-pose can be harder to rig and makes smooth, correct shoulder and upper-arm deformation harder. — [Unreal Engine forum](https://forums.unrealengine.com/t/inside-unreal-animating-with-the-control-rig-sample-project/147978/27)
- In a T-pose the arm travels about 90° to reach a neutral rest; bound in an A-pose the shoulder moves only about 45° to reach its most common positions. The T-pose's advantage is axis-aligned, easy-to-read joints. — [Neural4D blog, A-pose vs T-pose (vendor blog)](https://blog.neural4d.com/comparisons/a-pose-vs-t-pose/)
- It can be easier to model in a T-pose (it shows at a glance whether both sides match) and move to a neutral pose before skinning. — [Polycount comment](https://polycount.com/discussion/comment/2582806/)
- The CAESAR scan survey captured one standing A-pose and two seated poses. — [3dMD, SMPL note](https://3dmd.com/2015/11/02/smpl/)
- Anatomical position, used by medicine as the reference posture: body erect, feet slightly apart, arms at the sides, palms facing forward, thumbs pointing away from the body. — [Pearson study guide, anatomical position](https://www.pearson.com/channels/anp/study-guides/the-human-body-an-orientation-anatomical-position)
- **[measured]** MakeHuman's rest pose: upper arm 41° to 45° from hanging straight down, elbow flexed about 39° to 47° with the forearm angled forward, forearm turned palm-down (wrist section 86° to 89° from the elbow hinge axis), legs apart with the ankles 20.6 to 22.8 %H apart against hip joints 12 %H apart (each leg about 6° out from vertical), knees almost straight. — [MakeHuman/MPFB2 CC0 base mesh](https://pypi.org/project/anny/)

### Inferences
- An order that follows these sources, for a procedural builder: (1) set height and landmark heights (chin, shoulder joint, waist, hip joint, crotch, knee, ankle); (2) place head, rib cage egg and pelvis block with their tilts and check the side profile; (3) add the neck leaning forward; (4) add the shoulder yoke; (5) add limbs as tapered, offset segments with joint boxes; (6) add hand and foot wedges; (7) fuse (metaballs or voxel remesh) and check the silhouette from front, side and three-quarter in flat shading; (8) only then add secondary forms (pectorals, shoulder blades, buttocks, calf, kneecap, collar bones); (9) retopologise or project onto a clean base mesh when the forms are approved; (10) detail last.
- Fused soft volumes (metaballs) tend to erase exactly the features that carry likeness: hollows (armpit, lumbar curve, under the buttock, behind the knee) fill in, and narrow parts next to wide parts (wrist, ankle, neck) get thickened by neighbouring influence. Counter this with smaller radii at the narrow points, negative metaballs or a post-remesh sculpt or shrink step, and re-measure after fusing.
- The Skin modifier builds limbs as tubes around edges with one radius pair per vertex, so it gives taper and elliptical sections (radius X and Y) but no offset of mass from the bone line; add offset by placing the edge path through the belly of the muscle mass, not through the joint line, or by layering extra volumes.
- Why slightly bent joints: a hinge modelled at the middle of its range stretches the skin less in both directions, and a slight bend tells the rig which way the joint folds. Why arms at about 45°: the shoulder is the joint with the largest range, so the bind pose sits near the middle of everyday use. Why palms down in many rest poses: it matches the forearm twist most used in action, at the cost of a wrist section already turned relative to the elbow.
- The scapula's resting turn of about 30° to 40° toward the front suggests the rest-pose arm should also sit slightly forward of the trunk's side plane, not exactly sideways.

### Gaps
- Studio talks named in the brief (Rafael Grassetti, Ryan Kingslien, GDC Vault, ArtStation Learning, Grant Abbitt) were not retrieved; nothing here is attributed to them.
- The Polycount wiki pages (BaseMesh, Limb Topology) could not be opened; only forum posts that refer to them were seen.
- The Blender manual's metaball page (influence threshold, negative metaballs) was not retrieved.
- No source stated a preferred foot spacing or palm orientation with reasons; the reasons above are inference.

## 8. Faults that make a base body look wrong, with checks and fixes

### Takeaway
Nearly every "off" figure fails a small set of measurable checks: the trunk is one round tube without a rib cage, waist and pelvis; the side view is straight; arms and legs are constant-width tubes centred on the bone; and the ends (neck, hands, feet) are attached at the wrong place. The table in Inferences gives 35 faults with a numeric test and a fix; the reference numbers come from the measurements in sections 1 to 5.

### Cited Findings
- Poor construction of the abdominal muscles is a common error, and the biceps is often wrongly placed over the chest muscles. — [Creative Bloq, 10 anatomy tips for 3D artists](https://creativebloq.com/10-anatomy-tips-3d-artists-3113091)
- Beginners often draw heads too large and legs too short; marking the halfway point of the body (usually the pubic bone) guards against short legs. — [PoseMy.Art, figure drawing mistakes](https://posemy.art/blog/figure-drawing-mistakes/) (attribution within the search extract is approximate)
- The elbows usually align with the bottom of the rib cage; a Polycount reviewer notes that elbows should line up with the navel. — [PoseMy.Art, figure drawing mistakes](https://posemy.art/blog/figure-drawing-mistakes/); [Polycount discussion](https://polycount.com/discussion/comment/2642421) (approximate attribution)
- A Polycount proportion critique of a base mesh: extend the legs and neck, or shorten the arms and torso. — [Polycount discussion](https://polycount.com/discussion/comment/1516213) (approximate attribution)
- Base-mesh critiques: forms "not defined enough" and "too rectangular or too square"; fat distribution "like it's defying gravity". — [Polycount discussion](https://polycount.com/discussion/comment/2618768) (approximate attribution)
- A portfolio reviewer's complaint that every character had a "frozen" pelvis; the fix offered is to tilt the rib cage the opposite way and draw the spine as a subtle S-curve. — [PoseMy.Art, figure drawing mistakes](https://posemy.art/blog/figure-drawing-mistakes/) (approximate attribution)
- If the pelvis is not tilted correctly the leg sockets end up in the wrong place and redrawing the thighs does not help. — [PoseMy.Art, figure drawing mistakes](https://posemy.art/blog/figure-drawing-mistakes/) (approximate attribution)
- Detail added before the primary forms are right is the most common beginner mistake. — [CG Cookie, Top tips for beginner clay sculptors](https://cgcookie.com/articles/top-tips-for-beginner-clay-sculptors)
- Reference values used in the checks below are the measurements of the MakeHuman average adult. — [MakeHuman/MPFB2 CC0 base mesh](https://pypi.org/project/anny/)

### Inferences
The list below is compiled for these notes from the cited principles and the measured reference body; it is not taken from a single published list. "M" and "F" are the adult male and female reference values. Tolerances are suggestions.

| # | Fault | How to detect by measurement | Fix |
|---|---|---|---|
| 1 | Trunk is one tube: no rib cage, waist, pelvis | Trunk width by height has no minimum between two maxima. Expect chest 19.7 → waist 15.3 → hips 20.2 %H (M); 18.5 → 14.6 → 22.3 (F); waist at 63–65 %H | Build rib cage egg and pelvis block as separate volumes; bridge with a narrower, softer abdomen |
| 2 | Trunk cross-section is round | Width ÷ depth near 1.0. Expect about 1.4 to 1.5 at chest, waist and pelvis | Flatten front-to-back; widen side-to-side |
| 3 | Straight back in side view | Back contour at 76, 63 and 52 %H lies on one line. Expect −6.0, −4.0, −6.6 %H (M); −5.9, −3.1, −7.6 (F) | Lean the rib cage back, tilt the pelvis forward, pinch the lumbar area |
| 4 | No buttock mass | Rearmost point at 50–54 %H is not behind the lumbar hollow by 2.5 %H (M) to 4.5 %H (F); trunk depth there under about 12 %H | Add two volumes behind the hip joints, centred near hip-joint height |
| 5 | Flat chest plane, chest not ahead of the neck pit | Front contour at 73 %H is not about 4 %H ahead of the front at 82–84 %H | Push the rib cage front forward; keep the pit of the neck back |
| 6 | Rib cage too shallow or too deep | Chest depth far from head depth (expect about 13 %H against a 12.6 %H head) | Scale the egg front-to-back to about one head depth |
| 7 | Neck is a vertical post centred on the shoulders | Neck axis within about 5° of vertical. Expect about 20° forward; ear 1–2 %H ahead of the ankle line | Tilt the neck forward; attach it lower in front (pit of neck) than behind |
| 8 | Head stacked straight above or behind the trunk | Back of skull level with or behind the upper back (expect skull −3.8 against back −6.0); face not ahead of the chest (expect +8.5 against +7.5) | Move the head forward with the neck lean |
| 9 | Neck too thin or too thick | Neck width ÷ head width outside about 0.55 (F) to 0.65 (M) for a realistic adult | Resize; add the trapezius wedge instead of thickening the whole neck |
| 10 | No trapezius: neck meets shoulders at a right angle | Trunk width jumps from neck width to full shoulder width within 1 %H of height. Expect 8 → 15 → 17 → 19 %H over 86 → 80 %H (M) | Add a sloping wedge from the side of the neck to the outer clavicle (about 20° to 30° below horizontal) |
| 11 | Arms grow from the top or side of a torso tube | Shoulder joint at or above neck-base height, or inside the rib cage width. Expect joint 5–6 %H below neck base, 9.7–10.8 %H from the midline, outside the egg | Build clavicle, scapula pad and deltoid cap; start the arm inside the cap |
| 12 | Shoulders too narrow | Width across deltoids under about 1.3 × hip width (M) or under about 1.05 × (F); joint span under 19 %H | Move joints out; add the deltoid cap (about 3 %H each side) |
| 13 | Shoulders too square or too wide | Shoulder top is horizontal from neck to tip; deltoid width over about 30 %H | Lower the shoulder tip relative to the neck root; round the cap |
| 14 | No armpit, or arm merged into the chest wall | In the rest pose, no gap or hollow between upper arm and rib cage below the joint; front and back contours of the armpit at the same depth | Keep chest and back volumes separate where they reach the arm; leave the hollow between them |
| 15 | Sausage arms (constant width) | Section size varies under about 20 % along the arm. Expect 5.6 → 4.6 %H down the upper arm, 4.9 at the upper forearm, 2.2 × 3.1 at the wrist | Taper each segment; put the forearm's maximum about a fifth below the elbow |
| 16 | Arm section round everywhere | Width ÷ depth near 1.0 all along. Expect upper arm about 0.86 (deeper than wide), wrist about 1.4 : 1 and turned across the elbow axis when the palm is down | Use elliptical sections and rotate them along the arm |
| 17 | Elbow with no bony point | No corner behind the joint in side view; smooth arc | Add a small box or wedge at the back of the elbow and two side bumps |
| 18 | Forearm in a dead-straight line with the upper arm in a palms-forward pose | Angle between upper arm and forearm axes in front view is 0°. Expect about 5° to 17° outward | Angle the forearm outward at the elbow |
| 19 | Arms too short or too long | Arms down: elbow not near waist level, wrist not near crotch or hip-joint level | Rescale so the elbow reaches the bottom of the rib cage or navel level |
| 20 | Hands too small (or too large) | Hand length outside about 10 to 11.5 %H, or under about 0.75 head heights | Scale to about the face length; hand about three quarters of the foot |
| 21 | Mitten or paddle hand with the thumb on the side | Thumb base starts at the knuckle line instead of at the wrist | Add a wedge from the wrist corner for the thumb base; palm box about half the hand length |
| 22 | Legs are parallel tubes | Thigh, knee, calf and ankle widths nearly equal. Expect about 10.0 : 6.3 : 6.9 : 3.1 %H | Taper: wide thigh top, narrow above the knee, calf bulge, thin ankle |
| 23 | Leg masses centred on the bone line | Calf depth split evenly in front of and behind the knee-ankle line (expect about 73 % behind); thigh split evenly (expect about 65 % in front) | Shift the thigh volume forward and the calf volume back |
| 24 | No knee structure | Leg width has no local narrowing above the knee and no box at 28–30 %H; front contour is one curve from hip to ankle | Add a kneecap box in front and the two side bumps; narrow the leg just above |
| 25 | Knee at the wrong height | Knee joint centre outside about 27 to 30 %H, or far from the midpoint of hip joint and ankle joint | Reposition; then check that the calf is thicker than the ankle so the halfway knee reads correctly |
| 26 | Calf missing or symmetric | No rear maximum at 20–24 %H; inner and outer bulges at the same height | Add the calf behind the leg; put the outer bulge higher than the inner |
| 27 | Ankle too thick or round | Narrowest lower-leg width over about 4 %H, or as wide as it is deep (expect about 3 wide × 5 deep) | Thin side-to-side just above the ankle joint; keep depth for the heel tendon |
| 28 | Feet are ovals with the ankle in the middle | Ankle joint more than about 30 % of the foot length from the heel (expect 19–25 %); no heel behind the shin | Build a wedge with the shin over the back quarter and a heel block projecting 2.5–3.6 %H behind |
| 29 | Feet too small or too flat | Foot length under about 13 %H or far from the forearm length; no height at the instep; width ÷ length outside about 0.35 to 0.42 | Scale to about 15 %H; raise the instep; hollow the inner arch |
| 30 | Crotch too low or too high | Lowest midline point outside about 44 to 48 %H for an adult | Move the pelvis block; adult mid-height should fall near the pubic bone |
| 31 | Legs leave the pelvis at the wrong place | Hip joints at the outer edge of the hips or touching at the midline. Expect joints 12 %H apart, well inside a 20–22 %H hip width | Set hip joints at about 60 % of the half-width; let flesh cover the outside |
| 32 | Pelvis wrong size for the rib cage | Male hips much narrower than the rib cage, or female hips narrower than the rib cage (expect M about equal, F hips about 1.2 × rib cage) | Rescale the pelvis block |
| 33 | Waist at the wrong height or as wide as the chest | Minimum width not at 63–65 %H; waist ÷ rib cage over about 0.85 | Shorten or lengthen the rib cage; narrow the abdomen |
| 34 | Head size wrong for the intended age | Height in heads far from about 7.5 (adult), 6.6 (about ten years), 4.5 (infant) | Rescale the head, then re-check the neck and shoulder widths against it |
| 35 | Locked, perfectly straight joints in the rest pose | Elbow and knee angles exactly 180°; arms exactly horizontal or exactly at the sides | Bend elbows and knees a few degrees; set the arms near 45° |

### Gaps
- No single published checklist of base-mesh faults with measurements was found; FlippedNormals' "common anatomy mistakes" lesson is paid content and was not seen.
- The tolerances are suggestions built from one reference body per sex; they are not validated against a population.
- Checks for the armpit, the ankle bones and the calf's inner-outer offset rest on teaching convention more than on retrieved numbers.

## 9. Free human base meshes and body models that can serve as measuring references

### Takeaway
The MakeHuman family (MakeHuman, MPFB2 for Blender, and the Anny model built on it) and Blender Studio's Human Base Meshes are the only options here whose assets are CC0 or Apache 2.0 and usable commercially without negotiation; the scan-learned models (SMPL, SMPL-X, STAR) carry real population statistics but are licensed for non-commercial research only, and MB-Lab output is AGPL.

### Cited Findings
**Blender Studio Human Base Meshes**
- Released with Blender 3.6 as 17 character meshes made by Blender Studio, free under CC0. — [CG Channel, Download Blender Studio's free Human Base Meshes](https://www.cgchannel.com/2023/06/download-blender-studios-free-human-base-meshes)
- Current listing: Human Base Meshes v1.4.1, 49 MB, CC0, updated 20 January 2025, requires Blender 4.2 LTS or newer. — [blender.org, Demo files / Asset bundles](https://www.blender.org/download/demo-files/)
- The Blender 4.0 update added new models (including a planar head for reference or as a sculpting base), improved topology and fixes. — [Blender 4.0 release notes, Asset Bundles](https://developer.blender.org/docs/release_notes/4.0/asset_bundles/)
- A 2024 repository change applied rotations on all base meshes, matched base resolution to subdivision proportions and removed work-in-progress shape keys. The meshes are meant for sculpting with the Multiresolution modifier. — [Blender projects, studio/asset-bundles](https://projects.blender.org/studio/asset-bundles); [Blender wiki, Human Base Meshes bundle](https://wiki.blender.org/features/asset_system/asset_bundles/human_base_meshes/)

**MakeHuman / MPFB2**
- MPFB is a free and open source human generator for Blender; MPFB 2.x needs Blender 4.2 or later. — [MPFB2 README](https://github.com/makehumancommunity/mpfb2)
- MPFB uses the same licence setup as MakeHuman but with GPLv3 for the source code; assets are a separate part. — [MPFB2 LICENSE.md](https://github.com/makehumancommunity/mpfb2/blob/master/LICENSE.md)
- The source code is GPLv3 and the bundled assets are CC0. — [CG Channel, MPFB 2](https://www.cgchannel.com/2025/03/check-out-open-source-blender-character-generation-plugin-mpfb-2)
- **[inspected]** The base mesh file carries the note "This asset was explicitly released as CC0 in september 2020". The file has 19,158 vertices, of which 13,380 are the body and the rest are helper geometry and joint marker cubes. Body shape is driven by "macro" targets for gender, age (baby, child, young, old), muscle, weight, height, proportions and three ethnic groups, plus hundreds of local targets (breast, torso, hip, legs, arms, hands, feet and more). — [MakeHuman/MPFB2 assets inside the `anny` package](https://pypi.org/project/anny/)

**Anny (NAVER LABS Europe, 2025)**
- A scan-free, differentiable body model built on MakeHuman assets that replaces learned shape bases with interpretable phenotype parameters (age, gender, height, weight, muscle, proportions, each from 0 to 1), covering infants to elders in one topology. — [arXiv 2511.03589](https://arxiv.org/html/2511.03589v2)
- 13,718 vertices and 13,710 quad faces including tongue and eyes; a default 163-bone rig; a coarser 1,229-vertex variant. — [arXiv 2511.03589](https://arxiv.org/html/2511.03589v2)
- Calibration: the distributions of its phenotype parameters by age and gender were fitted to World Health Organization growth standards and body-mass-index references. — [arXiv 2511.03589](https://arxiv.org/html/2511.03589v2)
- Fit to real scans: 2.4 mm average point-to-mesh error on 3DBodyTex (400 adult scans); 2.7 mm on three child scans. — [arXiv 2511.03589](https://arxiv.org/html/2511.03589v2)
- Licence: code Apache 2.0; MakeHuman assets adapted from MPFB2 are CC0; an optional SMPL-X topology is non-commercial only. No registration or gated download. — [Anny README on GitHub](https://github.com/naver/anny); [NAVER LABS Europe blog](https://europe.naverlabs.com/blog/anny-a-free-to-use-3d-human-parametric-model-for-all-ages/)
- The package is on PyPI and newer versions default to a compact 104-bone rig. — [PyPI, anny](https://pypi.org/project/anny/); [Anny README](https://github.com/naver/anny)

**SMPL, SMPL-X, STAR**
- SMPL learns separate male and female linear shape models from the CAESAR dataset (about 2,000 scans per gender) with principal component analysis; pose correction was learned from 1,786 high-resolution scans in varied poses. — [SMPL paper copy](https://littlepure2333.github.io/resources/SMPL_A%20Skinned%20Multi-Person%20Linear%20Model.pdf); [review notes](https://pyhuman.readthedocs.io/en/latest/notes/review_smpl.html)
- SMPL has 6,890 vertices and 10 commonly used shape parameters, and a non-commercial licence; commercial licences go through Max Planck Innovation or Meshcapade. — [DEV Community comparison](https://dev.to/arkadiuss/a-3d-body-scan-for-nine-cents-without-smpl-4me1); [SMPL site](https://smpl.is.tue.mpg.de/); [Meshcapade](https://meshcapade.com/assets/body-models)
- SMPL-X has 10,475 vertices and 54 joints (including neck, jaw, eyeballs and fingers) and is under a "Software Copyright License for non-commercial scientific research purposes". — [SMPL-X README on GitHub](https://github.com/vchoutas/smplx)
- STAR was trained with an additional 10,000 scans of male and female subjects, has 20 % of SMPL's parameter count, and is publicly available for research purposes. — [arXiv 2008.08535](https://arxiv.org/abs/2008.08535)
- The CAESAR data behind SMPL covers adults aged 18 to 65 from the USA, the Netherlands and Italy, collected in the early 2000s, with fewer than 5,000 individuals. — [arXiv 2511.03589 (Anny paper's summary)](https://arxiv.org/html/2511.03589v2)

**MB-Lab**
- MB-Lab is a community fork of ManuelBastioniLAB; version 1.8.1 is its final version (development moved to CharMorph) and needs Blender 4.0 or later; it includes anime models with a cel shader. — [MB-Lab README on GitHub](https://github.com/animate1978/MB-Lab)
- Characters generated with it are released under AGPL 3 as derivatives of AGPL data. — [Wikipedia, MB-Lab](https://www.wikipedia.org/wiki/MB-Lab); [Digital Production, 2019](https://digitalproduction.com/2019/07/24/open-source-character-creation-mit-mb-lab/)

**Scan stores and anthropometric surveys**
- 3D Scan Store offers free male, female and "super average" base meshes, the averages made from over 100 head scans, compatible with its retopologised scans. Its free head model is for personal use only, with commercial use by arrangement. — [3D Scan Store, Free base mesh](https://www.3dscanstore.com/blog/Free-Base-Mesh); [80 Level](https://80.lv/articles/3d-scan-store-ships-a-new-high-quality-free-head-model)
- ANSUR II (US Army): public male and female files with 93 directly measured dimensions for 4,082 men and 1,986 women, including biacromial breadth, bideltoid breadth, hip breadth and chest depth. Its 3D scans are not public. — [US Army Public Health Center, Anthropometric database](https://ph.health.mil/topics/workplacehealth/ergo/Pages/Anthropometric-Database.aspx)
- An Anatomy for Sculptors "Human Proportions Calculator" exists online. — [hpc.anatomy4sculptors.com](https://hpc.anatomy4sculptors.com/hpc)

### Inferences
- For a script that must check its own output, the most practical reference is the MakeHuman base mesh with its targets: it is CC0, small, already in a parametric form (male, female, child, baby, old, heavy, thin, muscular), and it was measured for these notes with about 200 lines of NumPy and no Blender. The same cuts can be run on a generated body and compared level by level.
- Anny adds population realism on top of the same mesh (WHO-calibrated sampling by age and sex), so sampling many Anny bodies and measuring them would give ranges, not just one average; this needs PyTorch.
- SMPL-family models hold the best real shape statistics but cannot be shipped in a commercial or openly licensed tool; they can still inform design if only published numbers are used.
- Blender Studio's bundle is the best hand-made artistic reference inside Blender (realistic and stylised bodies with clean quads) but publishes no statistics; measure it the same way if it can be downloaded.
- ANSUR II gives real widths, depths and heights (military population, so fitter and younger than average) and is the natural source for shoulder, chest and hip breadths in millimetres; another researcher's notes on proportion data should carry those.

### Gaps
- The Blender wiki page listing the exact meshes in the Human Base Meshes bundle (and their rest pose and proportions) could not be opened; the 17-mesh count is from 2023 press coverage.
- The licence text for 3D Scan Store's free base meshes and the access terms and price of the CAESAR data were not retrieved.
- SMPL's exact scan counts per gender were not confirmed beyond "about 2,000 per gender"; the official SMPL licence page could not be opened.
- MakeHuman's own statement about the licence of exported characters (section D of the MPFB licence file) was not read in full.
- The Blender Studio bundle, MB-Lab and SMPL meshes were not measured; only the MakeHuman mesh was.
