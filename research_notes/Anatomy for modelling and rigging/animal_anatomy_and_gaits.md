# Animal anatomy and gaits for artists, 3D modellers and riggers (quadrupeds, birds, sprawlers, anthro characters) compared with humans

Reading note for the report writer. In this session most reference sites could not be opened directly (en.wikipedia.org, docs.blender.org, vanat.ahc.umn.edu, thieme-connect.de, gamedeveloper.com and pubmed.ncbi.nlm.nih.gov did not resolve; several PMC pages returned a browser check). Findings marked "(search summary)" come from the search tool's summary of the linked page, not from a full read. Findings marked "(read in full)" were fetched. The Rigify bone chains were read directly from the Rigify source shipped with the locally installed `bpy 5.3.1` (`/usr/local/lib/python3.13/dist-packages/bpy/5.3/scripts/addons_core/rigify/metarigs/`), so those are primary. Anything I know from the art books (Goldfinger, Ellenberger, Hultgren, Williams) but could not confirm online is listed under Gaps as unverified, never under Cited Findings.

## 1. Homology with the human skeleton and the three limb postures

### Takeaway
Every mammal limb has the same bone sequence as a human arm or leg; what changes is which part of the hand or foot touches the ground. The joint that looks like a "backward knee" on a dog, cat, horse, deer or bird is the ankle (hock), and the horse's front "knee" is the wrist (carpus).

