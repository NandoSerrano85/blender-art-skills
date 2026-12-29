# Courses and references

Read these at the source. They belong to their authors: link to them and learn from them, but do not copy their text, pictures or project files into a deliverable unless their licence allows it. Checked in December 2026.

| Source | Good for | Blender version | Terms |
|---|---|---|---|
| [Camp Blender, Oregon State University](https://web.engr.oregonstate.edu/~mjb/blender/) (Mike Bailey) | The whole program from zero, Blender 5.2; clear on modifiers, materials, 3D printing | 5.2 | CC BY-NC-ND 4.0: share unchanged, not commercially |
| [Blender Full Course, project files and notes](https://github.com/FurkanGozukara/Blender-Full-Tutorial-Lecture-2026-2027) (Furkan Gözükara) | 14 lectures on Blender 5.2, with saved scenes after each step and exact settings; strong on topology, UVs and baking, lighting, rigging, loops | 5.2 | No licence for the whole; read and link |
| [Sculpting the Blender Way, project files](https://github.com/PacktPublishing/Sculpting-the-Blender-Way) (Xury Greer, Packt) | Start and end files for heads, eyes, anime eyes, hair, cloth, retopology | 2.93 LTS; the publisher says 3.0 also works (January 2022) | The repository's files are MIT; the book is sold |
| [Character creation cheat sheet](https://codernunk.com/resources/Blender-Cheat-Sheet.pdf) (codernunk) | The order of work for a game-ready stylised character | Not stated | No terms given |
| [Let's make a character](https://avatavi.com/PDF/HowtoCreateAvatar_inBlender_EN.pdf) (AVATAVI) | A first simple character from front and side sketches to FBX | Not stated | No terms given |
| [3D modeling using Blender](https://lgm.fri.uni-lj.si/wp-content/uploads/2022/06/Blender-2022-eng.pdf) (Ciril Bohak, University of Ljubljana) | Lecture notes: curves, modifiers, UVs, light | Estimated: 3.x, from its date (2022) | No terms given; from 2022 |
| [Learning Blender, sample](https://ptgmedia.pearsoncmg.com/images/9780136411758/samplepages/9780136411758_Sample.pdf) (Oliver Villar, Pearson) | Contents and one free chapter; the book follows one character through the whole pipeline | 2.83 LTS and later (third edition, April 2021) | Copyrighted, sold |
| [Blender Secrets, 30-page sample](https://www.3dsecrets.com/freesample) (Jan van den Hemel) | Hundreds of short tips; the sample is sent by email | Estimated: varies from tip to tip | Copyrighted, sold |
| [SaTales free Blender guide](https://www.patreon.com/SaTales/posts/free-blender-121268527) (Sandra Kolar) | 30 or so small projects, Blender 5.0 | 5.0 | All rights reserved; not read for this skill |
| [Blender 3D: Noob to Pro](https://en.wikibooks.org/wiki/Blender_3D:_Noob_to_Pro) (Wikibooks) | Wide coverage, partly for old versions | Estimated: mixed, much of it older than 2.8 | CC BY-SA; not read for this skill |
| [Guilty Gear Xrd's art style](https://www.ggxrd.com/Motomura_Junya_GuiltyGearXrd.pdf) (Junya Motomura, Arc System Works) | How a studio makes 3D read as anime | None: made with Softimage and Unreal Engine 3 (talk of March 2015) | Conference slides |
| [Blender manual](https://docs.blender.org/manual/en/latest/) and [Python API](https://docs.blender.org/api/current/) | The final word on any setting | The current release; older manuals stay online by version number | CC BY-SA 4.0 |

The version is the one the source or its publisher states (looked up again on 29 December 2026 for the two books and the conference talk). "Estimated" marks a guess from the date or the kind of source, where none is stated or the source was not read; "Not stated" means it was read and names none.

## A source older than Blender 5

Most teaching material was made for Blender 2.8 to 4.x, and its craft still holds: proportion, topology, light, timing. Its menus and Python names often do not. Before following such a source, look the step up in the "Version traps" table of the skill it belongs to (`references/pitfalls.md`), which sets the old way beside the Blender 5 way. A script written from an old tutorial is caught twice: `tests/test_static.py` refuses any name no Blender 5 has, and `python tests/version_probe.py` prints what the Blender in use offers.

The video tutorials reviewed for this repository's road map, by the version each names in its title or shows on screen:

| Blender | Tutorials |
|---|---|
| Before 2.8 | The multiresolution bust (its interface is from before 2.8) |
| 2.8 to 2.9 | The architecture build (2.82), the farm animal playlist (2.91) |
| 3.x | The Kreuter character series (3.0), the Abbitt horse and cat |
| 4.x | The Enhanced Sight landscape course and the animal rig video (4.0), the second MakeHuman baby (4.1), "Realistic Fur From Scratch" (4.2) |
| 5.x | The low-poly deer, "A Simple Way to Sculpt Better Faces", the Nina Shaw environment, the MakeHuman baby made in 5.1 |

Any other source that does not say is treated as older than Blender 5.

Search results also offer full scans of books that are still on sale. Those are unauthorised copies, whatever site hosts them: use the publisher's sample or buy the book.
