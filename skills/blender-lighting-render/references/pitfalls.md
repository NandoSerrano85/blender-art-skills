# Pitfalls: lighting and rendering

What goes wrong, why, and how to put it right. "Caught by" names the check in this skill's scripts that reports it; "eye" means only looking at a render will.

## Framing and lens

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| An empty picture | No visible mesh in the scene | Unhide the subject, or build it first | `shot_check.check` |
| The render fails for want of a camera | The scene has none | `studio.camera(objects)` adds one and frames the subject | `shot_check.check` |
| Only background in the picture | The subject is outside the frame | Reframe with `studio.camera(objects)` | `shot_check.check` |
| The subject is cut by an edge of the picture | The margin is too small or the lens too long | Raise `margin=` in `studio.camera` (1.1 to 1.3), unless the crop is meant | `shot_check.check` |
| A small subject in a mostly empty picture | It takes under a quarter of the frame | Move in: `studio.camera(objects, margin=1.2)` | `shot_check.check` |
| The picture shows the inside of the model, or one flat tone | The camera is inside the subject or too close: part of it is behind the camera | Reframe with `studio.camera` | `shot_check.check` |
| Part of the subject is sliced away | The camera's clip start and end do not span the subject | Set clip start and end round the subject (`studio.camera` does) | `shot_check.check` |
| Things near the edge look stretched | A lens shorter than 20 mm | 50 to 85 mm for objects and people, 24 to 35 for rooms | `shot_check.check` |
| A round subject sits a few percent off centre | `studio.camera` frames by the boxes round the objects, not by their surface | Nudge it with `thirds=`; `shot_check.frame` gives the exact position | eye |

## Focus

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The subject is blurred | The focus distance lies in front of or behind it | `studio.camera(objects, fstop=4, focus=obj)` focuses on the subject | `shot_check.check` |
| The scene looks like a miniature | An f-number under 1, wider than real lenses | f/2 to f/8: f/2.8 to f/5.6 for a tabletop, f/8 for a portrait at one metre | `shot_check.check` |
| Blur of the wrong size though the numbers look right | The camera object is scaled, so focus distance is measured wrong | Set the camera's scale to 1 | `shot_check.check` |

## Light strength and units

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A black or nearly black render | No lamp, no bright world, no glowing material, or something shuts every lamp in. The check follows straight lines and does not measure brightness | Start with `studio.three_point(objects)` or `studio.softbox(objects)`; render small and look | `shot_check.check` |
| The picture is burnt white | A sun given a lamp's number: sun strength is in watts per square metre, and 2 to 6 is daylight | `studio.sun(azimuth, elevation, strength=3)` | `shot_check.check` |
| A lamp adds nothing you can see | Lamps are in watts and need tens to thousands, growing with the square of the distance | `studio.area` works the watts out from the distance: strength 1 is a normal key | `shot_check.check` |
| A light does nothing at all | Its strength is 0 | Give it a strength, or delete it | `shot_check.check` |
| An area light is too bright or too dim after resizing | It was enlarged by object scale, so strength and size no longer match | Set its scale to 1 and change its size value | `shot_check.check` |
| Every shadow is pale and washed out | The world shines with strength over 3 and drowns the lamps | Keep the world under 1 when lamps do the work: `studio.world(strength=0.4)` | `shot_check.check` |
| The picture only looks right with exposure beyond 3 stops | The lights have the wrong strength | Fix the lights, then bring exposure back near 0 | `shot_check.check` |

## Shadows and what blocks light

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A black render from `moonlight` or `golden_hour` with a `sweep` | Their sun stands behind the subject, and the wall of the backdrop blocks it | Leave the backdrop out for outdoor light | `shot_check.check` |
| One light is missing from the picture | A wall or another object shades the whole subject from it | Move the light to the open side | `shot_check.check` |
| Razor sharp shadows | A point or spot light of size 0, which no real lamp has | Give it a radius: the larger the light, the softer the shadow | `shot_check.check` |
| Several shadows from one object, a staged look | More than six lights cast shadows | Three lights are enough for most subjects | `shot_check.check` |