### Cited Findings
- The carpus is the set of wrist bones and the tarsus is the set of ankle bones in all tetrapods; hand and foot posture comes in three kinds: plantigrade, digitigrade and unguligrade (search summary) — [UC Berkeley, Morphology of the Vertebrate Skeleton, ch. 9](https://berkeley.pressbooks.pub/morphology/?p=65)
- Plantigrade: the whole foot is on the ground (humans, bears). Digitigrade: weight is on the toes with the heel raised (cats, dogs). Unguligrade: weight is on the hoof tips (horses, deer) (search summary) — [Murray State University, Mammalian Stances](https://campus.murraystate.edu/faculty/tderting/CVA_atlases/mammalian_stances/MammalianStances_Plantigrade_Digitigrade_andUnguligrade.html)
- In plantigrade animals the hock (ankle) and calcaneus (heel) form the bottom of the leg; in digitigrade and unguligrade animals the ankle sits higher because the foot is lengthened (search summary) — [University of Minnesota Veterinary Anatomy, Plantigrade - Digitigrade - Unguligrade](https://vanat.ahc.umn.edu/run/plate6.html)
- A digitigrade animal stands on its phalanges with the rest of the foot lifted, which effectively lengthens the leg (search summary) — [Wikipedia, Digitigrade](https://en.wikipedia.org/wiki/Digitigrade)
- The horse is "the ultimate unguligrade": each limb has a single digit (search summary) — [University of Minnesota Veterinary Anatomy, Designed for Running](https://vanat.ahc.umn.edu/run/)
- In the horse the distal pelvic limb (tarsus and below) is lengthened because of unguligrade locomotion (search summary) — [University of Minnesota, Large Animal Anatomy, Pelvic Limb](https://open.lib.umn.edu/largeanimalanatomy/chapter/pelvic-limb/)
- Horse metacarpals 2 and 4 are vestigial splint bones, so the cannon is one main bone (metacarpal 3) (search summary) — [PeerJ, A critical survey of vestigial structures in the postcranial skeletons of extant mammals](https://peerj.com/articles/1439)
- "Digitigrade animals don't have backward knees": the raised joint that seems to bend the wrong way is the ankle, because the animal stands on its toes (search summary) — [Line of Action](https://line-of-action.com/article/digitrade-animals-dont-have-backward-knees/)
- Practical placement rule from an artists' error guide: put the stifle (true knee) high near the flank, the hock about midway down the leg, then draw the long foot bones down to the paw or hoof (search summary) — [Art Mistakes, Animal legs drawn from memory with wrong joints](https://www.artmistakes.com/mistakes/pencil/animal-legs-drawn-from-memory-with-wrong-joints/)
- Rabbits' hind feet lie flat on the ground at rest and rise onto the toes when running; the hind leg bones are longer and thicker than the front, with more muscle (search summary) — [Clip Studio, How to Draw Rabbits and Hares](https://www.clipstudio.net/how-to-draw/archives/175488)
- Birds: the knee (femur to tibiotarsus) points forward but is hidden in the body feathers; the visible backward-pointing joint is the ankle, between the tibiotarsus and the tarsometatarsus. The tarsometatarsus is a fusion of ankle and foot bones, and most birds are digitigrade (search summary) — [Wikipedia, Bird feet and legs](https://en.wikipedia.org/wiki/Bird_feet_and_legs)

Homology table (rows built from the findings above; veterinary names in brackets):

| Human | Dog / cat | Horse | Bird leg or wing |
|---|---|---|---|
| Shoulder blade | Scapula on the side of the chest | Same, long and sloped | Scapula plus strut-like coracoid |
| Shoulder | Shoulder ("point of shoulder") | Same | Wing root |
| Elbow | Elbow, at the bottom line of the chest | Same | Wing elbow |
| Wrist | Carpus | "Knee" of the foreleg | Wing wrist |
| Palm (metacarpals) | Pastern of the forepaw | Cannon bone + splints | Fused hand (carpometacarpus) |
| Knuckle | Paw joint | Fetlock | - |
| Fingers | Toes, weight on them | One finger; hoof = fingernail | Reduced fused digits |
| Hip | Hip | Hip | Hip |
| Knee | Stifle, high by the flank | Stifle | Knee, hidden in feathers |
| Ankle / heel | Hock, the "backward knee" | Hock | The visible "backward knee" |
| Sole (metatarsals) | Rear pastern | Hind cannon | Tarsometatarsus (the scaly "shank") |
| Toes | Toes on the ground | Hoof | Toes on the ground |

### Inferences
- Because the same number of segments is present, a human leg rig (thigh, shin, foot, toe) can be reused for a digitigrade leg only if the "foot" bone is made long and lifted off the ground and treated as a full limb segment. The digitigrade or unguligrade leg then has three long visible segments (thigh, shin, foot) and one short contact segment (toes or hoof), where a human has two long and one short.
- Limb proportion follows posture: the further up onto its toes the animal stands, the longer and thinner the distal segments and the higher and more bunched the muscle near the body. This is why a horse's lower leg has no muscle below the carpus and hock, which matters for modelling (tendon and bone only) and for weights (rigid segments).

### Gaps
- The table rows "Hoof = fingernail" and "fetlock = knuckle" are standard anatomy that I could not open a source for in this session (vanat.ahc.umn.edu and en.wikipedia.org did not resolve). They follow from the single-digit statement but are not separately cited.
- No source was read for raccoons as plantigrade. Bears and humans are confirmed plantigrade above.

## 2. The shoulder: no working collarbone, a sliding scapula, and the thoracic sling

### Takeaway
A dog, cat or horse has no bony joint between forelimb and trunk: the ribcage hangs between the two shoulder blades in a sling of muscle, and each scapula rotates and slides on the side of a narrow chest with every stride. A rig needs a scapula bone per side that moves on the ribcage, and the mesh needs front legs set close together under a deep chest, not hung from wide shoulders.

### Cited Findings
- In the horse the clavicle is absent, so the distal end of the scapula is mobile and can lengthen stride reach in fast running (search summary) — [University of Minnesota Veterinary Anatomy, Equine Thorax and Scapula](https://vanat.ahc.umn.edu/run/plate3.html)
- In cursorial mammals such as the horse the scapula hangs vertically on the side of the thorax, the clavicle is absent, and the thorax hangs between the scapulae from the serratus and pectoral muscles (search summary; I could not open the page to confirm which of the returned papers says this) — [PMC5879960](https://pmc.ncbi.nlm.nih.gov/articles/PMC5879960)
- In trotting dogs the thoracic part of serratus ventralis is the main antigravity muscle of the shoulder (search summary) — [Carrier lab, University of Utah, "muscular sling" paper PDF](https://carrier.biology.utah.edu/Dave's%20PDF/muscular%20sling.pdf)
- The sling is not universal: in the two-toed sloth serratus ventralis and rhomboideus are unsuited to suspend the thorax between the limbs (search summary) — [PMC3171773, figure 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC3171773/figure/fig01)
- Cats keep a small ossified clavicle, 2 to 5 cm long, flat and slightly curved, embedded in the brachiocephalicus muscle with no bony articulations (search summary) — [University of Minnesota, Dog and Cat Anatomy Lab Guide, appendix](https://pressbooks.umn.edu/dogcatanatomylabguide/back-matter/appendix); the clavicle is classed as vestigial in many carnivorans — [PeerJ vestigial structures survey](https://peerj.com/articles/1439)
- Scapular rotation is the main driver of forelimb motion in Beagles at walk and trot, and skin-marker data for the scapula differ substantially from X-ray fluoroscopy (search summary) — [Andrada et al. 2017, Three-dimensional inverse dynamics of the forelimb of Beagles at a walk and trot (AGRIS record)](https://agris.fao.org/search/en/records/65dff24c63b8185d9cb0352b)
- Beagle scapula and humerus also rotate about 10 degrees about their long axes during the stride (search summary) — [Scientific Reports, s41598-018-34310-0](https://link.springer.com/10.1038/s41598-018-34310-0)
- In one Mini Shetland pony measured by biplanar fluoroscopy the scapula's range of motion was about 27.6 degrees at walk and 23.3 degrees at trot, and it rotates about a moving (instantaneous) centre, not a fixed pivot. One animal only (search summary) — [Mad Barn research summary of the pony fluoroscopy study](https://madbarn.com/research/equine-upper-limb-kinematics-comparison-between-biplanar-high-speed-fluoroscopic-kinematography-and-optoelectronic-motion-capture-in-one-mini-shetland-pony/)
- In dogs the forelimb's virtual pivot point lies above and behind the scapulothoracic joint and moves closer to it at trot than at walk (search summary) — [Andrada et al. 2023, PMC10360120](https://pmc.ncbi.nlm.nih.gov/articles/PMC10360120)
- Riggers treat this explicitly: "unlike bipeds, a quadruped's shoulder joint must be set up to slide along the ribcage"; the Gnomon production workshop builds a scapula auto-aim plus an auto-rotate and limb-lock pair so the shoulder can follow the leg or stay planted (search summary) — [CG Channel, Tutorial: Creating a Quadruped Rig for Production](https://www.cgchannel.com/2024/06/tutorial-creating-a-quadruped-rig-for-production/); [The Gnomon Workshop](https://www.thegnomonworkshop.com/workshops/creating-a-quadruped-rig-for-production)
- Rigify's own animal metarigs give every quadruped a separate `shoulder.L/R` bone between the spine and the front leg chain (read in full from the local Rigify source) — [Blender source, rigify/metarigs/Animals](https://projects.blender.org/blender/blender/src/branch/main/scripts/addons_core/rigify/metarigs/Animals)

### Inferences
- With roughly 23 to 28 degrees of scapular swing in a pony and scapular rotation described as the main driver in dogs, the real pivot of a quadruped front leg is high on the shoulder blade, not at the shoulder joint. A front leg rigged to swing only from the humerus head will look short-strided and "pinned".
- Because the pivot is not fixed, a sensible script-level approximation is a scapula bone whose head sits near the top of the blade (below the withers) with the tail at the shoulder joint, rotated automatically by a fraction of the upper-arm swing, plus a small up-and-down translation as the leg takes weight. That produces the visible rise of the scapula top past the spine line on the loaded leg.
- Mesh consequences: the chest between the front legs is narrow (the legs nearly touch under the brisket in a dog or horse), the shoulder mass lies flat on the side of the ribs, and there is no shoulder "shelf" like a human's. Weight-paint the scapula region so the skin slides over the ribs (broad soft falloff) instead of bending at a crease.

### Gaps
- I found no measured value for how far the top of a dog's or cat's scapula rises above the spine line when the leg is loaded; the big-cat "shoulder blades pumping above the back" look is well known but not quantified in anything I could open.
- No sagittal scapular rotation angle for dogs in degrees was found (only the 10 degree long-axis value).
- Attribution of the "thorax hangs between the scapulae" sentence to PMC5879960 is from a search summary and should be checked before quoting.

## 3. Spine, ribcage, pelvis, neck and tail

### Takeaway
Dog and cat share the formula C7 T13 L7 S3 with about 20 tail vertebrae; the horse has C7 T18 L5-6 S5 and 15 to 21 tail vertebrae. Carnivore backs flex and extend strongly in the gallop; a horse's back moves only a few degrees, mostly at the lumbosacral joint, so its "spine" should be animated nearly rigid with the motion placed at the loin, neck and scapulae.

### Cited Findings
- Dog vertebral formula: C7 T13 L7 S3 Cd20 (search summary) — [Auburn University, Canine Osteology, Vertebral Column](https://canineosteology.vetmed.auburn.edu/Vertebral_column/Vertebrae.html)
- A 2021 comparative table gives dog and cat both as C7, T13, L7, S3 with 20 to 23 caudal vertebrae, and horse as lumbar 6 (sometimes 5), sacral 5, caudal 15 to 21; an equine source writes the horse as C7 T18 L5-6 S5 Cd15-21 (search summary) — [PMC11148713, Table 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC11148713/table/T2)
- Thirteen thoracic vertebrae mean 13 pairs of ribs in dog and cat and 18 in the horse (follows from the formulae above) — [PMC11148713](https://pmc.ncbi.nlm.nih.gov/articles/PMC11148713/)
- Horse back motion in vivo: thoracolumbar flexion and extension range was about 4 degrees at walk rising to 9 degrees at canter in horses moving on a circle (search summary; the search did not make clear which of two returned 2023 papers holds this figure) — [PubMed 38230834](https://www.pubmed.gov/38230834/); [Veterinary Research Communications s11259-023-10132-y](https://link.springer.com/10.1007/s11259-023-10132-y)
- Equine thoracolumbar joints each have little range and thick epaxial muscle; in vitro the largest dorsoventral range was at T9 to T11 (search summary) — [Mad Barn summary, Kinematics of the equine thoracolumbar spine](https://madbarn.com/research/kinematics-of-the-equine-thoracolumbar-spine)
- "The back of the cheetah undergoes substantial flexion and extension", while horse spine motion is much smaller and mostly at the lumbosacral junction (read in full) — [Bertram and Gutmann 2009, Motions of the running horse and cheetah revisited, PMC2696142](https://pmc.ncbi.nlm.nih.gov/articles/PMC2696142)
- In the carnivore gallop the spine is flexed in the gathered flight and extended in the extended flight, which swings the limbs further and lengthens the stride (search summary) — [Scientific Reports s41598-021-88879-0](https://www.nature.com/articles/s41598-021-88879-0)
- Relative to height, a cheetah's stride is about twice a horse's; spinal flexion and extension add effective stride length and make up for short limbs (search summary; educational page) — [University of Minnesota Veterinary Anatomy, Ungulate and Carnivore Gallop Comparison](https://vanat.ahc.umn.edu/run/plate1.html)
- In the standing cat the sagittal range is similar across most thoracic and lumbar joints, with less at the thoracic-to-lumbar transition (search summary) — [Macpherson and Ye 1998 (PDF)](https://gwern.net/doc/cat/biology/1998-macpherson.pdf)
- Horse neck: the seven cervical vertebrae form an S-shape from poll to withers; except near the poll they lie deep and low in the neck, the lower ones curving down to the base of the underside of the neck at the chest; most of the topline (crest) is muscle, not bone (search summary) — [The Horse, The Incredible Equine Neck](https://thehorse.com/1121008/the-incredible-equine-neck-2/)
- Horse ribcage depth: withers to chest floor is about the same as chest floor to ground, so the trunk takes about half the height (search summary) — [University of Georgia Extension, Evaluating Horse Conformation](https://fieldreport.caes.uga.edu/publications/B1400/evaluating-horse-conformation/)
- The tail is the caudal part of the vertebral column (about 20 vertebrae in the dog, 15 to 21 in the horse) — [Auburn canine osteology](https://canineosteology.vetmed.auburn.edu/Vertebral_column/Vertebrae.html); [PMC11148713 Table 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC11148713/table/T2)
- Nuchal ligament elastic energy supplies about 55 percent of the work of moving a horse's head and neck at walk and 33 and 31 percent at trot and canter (search summary, attributed to Gellman and Bertram) — [Egenvall et al. (SLU repository)](https://pub.epsilon.slu.se/id/document/19909561)

### Inferences
- Rig spine counts can be far lower than vertebra counts, but the bones should be placed where the motion is: for a cat or dog put most of the flexion in the lumbar bones and the thoracolumbar junction; for a horse keep the thoracic bones almost locked and give the motion to the lumbosacral joint, neck base and tail root.
- A horse neck skeleton should enter the chest low, between the points of the shoulders, not at the withers. The withers are the tall spines of the first thoracic vertebrae, which is why a neck modelled as a tube growing from the top of the shoulders looks wrong: the bone line runs from the lower chest up in an S to the poll, with muscle filling the crest.
- Tail bone chains should start at the end of the sacrum, in line with the spine at the top of the croup, not from the back of the thighs.

### Gaps
- No source was opened for typical ribcage width to depth ratios (deep narrow dog and horse chest versus the rounder human chest), pelvis slope angles, or bird neck vertebra counts. Commonly quoted but unverified here: horse pelvis slope around 18 to 25 degrees from horizontal; birds have 13 to 25 cervical vertebrae.
- No directly comparable degree figure for cat or dog spine flexion in a gallop was found.
- Tail motion by gait (counter-swing in the walk, balance in turns) was not found in a citable source.

## 4. Proportions with numbers

### Takeaway
Reliable published rules exist for the horse (about 2.5 head lengths at the withers, body roughly square, chest depth about half the height) and for dog breeds through kennel-club standards (square to about 10:9 length to height, ribs reaching the elbow). For cats, bears, rabbits, cattle, deer and birds I found only size ranges or nothing citable, so those need reference photos or the art books.

### Cited Findings

Horse
- An 1843 veterinary text (the classical canon) puts poll to ground at about three head lengths and withers to ground at about two and a half (search summary; the page is a scan, not machine-readable) — [Normal Proportions of the Horse, West J Med Surg 1843, PMC10367726](https://pmc.ncbi.nlm.nih.gov/articles/PMC10367726/)
- A well-proportioned horse is roughly square: height at the withers about equals body length from point of shoulder to point of buttock; the back is about one third of body length and the hip to buttock length another third; hip and withers heights are about the same (search summary) — [University of Minnesota Extension, Conformation of the Horse](https://extension.umn.edu/horse-care-and-management/conformation-horse)
- Neck, shoulder, back and hip are roughly equal in length, and the topline is shorter than the underline; depth from withers to chest floor about equals chest floor to ground (search summary) — [University of Georgia Extension, Evaluating Horse Conformation](https://fieldreport.caes.uga.edu/publications/B1400/evaluating-horse-conformation/)
- Neck length rules conflict: about 1.5 times head length; or one third of total body length and equal to front leg length; or head (poll to upper lip) about two thirds of the neck topline (search summary) — [Wikipedia, Equine conformation](https://en.wikipedia.org/wiki/Equine_conformation); [UMN Extension](https://extension.umn.edu/horse-care-and-management/conformation-horse)
- The point of the hock should be level with the top of the chestnut on the front leg, and the chestnut sits a few inches above the "knee" (carpus), so the hock is higher than the carpus (search summary) — [University of Minnesota Extension, Conformation of the Horse](https://extension.umn.edu/horse-care-and-management/conformation-horse)

Dog
- Dobermann (medium-large, square breed): height at the withers equals length from forechest to the rear of the upper thigh; ribs deep and well sprung, reaching to the elbow (search summary) — [The Kennel Club, Dobermann breed standard](https://thekennelclub.org.uk/breed-standards/working/dobermann)
- German Shepherd (rectangular breed): length to height ratio 10 to 9 or 8.5; length of foreleg slightly exceeds depth of chest (search summary) — [The Kennel Club, German Shepherd Dog breed standard](https://thekennelclub.org.uk/breed-standards/pastoral/german-shepherd-dog)
- Chest depth is about half the height at the withers in several standards (Chesapeake Bay Retriever "slightly less than half", Spanish Water Dog 4/8), and in the Brittany shoulder to elbow equals elbow to ground (search summary; flashcard copies of the standards, lower reliability) — [Brainscape breed standard cards](https://www.brainscape.com/flashcards/13668760/packs/21462644)
- Mastiff-type standards ask for a body 10 to 15 percent longer than tall (search summary) — [Modern Molosser](https://www.modernmolosser.com/short-square-bodies-are-persistent-problem-in-many-molossers-how-to-measure-length)

Fox
- Red fox: shoulder height 35 to 46 cm, body length 56 to 86 cm (search summary) — [Dimensions.com, Red Fox](https://www.dimensions.com/element/red-fox); adult head and body 45 to 90 cm with tail 30 to 55 cm; males 40 to 50 cm at the shoulder, females 35 to 45 cm (search summary) — [Wildlife Online, Red Fox Size](https://wildlifeonline.me.uk/animals/article/red-fox-size)

Cat
- House cat rough size: about 10 inches (25 cm) tall and 20 inches (51 cm) long (search summary; popular site, approximate) — [A-Z Animals](https://a-z-animals.com/blog/fox-size-comparison-just-how-big-do-they-get/)
- Head construction warning for artists: do not default to the "cute kitten" formula of large eyes and small ears; spacing of ears, eyes, nose and mouth decides likeness (search summary) — [Creative Bloq, How to draw a cat](https://creativebloq.com/how-to/draw-a-cat)

Rabbit
- Hind legs longer, thicker and more muscled than the forelegs; hind feet flat at rest (search summary) — [Clip Studio, How to Draw Rabbits and Hares](https://www.clipstudio.net/how-to-draw/archives/175488)

Human reference point for comparison
- Human proportions are covered by another researcher; the only cross-species ratio used here is that a horse's trunk depth is about half its height (above), where a standing human's leg length is about half the height.

### Inferences
- Fox numbers give ratios a modeller can use: body length about 1.6 to 1.9 times shoulder height (56 to 86 cm over 35 to 46 cm) and a tail about 55 to 70 percent of head-and-body length. The fox is therefore clearly longer than tall with a tail more than half the body, which is the main silhouette cue separating it from a square dog.
- The house cat figures give a body about twice as long as the shoulder height (51 over 25 cm), again longer than a square dog.
- Combining the horse rules: with the trunk half the height and the elbow at the chest floor, the elbow sits at about half the withers height, and the hock is above the carpus. The front leg below the elbow and the hind leg below the stifle therefore are each about half the animal's height.
- "Square" (dog, horse) and "rectangular" (German Shepherd 10:8.5 to 10:9, mastiffs 1.10 to 1.15) are the two body outlines worth encoding as a parameter in a script: `body_length / withers_height` from 1.0 to about 1.18 for dogs and horses, about 1.6 to 2.0 for foxes and cats.

### Gaps
- I could not open the art-book canons. Unverified from memory, to be checked against the books before use: horse about 2.5 heads tall at the withers and about 2.5 to 3 heads long (Hultgren and Ellenberger-style canons); horse neck about 1 to 1.5 heads; dog head about one third to two fifths of withers height in medium breeds; cat about 2 to 2.5 heads tall at the shoulder and 3.5 to 4 heads long without the tail; bear shoulder height about half to three fifths of body length with a shoulder hump in brown bears; cattle body length about 1.3 to 1.5 times withers height with very deep chest and short legs; deer legs longer than chest depth.
- No citable proportions were found for bear, cow, deer, generic bird, chicken, or a sprawling lizard or four-legged dinosaur. The searches returned only course descriptions and size ranges.
- "Paw size relative to leg" and "eye position on the skull" (side-set in prey animals, forward in predators) were not found in an openable source.

## 5. Joint ranges and directions

### Takeaway
Veterinary goniometry gives usable limits: a dog's limb joints fold to about 30 to 60 degrees and open to about 160 to 200 degrees (measured as the included angle between segments), the carpus being the widest-ranging joint. Dog and horse limbs move almost only fore and aft; cats can turn the forearm, dogs a little, horses essentially not at all.

### Cited Findings
- French Bulldog, 20 healthy dogs, mean of right and left, included angle in degrees (read in full): shoulder flexion 51 to 52, extension 160, range 108 to 109; elbow flexion 49 to 51, extension 174 to 175, range 123 to 126; carpus flexion 32, extension 204, range 172; hip flexion 58 to 59, extension 179 to 181, range 121 to 123; stifle flexion 58 to 59, extension 172 to 174, range 114 to 115; tarsus flexion 39 to 40, extension 188, range 149 — [Formenton et al. 2019, Goniometric Assessment in French Bulldogs, PMC6923198](https://pmc.ncbi.nlm.nih.gov/articles/PMC6923198/)
- Miniature Dachshund, pooled means (read in full): hip flexion 51.6, extension 154.7; stifle flexion 50.1, extension 160.3; hock flexion 39.3, extension 169.4 — [Thomovsky et al. 2016, PMC4925976](https://pmc.ncbi.nlm.nih.gov/articles/PMC4925976)
- Labrador Retriever (the standard reference, Jaegger, Marcellin-Little and Levine 2002, 16 adult dogs): goniometry is reliable; variability is larger in the proximal joints (shoulder, hip, stifle) than in the distal ones (search summary) — [Four Leg News summary](https://www.fourleg.com/media/9%281%29FourLegNews.pdf); a snippet of the paper's table gives Labrador carpal flexion as 32 degrees — [ResearchGate record of the paper](https://www.researchgate.net/publication/11259558_Reliability_of_goniometry_in_Labrador_Retrievers)
- A rehabilitation blog quotes Labradors at about 165 degrees shoulder extension and about 57 degrees shoulder flexion, against French Bulldogs at 160 and 51 (search summary; secondary) — [Onlinepethealth](https://onlinepethealth.com/goniometry-and-passive-range-of-motion-the-importance-of-the-individual/)
- French Bulldog shoulder extension and shoulder, carpal and tarsal flexion are similar to the Labrador values; cat shoulder extension is also similar (read in full) — [PMC6923198](https://pmc.ncbi.nlm.nih.gov/articles/PMC6923198/)
- Breed matters: "one universal table for normal joint angle values may not be applicable between dog breeds" (search summary) — [Frontiers in Veterinary Science 2019, fvets.2019.00424](https://www.frontiersin.org/articles/10.3389/fvets.2019.00424)
- Horses: goniometry of carpal, fetlock (metacarpophalangeal), tarsal and hind fetlock joints is valid and repeatable in 17 standing sedated horses, with a mean 0.4 degree difference from radiographs (search summary; the reference values themselves were not retrievable) — [Adair et al. 2016, PubMed 27124214](https://pubmed.ncbi.nlm.nih.gov/27124214/)
- Cats: goniometry validated in 20 adult cats against radiographs (search summary; values not retrievable) — [Jaeger et al. 2007, AJVR 68:822](https://oa.mg/work/10.2460/ajvr.68.8.822)
- Rotation of the forearm (pronation and supination) is much more limited in domestic animals than in humans (search summary) — [WikiVet, Forelimb Anatomy and Physiology](https://en.wikivet.net/Forelimb_-_Anatomy_&_Physiology); cats have a wider gap between radius and ulna, linked to pronounced supination and pronation (search summary; flashcard source, lower reliability) — [Brainscape, Musculoskeletal System: Cat Differences](https://www.brainscape.com/flashcards/musculoskeletal-system-cat-differences-9196291/packs/15994769)
- Direction of fold, from the homology in section 1: each joint bends the same way as its human counterpart. Shoulder point forward, elbow point backward, carpus folds so the paw or hoof goes back and up, stifle point forward, hock point backward, toes fold back — [Line of Action](https://line-of-action.com/article/digitrade-animals-dont-have-backward-knees/); [Berkeley morphology text](https://berkeley.pressbooks.pub/morphology/?p=65)

Dog joint limits ready for a script (French Bulldog means above; treat as one breed, not universal):

| Joint | Fully folded (included angle) | Fully open | Range |
|---|---|---|---|
| Shoulder | about 51 | about 160 | about 109 |
| Elbow | about 50 | about 175 | about 125 |
| Carpus | about 32 | about 204 (hyperextends past straight) | about 172 |
| Hip | about 58 | about 180 | about 122 |
| Stifle | about 58 | about 173 | about 115 |
| Hock | about 40 | about 188 | about 149 |

### Inferences
- The zig-zag standing pose sits well inside these limits, so none of the joints is straight at rest: the shoulder, elbow, stifle and hock are all partly folded. A rest pose with these bends is also what IK solvers need (see Rigify's note in section 8).
- The carpus opening to about 200 degrees means the dog's wrist bends slightly backward under load; a wrist locked at 180 looks stiff in a landing or a gallop.
- For script limits, express them as bend from the rest pose. Example: if the hock rests at 140 degrees included angle, allow about 100 degrees of extra flexion and about 30 to 45 of extension.
- Abduction (leg out to the side) should be limited tightly on cursorial animals (dog, horse) and allowed more on cats and bears; twist on the lower front leg near zero for horses, small for dogs, large for cats.

### Gaps
- The full Jaegger 2002 Labrador table could not be opened. Unverified values widely quoted from that paper, from memory: shoulder flexion 57, extension 165; elbow 36, 165; carpus 32, 196; hip 50, 162; stifle 42, 162; tarsus 39, 164 (two of these, carpal flexion 32 and shoulder 57 and 165, match the sources above). Confirm in the paper before publishing.
- Horse reference values (Adair 2016) and cat values (Jaeger 2007) were not retrievable; thieme-connect.de and the AJVR full text were unreachable.
- No measured abduction or internal and external rotation limits for dog or horse limbs were found.
- Horse stifle and hip goniometry was not found at all.

## 6. Gaits: footfall order, timing, speeds and what the body does

### Takeaway
A walk is a four-beat lateral sequence (left hind, left fore, right hind, right fore) with a quarter-cycle offset in the ideal case; the trot pairs diagonals with a suspension; the canter is three beats with a lead; horses use a transverse gallop with one gathered suspension, dogs, cats and cheetahs use a rotary gallop with two suspensions and a flexing spine. Rabbits half-bound and deer pronk.

### Cited Findings

Classification and timing
- Quadrupeds use five symmetrical gaits (lateral and diagonal sequence walk, trot, pace, amble) and six asymmetrical gaits (lope, transverse gallop, rotary gallop, half-bound, bound, pronk). Duty factor is the fraction of the stride a foot is on the ground. The lateral sequence walk is the most common; most primates use a diagonal sequence (read in full) — [Lee and Harris 2018, Linking Gait Dynamics to Mechanical Cost of Legged Locomotion, PMC7805771](https://pmc.ncbi.nlm.nih.gov/articles/PMC7805771)
- Quadrupedal mammals, crocodiles, lizards and salamanders normally walk at slow speeds and trot at intermediate speeds; pace and amble are used by only a few mammals; wolves alternate lope and trot over distance; deer, antelope, goats and sheep use bound and pronk for display, warning and steep ground; the half-bound is typical of rabbits; the gallop is the commonest asymmetrical gait above about 5 kg (read in full) — [Lee and Harris 2018, PMC7805771](https://pmc.ncbi.nlm.nih.gov/articles/PMC7805771)
- Hildebrand (1965) reduced any symmetrical gait to duty factor and the phase lag between a hind foot and the forefoot on the same side; plotting them gives the "Hildebrand diagram". Phase 0 to 50 percent is lateral sequence. The diagram assumes fore and hind contacts last equally long (search summary) — [Abourachid 2003, Comptes Rendus Biologies](https://comptes-rendus.academie-sciences.fr/biologies/articles/10.1016/j.crvi.2003.11.005/)
- Limb phase is near 0 for lateral gaits such as the pace (range -0.06 to 0.06), near 0.50 for diagonal gaits such as the trot (0.44 to 0.56), and 0.25 for an ideal dressage walk. A duty factor above 0.5 in the fore or hind pair rules out an aerial phase (read in full) — [Clayton and Hobbs 2019, PMC6826507](https://pmc.ncbi.nlm.nih.gov/articles/PMC6826507)
- Dynamic similarity: animals of different size move alike at equal Froude number (speed squared over gravity times hip height); humans change from walk to run near Froude 0.5, and cursorial mammals change gait at similar Froude numbers (search summary) — [Wikipedia, Transition from walking to running](https://en.wikipedia.org/wiki/Transition_from_walking_to_running); [Alexander-based review, PMC4933880](https://pmc.ncbi.nlm.nih.gov/articles/PMC4933880)

Horse
- Walk: four-beat, about 7 km/h (4.3 mph), order left hind, left front, right hind, right front (search summary) — [Wikipedia, Horse gait](https://en.wikipedia.org/wiki/Horse_gait)
- Dressage speeds: walk 1.4 to 1.8 m/s, trot 3.2 to 4.9 m/s, canter 3.3 to 6.0 m/s. Ponies change from walk to trot at about 2 m/s and from trot to gallop at 4 to 5 m/s (read in full) — [Clayton and Hobbs 2019, PMC6826507](https://pmc.ncbi.nlm.nih.gov/articles/PMC6826507)
- Trot: two-beat, diagonal pairs together, separated by a suspension. Collected trot duty factor 35 to 42 percent, aerial phase 76 ms or 9.1 percent of the stride. Trot aerial phase spans 0 to 15 percent of stride, gallop 0 to 30 percent. A western jog at 1.13 m/s has duty factors 0.68 fore and 0.61 hind and no suspension (read in full) — [Clayton and Hobbs 2019, PMC6826507](https://pmc.ncbi.nlm.nih.gov/articles/PMC6826507)
- Canter: three beats: one hind leg, then the other hind with its diagonal foreleg, then the leading foreleg, then suspension. On the left lead: right hind; left hind with right fore; left fore (search summary) — [University of Nebraska MediaHub, Footfall sequences of horse gaits](https://mediahub.unl.edu/media/24357); [Wikipedia, Canter and gallop](https://en.wikipedia.org/wiki/Canter_and_gallop)
- Gallop: the diagonal pair splits to give four beats; about 40 to 48 km/h (25 to 30 mph) (search summary) — [Wikipedia, Horse gait](https://en.wikipedia.org/wiki/Horse_gait)
- In canter and gallop the first limb of each pair to land is the trailing limb and the second is the leading limb; horses normally lead on the same side in front and behind (read in full) — [Clayton and Hobbs 2019, PMC6826507](https://pmc.ncbi.nlm.nih.gov/articles/PMC6826507)
- Transverse gallop sequence: near hind, far hind, near fore, far fore; the horse lands on a hind limb, takes off from the opposite forelimb, and has its main flight with the limbs collected under the body (read in full) — [Bertram and Gutmann 2009, PMC2696142](https://pmc.ncbi.nlm.nih.gov/articles/PMC2696142)
- The withers move vertically through two cycles per walk stride (search summary) — [PMC9657284](https://pmc.ncbi.nlm.nih.gov/articles/PMC9657284)

Dog, cat, cheetah
- Dog walk: four-beat, right rear, right front, left rear, left front; the walk is the only dog gait where three feet can be on the ground together. The amble is a quickened walk used for short transitions. The pace is treated as abnormal in dogs. Trot: diagonal pairs with suspension. Dogs' canter and gallop are usually rotary (search summary) — [Wikipedia, Canine gait](https://en.wikipedia.org/wiki/Canine_gait); [University of Minnesota, Canine Gaits](https://vanat.ahc.umn.edu/gaits/)
- Typical cursorial gaits are walk, amble, trot, pace, canter, transverse gallop and rotary gallop; only carnivores typically use the rotary gallop, a four-beat double-suspension gait that is the fastest and most tiring (search summary) — [University of Minnesota, Rotary Gallop](https://vanat.ahc.umn.edu/gaits/rotGallop.html)
- Rotary gallop (cheetah): lands on a forelimb, then the opposite forelimb, then the far-side hind, then takes off from the near-side hind; "there are regularly two non-contact phases in each stride", a collected flight after the forelimbs and a longer extended flight after the hindlimbs. Hildebrand (1959) reported the collected flight lasts about three quarters as long as the extended flight (read in full) — [Bertram and Gutmann 2009, PMC2696142](https://pmc.ncbi.nlm.nih.gov/articles/PMC2696142)
- Dog gallop speeds: 4.8 m/s for a single-flight gallop, 8.6 m/s for a double-flight gallop, 9.3 to 9.9 m/s for rotary-galloping dogs, 14 to 19 m/s for greyhounds. Muybridge's plates show dogs using a stiff-backed horse-like gallop at modest speed and a cheetah-like gallop at high speed (read in full) — [Bertram and Gutmann 2009, PMC2696142](https://pmc.ncbi.nlm.nih.gov/articles/PMC2696142)

Rabbit, squirrel, deer
- Half-bound: hind limbs move together, forelimbs land one after the other. Jackrabbits use a stiff-backed, hindlimb-initiated half-bound at slower speeds; rabbits and hares use a flexed-back, cheetah-like half-bound in fast escape running. In the bound the hind limbs land nearly together and the forelimbs together or slightly apart (read in full) — [Bertram and Gutmann 2009, PMC2696142](https://pmc.ncbi.nlm.nih.gov/articles/PMC2696142)
- Pronk or stot: all four legs used together in a stiff-legged bounce, seen in gazelles and similar ruminants (search summary) — [Wikipedia, Stotting](https://en.wikipedia.org/wiki/Stotting)

Muybridge
- Muybridge's June 1878 Palo Alto series showed that a galloping horse has all four feet off the ground at once, and that this happens with the legs gathered beneath the body, not stretched out as in Géricault's 1821 "Derby at Epsom" (search summary) — [IEEE Spectrum, June 1878: Muybridge Photographs a Galloping Horse](https://spectrum.ieee.org/consumer-electronics/audiovideo/june-1878-muybridge-photographs-a-galloping-horse); [Cornell University Library exhibit](https://exhibits.library.cornell.edu/DawnsEarlyLight/feature/moving-pictures)

Animators' working rules
- Treat a quadruped walk as two offset bipedal walks, with hips and chest as two offset bouncing balls (attributed to Preston Blair 1948) (search summary) — [Game Developer, Animating Four-Legged Beasts](https://gamedeveloper.com/art/animating-four-legged-beasts); [AnimSchool blog](https://blog.animschool.edu/?p=1094)
- When a front leg is in the contact pose the back leg should be in the passing pose; the hind foot is followed by the front foot on the same side after a shorter gap than the gap between the two front feet (search summary) — [UAL Advanced and Experimental Animation blog on Williams' quadruped walk](https://advancedandexperimentalanimationunit.myblog.arts.ac.uk/2022/03/14/week-8-walk-and-run-animation-cycle/)
- Hips drive the walk and the head and shoulders steer; shoulders counter-rotate against the hips; the head bobs up when the hips are up and the shoulders down; head and tail trail as overlap; keep sway and bob subtle (search summary) — [Animation Mentor, How to animate a quadruped walk cycle](https://www.animationmentor.com/blog/tutorial-how-to-animate-a-quadruped-walk-cycle/page/43)

Footfall table for scripts (phase as fraction of the stride at which each foot lands; LH = left hind):

| Gait | LH | LF | RH | RF | Duty factor | Suspension | Source basis |
|---|---|---|---|---|---|---|---|
| Walk (ideal, lateral sequence) | 0.00 | 0.25 | 0.50 | 0.75 | above 0.5 | none | limb phase 0.25, order LH LF RH RF |
| Pace | 0.00 | about 0.00 | 0.50 | about 0.50 | variable | possible | limb phase near 0 |
| Trot | 0.00 | 0.50 | 0.50 | 0.00 | about 0.35 to 0.42 collected | 0 to 15 percent of stride | limb phase near 0.5 |
| Canter, left lead | RH first, then LH with RF together, then LF | | | | below 0.5 | one, after the lead foreleg | three beats |
| Transverse gallop, left lead | RH, LH, RF, LF | | | | low | one, gathered | horse |
| Rotary gallop | e.g. LH, RH, RF, LF (hind and fore leads on opposite sides) | | | | low | two: gathered and extended | dog, cat, cheetah |
| Half-bound | both hinds together, forefeet one after the other | | | | low | one or two | rabbit, hare |
| Pronk | all four together | | | | low | one | deer, gazelle |

### Inferences
- The table's phase numbers are derived from the cited limb-phase definitions and footfall orders; the cited sources give the walk as "ideally 0.25" and real walks drift toward lateral or diagonal couplets, so a small timing jitter (0.20 to 0.30) is still a walk.
- Two withers cycles per walk stride means the chest rises and falls once per front step. With the nuchal ligament doing over half the work of head motion at the walk, the horse's head and neck nod is a passive pendulum on that chest motion: two nods per stride at the walk. At trot the trunk is nearly level in pitch, so the head is steadier. At canter and gallop the body rocks once per stride, so the head nods once per stride.
- Speed changes should change the gait, not only the playback rate: by Froude scaling a small animal changes gait at a much lower absolute speed than a large one. Using the pony data (walk to trot about 2 m/s, trot to gallop 4 to 5 m/s) as an anchor and scaling by the square root of leg length gives a usable estimate for other sizes.
- The body-shape difference between the two gallops is the easiest thing to get wrong: horse back nearly straight with one tucked-up airborne moment; dog, cat and rabbit backs alternately arched (hind feet reaching past the forefeet) and fully stretched, with an airborne moment in each.

### Gaps
- The exact duty factor versus speed curves (Alexander; Hildebrand 1989) and the trot-to-gallop Froude number (usually quoted as 2 to 3) could not be confirmed from an opened source.
- Richard Williams' own quadruped pages and Rune Bennicke's or Felix Sputnik's notes were not retrievable; the "two people in a horse costume" framing could not be confirmed as Williams' wording.
- Head bob counts per stride at trot and canter for the horse were not found stated outright; the statements above are inference from the withers data.
- Cheetah and horse top speeds and stride lengths were not retrieved in this session.
- Frame counts per stride for 24 fps animation by species were not found in a citable source.

## 7. Birds

### Takeaway
A bird is a biped whose visible leg starts at the ankle: thigh and knee are inside the body feathers, the "backward knee" is the ankle, and it walks on its toes. The wing is an arm with a fused hand, powered from a keeled breastbone by a large downstroke muscle and a smaller upstroke muscle that works through a pulley at the shoulder.

### Cited Findings
- The knee points forward and is hidden within the feathers; the backward-pointing joint is the ankle between tibiotarsus and tarsometatarsus; the tarsometatarsus is fused distal tarsals plus metatarsals II to IV; most birds are digitigrade (search summary) — [Wikipedia, Bird feet and legs](https://en.wikipedia.org/wiki/Bird_feet_and_legs); [BBC Discover Wildlife, Do birds have knees?](https://www.discoverwildlife.com/animal-facts/birds/do-birds-knees)
- Wing skeleton: the humerus joins radius and ulna at the elbow; carpus and metacarpus form a wrist and hand with fused digits (search summary) — [Wikipedia, Bird anatomy](https://en.wikipedia.org/wiki/Bird_anatomy)
- The sternum carries a prominent keel for the flight muscles; flightless ratites lack it. The supracoracoideus tendon passes through the triosseal canal, formed by humerus, scapula and coracoid, to lift the wing (search summary) — [UC Museum of Paleontology, Aves: More on Morphology](https://ucmp.berkeley.edu/diapsids/birds/birdmm.html)
- The pectoralis powers the downstroke and is about 8 to 11 percent of body mass; the supracoracoideus lies beneath it, is about one fifth of its mass (about 2 percent of body mass), and elevates and supinates the wing on the upstroke (search summary; likely Biewener 2011) — [PMC3130450](https://pmc.ncbi.nlm.nih.gov/articles/PMC3130450)
- Forelimb build: large keel, strut-like coracoids, bowed ulna; flight feathers attach to the ulna and the hand bones and pass their loads to the skeleton (search summary) — [PLOS ONE figure, journal.pone.0153446](https://doi.org/10.1371/journal.pone.0153446.g001); [BMC Ecology and Evolution s12862-015-0303-7](https://bmcecolevol.biomedcentral.com/articles/10.1186/s12862-015-0303-7)
- A bird's skeleton is about 5 percent of body weight (search summary) — [Wikipedia, Bird anatomy](https://en.wikipedia.org/wiki/Bird_anatomy)
- Head bobbing while walking has a hold phase (head fixed relative to the surroundings while the body moves on) and a thrust phase (head thrown forward relative to the body), coordinated with footfalls in quail and many other birds (search summary) — [Frontiers in Zoology 2014 quail study, PMC3987125](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3987125/)
- In pigeons the hold phase tends to coincide with leg lift-off and the thrust starts just before a foot touches down; bobbing runs at about five to eight times a second in a walking pigeon (search summary) — [Live Science, Why do pigeons bob their heads?](https://www.livescience.com/why-pigeons-bob-heads.html)
- Rigify's bird metarig models the wing as three bones (`Wing`, `Wing.001`, `Wing.002`) and the leg as a four-bone paw chain (`thigh, shin, foot, toe`) with three front toes and a rear toe (read in full from the local Rigify source) — [Blender source, rigify/metarigs/Animals/bird.py](https://projects.blender.org/blender/blender/src/branch/main/scripts/addons_core/rigify/metarigs/Animals/bird.py)

### Inferences
- The bird leg is the same three-segment zig-zag as a dog's hind leg (thigh hidden, shin, long foot, toes), so one digitigrade leg routine can serve dogs' hind legs, birds and bipedal dinosaurs if the thigh length and how deep it is buried in the body are parameters.
- A three-bone wing (upper arm, forearm, hand) folds into a Z: elbow pointing back, wrist pointing forward, hand folded back along the forearm. Feathers should be parented to the forearm (secondaries) and hand (primaries), matching where they attach on the real bones.
- For a walk, key the bird's head in world space: hold it still while the body advances, then snap it forward once per step. Constant head velocity is what makes bird walks look wrong.
- A chicken or pigeon body should be modelled with the mass (keel and breast muscle) low and forward of the legs and the hip joint well back, with the knee near the front of the wing fold, so the visible leg emerges from under the body centre.

### Gaps
- The Z-fold of the wing, the alula, primary and secondary counts, and the wing-beat cycle (downstroke with wing extended, upstroke partly folded, wrist leading) were not found in an opened source; the fold description above is inference from the bone list.
- The 8 to 11 percent pectoralis figure conflicts with the 15 to 25 percent total flight muscle fraction often quoted for strong fliers; I could not confirm whether the review's figure is per side or which species it covers.
- No chicken-specific proportions (body length to height, leg length) and no perching mechanism source (toe-locking tendons) were retrieved.
- Whether there is exactly one head bob per step is not stated in the sources found.

## 8. Rigging practice for quadrupeds

### Takeaway
The standard quadruped rig is: a spine of 4 to 6 bones, a separate scapula/shoulder bone per side, front legs as a 4 or 5 bone "front paw" chain, hind legs as a three-segment "rear paw" chain whose thigh and foot stay roughly parallel, a 3 to 5 bone neck and head chain, and tail and ear chains for follow-through. Rigify ships exactly this in its horse, cat, wolf, bird and basic quadruped metarigs.

### Cited Findings

Rigify limb types (Blender manual, search summary)
- `limbs.paw` needs a chain of four or five connected bones: thigh, shin, paw, optional digit, toe — [Blender Manual, Rigify limbs](https://docs.blender.org/manual/en/latest/addons/rigify/rig_types/limbs.html)
- `limbs.front_paw` adds IK that limits how much the angle between the shin and paw bones (2nd and 3rd) changes as the IK control moves; `limbs.rear_paw` adds IK that tries to keep the thigh and paw bones (1st and 3rd) nearly parallel — [Blender Manual, Rigify limbs](https://docs.blender.org/manual/en/latest/addons/rigify/rig_types/limbs.html)
- Rest pose advice: the shin should not be parallel to the thigh or the paw, and every joint of the paw should have some bend — [Blender Manual, Rigify limbs](https://docs.blender.org/manual/en/latest/addons/rigify/rig_types/limbs.html)
- Rigify metarigs include Basic Human, Basic Quadruped, Human, Cat, Wolf, Horse, Shark and a Bird with wings, feathers, claws and beak; all the animal metarigs have a tail option in the spine — [Blender Manual 2.81, Rigify](https://docs.blender.org/manual/en/2.81/addons/rigging/rigify.html); [Blender 2.79 release notes, add-ons](https://developer.blender.org/docs/release_notes/2.79/add_ons/)

Rigify metarig bone chains (read in full from the Rigify source in the local bpy 5.3.1 install; upstream location linked)
- Horse, 70 bones: spine `spine.001` to `spine.006` (6 bones, `spines.basic_spine`); tail `tail.001` to `tail.005` (5, `spines.basic_tail`); neck `neck.001` to `neck.004` plus `head` (5-bone `spines.super_head`); per side `shoulder` (`basic.super_copy`, child of `spine.005`), then `upper_arm, forearm, forefoot, f_toe, f_hoof` (5-bone `limbs.front_paw`); `pelvis.L/R`, then `thigh, lower_leg, hind_foot, r_toe, r_hoof` (5-bone `limbs.rear_paw`); two-bone ears and jaw as `limbs.simple_tentacle`; six mane chains; helper bones `breast.L/R`, `chest`, `hip`, `abdomen` — [Blender source, rigify/metarigs/Animals/horse.py](https://projects.blender.org/blender/blender/src/branch/main/scripts/addons_core/rigify/metarigs/Animals/horse.py)
- Cat, 174 bones with face and digits: spine 4 bones; neck and head 3 bones (`spines.super_head`); tail 4 bones; per side `shoulder`, then `upper_arm, forearm, hand, f_toe` (4-bone `limbs.front_paw`); `thigh, shin, foot, r_toe` (4-bone `limbs.rear_paw`); four digits per paw under a `limbs.super_palm`; ears as 5-bone chains; `faces.super_face`; helpers `pelvis.L/R/C`, `belly.C`, `Breast.C` — [Blender source, rigify/metarigs/Animals/cat.py](https://projects.blender.org/blender/blender/src/branch/main/scripts/addons_core/rigify/metarigs/Animals/cat.py)
- Wolf, 190 bones: spine 5 bones; tail 4 bones; neck and head 3 bones; `shoulder`, then `front_thigh, front_shin, front_foot, front_toe` (`limbs.front_paw`); `thigh, shin, foot, toe` (`limbs.rear_paw`); four digits per paw; 5-bone ears; face — [Blender source, rigify/metarigs/Animals/wolf.py](https://projects.blender.org/blender/blender/src/branch/main/scripts/addons_core/rigify/metarigs/Animals/wolf.py)
- Basic quadruped, 34 bones: the wolf's core without digits or face (spine 5, tail 4, neck and head 3, shoulders, breast helpers, 4-bone front and rear paws) — [Blender source, rigify/metarigs/Basic/basic_quadruped.py](https://projects.blender.org/blender/blender/src/branch/main/scripts/addons_core/rigify/metarigs/Basic/basic_quadruped.py)
- Bird, 75 bones: spine 4, tail 3, neck 2 plus head, legs as plain `limbs.paw` (`thigh, shin, foot, toe`), wings as 3-bone `limbs.simple_tentacle`, wing, tail and neck feather copy bones, two-part beak — [Blender source, rigify/metarigs/Animals/bird.py](https://projects.blender.org/blender/blender/src/branch/main/scripts/addons_core/rigify/metarigs/Animals/bird.py)

Other tools and production practice (search summary)
- A digitigrade IK leg needs hip, knee and ankle all to rotate when the foot control moves, and a good hind-leg setup can switch between digitigrade and plantigrade modes — [Jonah Reinhart, Hindleg Design Process](https://www.jonah-reinhart.com/copy-of-hindleg-research)
- Community tip: treat the rear leg as if it were always on tiptoe, and one IK constraint may be enough (user opinion) — [Blender Artists, How to rig the hind leg of a quadruped with IK](https://blenderartists.org/t/how-to-rig-the-hind-leg-of-a-quadruped-with-ik/1596702)
- Production quadruped rigs use a scapula auto-aim, auto-rotate with limb lock, and spline IK under FK so shoulders and hips can be animated independently — [The Gnomon Workshop, Creating a Quadruped Rig for Production](https://www.thegnomonworkshop.com/workshops/creating-a-quadruped-rig-for-production); [Udemy/3dmotive, Rig a Complex Quadruped in Maya](https://www.udemy.com/course/3dmotive-learn-to-rig-a-complex-quadruped-in-maya/)
- The scapula moves independently of the ribcage, and the thigh to pelvis and shoulder to neck areas need extra care in skinning to avoid volume loss — [Quadruped Character Creation and Rigging Pipeline](https://salivity.github.io/game-development/article/quadruped-character-creation-and-rigging-pipeline)
- Unreal Engine: Modular Control Rig builds rigs from spine, arm and leg modules; quadruped modules arrived in the beta, and an Animal Hindleg module in 5.5; users report no tail socket on the Animal Spine module and hind-leg twisting — [Epic, Modular Control Rigs in Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/modular-control-rigs-in-unreal-engine); [Unreal forum thread](https://forums.unrealengine.com/t/rear-legs-twist-when-character-is-moved/2763134)
- In a four-legged rig the spine's position between the legs depends on all four feet, so it needs correction chains — [Brycetown, Deep Dive: Rigging and animating a quadruped](https://brycetown.substack.com/p/deep-dive-rigging-and-animating)
- Anatomy must follow the design: a stylised cartoon dog can be bipedal and plantigrade and must then be rigged that way — [School of Motion, Quadruped Anatomy for Animators](https://schoolofmotion.com/blog/how-to-rig-quadrupeds-animation)

### Inferences
- Minimum deform skeleton for a scripted quadruped, taken from the Rigify basic quadruped: root; spine 5; neck 2 plus head; tail 4; per front leg scapula, upper arm, forearm, paw (metacarpus), toe; per hind leg thigh, shin, foot (metatarsus), toe. That is 34 bones with helpers, 30 without. Add a hoof bone for ungulates (Rigify's horse uses five-bone legs) and ear chains of 2 to 5 bones.
- Rigify's rear-paw behaviour (thigh and foot kept nearly parallel) is the simplest believable rule for a scripted hind leg without IK: when the leg folds, rotate thigh and metatarsus by the same amount and the shin by the opposite amount, so the leg folds like a Z.
- Rigify's front-paw behaviour (limit the change in the forearm to paw angle) matches the anatomy: the carpus stays nearly straight under load and folds only in the swing phase.
- Weight-painting risk areas implied by the anatomy and sources: (1) the shoulder, where skin must slide over the ribs; (2) the elbow, which lies against the chest wall, so chest vertices must not follow the elbow; (3) the flank fold or skin web between stifle and belly, which should stretch as a sheet, not collapse; (4) the neck base, where a deep neck joins a narrow chest; (5) the tail root and the hip, where volume is lost.

### Gaps
- docs.blender.org could not be opened, so the Rigify manual statements are from search summaries; the bone chains are from source and are solid.
- No Weta, ILM, GDC or SIGGRAPH creature-rig talk, and no CGDive or P2design tutorial, was opened; "auto-scapula" formulas (what fraction of upper-arm rotation the scapula takes) were not found.
- Spine control counts for production rigs (commonly hips, chest and a mid control) were not confirmed from a source.
- A 2026 comparison page claimed Rigify has no bird template, which is wrong for the 5.3.1 source I read (`metarigs/Animals/bird.py` exists) — [afk.ai](https://afk.ai/best-auto-riggers-for-animals)

## 9. Anthropomorphic, cartoon and mascot animals

### Takeaway
Bipedal animal characters are human rigs with species markers added; the design decision that most affects rigging is whether the legs are plantigrade (human-like, the common cartoon choice) or digitigrade. What keeps the species readable is head shape, ears, tail, relative size and a few movement habits, not accurate limb anatomy.

### Cited Findings
- A common convention is to draw digitigrade or even unguligrade animals with a flat, human-style plantigrade foot (search summary) — [TV Tropes, Humanlike Foot Anatomy](https://tvtropes.org/pmwiki/pmwiki.php/Main/HumanlikeFootAnatomy)
- Animation guidance: adapt the anatomy to the design; a stylised cartoon dog can be bipedal and plantigrade and must be rigged that way (search summary) — [School of Motion, Quadruped Anatomy for Animators](https://schoolofmotion.com/blog/how-to-rig-quadrupeds-animation)
- Digitigrade legs on anthro characters are widely taught in community tutorials and are noted as hard to draw for artists unfamiliar with the structure (search summary) — [Twokinds, Digitigrade Legs Guide](https://www.deviantart.com/twokinds/art/Tkturials-Digitigrade-Legs-Guide-439423997)
- An anthro anatomy blog argues digitigrade and unguligrade legs store elastic energy in four-legged walking and are less efficient on two legs (search summary; blog) — [Anthro Anatomica](https://anthroanatomica.blogspot.com/search/label/anatomy?m=0)
- Zootopia (Disney, 2016): the team kept realistic size differences between species (about 95 of the smallest character stacked equals the tallest), assumed all species had evolved to be bipedal, and required quadrupeds to adapt to bipedal movement "without losing their distinctive animalness"; animators put how a real cheetah runs into Clawhauser; short-legged species wear shorts because their legs are too short for trousers (search summary) — [SIGGRAPH blog, The Making of Zootopia](https://blog.siggraph.org/2017/02/the-making-of-zootopia.html/); [AllEars, Zootopia press day part 3](https://allears.net/blogs/lauragilbreath/2016/01/zootopia_press_day_part_3.html)
- Character design supervisor Cory Loftis: it is strong personality, not the design alone, that makes Disney animal characters memorable (search summary) — [ACMI, Disney Zootopia: illustrating humanity through animals](https://www.acmi.net.au/stories-and-ideas/disney-zootopia-illustrating-humanity-through-animals/)
- For cats, likeness sits in the spacing of ears, eyes, nose and mouth, and the "cute" default (big eyes, small ears) removes the species look (search summary) — [Creative Bloq, How to draw a cat](https://creativebloq.com/how-to/draw-a-cat)

### Inferences
- For chibi or mascot characters such as a fox or a panda, a plantigrade human leg rig is the conventional and defensible choice; the species should then be carried by: ear shape and position (tall triangular and wide-set for the fox, small round and set on the upper corners of the head for the panda), muzzle length (short wedge for the fox, very short broad muzzle for the panda), tail (long, more than half body length and thick for the fox per the measurements in section 4; a short stub for the panda), markings, and hand treatment (mitten paws with pads).
- Ears and tail are the secondary-motion chains that sell "animal": both attach where the real ones do (ears on the skull, tail as the continuation of the spine at the top of the pelvis, not from the lower back or buttocks) and should lag the head and hips.
- If digitigrade legs are used on a biped, they need the three-segment hind-leg rig from section 8 and a centre of mass placed over the toes; mixing a digitigrade silhouette with a two-bone human leg rig produces a knee that bends the wrong way.
- Even on a flat-footed mascot, borrowing one real movement habit per species (the fox's light trot timing, the panda's rolling plantigrade waddle with inward-turned front paws) does more for recognition than limb accuracy, in line with the Zootopia approach.

### Gaps
- I found no authoritative source giving muzzle-length ratios, eye placement rules or ear proportions for anthropomorphic characters; the specifics above are inference.
- The statement that pandas walk pigeon-toed with a rolling gait is from general knowledge, not from a source opened here.
- No source on mascot costume or chibi animal proportion systems was retrieved.

## 10. Common mistakes when modelling or rigging animals by analogy with humans, with corrections

### Takeaway
Most errors come from reading the animal as a person on all fours: wrong joint identities, shoulders too wide and fixed, legs too straight, a spine that is either too stiff (cats, dogs) or too bendy (horses), and footfall patterns borrowed from the wrong gait.

### Cited Findings
1. Hind leg given a "backward knee". Correction: that joint is the hock (ankle); the real knee (stifle) is high by the flank and bends forward like a human's — [Line of Action](https://line-of-action.com/article/digitrade-animals-dont-have-backward-knees/)
2. Stifle and hock placed by guesswork. Correction: stifle near the flank, hock about midway down the leg, then long foot bones to the ground — [Art Mistakes](https://www.artmistakes.com/mistakes/pencil/animal-legs-drawn-from-memory-with-wrong-joints/)
3. Horse front "knee" treated as a knee. Correction: it is the carpus (wrist); it folds so the cannon and hoof swing back and up — [Berkeley morphology text](https://berkeley.pressbooks.pub/morphology/?p=65)
4. Bird leg bent backward at a "knee". Correction: the visible joint is the ankle; the knee is hidden in the body feathers and points forward — [Wikipedia, Bird feet and legs](https://en.wikipedia.org/wiki/Bird_feet_and_legs)
5. Legs as straight, thin posts. Correction: every joint shows an angle change; legs drawn too straight and too thin are a flagged error — [Skyrye Design deer guide](https://skyryedesign.com/art/drawing/deer-drawing/); and for rigs, no joint of a paw chain should be straight in the rest pose — [Blender Manual, Rigify limbs](https://docs.blender.org/manual/en/latest/addons/rigify/rig_types/limbs.html)
6. Front legs hung from wide, human-style shoulders with a collarbone. Correction: no functional clavicle; the scapulae lie on the sides of a narrow chest and the trunk hangs between them — [UMN, Equine Thorax and Scapula](https://vanat.ahc.umn.edu/run/plate3.html); [Carrier lab paper](https://carrier.biology.utah.edu/Dave's%20PDF/muscular%20sling.pdf)
7. Scapula static, leg swinging from the shoulder joint only. Correction: scapular rotation is the main driver of forelimb motion in dogs, and a pony's scapula swings about 23 to 28 degrees — [Andrada et al. 2017](https://agris.fao.org/search/en/records/65dff24c63b8185d9cb0352b); [pony fluoroscopy summary](https://madbarn.com/research/equine-upper-limb-kinematics-comparison-between-biplanar-high-speed-fluoroscopic-kinematography-and-optoelectronic-motion-capture-in-one-mini-shetland-pony/)
8. Shoulder skinned like a hinge. Correction: the shoulder must slide along the ribcage — [CG Channel quadruped rig tutorial](https://www.cgchannel.com/2024/06/tutorial-creating-a-quadruped-rig-for-production/)
9. Chest too shallow, elbow hanging below the chest line. Correction: chest depth is about half the height and the ribs reach the elbow — [UGA Extension](https://fieldreport.caes.uga.edu/publications/B1400/evaluating-horse-conformation/); [Kennel Club Dobermann standard](https://thekennelclub.org.uk/breed-standards/working/dobermann)
10. Hock at the same height as the carpus. Correction: the hock is higher, level with the chestnut a few inches above the horse's carpus — [UMN Extension, Conformation of the Horse](https://extension.umn.edu/horse-care-and-management/conformation-horse)
11. Back too long, topline longer than the underline. Correction: a horse is roughly square, back about one third of body length, topline shorter than underline — [UMN Extension](https://extension.umn.edu/horse-care-and-management/conformation-horse); [UGA Extension](https://fieldreport.caes.uga.edu/publications/B1400/evaluating-horse-conformation/)
12. Limbs too long or too short for the torso. Correction: check leg length against chest depth before detailing — [Draw Vancouver](https://drawvancouver.com/how-do-you-draw-animals-in-motion)
13. Horse neck as a straight tube from the top of the shoulders with the bones along the crest. Correction: the vertebrae form an S, deep and low, entering the chest at the base of the neck; the crest is muscle — [The Horse](https://thehorse.com/1121008/the-incredible-equine-neck-2/)
14. Cat or dog spine kept rigid in a run. Correction: the carnivore back flexes and extends strongly, with a gathered and an extended flight — [Bertram and Gutmann 2009](https://pmc.ncbi.nlm.nih.gov/articles/PMC2696142)
15. Horse back bent like a cheetah's. Correction: horse back motion is a few degrees (about 4 at walk to 9 at canter), mostly at the lumbosacral junction — [PubMed 38230834](https://www.pubmed.gov/38230834/); [Bertram and Gutmann 2009](https://pmc.ncbi.nlm.nih.gov/articles/PMC2696142)
16. Trot footfalls (diagonal pairs together) used for a walk. Correction: the walk is four separate beats in lateral sequence: left hind, left fore, right hind, right fore — [Wikipedia, Horse gait](https://en.wikipedia.org/wiki/Horse_gait)
17. Walk animated in diagonal sequence. Correction: lateral sequence is the normal mammal walk; diagonal sequence is a primate trait — [Lee and Harris 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC7805771)
18. Front and hind pairs moving in step or exactly opposite. Correction: when a front leg is at contact the hind leg is at passing (a quarter-cycle offset) — [UAL animation blog on Williams](https://advancedandexperimentalanimationunit.myblog.arts.ac.uk/2022/03/14/week-8-walk-and-run-animation-cycle/); [Clayton and Hobbs 2019](https://pmc.ncbi.nlm.nih.gov/articles/PMC6826507)
19. "Flying gallop" pose, all four legs stretched out in the air, for a horse. Correction: the horse is airborne with its legs gathered under the body — [IEEE Spectrum on Muybridge](https://spectrum.ieee.org/consumer-electronics/audiovideo/june-1878-muybridge-photographs-a-galloping-horse)
20. Horse gallop pattern used for a dog, cat or cheetah (or the reverse). Correction: horses use a transverse gallop with one suspension; carnivores use a rotary gallop with two — [UMN, Rotary Gallop](https://vanat.ahc.umn.edu/gaits/rotGallop.html); [Bertram and Gutmann 2009](https://pmc.ncbi.nlm.nih.gov/articles/PMC2696142)
21. Pace (both legs of one side together) as a dog's normal medium gait. Correction: pacing is treated as abnormal in dogs; they trot — [Wikipedia, Canine gait](https://en.wikipedia.org/wiki/Canine_gait)
22. Rabbit run animated as a gallop or walk. Correction: rabbits half-bound, hind feet together — [Lee and Harris 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC7805771); [Bertram and Gutmann 2009](https://pmc.ncbi.nlm.nih.gov/articles/PMC2696142)
23. Two-bone human IK on a digitigrade hind leg. Correction: hip, knee and ankle must all rotate; use a three-segment solution such as Rigify's rear paw, which keeps thigh and foot nearly parallel — [Jonah Reinhart](https://www.jonah-reinhart.com/copy-of-hindleg-research); [Blender Manual, Rigify limbs](https://docs.blender.org/manual/en/latest/addons/rigify/rig_types/limbs.html)
24. Human-style forearm twist on a dog or horse. Correction: pronation and supination are much more limited in domestic animals; only cats have much — [WikiVet, Forelimb](https://en.wikivet.net/Forelimb_-_Anatomy_&_Physiology)
25. One set of joint limits for every species or breed. Correction: ranges differ by breed; no universal table — [Frontiers in Veterinary Science 2019](https://www.frontiersin.org/articles/10.3389/fvets.2019.00424)
26. Bird head gliding at constant speed in a walk. Correction: hold then thrust, timed to the feet — [Frontiers in Zoology quail study](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3987125/)
27. Rabbit hind feet on tiptoe at rest. Correction: flat (plantigrade) at rest, on the toes only when running — [Clip Studio](https://www.clipstudio.net/how-to-draw/archives/175488)
28. Cat head built on the "cute" formula. Correction: mind the real spacing and size of ears, eyes and nose — [Creative Bloq](https://creativebloq.com/how-to/draw-a-cat)
29. Volume loss at thigh to pelvis and shoulder to neck. Correction: these areas need deliberate weighting or helper bones — [Quadruped rigging pipeline article](https://salivity.github.io/game-development/article/quadruped-character-creation-and-rigging-pipeline)
30. Real anatomy forced onto a stylised design, or the reverse. Correction: rig what the design shows; a plantigrade cartoon dog gets a plantigrade rig — [School of Motion](https://schoolofmotion.com/blog/how-to-rig-quadrupeds-animation)

### Inferences
- Further mistakes that follow from the cited anatomy but for which I found no source naming them as mistakes: upper and lower limb segments made the same length (digitigrade and unguligrade legs have a long third segment, and segment lengths differ between front and hind); tail attached below the spine line or from the back of the thighs (it continues the sacrum); front and hind legs of the same design (front is a column under a sliding scapula, hind is a folded spring from a fixed hip); eyes placed on the front of the face on a prey animal as on a human; paws or hooves too small to support the leg; muscles modelled on a horse's lower leg (none below carpus and hock); hips as wide as the ribcage on a dog or cat; the neck of a dog or cat emerging from the top of the back instead of from between the shoulder blades.
- A quick silhouette test for a script: in side view the front leg line should run scapula back-sloped, humerus forward-sloped, forearm vertical; the hind leg line thigh forward, shin back, metatarsus vertical. If any adjacent pair is collinear the leg will read as a post and the IK will be unstable.

### Gaps
- No single authoritative published list of quadruped modelling and rigging mistakes was found; this list is assembled from separate anatomy, veterinary, art and rigging sources.
- "Eyes placed like a human's" and "paws too small" have no citation here.
- Sprawling posture (lizard, crocodile, four-legged dinosaur) is thinly covered. What I could source: lizards, crocodiles and salamanders walk and trot like mammals in footfall terms — [Lee and Harris 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC7805771); archosaurs evolved a more erect posture and parasagittal gait early, and early dinosaurs were the first habitual striding bipeds — [Hutchinson 2006, C. R. Palevol (PDF)](https://www.rvc.ac.uk/Media/Default/Structure%20and%20Motion/Documents/JRHrep01.pdf); muscle action depends on limb posture more than on bone shape when a sprawling crocodile is compared with an erect sauropodomorph — [NSF-hosted study](https://par.nsf.gov/servlets/purl/10639942). Not sourced: that sprawlers hold humerus and femur out sideways with elbows and knees pointing outward, and bend the spine side to side with each step, while dinosaurs carried the limbs upright under the body; so a "dinosaur" should not be given a lizard sprawl. Proportions for sprawlers were not found.
- Hosts that would need allowing for a fuller pass: en.wikipedia.org, docs.blender.org, vanat.ahc.umn.edu, thieme-connect.de, pubmed.ncbi.nlm.nih.gov, www.gamedeveloper.com.
