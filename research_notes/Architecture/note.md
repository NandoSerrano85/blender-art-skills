# Building a house at human size: the numbers behind blender-architecture

2 January 2027. England unless another country is named.

**How each number was read.** This session's network refused gov.uk and nhbc.co.uk, so no rule was read in its own text.
**(S)** = read in a web search's summary of the page linked. **(H)** = set here, our own choice; no source claimed.
No number is marked as read in the source. Check (S) against the document before building a real house from it.

## Stairs
| What | Number | How |
|---|---|---|
| Private stair: rise | 150 to 220 mm | (S) [K] England |
| Private stair: going | 220 to 300 mm | (S) [K] |
| The rule that ties them | 2 × rise + going = 550 to 700 mm | (S) [K] |
| Steepest pitch | 42° (so 220 rise with 220 going is not allowed) | (S) [K], [Bath] |
| USA: riser at most, tread at least | 196 mm (7¾ in), 254 mm (10 in) | (S) [IRC] |
| Guard (railing) height at a drop | 900 mm in England, 914 mm (36 in) in the USA | (S) [Bath], [IRC] |
| Gap a sphere must not pass | 100 mm | (S) [Bath] |
| Headroom over a stair | 2.0 m (less allowed in a loft conversion: 1.9 m) | (S) [appeal] England |
| Guard at an upper balcony or landing | 1100 mm in dwellings, higher than a stair's 900 | (S) [guard] England, a secondary summary |
| Guard at a window | wanted where the sill is under 800 mm | (S) [labc] England |
| Steps of ours to a door | rise 150 mm, going 300 mm | (H) inside the rules above |

## Rooms, doors, windows
| What | Number | How |
|---|---|---|
| Ceiling height at least | 2.3 m (NDSS, a planning standard); USA 2.13 m (7 ft) | (S) [NDSS], [IRC] |
| Internal door leaf | 762 × 1981 × 35 mm | (S) [DB door] |
| Front door leaf | 838 × 1981 × 44 mm | (S) [DB door], the weaker of the two |
| Clear opening, visitable house | 775 mm at the entrance, 750 mm inside | (S) [DB clear] |
| USA: egress door clear | 813 × 1981 mm (32 × 78 in) | (S) [IRC] |
| Escape window sill at most | 1100 mm above the floor; opening 450 mm wide and high at least, 0.33 m² | (S) [B] |
| Our storey, floor to floor | 2.7 m (2.4 m clear, 0.3 m floor) | (H) |
| Our window sill, window head, door head | 900, 2100, about 2100 mm: one head line | (H) |

## Walls, sizes of what they are made of
| What | Number | How |
|---|---|---|
| Brick | 215 × 102.5 × 65 mm | (S) [TP] British Standard size |
| Joint, and the co-ordinating size | 10 mm; 225 × 75 mm a brick and its joint | (S) [DB brick] |
| Bricks per square metre, one leaf | 60 | (S) [DB brick] |
| Cavity wall, outside, overall | 250 to 300 mm | (S) [forum], weak; we use 300 (H) |
| Partition inside | 100 mm | (H) |
| Damp proof course above ground | 150 mm at least: the plinth | (S) [C] |
| Lintel bearing | 100 to 150 mm each side | (S) [NHBC] |
| Interlocking concrete tile | 420 × 330 mm, laid at 345 mm gauge at most | (S) [tile] |
| Plain tile | 265 × 165 mm, gauge 100 mm | (S) [plain] |
| Skirting board | about 145 mm high, 20 mm thick | (S) [skirt] |
| Floor board | 150 mm wide, 2.4 m long | (H) |

## Roofs
| Covering | Least pitch | How |
|---|---|---|
| Plain tiles | 35° | (S) [fp] maker's sheet |
| Natural slate, double lap | 20° | (S) [5534] an informal quote of BS 5534 |
| Interlocking concrete tile | 17.5° (with 100 mm headlap and a short rafter) | (S) [bmi], [fao] |
| Flat roof fall, parapet height | 1:40, 300 mm above the roof for a roof nobody walks on | (H) |

