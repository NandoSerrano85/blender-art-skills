# Blender Art Skills

Seven skills that help an AI agent make professional 3D and cel-shaded art in Blender. They work with any agent that can read files and run Python in Blender: from a terminal, through `pip install bpy`, or through a Blender MCP.

![A realistic still life, a cel-shaded windmill on a floating island and a cel-shaded character portrait](examples/images/made-with-the-skills.jpg)

Everything in these pictures was modelled, textured, lit and rendered by the scripts in this repository. No downloaded models or textures.

| Windmill, drawn on twos | Jelly hop, with ears that arrive late |
|---|---|
| ![Windmill with turning sails](examples/images/windmill-loop.webp) | ![Hopping jelly with floppy ears](examples/images/jelly-hop.webp) |

## The skills

| Skill | What it does |
|---|---|
| [blender-art-director](skills/blender-art-director/SKILL.md) | Start here: plan, choose the right skill, review each render |
| [blender-modeling](skills/blender-modeling/SKILL.md) | Props, food, buildings, plants, sets |
| [blender-character-modeling](skills/blender-character-modeling/SKILL.md) | Heads, drawn faces, hair, bodies, clothes |
| [blender-textures](skills/blender-textures/SKILL.md) | 19 materials, texture sites and their licences, unwrapping, baking |
| [blender-lighting-render](skills/blender-lighting-render/SKILL.md) | Light, camera, render settings, finishing |
| [blender-cel-shading](skills/blender-cel-shading/SKILL.md) | Anime and illustration look, ink lines, skies |
| [blender-character-animation](skills/blender-character-animation/SKILL.md) | Rigs, weights, movement, loops, export |

Each folder stands alone, so you can take one or all.

## Install

**Claude Code**

```bash
git clone https://github.com/NandoSerrano85/blender-art-skills.git
mkdir -p ~/.claude/skills && cp -r blender-art-skills/skills/* ~/.claude/skills/
```

**Claude apps:** run `python tools/package.py`, then add the `.skill` files from `dist/`.

**Any other agent:** put `skills/` where the agent can read it and tell it to read `blender-art-director/SKILL.md` first.

## Try it

```bash
pip install bpy pillow        # or: blender -b -P examples/portrait.py -- portrait.png 60
                              # (the two loops also need Pillow, to join their frames)
python examples/portrait.py portrait.png 60
python examples/windmill.py windmill.png 60
PCT=40 SPP=24 python examples/still_life.py preview still.png
python examples/jelly_hop.py jelly.webp 60
```

`python tests/smoke_test.py` runs the main tools of every skill. It passes on Blender 4.5 LTS and 5.3; 4.2 and later should work.

## Good to know

- Bodies come out as a clean base with mitten hands. Realistic faces need sculpting on top.
- `fetch_textures.py` downloads from Poly Haven and ambientCG. It has been tested against a stand-in server that copies their formats, not yet against the live sites.
- Texture sites and courses are listed with their terms in [sources.md](skills/blender-textures/references/sources.md) and [learning.md](skills/blender-art-director/references/learning.md). None of their files or text are included here.

MIT licence.
