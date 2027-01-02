# Pitfalls: particles

What goes wrong, why, and how to put it right. "Caught by" names the check in this skill's scripts that reports it; "eye" means only looking will. Numbers were measured on Blender 5.0.1 and 5.3.1.

## Particle systems and simulations

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The particles are not in the render at all | The render type of a new particle system is Halo, and neither engine draws it (0 lit pixels) | Render as an object or a collection | `particle_check.emitters` |
| A grey plane hangs in the picture | The emitter is drawn with its particles | `o.show_instancer_for_render = False` | `particle_check.emitters` |
| One large flake stands still somewhere | The object that is copied is in the scene and in view | `hide_render` on it; the copies stay | `particle_check.source_shows` |
| A frame rendered alone differs from the film | The system is worked out frame after frame, and a jump skips the frames between | Bake it (`bpy.ops.ptcache.bake_all(bake=True)`) | `particle_check.caches` |
| A change of the count has no effect, or an odd one | A bake, or a simulation zone's bake, stays after the change, and nothing says that it is old | Free it and bake again after every change | eye |
| The snow stops before the shot ends | The bake, the emission or the lifetime ends early | `frame_end`, `lifetime` and the bake beyond the shot | `particle_check.caches`, `particle_check.counts` |
| 500 asked, 160 to be seen | `count` is the number born over the whole span, not the number in the air | Count what is alive, or `particles.snow`, whose count is what is there | `particle_check.counts` |
| The film does not loop | A simulation never comes back to its first state | A formula of the frame: `loop=True` | eye |

## Looks

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Dust that looks like stars all over the room | Motes lit by the lamps of the scene show wherever any light falls | `particles.dust`: only motes that the beam's lamp reaches are shown | eye |
| Balls in the air instead of dust | Too large for their distance | Smaller, none near the lens, or focus blur | `particle_check.counts` |
| The snow vanishes | White before a white sky, snow field or wall | Something darker behind it, or a darker tint | `particle_check.made_out` |
| A few dots that read as dirt on the lens | Too few pieces | `amount=` | `particle_check.counts` |
| Long smears from top to bottom with motion blur | A piece that wraps from the floor to the top is drawn along the whole way (178 of 180 px in Eevee) | No size within a frame's fall of both ends, as `particles` does | eye |
| Rain streaks longer in Eevee than in Cycles with motion blur | Eevee draws motion blur about twice as long as the shutter says | Streaks made as shapes, motion blur off | eye |
| Drawn white pieces look grey | A view transform that is made for light, such as AgX | `sc.view_settings.view_transform = 'Standard'` | eye |

## Version traps

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| `settings.render_type` is never `'HALO'` in a script that worked before, or nothing shows | Blender 5 draws no halo, and it is still the default of a new particle system | `'OBJECT'` or `'COLLECTION'` | `particle_check.emitters` |

## Shot and files

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The camera moves out of the snow | The effect was built for another path or frame range | Call it again after the camera and the range are set | `particle_check.counts` |
| A hitch where the loop closes | The shot is not a whole number of loops | `loop=True`; the builder prints the nearest length that fits | `particle_check.counts` |
| A clean report, and nothing was looked at | Without a camera, or without particles, there is nothing to judge: the report is a note | Set the camera, then check | `particle_check.check` |
| Snow falls through a roof into the house | A formula knows nothing of the scene. `particles` casts a ray down for each piece | Keep `ground=` unset; the roof must be in a render | eye |
| No weather at all, or only a strip of it | Something large lies over the place, such as a shell round the scene | Read what the builder printed: it names the object | `particle_check.counts` |
| A house was moved and a dry patch stayed behind | What stood still when the effect was built is joined once | Call the effect again | `particle_check.shelters` |
| Fewer flakes when the camera looks down at near ground | The fall is equally thick in space, and the view holds less of it | `amount=` higher for that shot | eye |
| A frame takes a second | A mesh of a million faces that moves is joined anew for the rays | `ground=`, or a simple stand-in for the mesh | eye |
| Snow seen from a house or from behind a wall is counted and not seen | The box follows the camera, through walls too | Move the camera, or `area=` where a window looks | `particle_check.counts` |
| An empty .glb or .fbx, and no error | Instances and points of geometry nodes are written in no format; as real meshes .glb and .fbx hold one still pose | Rendered frames, or Realize Instances and USD or Alembic | `particle_check.exported` |
| Blender crashes while a script reads the instances | `depsgraph.object_instances` hands out values that die as the loop goes on | Copy at once: `tuple(i.matrix_world.translation)` | eye |