| What | Number | How |
|---|---|---|
| Eaves overhang, verge overhang | 300 mm, 150 mm | (H) |
| Fascia board | 200 × 20 mm | (H) |
| Half-round gutter | 112 mm across | (H) |
| Chimney above the ridge | 600 mm where it stands within 600 mm of the ridge | (S) [J] |
| Window sill | projects 50 mm past the wall (no drip is built) | (H) |
| Window frame, set back from the outer face | 60 × 70 mm, 100 mm back | (H) |

## What sits on what
Ground, then the plinth (to the damp proof course), the walls, a lintel over every opening with its ends on the wall, a sill
under a window, the frame in the opening, the floor joists on the walls, the wall plate, rafters over the plate past the wall
(the eaves), the fascia on the rafter ends, the gutter on the fascia, tiles up to the ridge, ridge tiles over the meeting of the
two slopes. A gable is wall carried up under the roof; a hip has none. This order is general building knowledge, no one source (H).

## What this means for the builders
1. A door leaf of 1981 mm lets a person of 1.7 m through; anything under 1.9 m clear is a fault (H).
2. Sills, heads and door heads share lines; windows of two storeys stand over each other (H, drawing practice).
3. The stair rule is arithmetic and can be checked: rise, going, 2R+G, pitch.
4. Bricks and tiles have a size in metres, so UVs must be in metres of wall, not 0 to 1 per face.
5. The roof rests on the walls: the eaves come out past them and down below the wall head by pitch × overhang.

## Sources
- [K] https://assets.publishing.service.gov.uk/media/60d5bdcde90e07716f516cfd/Approved_Document_K.pdf
- [Bath] https://buildingcontrol.bathnes.gov.uk/node/47
- [appeal] https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/3011/Building_regulations_appeal_45-3-161.pdf
- [guard] https://www.homebuilding.co.uk/structure/approved-document-k
- [labc] https://members.labc.co.uk/sites/default/files/bca_guidance_note_16_guarding_to_windows_with_low_cills.pdf
- [IRC] https://bsd.dli.mt.gov/_docs/Training/2021-IRC-Means-of-Egress-Thursday-AM.pdf and https://Austintexas.gov/sites/default/files/files/Development_Services/RES_ResidentialTechnicalReviewHandout.pdf
- [NDSS] https://www.gov.uk/government/publications/technical-housing-standards-nationally-described-space-standard
- [DB door] https://www.designingbuildings.co.uk/wiki/Door_size
- [DB clear] https://designingbuildings.co.uk/wiki/Door_clear_opening_width
- [B] https://www.north-norfolk.gov.uk/media/1809/building-control-guidance-notes-means_of_escape.pdf
- [TP] https://www.travisperkins.co.uk/content/brick-sizes
- [DB brick] https://www.designingbuildings.co.uk/wiki/Brick_sizes
- [forum] https://www.diynot.com/diy/goto/post?id=1807492
- [C] https://www.designingbuildings.co.uk/wiki/Damp_proof_course
- [NHBC] https://nhbc-standards.co.uk/2019/6-superstructure-excluding-roofs/6-1-external-masonry-walls/6-1-12-lintels/
- [tile] https://www.howarth-timber.co.uk/roof-tile-concrete-interlocking-double-roman-smooth-grey-420-x-330mm/
- [plain] https://source.thenbs.com/product/keymer-traditional-plain-tile/pqP823DqtcimRKSYey6HQ/dfAjbUgaTzYszHGmbnD9pK
- [skirt] https://www.howarth-timber.co.uk/dual-torus-ovolo-sanitary-redwood-timber-skirting-boards-25-x-150mm
- [fp] https://fpmccann.co.uk/?p=22756
- [5534] https://groups.google.com/g/uk.d-i-y/c/kkcVfzc4xJU
- [bmi] https://www.bmigroup.com/uk/bmi-from-the-rooftop-blog/suitable-roof-tiles-for-a-low-pitch-roof/
- [fao] https://www.fao.org/4/S1250E/S1250E0l.htm
- [J] https://assets.publishing.service.gov.uk/media/6336e58be90e0772dc9651a2/ADJ_2022.pdf

Looked for and not found: a standard sheet or board size for walls and floors, and a figure for eaves overhang or window sill
projection. No textbook could be opened. No other repository was opened.
