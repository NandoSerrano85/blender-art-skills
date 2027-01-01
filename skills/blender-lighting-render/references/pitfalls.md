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
| The walls of a building lean toward each other | The camera is tilted up or down | `studio.camera(house, eye_height=1.6)` holds it level and shifts the lens. Leave the tilt when it is the point | `shot_check.check` |
| Walls slide while the camera moves | `keep_verticals` frames by shifting the lens, and the shift changes from place to place | Use it for stills; for a moving shot set the shift once and keep it | eye |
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
| Fog, a visible lamp, a room or a flicker goes wrong | See the table in `references/air_and_rooms.md` | There | `shot_check.check` |
| Several shadows from one object, a staged look | More than six lights cast shadows | Three lights are enough for most subjects | `shot_check.check` |
| Dappled shade from `blocker` misses the subject, or covers its face | The holes fall where the noise puts them | Another `seed=`, `spare=1` to keep the middle in light, `cover=` for less shade | eye |

## Faces and portrait light

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Rembrandt light without the triangle, or loop that turned into it | The shadow of the nose does not meet the shadow of the cheek (or does). It depends on the nose and on which way the head looks, not on degrees alone | `studio.portrait(head, 'rembrandt')`; `shot_check.pattern` names what is there, with angles | `shot_check.portrait` |
| The triangle does not come at the usual angles | The nose stands out under a tenth of the width of the face, as on illustrated heads (an adult: about 18 %) | Turn the key a few degrees either way; if that does not do it, take loop, butterfly or split | `shot_check.portrait` |
| The pattern is set right and cannot be seen | The fill or the world gives the shadows more than half of what the lit side gets | Fill at most half of the key, world near 0.05 | `shot_check.portrait` |
| A face as in a horror film | The key stands below the eyes | Raise it, unless that is the story | `shot_check.portrait` |
| A big nose and small ears on a head that measures right | The camera is too near. The distance does it, not the lens | `studio.camera(head, lens='face')`, about 1.5 m from an adult | `shot_check.portrait` |
| A dark face, perhaps with a lit edge | No lamp reaches it: something stands in the way, the lamp points away or is linked to other things, or none is there | The check names what is in the way; else `studio.portrait(head)` | `shot_check.portrait` |
| Light through glass, a visor or a window goes out in Eevee | There glass throws the shadow of a wall; in Cycles it lets about half of the light pass | `visible_shadow` off on the glass, or Cycles | `shot_check.portrait` |
| "Too little of this face can be seen" | A mask, hair or a board covers it, or the face looks elsewhere | Pass the head without it, or `front=` | `shot_check.portrait` |
| The render has a shadow, or a wall, that the check did not mention | Something is hidden in the viewport only and still renders | Show it and check again, or switch off its camera icon | `shot_check.check` |
| The key adds nothing and the face is lit by the fill | Something stands between the key and the face | Move one of them | `shot_check.portrait` |
| Nose and brow throw no shadow | The shadow of the key is switched off | Turn `use_shadow` on | `shot_check.portrait` |
| The pattern hardly shows on dark skin | It sends back little light, so the lit side comes out dark too. A rim does not change that | `studio.portrait(head, strength=4)`, or more exposure | `shot_check.portrait` |
| Dark skin melts into a dark backdrop | Nothing lights its outline | `studio.portrait(head, rim=.5)`, or a lighter `sky_override` | `shot_check.portrait` |
| The picture shows the back of the head | The camera counts its azimuth from -Y, and the head looks elsewhere | `azimuth=` to the side the face looks to | `shot_check.portrait` |
| The check cannot name the pattern | The light comes from the world or from something that glows, and it follows lamps only | Look at the shadow of the nose in a small render | `shot_check.portrait` |
| "More than a head" | A figure or a bust was passed, whose middle is not the face | `head=` its height from chin to crown, or the head alone | `studio.face` |
| The light comes from the wrong side of the head | The head was turned and the turn applied, or it was imported lying on its back, so its own axes no longer say where it looks | `front=` in `studio.portrait` (0 is toward -Y, 90 toward +X). A head on its back is refused with that advice | eye |

## Daylight and skies

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A sky texture burns the picture white | The model is as bright as the real sky, and thirty times brighter at noon than at sunset | `studio.daylight(objects, hour=16)` measures it and sets one level at every hour | eye |
| The sun of the sky texture is missing in Eevee | Its disc is for Cycles only | `studio.daylight` puts a sun lamp of the same strength and colour in its place | eye |
| A sunset without a sun | The camera looks elsewhere or the subject covers it | `studio.camera(objects, azimuth=0, margin=2.4, thirds=(-.18, 0), eye_height=1.6)`, for something small .4 of its height: the check works it out | `shot_check.check` |
| The sun is in the picture and cannot be seen | At the exposure of the day the sky round it burns out to the same white | `studio.sunset(objects)`, two stops darker, or lower `expose=` | eye |
| Night as bright as noon | A sky brought to one level at every hour | `studio.daylight` falls with the sun and refuses under -6 degrees: `studio.moonlight` | `studio.daylight` |
| Daylight on the shaded side differs between Eevee and Cycles | In Eevee the ground neither hides the sky nor throws sunlight back | Render in Cycles where that side matters: at sunset it is up to 2.5 times redder in Eevee | eye |
| An old lamp shines into the new light | Setting up a light removes only what `studio` made | Delete or hide the lamps that `studio.clear` names | `studio.clear` |
| Mountain air makes walls no bluer | Altitude makes the sky overhead bluer and leaves the horizon as it was, and the horizon is what lights an upright wall | `ozone=3` or more colours both | eye |

## Render settings and noise

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A grainy picture | Fewer than 512 samples and no denoiser | Turn denoising on (`studio.settings` does) | `shot_check.check` |
| Detail turned to smears and blotches | Fewer than 16 samples: too few even for the denoiser | Use at least 24; for blotches double the samples or enlarge the light | `shot_check.check` |
| The final picture is rough | Fewer than 128 samples is a preview setting (reported with `final=True`) | `studio.settings('final')` | `shot_check.check` |
| The final picture is smaller than asked | The render size is under 100 %: draft is 50, preview 60 (reported with `final=True`) | `studio.settings('final')`, or `percent=100` in `studio.render` | `shot_check.check` |
| Leaves, hair cards or what stands behind them render black or too dark | Light has to come in through them and out again: it takes twice as many transparent bounces as see-through surfaces lie behind one another | `studio.settings` sets 64 when there are alpha cards and leaves a higher number alone; call it after they are built. Where a picture sets the alpha the check says "may" | `shot_check.check` |
| Speckled shadows under hair in Eevee | A draft has 16 samples | `studio.settings('final', engine='EEVEE')` | eye |
| Shadows go black in Eevee and not in Cycles | Eevee drops lamps under a threshold of 0.01, and a weak fill is under it. At exactly 0 lamps shine through walls on 5.3 | `studio.settings` sets 0.00001 | `studio.settings` |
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