## Render settings and noise

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A grainy picture | Fewer than 512 samples and no denoiser | Turn denoising on (`studio.settings` does) | `shot_check.check` |
| Detail turned to smears and blotches | Fewer than 16 samples: too few even for the denoiser | Use at least 24; for blotches double the samples or enlarge the light | `shot_check.check` |
| The final picture is rough | Fewer than 128 samples is a preview setting (reported with `final=True`) | `studio.settings('final')` | `shot_check.check` |
| The final picture is smaller than asked | The render size is under 100 %: draft is 50, preview 60 (reported with `final=True`) | `studio.settings('final')`, or `percent=100` in `studio.render` | `shot_check.check` |
| Single bright dots (fireflies) | A small bright light seen in reflections | Enlarge the light, or lower `sample_clamp_indirect` (`studio.settings` sets 6) | eye |
| An Eevee render ends the whole program, with no Python error | Eevee needs a graphics context and there is none (no window, no graphics card) | Use Cycles, or on Linux a software driver such as Mesa lavapipe | eye |

## Colour management, file output and finishing

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A transparent background saves as black | The film is transparent but the file keeps no alpha | `studio.settings(transparent=True)` sets the colour mode to RGBA | `shot_check.check` |
| The transparent background is lost in a JPEG | JPEG cannot store transparency | Save PNG or WebP | `shot_check.check` |
| Colours shift | Gamma is not 1 | Leave gamma at 1; change contrast with `contrast=` in `studio.settings` | `shot_check.check` |
| Palette colours come out greyer: `#e2574c` rendered as `#c86152` | AgX fades strong colours toward white, as film does | `studio.settings(look='Standard')` for logos and flat work; under AgX choose richer materials | eye |

## Version traps (what scripts written for Blender 4 and older get wrong on Blender 5)

| An older tutorial says | Now |
|---|---|
| `scene.render.engine = 'BLENDER_EEVEE_NEXT'` | The name on 4.2 to 4.5 only, and an error on Blender 5, where it is `BLENDER_EEVEE` again: `studio.eevee()` returns it |
| Turn on Bloom, Ambient Occlusion or Screen Space Reflections in Eevee (`eevee.use_bloom`, `use_gtao`, `use_ssr`) | Not there on 5.3: `studio.settings(engine='EEVEE')` turns on ray tracing, and `finish.apply(glow=...)` adds the glow |
| `scene.node_tree` for compositor nodes | Gone on 5.3: the compositor is a node group at `scene.compositing_node_group`; `finish.apply` works on the saved file and needs neither |
| `world.use_nodes = True`, `material.use_nodes = True` | On 5.3 a new world or material already has nodes, and setting this warns that it leaves in 6.0: set it only when it reads False |
| `cycles.feature_set = 'EXPERIMENTAL'` for adaptive subdivision | Gone on 5.3: set `use_adaptive_subdivision` on the Subdivision modifier |
| Set the Principled input `Emission` to make a thing glow | The input is `Emission Color`, and `Emission Strength` starts at 0: nothing glows until it is raised |
| Soft Shadows and Contact Shadows in the Eevee settings | Gone: shadows are switched per light with `use_shadow`, and their softness is the size of the light |
| A compositor tree that ends in a Composite node; `glare.glare_type = 'FOG_GLOW'` | The node group ends in a Group Output, and the kind of glare is a menu input named Type |
| Nishita sky (`sky_type = 'NISHITA'`) | Refused: the Sky Texture kinds are `SINGLE_SCATTERING`, `MULTIPLE_SCATTERING` (the default), `PREETHAM` and `HOSEK_WILKIE` |
| Filmic as the look of every render | AgX is the default view; Filmic, Standard, Khronos PBR Neutral and ACES are still there to choose. The two are close: on one test scene (Cycles, one area light) AgX came out 4 % darker in the mean and 5 % lower in the highlights than Filmic, so look at a render before changing a light that was tuned under Filmic |
| Volumetric Lighting and Volumetric Shadows ticked in Eevee | `volumetric_samples` and `volumetric_tile_size` remain; `use_volumetric_shadows` is off by default |
| `image_settings.file_format = 'FFMPEG'` to render a video | Refused until `image_settings.media_type = 'VIDEO'` is set first. AVIF pictures exist from 5.1 only |
