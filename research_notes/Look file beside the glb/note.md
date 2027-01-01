# The look file: what was decided

Gate note for issue 39. The fields, the formula, the engine table and what is not carried are in [look-file.md](../../skills/blender-cel-shading/references/look-file.md), which is the text to go by. This note keeps the decisions behind it. The full first note is in this file's history.

## Settled after the review

1. Every material gets an entry, also PBR and flat ones, so that "nothing is missing" can be checked.
2. Names plus parts, no tag inside the `.glb`. A tool that renames both the material and its node breaks the link, and the validator says so.
3. `deep` and `fade` are carried, although the issue does not list them. Leaving them out would change the look.
4. The shading formula is part of the file's meaning.
5. The writer and the reader go in `look.py` (source in blender-cel-shading, a copy in blender-character-animation, as `leaving.py` is). The reader is plain Python. `toon.toon` does not need to change.
