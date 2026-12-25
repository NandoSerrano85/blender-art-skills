# Medical and biomechanical anthropometry, joint centres and ranges of motion (numbers for character building and rigging)

Reading notes for the report writer:

- H = stature (standing height). "M" = men, "F" = women. All angles in degrees from the anatomical neutral standing position unless stated.
- Access limits in this session: only PubMed Central (through the NCBI API), arXiv and Zenodo could be opened directly. Winter's textbook pages, the CDC range-of-motion page, Physiopedia, StatPearls, NASA MSIS, Wikipedia, the Visual3D wiki and the university course pages were blocked by the session's network settings. Facts from those are taken from web-search summaries of the pages and are marked "(search summary)". They are less certain than the facts marked "(full text read)" or "(computed from raw data)".
- I did not copy any number from memory into "Cited Findings". Textbook values I could not confirm against a page are listed under "Gaps" and marked unverified.

## 1. Segment lengths as fractions of stature (Drillis and Contini / Winter), with sex differences and percentile ranges (ANSUR II, NASA)

### Takeaway
The Drillis and Contini (1966) fractions that Winter reprints are a usable first approximation, but they come from a population that was never validated and they have no sex split; measured US Army data (ANSUR II, 2012, 4,082 men and 1,986 women) agree with them to within about 0.005 H for limb lengths and landmark heights, but disagree clearly for widths: real shoulder (biacromial) width is 0.237 H in men and 0.224 H in women, not 0.259 H, and hip breadth is 0.197 H in men and 0.217 H in women, not 0.191 H. Sex differences are small in lengths as a share of height and large in widths: shoulders are 1.21 times hip breadth in men and 1.04 times in women.

### Cited Findings

Drillis and Contini / Winter figures (status of each number)

- Winter's text states that the segment proportions, expressed as a fraction of body height, were prepared by Drillis and Contini (1966), are shown in his Figure 4.1, and "serve as a good approximation in the absence of better data" (search summary). — [Winter, chapter 4 scan, Univ. of Illinois course copy](https://courses.grainger.illinois.edu/me481/sp2021/Anthro-Winter.pdf)
- Confirmed against a scanned copy of the Drillis and Contini table: floor to hip 0.530 H, floor to knee 0.285 H, floor to ankle 0.039 H, floor to shoulder 0.818 H (search summary). — [Drillis and Contini, "Body Segment Parameters", scanned copy](https://www.scribd.com/document/709908571/articulo-original-drillis-y-contini-1)
- Confirmed in a study sheet that reproduces Winter's figure: hand 0.108 H and foot length 0.152 H appear together (search summary; the sheet's text was garbled, so the other labels could not be matched). — [CliffsNotes copy of Winter's anthropometric table](https://www.cliffsnotes.com/study-notes/20058994)
- Confirmed in a peer-reviewed paper that cites Winter (2009): the shoulder joint lies 0.129 H from the body midline (half of the 0.259 H shoulder width) (full text read). — [Amabile, Bull and Kedgley 2016, J Biomech, PMC4894247](https://pmc.ncbi.nlm.nih.gov/articles/PMC4894247/)
- Caveat from Penn State's Open Design Lab: the Drillis and Contini ratios "were calculated from a population that has never been validated", and the authors gave no formal definitions of the body dimensions each ratio predicts (search summary). — [Penn State OPEN Design Lab, Proportionality Constants](https://www.openlab.psu.edu/proportionality-constants/)
- Validation in children: lengths predicted from Drillis and Contini correlated highly with measured lengths (0.95 < r < 0.98) but under-predicted arm length, forearm length and sitting height and over-predicted shoulder width; the authors attribute this to children's different proportions (search summary). — [Upper body segment lengths as a proportion of height in children, SPONET record](https://sponet.de/Record/3040184)
- Individual variation: one source notes that an individual's segment ratios are unlikely to be "average" and that the authors admit deviations of up to 2 cm in segment measurements (search summary; the summary did not name the page, and this link is the most likely of the pages returned). — [ISBS conference paper, Univ. Konstanz OJS](https://ojs.ub.uni-konstanz.de/cpa/article/view/292/249)
- A different textbook table gives segment lengths by sex and does not match Winter: for example thigh 23.2 % of height in males against Winter's 24.5 % (search summary). — [McGraw-Hill AccessPhysiotherapy, Appendix D: Anthropometric Parameters for the Human Body](https://accessphysiotherapy.mhmedical.com/content.aspx?bookid=445&sectionid=41288127)

ANSUR II (US Army, measured 2010 to 2012, mean age about 30) — computed in this session from the public raw data

- Data set: 93 directly measured dimensions on 4,082 men and 1,986 women, US Army personnel. — [Penn State OPEN Design Lab, ANSUR II](https://www.openlab.psu.edu/ansur2/)
- All values in the table below are my own calculation from the two public ANSUR II files (`ANSUR II MALE Public.csv`, `ANSUR II FEMALE Public.csv`) as redistributed in a Zenodo archive (computed from raw data; means, standard deviations, 5th and 95th percentiles in mm; "/H" is the mean of each person's value divided by their own stature). — [Zenodo record 21414263, which bundles the ANSUR II public files](https://zenodo.org/records/21414263)

| Dimension (ANSUR II name) | Men mean (SD) | Men 5th–95th | Men /H | Women mean (SD) | Women 5th–95th | Women /H |
|---|---|---|---|---|---|---|
| Stature | 1756 (69) | 1648–1870 | 1.000 | 1628 (64) | 1525–1740 | 1.000 |
| Body mass, kg | 85.5 (14.2) | 64.4–110.7 | – | 67.8 (11.0) | 51.3–87.1 | – |
| Eye height standing (stature − sitting height + sitting eye height) | 1642 (67) | 1536–1753 | 0.935 | 1520 (62) | 1421–1626 | 0.933 |
| Cervicale height (C7 spinous process) | 1517 (63) | 1416–1623 | 0.864 | 1396 (60) | 1300–1498 | 0.857 |
| Acromial height (shoulder point) | 1441 (63) | 1339–1546 | 0.820 | 1335 (58) | 1242–1434 | 0.820 |
| Suprasternale height (notch between collarbones) | 1439 (61) | 1341–1540 | 0.819 | 1330 (57) | 1236–1428 | 0.816 |
| Axilla height (armpit) | 1329 (60) | 1234–1427 | 0.757 | 1239 (56) | 1149–1333 | 0.761 |
| Chest height (nipple level) | 1291 (57) | 1200–1387 | 0.735 | 1172 (55) | 1080–1266 | 0.719 |
| Tenth rib height | 1121 (54) | 1034–1211 | 0.638 | 1056 (50) | 976–1140 | 0.648 |
| Waist height at navel | 1056 (52) | 972–1145 | 0.601 | 980 (50) | 900–1064 | 0.602 |
| Iliocristale height (top of hip bone) | 1062 (52) | 977–1148 | 0.604 | 996 (50) | 918–1080 | 0.611 |
| Trochanterion height (top of greater trochanter) | 901 (49) | 824–985 | 0.513 | 845 (45) | 774–919 | 0.519 |
| Crotch height | 846 (46) | 771–925 | 0.482 | 782 (45) | 712–857 | 0.480 |
| Wrist height (arm hanging) | 848 (42) | 780–917 | 0.483 | 794 (38) | 732–860 | 0.488 |
| Lateral femoral epicondyle height (knee axis level) | 492 (27) | 449–537 | 0.280 | 466 (27) | 422–511 | 0.286 |
| Knee height, mid-patella | 488 (28) | 443–536 | 0.278 | 449 (26) | 408–493 | 0.276 |
| Tibial height (top of shin bone) | 468 (27) | 426–513 | 0.266 | 438 (25) | 399–479 | 0.269 |
| Lateral malleolus height (outer ankle bone) | 73 (6) | 64–83 | 0.042 | 63 (5) | 54–71 | 0.039 |
| Upper arm, acromion to radiale | 335 (17) | 307–365 | 0.191 | 311 (17) | 283–340 | 0.191 |
| Forearm, radiale to stylion | 268 (15) | 244–295 | 0.153 | 241 (15) | 218–268 | 0.148 |
| Hand length | 193 (10) | 177–210 | 0.110 | 181 (10) | 165–199 | 0.111 |
| Palm length | 116 (6) | 107–127 | 0.066 | 109 (6) | 100–119 | 0.067 |
| Hand breadth | 88 (4) | 81–96 | 0.050 | 78 (4) | 72–85 | 0.048 |
| Thigh, trochanterion to lateral femoral epicondyle (derived) | 409 (28) | 364–458 | 0.233 | 379 (24) | 340–418 | 0.233 |
| Shank, lateral femoral epicondyle to lateral malleolus (derived) | 419 (25) | 379–460 | 0.238 | 403 (26) | 361–446 | 0.248 |
| Foot length | 271 (13) | 250–293 | 0.154 | 246 (12) | 226–268 | 0.151 |
| Foot breadth | 102 (5) | 94–111 | 0.058 | 93 (5) | 85–101 | 0.057 |
| Ball-of-foot length (heel to ball) | 201 (10) | 184–218 | 0.114 | 182 (10) | 167–198 | 0.112 |
| Biacromial breadth (bone to bone) | 416 (19) | 384–447 | 0.237 | 365 (18) | 335–396 | 0.224 |
| Bideltoid breadth (widest, over muscle) | 510 (33) | 459–567 | 0.291 | 450 (29) | 406–499 | 0.277 |
| Chest breadth | 289 (18) | 261–320 | 0.165 | 269 (19) | 241–302 | 0.165 |
| Chest depth | 254 (26) | 211–298 | 0.145 | 247 (27) | 205–296 | 0.152 |
| Waist breadth | 326 (35) | 272–385 | 0.186 | 300 (33) | 250–356 | 0.184 |
| Waist depth | 238 (35) | 188–300 | 0.135 | 213 (31) | 169–271 | 0.131 |
| Bicristal breadth (across hip bones) | 275 (18) | 247–305 | 0.157 | 273 (22) | 237–310 | 0.168 |
| Hip breadth (widest, standing) | 346 (24) | 308–387 | 0.197 | 354 (27) | 311–400 | 0.217 |
| Buttock depth | 246 (26) | 204–291 | 0.140 | 233 (24) | 196–277 | 0.143 |
| Head length (front to back) | 200 (7) | 188–211 | 0.114 | 190 (7) | 178–202 | 0.117 |
| Head breadth | 154 (6) | 146–163 | 0.088 | 148 (5) | 140–156 | 0.091 |
| Tragion (ear) to top of head | 131 (6) | 121–141 | 0.075 | 126 (7) | 116–137 | 0.078 |
| Face, menton to sellion (chin to nose bridge) | 123 (7) | 112–134 | 0.070 | 113 (6) | 104–123 | 0.070 |
| Stature − cervicale height (head plus neck above C7) | 239 (13) | 218–260 | 0.136 | 233 (12) | 214–253 | 0.143 |
| Arm span | 1814 (85) | 1680–1957 | 1.033 | 1660 (83) | 1529–1803 | 1.019 |
| Neck circumference | 398 (26) | 360–443 | – | 330 (19) | 302–363 | – |
| Biceps circumference, flexed | 358 (35) | 303–418 | – | 306 (31) | 259–360 | – |
| Forearm circumference, flexed | 310 (22) | 275–348 | – | 264 (19) | 235–296 | – |
| Wrist circumference | 176 (9) | 162–191 | – | 155 (8) | 142–168 | – |
| Thigh circumference | 625 (58) | 532–723 | – | 616 (56) | 527–711 | – |
| Calf circumference | 392 (30) | 346–443 | – | 373 (29) | 328–423 | – |
| Bimalleolar breadth (ankle width) | 75 (4) | 68–81 | – | 67 (3) | 61–73 | – |
| Ratio biacromial breadth / hip breadth | 1.21 (0.08) | 1.08–1.33 | – | 1.04 (0.08) | 0.91–1.17 | – |
| Ratio chest depth / chest breadth | 0.88 (0.08) | 0.75–1.00 | – | 0.92 (0.08) | 0.80–1.05 | – |

- Independent published check on the same data: trunk plus head (stature minus trochanterion height) is 48.7 % of stature in men and 48.1 % in women; foot length is 15.4 % in men and 15.1 % in women; the within-sex standard deviation of foot length is 1.2 to 1.3 cm (full text read). These match my table. — [arXiv 2610.25187, "The chair challenge", analysis of ANSUR II](https://arxiv.org/abs/2610.25187)
- Other published ANSUR II means agree with the table: biacromial breadth 422 mm (SD 20.5) men and 377 mm (SD 16.5) women in a NIOSH comparison table, and male acromial height 1441 mm in one comparison table (search summary; that report's column labels were unclear, and its 422 mm differs from my 416 mm, possibly a weighted or differently defined sample). — [NIOSH NOIRS special issue, CDC Stacks](https://stacks.cdc.gov/view/cdc/224382/cdc_224382_DS1.pdf)

NASA

- NASA-STD-3000 Volume I Section 3 holds the NASA anthropometric and joint motion tables; its joint data were taken in 1979 and 1980 at NASA Johnson Space Center on 192 male (mean age 33) and 22 female (mean age 30) astronaut candidates (search summary). — [NASA MSIS, Section 3 Anthropometry and Biomechanics](https://msis.jsc.nasa.gov/sections/Section03.htm)
- Current NASA guidance (OCHMO-HB-004 Rev A, 2023) recommends designing for 1st percentile female to 99th percentile male (search summary). — [NASA OCHMO-HB-004 Rev A](https://www.nasa.gov/wp-content/uploads/2023/12/ochmo-hb-004-rev-a-dec2023.pdf)

### Inferences
- Winter versus measured data, for the fractions I could compare: shoulder height 0.818 (Winter) against 0.820 (ANSUR acromial height, both sexes); knee 0.285 against 0.280 men / 0.286 women (lateral femoral epicondyle); ankle 0.039 against 0.042 men / 0.039 women (lateral malleolus); hand 0.108 against 0.110 / 0.111; foot 0.152 against 0.154 / 0.151. These agree within about 0.005 H, so the Winter length and height fractions are safe defaults.
- Winter's hip height (0.530 H) is about 0.015 H (roughly 25 to 30 mm on an adult) above the measured top of the greater trochanter (0.513 H men, 0.519 H women). Section 2 shows the true hip joint centre lies close to the level of the trochanter tip, so 0.530 H is probably a little high for the hip pivot; 0.51 to 0.52 H is better supported by the measured data.
- Winter's widths are the weak part. 0.259 H for shoulder width sits between the measured bony width (0.237 men, 0.224 women) and the outer width over the deltoids (0.291 men, 0.277 women). A builder should hold two widths: shoulder joint spacing from the bony width, and silhouette width from the bideltoid figure.
- Strong sex differences worth encoding: biacromial 0.237 H (men) against 0.224 H (women); hip breadth 0.197 H against 0.217 H; shank a little longer relative to height in women (0.248 against 0.238) with equal thigh fraction (0.233); neck circumference 398 against 330 mm; chest is rounder front-to-back in women (depth/breadth 0.92 against 0.88). Limb length fractions (upper arm 0.191 in both) barely differ.
- Arm span exceeds stature by about 3 % in men and 2 % in women, so "span equals height" slightly under-lengthens the arms of an average adult man.
- ANSUR II is a fit, working-age military population (mean body mass 85.5 kg men, 67.8 kg women). Lengths transfer well to civilians; circumferences and depths reflect a muscular, not sedentary and not elderly, group.

### Gaps
- I could not open Winter's Figure 4.1 or the original report, so these commonly reproduced fractions are NOT verified in this session: upper arm 0.186 H, forearm 0.146 H, thigh 0.245 H, shank 0.246 H, shoulder width 0.259 H (only its half, 0.129 H, was confirmed), hip width 0.191 H, eye height 0.936 H, foot breadth 0.055 H, chest width 0.174 H, chin height 0.870 H (one paper was reported to cite 0.870 H for a face landmark, label not confirmed). Hosts to allow for a direct check: courses.grainger.illinois.edu, www.openlab.psu.edu, www1.udel.edu.
- CAESAR (civilian 3D scan survey) summary statistics were not found; no civilian percentile table was retrieved.
- NASA-STD-3000 body dimension tables (as opposed to joint motion, section 3) were not retrieved; msis.jsc.nasa.gov and standards.nasa.gov were blocked.
- No child, adolescent or elderly proportions were gathered beyond the one children's validation study.
- ANSUR II has no hip joint centre, knee joint centre or shoulder joint centre measures; the thigh and shank rows above are landmark-to-landmark, not joint-to-joint.

## 2. Where the true joint centres lie relative to palpable landmarks and the skin

### Takeaway
Joint centres sit well inside the body, not on its surface and not always mid-limb. The hip joint centre lies about 85 mm to the side of the midline, 45 mm behind and 80 mm below the midpoint between the two front hip bone points (ASIS), which puts the two hip joints only about 170 mm apart, roughly half the outer hip breadth; the shoulder (glenohumeral) centre is taken as 50 to 60 mm below the acromion; the elbow axis runs through the centres of the trochlea and capitellum, about 10 mm in front of and below the line joining the epicondyles; and the spine's vertebral bodies lie 65 to 95 mm in from the skin of the back, in the back half of the trunk at mid-chest level.

### Cited Findings

Hip joint centre

- Regression equations for the right hip joint centre, origin at the midpoint between the two ASIS, in pelvis axes, in mm (PW = pelvis width, the ASIS-to-ASIS distance; PD = pelvis depth, mid-ASIS to mid-PSIS; LL = leg length) (full text read): Bell: lateral 0.36 PW, posterior 0.19 PW, inferior 0.30 PW. Harrington, pelvis only: lateral 0.33 PW + 7.3, posterior 0.24 PD + 9.9, inferior 0.30 PW + 10.9. Harrington with leg length: lateral 0.28 PD + 0.16 PW + 7.9, posterior 0.24 PD + 9.9, inferior 0.16 PW + 0.04 LL + 7.1. Hara: lateral 0.086 LL + 8.0, posterior 0.063 LL − 11.0, inferior 0.078 LL + 9.0 (I have rewritten the paper's signed anteroposterior and superoinferior terms as posterior and inferior distances). — [Song et al., "Can Predictive and Functional Methods Locate the Dysplastic Hip Joint Center?", Table 1, PMC12614639](https://pmc.ncbi.nlm.nih.gov/articles/PMC12614639/)
- Measured values in 11 adults by biplane fluoroscopy: pelvis width 228.8 mm (SD 17.0), pelvis depth 139.4 mm (SD 6.8), leg length 917.8 mm (SD 47.2); hip joint centre 86.7 mm lateral (SD 5.3), 43.8 mm posterior (SD 6.5) and 80.3 mm inferior (SD 6.7) of the mid-ASIS origin (full text read by the fetch tool). — [Fiorentino et al. 2016, PMC4893978](https://pmc.ncbi.nlm.nih.gov/articles/PMC4893978)
- Accuracy of the regressions against the true centre in that study: Harrington 13.2 mm with skin markers (10.6 mm from bone landmarks), Bell 18.5 mm (16.9), Davis 22.7 mm (24.9); functional (movement-based) methods 11 mm with skin markers. — [Fiorentino et al. 2016, PMC4893978](https://pmc.ncbi.nlm.nih.gov/articles/PMC4893978)
- In 20 healthy young women against MRI, errors were Harrington pelvis-only 16.2 mm, Bell 16.5 mm, Hara 14.7 mm; no method stood out for normal hips (full text read). — [Song et al., PMC12614639](https://pmc.ncbi.nlm.nih.gov/articles/PMC12614639/)
- Harrington's pelvis depth term is less robust in practice because of soft tissue over the landmarks; a 2016 study found leg length the best single predictor of all three coordinates (search summary). — [Hara et al. 2016, Scientific Reports](https://www.nature.com/articles/srep37707)
- A sideways error in the hip centre matters: a 30 mm lateral mislocation changes the computed hip abduction moment by 15 %, and 20 mm lateral shifts change abductor moments by 40 % (full text read, citing earlier work). — [Song et al., PMC12614639](https://pmc.ncbi.nlm.nih.gov/articles/PMC12614639/)
- Relative to the greater trochanter: the textbook rule is that the tip of the greater trochanter is level with the centre of the femoral head, but radiographic series disagree by a few millimetres either way: one study of 100 normal pelvic films found the trochanter tip on average about 8 mm above the head centre; another reported the tip on average 3.4 mm proximal to the head centre, with a range from 20 mm proximal to 10 mm distal (search summary; the two disagree on size, not on the fact that the levels are within about 1 to 2 cm). — [Common misconceptions of normal hip joint relations on pelvic radiographs, PubMed 16627151](https://pubmed.ncbi.nlm.nih.gov/16627151/); [Memon et al., Acta Orthopaedica Belgica](http://actaorthopaedica.be/assets/1921/08-Memon_et_al.pdf)

Shoulder (glenohumeral) centre

- Motion capture practice places the glenohumeral centre a fixed distance straight below the acromion marker: 60 mm in one recent scapular tracking study (full text not read; search summary). A second convention reported in the same search uses 50 mm below the acromion (attributed to Nussbaum and Zhang 2000) plus 10 mm for the marker, which is the same total. — [Repeatability of scapular motion tracking in individuals with high body mass index, PMC12833069](https://pmc.ncbi.nlm.nih.gov/articles/PMC12833069/)
- These offsets are rough: against MRI, a purpose-built regression located the centre within 13 mm (SD 4.6) and a simple 3D offset within 12 mm (SD 4.6), while established predictive methods were 14 to 50 mm off and the ISB-recommended regression 32 mm (SD 8.2) (search summary). — [Campbell et al. 2009, UWA repository record](https://research-repository.uwa.edu.au/en/publications/identification-of-the-glenohumeral-joint-rotation-centre-an-mri-v/)
- Meskers et al. estimated the glenohumeral rotation centre from scapular bony landmarks by linear regression with errors of about 2.8 to 3.5 mm on dry scapulae (search summary). — [Meskers et al. 1998, TU Delft record](https://repository.tudelft.nl/record/uuid:0cdfe13b-ac8e-4039-8b49-f10a8793c31a)
- The pivot of the whole shoulder complex is not fixed: in 12 adults (height 1.76 m) the centre of rotation of the arm relative to the thorax moved by up to 20 mm over the range of elevation in every plane; its mean position was 57 % (range 47 to 69 %) of 0.129 H lateral of C7 for coronal and scapular plane raising and 78 % (69 to 89 %) for forward flexion, at about the height of the midpoint between the acromioclavicular joints (0 %, range −6 to +4 %, of the trunk length) and offset from C7 by about 61 to 65 % (range 49 to 79 %) of the front-to-back chest dimension (full text read; the text I read gives the coefficient as negative without stating the direction, which anatomically must be forward). — [Amabile, Bull and Kedgley 2016, PMC4894247](https://pmc.ncbi.nlm.nih.gov/articles/PMC4894247/)

Elbow

- The true flexion axis follows the trochlea and capitellum, not the epicondyles. In 15 cadaver elbows (CT), the point where the axis leaves the bone on the inner side lay 23 mm (SD 3.4) from the medial epicondyle: 14.1 mm anterior, 12.3 mm lateral (that is, inward toward the joint), 12.1 mm distal. On the outer side it lay 16 mm (SD 3.6) from the lateral epicondyle: 11.4 mm anterior, 3.1 mm medial, 9.2 mm distal. The axis as a whole was offset from the epicondylar line by 11.1 mm (SD 7.3): 8.8 mm anteroposterior and 9.4 mm inferior-superior, with almost no difference in direction (1.9, 2.1 and 0.5 degrees in the three planes) (full text read). — [Gan et al. 2024, Cureus, PMC11531660](https://pmc.ncbi.nlm.nih.gov/articles/PMC11531660/)
- The axis makes 83.7 degrees (SD 3.8) with the long axis of the humerus rather than 90, which is the bony basis of the carrying angle (full text read). — [Gan et al. 2024, PMC11531660](https://pmc.ncbi.nlm.nih.gov/articles/PMC11531660/)
- The elbow is a "loose hinge": instant centres of rotation move less than 2 mm through flexion and extension, the axis passes through the origin of the lateral collateral ligament, and a line from the capitellum centre to the anteroinferior medial epicondyle approximates it (search summary). — [Anatomy and Biomechanics of the Elbow, Musculoskeletal Key](https://musculoskeletalkey.com/anatomy-and-biomechanics-of-the-elbow/)
- Carrying angle (forearm angled outward from the upper arm with the elbow straight and palm forward): 10.97 degrees (SD 4.27) in men and 15.07 (SD 4.95) in women in 600 students; 9.81 (SD 2.82) men and 13.99 (SD 3.97) women in another healthy sample; a radiographic adult study gave 9.29 (SD 2.98, range 5 to 17) men and 18.47 (SD 4.12, range 10 to 27) women; the commonly quoted range is 5 to 10 men, 10 to 15 women (search summary). — [Evaluation of the Elbow Carrying Angle in Healthy Individuals, Int J Morphol](https://www.scielo.cl/scielo.php?script=sci_arttext&pid=S0717-95022018000100135&lng=en&nrm=iso&tlng=en); [Radiographic Evaluation of the Normal Elbow Carrying Angle in Adults](https://scialert.net/fulltext/?doi=jms.2010.40.44)

Forearm rotation axis

- The pronation-supination axis runs from the centre of the radial head at the elbow to the ulnar head at the wrist (in supination through the ulnar attachment of the articular disc; in pronation the far end shifts to pass through the head of the ulna). The radius rotates around a fixed ulna (search summary). — [Kenhub, Distal radioulnar joint](https://www.kenhub.com/en/library/anatomy/distal-radioulnar-joint)

Knee

- The optimal flexion axis passes through the centres of the posterior femoral condyles and is not significantly different from the transepicondylar axis (the line between the femoral epicondyles); a later study found a geometric-centre axis fits slightly better, so the literature is not fully settled (search summary). — [Churchill et al., "The transepicondylar axis approximates the optimal flexion axis of the knee", Houston Methodist record](https://scholars.houstonmethodist.org/en/publications/the-transepicondylar-axis-approximates-the-optimal-flexion-axis-o/)
- The classical "moving instant centre" of the knee is regarded as a measurement artefact of sagittal sections that ignored rotation (search summary). — [Development of the concepts of knee kinematics, Arch Phys Med Rehabil](https://www.archives-pmr.org/article/S0003-9993(03)00281-8/abstract)
- Landmark heights (ANSUR II, computed): lateral femoral epicondyle 492 mm men / 466 mm women above the floor; mid-patella 488 / 449 mm; top of tibia 468 / 438 mm. So the knee axis (epicondyle level) is 24 to 28 mm above the joint line. — [Zenodo record 21414263, ANSUR II public files](https://zenodo.org/records/21414263)

Ankle and subtalar joint

- The ankle (talocrural) axis for up-and-down foot motion passes through the two malleoli; it is oblique, which is why the foot turns in slightly as it points down. Separate dorsiflexion and plantarflexion axes have been proposed that differ by up to 30 degrees in the coronal plane (full text read). — [Brockett and Chapman 2016, "Biomechanics of the ankle", PMC4994968](https://pmc.ncbi.nlm.nih.gov/articles/PMC4994968/)
- The subtalar axis (side-to-side tilting of the heel) runs from back to front at about 40 degrees up from horizontal and 23 degrees inward from the midline of the foot (full text read); cadaver work by Manter and by Isman and Inman gives 42 degrees (search summary). — [Brockett and Chapman 2016, PMC4994968](https://pmc.ncbi.nlm.nih.gov/articles/PMC4994968/); [Inman, "The Influence of the Foot-Ankle Complex on the Proximal Skeletal Structures", O&P Library](https://www.oandplibrary.org/al/1969_01_059.asp)
- The outer ankle bone is 73 mm (men) and 63 mm (women) above the floor (0.042 H and 0.039 H) (computed). — [Zenodo record 21414263, ANSUR II public files](https://zenodo.org/records/21414263)

Spine depth and neck

- Distance from the centre of the vertebral body to the tip of the spinous process, and on to the skin of the back, from CT (20 German patients aged about 54 to 88 with spinal curvature; "mild" group values): C7 58 mm and 72 mm; T1 65 and 81; T4 57 and 73; T7 55 and 65; T10 60 and 69; T12 62 and 73; L1 68 and 77; L3 73 and 85; L5 68 and 93. Regional means across the paper's four patient groups: T2–T11 54 to 58 mm to the spinous tip and 69 to 76 mm to the skin; L2–L5 68 to 70 mm and 87 to 104 mm. Values are often smaller in women (full text read). — [Grünwald, Roy and Lampe 2024, BMC Medical Imaging, PMC11094998](https://pmc.ncbi.nlm.nih.gov/articles/PMC11094998/)
- Position within the trunk outline: at upper thoracic and lower lumbar levels the vertebral bodies cluster near the centre of the body cross-section; at T7 to T10 the cluster shifts to the middle of the back half of the section (full text read). — [Grünwald, Roy and Lampe 2024, PMC11094998](https://pmc.ncbi.nlm.nih.gov/articles/PMC11094998/)
- Base of the neck: C7 is the "vertebra prominens", the bump felt at the base of the neck, but T1 can be the more prominent one: on radiographs C7 was the longer spinous process in 72.9 % of men, while in women T1 was longer in 57.3 % (search summary). — [Which is the most prominent spinous process in the cervico-thoracic junction?, PMC3847791](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3847791/)
- C7 spinous process height is 0.864 H in men and 0.857 H in women; the head and neck above it measure 239 mm and 233 mm (computed). — [Zenodo record 21414263, ANSUR II public files](https://zenodo.org/records/21414263)
- Head on neck: the occipital condyles sit on the underside of the skull beside the front half of the foramen magnum and rest on the atlas (C1); the mastoid process lies behind and below the ear canal (search summary, qualitative only). — [Radiopaedia, Occipital condyle](https://radiopaedia.org/articles/occipital-condyle?lang=us)

### Inferences
- Hip joints are much closer together than the hips are wide. With the measured lateral offset of 86.7 mm, the two hip centres are about 173 mm apart; mean outer hip breadth in ANSUR II men is 346 mm, so each joint centre is roughly 85 mm in from the side surface of the hip and the joint spacing is about half the silhouette width (about 0.10 H between centres against 0.197 H outer breadth). The samples differ (11 research subjects against 4,082 soldiers), so treat the 85 mm as approximate.
- Depth of the hip joint: 44 mm behind the front hip points. With a buttock depth of 246 mm in men, the hip centre sits in the front half of the pelvis depth when seen from the side, not in the middle of the buttock mass.
- Worked check of Harrington's formula with the measured means (PW 229, PD 139): lateral 82.9 mm, posterior 43.3 mm, inferior 79.6 mm, against measured 86.7, 43.8 and 80.3 mm. A rigger can therefore place hip pivots at one third of the ASIS width out, one quarter of the pelvis depth back, and 30 % of the ASIS width down, plus about 1 cm in each direction.
- Shoulder: with the bony shoulder points 416 mm apart in men, and the glenohumeral centre 50 to 60 mm below the acromion, the arm pivot is about 3 % of stature below the shoulder point (0.82 H → about 0.79 H). I found no sourced figure for how far medial of the acromion tip the centre lies.
- The effective pivot of the whole arm-plus-shoulder-girdle is further in than the ball joint. Amabile's coefficients put it 0.57 × 0.129 H = 0.074 H from the midline for sideways raising (about 129 mm at 1.76 m) and 0.78 × 0.129 H = 0.10 H for forward raising (about 177 mm), against about 208 mm from midline to the acromion (half of 416 mm). A single fixed shoulder pivot placed at the ball joint therefore swings the hand on too short a radius in sideways raising; this is the numerical case for a separate collarbone bone.
- Elbow: the pivot should sit about 1 cm forward and 1 cm toward the hand from the line between the two bony knobs of the elbow, and the axis should be tilted about 6 degrees off perpendicular to the upper arm so that the straight forearm angles outward 10 degrees in men and about 14 degrees in women.
- Spine: taking mid-chest values (65 to 73 mm from back skin to vertebral body centre) against an ANSUR chest depth of about 250 mm, the spine's bone column is centred roughly 26 to 30 % of the way from back to front at T7, and about 37 to 42 % at L3 to L5 (85 to 93 mm against a waist depth of 213 to 238 mm). The CT sample is elderly patients and ANSUR is young soldiers, so the percentages are indicative. The spinous tips lie only 10 to 25 mm under the back skin (difference between the two distances), which is why the back's midline groove tracks the spine closely.
- The knee pivot belongs in the back part of the femoral condyles at epicondyle level, about 25 mm above the visible joint line, not at the centre of the kneecap.

### Gaps
- No sourced millimetre figure for the glenohumeral centre's medial and anterior offset from the acromion (Rab's and Schmidt's rules and the Meskers coefficients could not be retrieved; www.ece.uvic.ca was blocked).
- No sourced distance from the ear canal or mastoid tip to the atlanto-occipital joint, and no sourced location of the head's centre of mass relative to that joint. The common statement that the head pivots "between the ears, behind the jaw" could not be confirmed with numbers.
- No sourced wrist centre location (the head of the capitate is the usual textbook answer; unverified here).
- Femoral head diameter, femoral offset and neck-shaft angle by sex were not retrieved.
- Leardini's hip regression and the ISB recommendations (Wu et al. 2002, 2005) were not read; the ISB shoulder regression was only seen through an accuracy comparison.
- Depth of joint centres below the skin (as distinct from bony landmarks) was found only for the spine.

## 3. Normal ranges of motion, per joint and axis

### Takeaway
Reference tables disagree by 5 to 15 degrees, because the 1965 AAOS values are rounded ideals and measured population means are lower for some motions: healthy adults in the CDC study average about 13 degrees of ankle dorsiflexion and 17 to 18 degrees of hip extension, against AAOS figures of 20 and 30. Women have a few degrees more range than men at almost every joint, range falls with age, and passive range is roughly 4 to 5 degrees larger than active at the elbow.

### Cited Findings

Measured population values (passive, goniometer)

- CDC Normal Joint Range of Motion Study: 674 healthy subjects aged 2 to 69 (53.6 % female), measured 2003 to 2006 with a standard goniometer, published as Soucie et al., Haemophilia 2011;17:500–507; 11 measurements on 5 joints; range decreased with age in both sexes (search summary). — [CDC, Normal Joint Range of Motion Study (archived)](https://archive.cdc.gov/www_cdc_gov/ncbddd/jointrom/index.html)
- CDC means for ages 20 to 44, women / men (search summary of a page that tabulates the CDC data; described there as passive values): hip extension 18.1 / 17.4; hip flexion 133.8 / 130.4; knee flexion 141.9 (SD 6.3) / 137.7; ankle dorsiflexion 13.8 / 12.7; ankle plantarflexion 62.1 / 54.6; shoulder flexion 172.0 (SD 6.8) / 168.8 (SD 8.0); elbow flexion 150.0 / 144.6; forearm pronation 82.0 / 76.9; forearm supination 90.6 / 85.0. — [Holsman Wellness, Normal Joint Range of Motion by Age and Sex (tabulates CDC data)](https://holsmanwellness.com/tools/range-of-motion-norms/)
- CDC means for ages 45 to 69, women / men: hip flexion 130.8 / 127.2; knee flexion 137.8 / 132.9; ankle dorsiflexion 11.6 / 11.9; shoulder flexion 168.1 / 164.0 (search summary). — [Holsman Wellness, Normal Joint Range of Motion by Age and Sex](https://holsmanwellness.com/tools/range-of-motion-norms/)
- CDC, children aged 2 to 8: hip flexion 140.8 in girls and 131.1 in boys (search summary). — [CDC, Normal Joint Range of Motion Study (archived)](https://archive.cdc.gov/www_cdc_gov/ncbddd/jointrom/index.html)
- Elbow and forearm, 352 healthy Dutch adults aged 18 to 79, dominant arm (full text read). Active: flexion 143 men / 148 women; extension 0 men / 5 degrees of hyperextension women; pronation 78 / 82; supination 85 / 88. Passive: flexion 147 / 153; hyperextension 2 / 8; pronation 82 / 86; supination 89 / 93. Female active flexion falls from 149 (ages 18 to 29) to 142 (ages 70 to 79); male active flexion is 145 at normal body mass index and 136 in the obese range. — [Zwerus et al. 2017, Shoulder and Elbow, PMC6555111](https://pmc.ncbi.nlm.nih.gov/articles/PMC6555111)
- Ankle complex: 10 to 20 dorsiflexion and 40 to 55 plantarflexion (65 to 75 total in the sagittal plane); about 35 total in the frontal plane, 23 inversion and 12 eversion. Walking uses at most 30 degrees of the sagittal range; stairs 37 (up) and 56 (down). Women aged 20 to 39 have more ankle range than men; in the oldest group (70 to 79) women have 8 degrees less dorsiflexion and 8 more plantarflexion than men (full text read). — [Brockett and Chapman 2016, PMC4994968](https://pmc.ncbi.nlm.nih.gov/articles/PMC4994968/)

AAOS (1965, "Joint Motion: Method of Measuring and Recording") and AMA values as reported by secondary compilations (search summaries; the booklet itself was not seen)

- Shoulder: flexion 180, extension 60, abduction 180 (one compilation 160 to 180), adduction 30, external rotation 90, internal rotation 70. AMA Guides (5th edition): flexion 180, extension 50, abduction 170, internal rotation 80, external rotation 60. — [goniometer.io AAOS chart](https://goniometer.io/range-of-motion); [Physiopedia, Range of Motion Normative Values](https://www.physio-pedia.com/Range_of_Motion_Normative_Values); [motionarc.ai comparison chart](https://motionarc.ai/resources/normal-range-of-motion/)
- Elbow flexion 150 (AAOS) against 140 (AMA). — [motionarc.ai comparison chart](https://motionarc.ai/resources/normal-range-of-motion/)
- Wrist: flexion 80 and extension 70 (AAOS) against 60 and 60 (AMA); radial deviation 20, ulnar deviation 30. — [Physiopedia, Range of Motion Normative Values](https://www.physio-pedia.com/Range_of_Motion_Normative_Values)
- Hip: flexion 120, extension 30, abduction 45, adduction 30, internal rotation 45, external rotation 45 in one AAOS compilation; other AAOS-based tables list extension 20, abduction 40 and adduction 20. — [goniometer.io AAOS chart](https://goniometer.io/range-of-motion); [Hendriks et al., supplementary table "Normal ROM values according to AAOS"](https://cdn-links.lww.com/permalink/prsgo/b/prsgo_8_6_2020_04_17_hendriks_gox-d-20-00155r2_sdc1.pdf)
- Knee: flexion about 135, extension 0. — [goniometer.io AAOS chart](https://goniometer.io/range-of-motion)
- Ankle and foot: dorsiflexion 20, plantarflexion 50, inversion 35, eversion 15 (a flashcard set gives eversion 12). — [zdrovia.ca range of motion chart](https://www.zdrovia.ca/resources/range-of-motion-norms/); [Quizlet, Normative ROM values according to AAOS](https://quizlet.com/707628067/normative-rom-values-according-to-aaos-flash-cards/)
- Neck (cervical spine): flexion 45, extension 45, side bending 45 each way, rotation 60 each way (Kendall gives 55 for rotation). — [goniometer.io cervical page](https://goniometer.io/cervical-range-of-motion); [J Turkish Spine Surgery 2023](https://jtss.org/pdf/f942abf9-a73b-4057-b48b-c3a4b7d0c2a5/articles/jtss.galenos.2023.33042/jtss-34-113-En.pdf)
- Trunk (AAOS, thoracolumbar measured together): flexion 80, rotation 45. — [J Turkish Spine Surgery 2023](https://jtss.org/pdf/f942abf9-a73b-4057-b48b-c3a4b7d0c2a5/articles/jtss.galenos.2023.33042/jtss-34-113-En.pdf)
- The AMA Guides give single "normal" values only for the arm; leg and spine motion is rated in impairment bands, and the 6th edition no longer uses range of motion as the basis for impairment. — [motionarc.ai comparison chart](https://motionarc.ai/resources/normal-range-of-motion/); [AMA Guides Sixth Edition overview](https://pdf4pro.com/cdn/ama-guides-sixth-edition-84c99.pdf)

NASA-STD-3000 (astronaut candidates, 5th and 95th percentile of each person's range; limb values average left and right)

- Men: shoulder flexion 164.4 to 210.9; elbow flexion 140.5 to 159.0; hip flexion 116.5 to 148.0. Neck rotation right: men 73.3 to 99.6, women 74.9 to 108.8; neck rotation left: men 74.3 to 99.1, women 72.2 to 109.0. Use the 5th percentile where people must reach a posture and the 95th where full free movement must be allowed (search summary of an unofficial copy of Figure 3.3.2.3.1-1). — [NASA-STD-3000 Volume I, ergodoc copy](https://ergodoc.com/docs/NASA%203000%20Man-Systems%20Integration%20Standards%20Volume_I%20(1995).pdf); [NASA MSIS Section 3](https://msis.jsc.nasa.gov/sections/Section03.htm)

Spine by region

- Neck, measured in 122 healthy Spanish adults aged 18 to 75 with a head-mounted inclinometer, thoracic spine stabilised: active flexion 39.9 (SD 9.8), extension 60.5 (SD 10.3). Upper neck alone (skull on C1 and C2): flexion 8.7 (SD 3.2), extension 24.7 (SD 6.9). Flexion falls 2.0 degrees per decade (46.8 at ages 18 to 25, 35.2 at 66 to 75); extension falls 3.3 per decade; women have more extension. Other studies of the upper neck report 4 to 15 flexion and 11 to 23 extension; a meta-analysis using inclinometry reports whole-neck flexion 61 and extension 77 at ages 20 to 50, the gap reflecting whether the upper back is held still (full text read). — [Association between Age, Sex and Cervical Spine Sagittal Plane Motion, PMC9967952](https://pmc.ncbi.nlm.nih.gov/articles/PMC9967952/)
- Neck rotation: C1 on C2 alone is as flexible in rotation as all the lower neck joints combined (cadaver data, 1,139 spinal segments) (full text read); a textbook summary gives about 40 degrees each way at C1–C2, more than half of total neck rotation (search summary). — [Wilke et al. 2025, JOR Spine, PMC11881816](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11881816/); [The Spine: Anatomy, Biomechanics, Assessment, Musculoskeletal Key](https://musculoskeletalkey.com/the-spine-anatomy-biomechanics-assessment-and-adjustive-techniques/)
- Mid-back (thoracic spine), living asymptomatic adults standing, systematic review: rotation about 40, side bending about 26, flexion about 21, extension about 13 (search summary). — [The shape and mobility of the thoracic spine in asymptomatic adults, PubMed 30100219](https://pubmed.ncbi.nlm.nih.gov/30100219/)
- Thoracic spine, cadaver totals T1 to T12: 28 flexion-extension, 36 side bending, 45 rotation; per segment 1.9 to 3.8 flexion-extension, 2.1 to 4.4 side bending, 2.4 to 5.2 rotation (search summary). — [Challenging the Conventional Standard for Thoracic Spine Range of Motion, PubMed 27487429](https://pubmed.ncbi.nlm.nih.gov/27487429/)
- Regional pattern from standardised cadaver tests: the neck is very flexible in flexion-extension; the thoracic spine is the least flexible in flexion-extension but allows moderate side bending and rotation; the rib cage strongly reduces thoracic motion, especially rotation in the mid-chest; the lumbar spine has low rotation and its flexion-extension increases toward the sacrum. White and Panjabi's classic per-level values run high, up to more than three times other data at some thoracic levels (full text read). — [Wilke et al. 2025, PMC11881816](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11881816/)
- White and Panjabi's thoracic flexion-extension per level, as cited: T1–T5 2 to 5 (typical 4); T6 2 to 7 (5); T7–T9 3 to 8 (6); T10 4 to 14 (9); T11–T12 6 to 20 (12); thoracic rotation up to 9 per level in the upper segments; lumbar rotation about 2 per level, rising to 5 at the lumbosacral joint (search summary). — [Thoracic spine range of motion review (ResearchGate copy)](https://www.researchgate.net/publication/301539565_Challenging_the_Conventional_Standard_for_Thoracic_Spine_Range_of_Motion_A_Systematic_Review); [Clinical Biomechanics of the Spine, book record](https://books.google.ae/books/about/Clinical_Biomechanics_of_the_Spine.html?id=U5NsAAAAMAAJ&redir_esc=y)
- Lower back (lumbar spine) in forward bending: 24 to 60 degrees across studies (see section 4). — [Lumbopelvic rhythm review, ResearchGate copy](https://www.researchgate.net/publication/303955239_Lumbopelvic_rhythm_during_trunk_motion_in_the_sagittal_plane_A_review_of_the_kinematic_measurement_methods_and_characterization_approaches)

Forearm, fingers, thumb, jaw

- Forearm rotation: total arc commonly given as 150 to 160; an in vivo study of nine healthy subjects measured 131.9 (SD 4.7); at the wrist-end joint alone about 61 to 66 pronation and 70 to 77 supination (search summary). — [Biomechanics of the Distal Radioulnar Joint, Thieme](https://www.thieme-connect.com/products/ejournals/pdf/10.1055/s-0040-1722334.pdf); [In vivo three-dimensional analysis of distal radioulnar joint kinematics](https://www.researchgate.net/publication/304025482_In_vivo_three-dimensional_analysis_of_distal_radioulnar_joint_kinematics_during_forearm_pronation-supination)
- Fingers (flexion): knuckle (MCP) about 90 (some references 80 to 90), middle joint (PIP) 100, end joint (DIP) 80 to 90. Thumb: MCP about 50, end joint (IP) 80, base joint (CMC) palmar abduction 0 to 60. These trace to the 1965 AAOS booklet (search summary). — [The OT Bench, Wrist and Hand ROM](https://theotbench.com/rom/wrist-hand); [goniometer.io, hand range of motion](https://goniometer.io/hand-range-of-motion); [McGraw-Hill, Principles of Goniometry](https://highered.mheducation.com/sites/0071474013/student_view0/chapter8/goniometry.html)
- Jaw: normal adult mouth opening is 35 to 55 mm between the front teeth; a study of symptom-free adults aged 18 to 70 gave 52.85 mm in men and 48.34 mm in women; a study of 700 healthy Nepalese adults gave 47.1 mm (range 33.7 to 60.4); below 35 mm is treated as restricted (search summary). — [Textbook chapter first page, ScienceDirect](https://www.sciencedirect.com/sdfe/pdf/download/eid/3-s2.0-B9780702049484000234/first-page-pdf); [Evaluation of normal range of mouth opening, Indian J Dent Res](https://journals.lww.com/ijdr/fulltext/2015/26040/evaluation_of_normal_range_of_mouth_opening_using.7.aspx)

Hip with knee straight, and knee rotation

- With the knee straight, hip flexion is limited by the hamstrings: the straight-leg-raise test takes the hip to about 70 to 90 degrees; some people need to bend the knee to pass 90 (search summary). — [Straight Leg Raise overview, ScienceDirect Topics](https://www.sciencedirect.com/topics/neuroscience/straight-leg-raise)
- Knee rotation at 90 degrees of bend, clinical reference: internal up to 10, external 30 to 40 (search summary of a clinical guide). A six-knee cadaver study shows how method-dependent this is: 4.8 (SD 9.4) with the transepicondylar axis against 13.8 (SD 10.2) with a geometric-centre axis. — [Bone and Spine, Knee Range of Motion](https://boneandspine.com/knee-range-of-motion/); [Sensitivity of knee joint kinematics calculation to selection of flexion axes, J Biomech](https://www.sciencedirect.com/science/article/abs/pii/S0021929004000673)
- Shoulder girdle (shoulder blade on the rib cage): elevation about 40 and depression about 10 in one reference (others give clavicle elevation near 45 and depression about 5); forward and backward movement (protraction, retraction) 15 to 30 each way (search summary; textbook sources that disagree). — [Kenhub, Scapulothoracic joint](https://www.kenhub.com/en/library/anatomy/scapulothoracic-joint); [BYU kinesiology text, Chapter 7](https://books.byui.edu/the_introduction_and_application_of_kinesiology_biomechanics_and_assessment/chapter_7)

### Inferences
- For rig limits, a defensible pair of numbers per axis is "typical healthy adult" (measured means) and "textbook maximum" (AAOS). Suggested working set from the sources above: shoulder flexion 170 typical / 180 maximum; elbow flexion 145 men, 150 women; elbow hyperextension 0 men, 5 women; pronation 77 to 82, supination 85 to 90; hip flexion with knee bent 130; hip flexion with knee straight 70 to 90; hip extension 17 to 18 typical (20 to 30 textbook); knee flexion 138 to 142; ankle dorsiflexion 13 typical (20 textbook), plantarflexion 50 to 62; inversion 23 to 35, eversion 12 to 15.
- The largest gaps between textbook and measured values are hip extension (30 against 17 to 18) and ankle dorsiflexion (20 against 13). Rigs that allow the textbook figures on these two will pose legs and feet beyond what most adults can reach.
- Sex difference is consistent in direction (women more) and small in size: 3 to 4 degrees at hip and knee flexion, 5 at elbow flexion, 5 at pronation and supination, 7.5 at plantarflexion, in the 20 to 44 age band.
- Age effect from 20–44 to 45–69 is about 3 to 5 degrees per joint; neck motion falls 2 to 3 degrees per decade.
- NASA's 95th percentile shoulder flexion of 210.9 degrees shows that "arm raised overhead" measured against the trunk can pass 180 when the trunk and shoulder girdle join in; it is not a pure ball-joint limit.

### Gaps
- The CDC table itself (with 95 % confidence intervals, all four age bands, knee extension and elbow extension) could not be opened; archive.cdc.gov, stacks.cdc.gov and cdn.clinicaltrials.gov were blocked. The values above come through one secondary site and should be re-checked against the CDC page.
- Kapandji and Norkin and White were not accessible. Unverified textbook values I know of but could not confirm here: Kapandji hip flexion 90 active with knee straight, 120 active with knee bent, about 145 passive; knee flexion 140 active with hip flexed, 120 with hip extended, 160 passive; knee axial rotation at 90 degrees bend about 30 internal and 40 external (this conflicts with the "internal up to 10" clinical figure above); knee hyperextension 5 to 10. One search summary attributed "about 120 passive and 145 active" hip flexion to Kenhub, which looks reversed.
- Not found with a source: hip rotation with hip flexed against extended; shoulder horizontal adduction and abduction; toe joints; thumb opposition; jaw side-to-side and forward movement in mm; the split of jaw opening into hinge rotation and forward glide.
- Lumbar totals per axis for living adults (flexion, extension, side bend, rotation) were not found as a clean set; unverified textbook figures are roughly 40 to 60 flexion, 20 to 35 extension, 15 to 20 side bending, 3 to 18 rotation, and Pearcy's radiographic segment values were not retrieved.
- NASA knee, ankle, wrist and female limb values were not confirmed (the search summary confirmed only the shoulder, elbow, hip and neck rows listed).
- Finger and thumb values rest on secondary pages citing the 1965 AAOS booklet; no measured population study of finger joints was retrieved.

## 4. Coupled motions that a one-bone-per-segment rig misses

### Takeaway
Raising the arm is shared between the ball joint and the shoulder blade at about 2 to 1 overall, with the collarbone lifting about 6 degrees, swinging back about 16 degrees and rolling backward about 30 degrees, so the shoulder point itself moves; bending forward is shared between the lower back (about 40 degrees) and the hips (about 70 degrees) with the back leading early and the hips late; the forearm twists by the radius swinging around a fixed ulna along the whole forearm; and the shin rotates outward on the thigh as the knee locks straight.

### Cited Findings

Shoulder (scapulohumeral rhythm)

- Classic ratio: Inman and colleagues (1944, radiographs) gave 2 degrees at the ball joint for every 1 degree of shoulder blade rotation; some sources state it as 3:1 for the arm relative to the trunk and 2:1 for the ball joint (search summary). — [Assessment of scapulohumeral rhythm with a modified digital inclinometer, PMC3377910](https://pmc.ncbi.nlm.nih.gov/articles/PMC3377910/); [Scapular kinematics variability systematic review, PMC12398250](https://pmc.ncbi.nlm.nih.gov/articles/PMC12398250/)
- The ratio is not constant: an inclinometer study found 2.34:1 overall but from 40:1 early in the lift to 0.90:1 over later increments; other work gives 1.7:1 to 2:1 (search summary). — [PMC3377910](https://pmc.ncbi.nlm.nih.gov/articles/PMC3377910/); [Scapulothoracic kinematics with and without rotator cuff arthropathy, PMC7571891](https://pmc.ncbi.nlm.nih.gov/articles/PMC7571891/)
- "Setting phase": the shoulder blade is largely held still over roughly the first 30 degrees of abduction in one account and the first 0 to 60 degrees in Inman's (search summary). — [PMC12398250](https://pmc.ncbi.nlm.nih.gov/articles/PMC12398250/); [Scapula motion after reverse shoulder arthroplasty, PMC3517751](https://pmc.ncbi.nlm.nih.gov/articles/PMC3517751)
- Bone-pin study, 12 healthy adults, sensors fixed to clavicle, scapula and humerus: during arm raising the collarbone elevates, retracts and rolls backward about its long axis; the shoulder blade rotates upward and tilts backward; the ball joint elevates and rotates outward. Collarbone backward roll averaged 31 degrees; shoulder blade backward tilt at the acromioclavicular joint averaged 19 degrees; the plane of ball-joint elevation differs by 46 degrees between forward flexion and sideways abduction (abstract read). — [Ludewig et al. 2009, J Bone Joint Surg Am, PMC2657311](https://pmc.ncbi.nlm.nih.gov/articles/PMC2657311/)
- Same study as quoted by its senior author's review: collarbone retraction increases by 16 degrees (from 23 to 39), elevation by 6 degrees (from 11 to 17) and backward roll by 31 degrees (from 0) in all three planes of raising; overall rhythm 2.1:1 in abduction, 2.4:1 in flexion, 2.2:1 in the scapular plane (search summary; the summary quoted these from secondary pages without naming them, and the two links are the most likely of the pages returned, so check the 2009 paper before quoting). — [Ludewig and Braman, "Shoulder Impingement: Biomechanical Considerations in Rehabilitation", PMC3010321](https://pmc.ncbi.nlm.nih.gov/articles/PMC3010321/); [E3 Rehab summary of Ludewig 2009](https://e3rehab.com/scapulardyskinesis/)
- Earlier surface-sensor study: collarbone elevation 11 to 15 maximum, retraction 15 to 29, backward roll 15 to 31, varying between people and planes (search summary). — [Ludewig et al. 2004, JOSPT](https://www.jospt.org/doi/10.2519/jospt.2004.34.3.140)
- Timing: most collarbone elevation happens between 30 and 90 degrees of arm raise; its backward roll comes after 70 to 80 degrees and is under 10 degrees while the arm is below 60 (search summary). — [Sternoclavicular joint overview, ScienceDirect Topics](https://www.sciencedirect.com/topics/medicine-and-dentistry/sternoclavicular-joint)
- Where shoulder blade rotation comes from: it is the sum of rotation at the outer collarbone joint and backward roll and elevation at the inner one; the outer joint supplies about 84 % between 30 and 60 degrees of arm raise, and collarbone elevation under 11 % throughout; the shoulder blade sits turned inward about 60 degrees on the collarbone at rest (search summary). — [The Coupled Kinematics of Scapulothoracic Upward Rotation, PMC8204887](https://pmc.ncbi.nlm.nih.gov/articles/PMC8204887/)
- Reaching in adults aged 45 to 75 (40 subjects): the ratio collarbone elevation : shoulder blade rotation : ball-joint elevation is 1:2:9 in forward flexion, 1:3:10 hand-to-head in the scapular plane and 1:3:11 in abduction (full text read). — [Three-dimensional range of motion of the clavicle, scapula and humerus during functional reach, PMC12222106](https://pmc.ncbi.nlm.nih.gov/articles/PMC12222106/)
- The effective pivot of the whole arm moves by up to 20 mm during elevation, least in the lower part of the range in the coronal and scapular planes (full text read). — [Amabile, Bull and Kedgley 2016, PMC4894247](https://pmc.ncbi.nlm.nih.gov/articles/PMC4894247/)

Forearm

- Pronation and supination happen between the two forearm bones, not at the wrist or elbow hinge: the radius rotates around a fixed ulna about an axis from the radial head to the ulnar head; the far end of the radius both rotates and slides around the ulnar head, giving 150 to 160 degrees overall (search summary). — [Imaging Findings of the Distal Radio-Ulnar Joint in Trauma, J Belgian Soc Radiol](https://jbsr.be/articles/jbr-btr.846); [Kenhub, Distal radioulnar joint](https://www.kenhub.com/en/library/anatomy/distal-radioulnar-joint)

Trunk bending (lumbopelvic rhythm)

- Full forward bend with straight knees totals about 110 degrees: about 40 from the lumbar spine and 70 from the hips (one study of healthy men: 41.6 lumbar and 69.4 hip of 111). Across studies lumbar motion ranges from 23.9 to 60 and hip motion from 26 to 66 (search summary). — [Lumbopelvic rhythm review, ResearchGate copy](https://www.researchgate.net/publication/303955239_Lumbopelvic_rhythm_during_trunk_motion_in_the_sagittal_plane_A_review_of_the_kinematic_measurement_methods_and_characterization_approaches); [Effects of lumbo-pelvic rhythm on trunk muscle forces and disc loads](https://www.researchgate.net/publication/328500878_Effects_of_Lumbo-Pelvic_Rhythm_on_Trunk_Muscle_Forces_and_Disc_Loads_during_Forward_Flexion_A_Combined_Musculoskeletal_and_Finite_Element_Simulation_Study)
- Timing: lumbar-to-hip ratios of 1.9, 0.9 and 0.4 for the early, middle and late thirds of the bend (search summary); in 60 symptom-free adults aged 20 to 70, lumbar-to-pelvis ratios over four equal time quarters were 1.95, 0.95, 0.68 and 1.09 going down and 0.49, 1.12, 1.95 and 1.32 coming back up (full text read). The back leads on the way down, the hips lead on the way up. — [Vazirian, Van Dillen and Bazrgari 2016, PMC5639918](https://pmc.ncbi.nlm.nih.gov/articles/PMC5639918/)
- People differ far more in the hip share than in the lumbar share: in one radiographic study the lumbar curve changed by 83.2 degrees (SD 9.5) in one group and 50.3 (SD 8.0) in another, while hip motion and the backward shift of the pelvis (12.7 to 15.7 cm) varied widely (full text read). — [Large individual differences in hip range affect dynamic spinopelvic rhythm, PMC6698516](https://pmc.ncbi.nlm.nih.gov/articles/PMC6698516/)
- Measuring hip flexion without allowing for the lumbar contribution overstates it by up to a third (search summary). — [Lumbopelvic rhythm review, ResearchGate copy](https://www.researchgate.net/publication/303955239_Lumbopelvic_rhythm_during_trunk_motion_in_the_sagittal_plane_A_review_of_the_kinematic_measurement_methods_and_characterization_approaches)
- Thoracic spine contributes little to forward bending: about 21 degrees of flexion in living adults over twelve vertebrae, and it is the least flexible region in flexion-extension, more so with the rib cage attached (search summary; full text read). — [PubMed 30100219](https://pubmed.ncbi.nlm.nih.gov/30100219/); [Wilke et al. 2025, PMC11881816](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11881816/)

Neck

- Neck motion is spread unevenly: nodding at the top two joints gives about 9 degrees of flexion and 25 of extension of the 40 and 60 whole-neck totals; about half of all rotation is at C1 on C2 (full text read for both studies). — [PMC9967952](https://pmc.ncbi.nlm.nih.gov/articles/PMC9967952/); [Wilke et al. 2025, PMC11881816](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11881816/)

Knee (screw-home)

- Over the last 20 degrees of straightening, the inner side of the shin keeps gliding forward because its joint surface is longer, which turns the shin outward on the thigh and locks the knee; the reverse happens as bending starts (full text read). — [Kim et al. 2015, Clin Orthop Surg, PMC4553277](https://pmc.ncbi.nlm.nih.gov/articles/PMC4553277/)
- Size: about 17 degrees during the swing phases of walking in 30 young Korean adults by motion capture (skin markers, likely an overestimate); an X-ray marker study of active knee extension found 9.9 degrees internal to 1.6 degrees external over the movement; in early stance the shin turned outward about 6 degrees while the knee bent about 15 ("paradoxical" screw-home) (full text read). — [Kim et al. 2015, PMC4553277](https://pmc.ncbi.nlm.nih.gov/articles/PMC4553277/)

Ankle and foot

- Because the ankle axis is oblique, pointing the foot down also turns it inward, and pulling it up turns it outward; ankle and subtalar motion combine into supination (down, in, sole facing inward) and pronation (up, out, sole facing outward) (full text read). — [Brockett and Chapman 2016, PMC4994968](https://pmc.ncbi.nlm.nih.gov/articles/PMC4994968/)

### Inferences
- A workable shoulder driver from the cited numbers: for a full overhead raise (about 170 degrees arm to trunk), allot roughly 110 to 120 degrees to the ball joint and 50 to 60 to the shoulder blade and collarbone; start the shoulder blade moving after about 30 degrees; lift the collarbone about 6 degrees mostly between 30 and 90 degrees of arm raise, swing it back about 16 degrees, and roll it backward up to 30 degrees after 70 to 80 degrees.
- Size of the shoulder point's movement: taking the collarbone as a lever of roughly 180 mm (half the ANSUR biacromial breadth of 416 mm less an allowance for the breastbone, an assumption I did not source), 6 degrees of elevation raises the shoulder point about 19 mm and 16 degrees of retraction moves it back about 50 mm during an ordinary arm raise; a full shrug of about 40 degrees would raise it roughly 110 mm. These are geometric estimates, not measured displacements.
- Forward bend driver: of 110 degrees, give about 40 to the lumbar bones and 70 to the hip joints, front-load the lumbar share on the way down and the hip share on the way up, and move the pelvis backward by 12 to 16 cm to keep balance; add at most about 20 degrees spread over the twelve thoracic bones.
- Forearm twist should be distributed from elbow to wrist with the elbow end fixed and the wrist end carrying the full 150 to 160 degrees; the hand then follows the radius. The cited anatomy (radius swinging about an axis that runs from the outer elbow to the little-finger side of the wrist) also means the forearm's cross-section changes shape during the twist rather than rotating as a rigid cylinder.
- Neck: with seven joints sharing motion, a three- or four-bone neck should give the top bone about half of the turning and a large share of the nodding backward, and spread the forward bend over the lower bones.
- Knee: a few degrees (5 to 10) of outward shin rotation tied to the last 20 degrees of straightening reproduces the screw-home effect; the 17 degree gait figure is probably inflated by skin movement.

### Gaps
- No measured linear displacement (cm) of the acromion or glenohumeral centre during arm raising or shrugging was found; only angles and the 20 mm pivot wander.
- I found no source describing how forearm twist is distributed through the skin and muscle along the forearm; the distribution above follows from bone geometry only.
- Hip–pelvis coupling in other directions (pelvic tilt with hip extension, pelvic drop with abduction) and rib cage motion with arm raising were not researched.
- Finger joint coupling (end joint following the middle joint) and thumb base motion were not researched.
- StatPearls and Physiopedia pages on scapulohumeral rhythm could not be opened (bot check and blocked host).

## 5. Soft tissue behaviour at bending joints

### Takeaway
Skin does not slide freely over a bending joint; it stretches a great deal on the outside of the bend and compresses on the inside: over the front of a fully bent knee skin stretches by 60 to 68 %, while behind the knee it shortens by about 31 %. Quantified data on muscle bulge and fat pads were not found in this session, so most of what a modeller wants here remains unsourced.

### Cited Findings
- Maximal knee flexion stretches the skin by more than 60 % directly over the knee, and by 10 to 20 % as far away as the upper thigh; postural changes cause extensive skin stretch around joints, on the trunk and on the face (search summary). — [Rupani et al. 2025, J R Soc Interface, "Local postural changes elicit extensive and diverse skin stretch around joints, on the trunk and the face"](https://royalsocietypublishing.org/rsif/article/22/223/20240794/90854/Local-postural-changes-elicit-extensive-and)
- 3D scanning of knee flexion: maximum mean principal strain 68 % (SD 14) around the kneecap, and compressive strain of −31 % (SD 4) at the back of the knee (search summary). — [Characterisation of knee brace migration and associated skin deformation during flexion](https://www.researchgate.net/publication/266484456_Characterisation_of_Knee_Brace_Migration_and_Associated_Skin_Deformation_During_Flexion_by_Full-Field_Measurements)
- Over 88 % of the leg's surface, knee flexion strains the skin by less than 30 % in either direction; a clinical study of fifteen people reported about 63.8 % (SD 10.2) tensile strain at the knee (search summary). — [3D skin length deformation of lower body during knee joint flexion](https://www.researchgate.net/publication/270345058_3D_skin_length_deformation_of_lower_body_during_knee_joint_flexion_for_the_practical_application_of_functional_sportswear)
- Resting biceps thickness by ultrasound in 21 healthy men (mean age 29.6, height 176.6 cm, mass 76.8 kg): 25.5 mm (SD 3.9) (search summary). — [Biceps brachii muscle hardness by push-in meter and strain elastography, Scientific Reports copy](https://d-nb.info/1224188772/34)
- Fat under the skin over the biceps is thin: 3.84 mm (SD 1.19) over the long head of biceps and 3.49 mm (SD 1.44) over brachioradialis; elbow flexor muscle architecture changes markedly with contraction up to 30 % of maximum effort and little beyond that (search summary). — [Electromyographic measures of muscle activation and changes in muscle architecture of human elbow flexors, J Appl Physiol](https://journals.physiology.org/doi/full/10.1152/japplphysiol.01058.2007)
- Bony reference depths on the back: spinous process tips lie about 8 to 25 mm under the skin (difference between vertebral body-to-tip and body-to-skin distances: 10 mm at T7, 16 mm at T1, 9 mm at L1, 25 mm at L5 in the mild group) (full text read; my subtraction). — [Grünwald, Roy and Lampe 2024, PMC11094998](https://pmc.ncbi.nlm.nih.gov/articles/PMC11094998/)
- Flexed against relaxed limb girths are not both in ANSUR II; the flexed biceps circumference is 358 mm (SD 35) in men and 306 mm (SD 31) in women, and the flexed forearm 310 mm and 264 mm (computed). — [Zenodo record 21414263, ANSUR II public files](https://zenodo.org/records/21414263)
- Elbow anatomy relevant to volume: the flexion axis passes through the origin of the outer collateral ligament and the joint behaves as a hinge with under 2 mm of centre movement, so the bony back of the elbow keeps a fixed radius while it bends (search summary). — [Anatomy and Biomechanics of the Elbow, Musculoskeletal Key](https://musculoskeletalkey.com/anatomy-and-biomechanics-of-the-elbow/)

### Inferences
- The knee data give a direct target for deformation: the front surface over the kneecap must lengthen by about two thirds at full bend while the back surface loses about a third of its length and folds. A rig that keeps surface length constant on both sides will look wrong on both.
- Because skin stretch spreads 10 to 20 % up the thigh, the deformation zone of a knee should extend well beyond the joint, not stop at a narrow band.
- Muscle activation changes shape early: most of the change in the elbow flexors happens by 30 % of maximum effort, so a "flex" shape should come in quickly with light effort and then saturate.

### Gaps
- Not found with a source: how much the biceps (or any muscle belly) thickens between relaxed and contracted, or between elbow straight and bent. The searches returned only resting values.
- Not found with a source: location and size of fat pads (below the kneecap, behind the knee, heel pad, buttock, palm), and how they displace when the joint bends.
- Not found with a source: which side of each joint stays bony and sharp. Unverified anatomy from general knowledge: the point of the elbow (olecranon), the kneecap and front of the shin, the knuckles, the ankle bones, the collarbone and the spinous processes lie directly under the skin and keep their shape; the front of the elbow and the back of the knee are muscle, tendon and fat that compress into a fold. This needs a cited anatomy source before use.
- Skin strain data for the elbow, shoulder, hip and fingers were not retrieved (the 2025 Royal Society paper covers several of these and should be read in full).

## 6. Whole-body centre of mass and segment mass fractions

### Takeaway
In quiet standing the body's centre of mass is at about 56 % of height in men and 54 to 55 % in women, just in front of the second sacral vertebra. De Leva's (1996) segment masses, which sum to 100 % and come with separate male and female values, are the better set for balance checks; the trunk is about 43 % of body mass, each thigh about 14 to 15 %, the head and neck about 7 %.

### Cited Findings

Whole-body centre of mass

- Standing with arms at the sides, centre of mass height is about 56 % of body height in men and about 54 % in women (search summary; the site cites an experimental source not named in the extract). — [The Biomechanist, Center of Mass](https://biomechanist.net/center-of-mass/)
- A reference answer places it slightly in front of the second sacral vertebra at 55 to 57 % of height (search summary; secondary). — [Testbook reference question](https://testbook.com/question-answer/the-centre-of-gravity-of-the-human-body--6a197ccf461386097950dc16)
- A small classroom measurement gave ratios of 0.543 for women and 0.560 for men (search summary; informal sample). — [The Physics Factbook, Center of Mass of a Human](https://hypertextbook.com/facts/2006/centerofmass.shtml)
- A forum post cites a 1922 study giving 56.18 % in men and 55.44 % in women (search summary; attribution not verified). — [MetaFilter thread citing the study](https://ask.metafilter.com/350766/Female-Male-Body-Part-Science)

De Leva (1996), adjustments to Zatsiorsky and Seluyanov

- Source population: 100 male and 15 female Caucasian physical education students scanned with gamma rays; de Leva re-referenced the data to joint centres. The female values rest on only 15 subjects (search summary; arXiv paper full text read for the sample sizes). — [de Leva 1996, J Biomech 29(9):1223–1230, PDF copy](https://robotics.unibs.it/Antropometria/deLeva-ParametriDinamiciAntropometria.pdf); [arXiv 2610.25187](https://arxiv.org/abs/2610.25187)
- Segment mass as % of body mass, men / women (search summary of a university page that excerpts de Leva's table): head and neck 6.94 / 6.68; trunk 43.46 / 42.58; upper arm 2.71 / 2.55; forearm 1.62 / 1.38; hand 0.61 / 0.56; thigh 14.16 / 14.78; shank 4.33 / 4.81; foot 1.37 / 1.29. — [Oregon State University, Body Segment Parameters (de Leva)](http://oregonstate.edu/instruct/exss323/CM_Lab/bsp_deleva.htm)
- Segment centre of mass, % of segment length from the upper (proximal) end, men / women: upper arm 57.72 / 57.54; forearm 45.74 / 45.59; thigh 40.95 / 36.12; shank 43.95 / 43.52 (search summary; shank from the Visual3D documentation). — [Oregon State University, Body Segment Parameters (de Leva)](http://oregonstate.edu/instruct/exss323/CM_Lab/bsp_deleva.htm); [Visual3D documentation, Adjusted Zatsiorsky-Seluyanov parameters](https://wiki.has-motion.com/doku.php?id=visual3d%3Adocumentation%3Adefinitions%3Aadjusted_zatsiorsky-seluyanov_s_segment_inertia_parameters)
- De Leva's list totals 100 % of body mass, whereas Plagenhoef's (1983) data, often shown beside it, add to more than 108 %; one site mislabels de Leva's numbers as Plagenhoef's (search summary). — [ExRx.net, Body Segment Data](https://exrx.net/Kinesiology/Segments)
- Published values for the thigh differ widely between models: 10.27 % (Clauser), 9.2 % (Okada), 12.72 % (Durkin and Dowling), 14.47 % attributed to de Leva in one comparison (the table above gives 14.16 % men, 14.78 % women) (search summary). — [Using 3D Scan to Determine Human Body Segment Mass in OpenSim Model, arXiv 1805.05330](https://arxiv.org/abs/1805.05330)

Dempster (1955) as tabulated by Winter

- Confirmed fragments: foot 0.0145, leg (shank) 0.0465, thigh 0.100, head and neck 0.081, whole arm 0.050 of body mass; thigh centre of mass at 0.433 of its length from the hip; trunk 0.497 (search summary; two of the three sources are a code repository note and a lecture handout). — [SimTK handout, Inertial Properties](https://simtk.org/docman/view.php/124/525/NeuromuscularBiomechanicsInertialPropertiesHandout.pdf); [GitHub pull request citing Dempster via Winter](https://github.com/ericxu1070/workout-tracker/pull/195); [Winter chapter copy](https://courses.grainger.illinois.edu/me481/sp2021/Anthro-Winter.pdf)
- Dempster's cadaver segments did not sum to 100 % because of fluid and tissue loss during dissection; references redistribute the missing mass differently, and trunk-plus-head coefficients vary from 49.68 to 56.50 % between investigators (search summary). — [Drillis, Contini and Bluestein, "Body Segment Parameters: A Survey of Measurement Techniques", O&P Library](https://www.oandplibrary.org/al/1964_01_044.asp)

Body proportions that set the balance point (ANSUR II)

- Trunk plus head (stature minus trochanterion height) is 48.7 % of stature in men and 48.1 % in women; it is not relatively longer in women (full text read; matches my calculation of 0.487 and 0.481). — [arXiv 2610.25187](https://arxiv.org/abs/2610.25187)

### Inferences
- I checked that the de Leva table is internally consistent: head and neck + trunk + 2 × (upper arm + forearm + hand) + 2 × (thigh + shank + foot) = 100.0 % for men (6.94 + 43.46 + 9.88 + 39.72) and 100.0 % for women (6.68 + 42.58 + 8.98 + 41.76).
- Legs carry more of a woman's mass (41.8 % against 39.7 %) and arms and trunk less, which is the mechanical reason the female centre of mass is 1 to 2 % of height lower, since trunk length as a share of height is the same in both sexes.
- For a pose check: both legs together are about 40 % of body mass, so lifting one straight leg sideways moves about 20 % of the mass and the trunk must shift the other way to keep the centre of mass over the standing foot; both arms together are only about 10 %, so arm poses shift balance little.
- The Dempster shares (thigh 10 %, shank 4.65 %, foot 1.45 %, about 16 % per leg) give lighter legs than de Leva (about 20 % per leg) because Dempster cut the thigh at the hip joint through the buttock crease on elderly cadavers, while de Leva's data are young living athletes with a different segment boundary. The two sets should not be mixed.

### Gaps
- De Leva's original table was not read directly (robotics.unibs.it and oregonstate.edu were blocked); the hand and foot centre of mass positions, the split of the trunk into upper, middle and lower parts, and the segment endpoint definitions were not retrieved.
- Winter's version of Dempster's table is only partly confirmed: hand 0.006, forearm 0.016, upper arm 0.028 of body mass and their centre of mass positions (0.506, 0.430, 0.436 from the upper end), and head-arms-trunk 0.678, are widely reproduced but NOT verified in this session.
- No primary, citable study of whole-body centre of mass height by sex was opened; the 54 to 57 % figures come from secondary and informal sources that agree with each other.
- No data on how the centre of mass differs with age, body fat or pregnancy were gathered.
