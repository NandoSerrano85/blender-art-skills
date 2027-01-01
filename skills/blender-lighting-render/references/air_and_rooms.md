# Air, lamps in the picture, rooms

The scripts are `air.py` and `rooms.py`. Order: light, camera, then air. A new light set-up takes the air away, because its colour comes from the sky; lamps of `rooms.practical` stay and move with their mesh. `rooms.dusk` keeps fog and mist and darkens them with the sky; shafts have to be called again.

## Air

- **Set fog by distance, not by density.** `air.fog(objs, visibility=300)`: things are just lost at 300 m. Fog is under 1000 m, haze 2000 to 5000. A metre is a unit of Blender: a scene drawn in centimetres needs 100 times the number. `clear=.8` instead keeps 80 % of the contrast of the subject, whatever the size of the scene; `.4` is moody, under `.2` it drowns.
- `height=4` lets it lie low. Haze, from 1000 m on, lies low by itself, so that the sky keeps its blue; `height=0` lets it reach up. Low fog seen from above keeps up to .07 more of the contrast in Eevee than in Cycles. It is the dear one: about five times the render time of no fog in Cycles, where even fog takes twice. A camera that moves needs its keys before the fog is made.
- `patches=15` makes thin and thick places. It takes the colour of the sky at the horizon, so the edge of the ground disappears, and glows toward the sun when the camera looks that way. In a room lit by `rooms.windows` it takes the light of the room and ends at the walls.
- `air.mist(at, size, thick=.6)` is one bank: before a row of hills, over a pond, across a path. Three thin ones at different depths say more than one thick fog.
- `air.shafts(room)` needs an opening that cuts the light, a dark wall behind the beam, and a camera that looks toward the light. `strength=.4` is a hint. In Eevee the beam is weaker, most of all in Blender 5.0 and 5.1: raise it by eye.
- **Fog from this module takes no light from the scene.** Fog made of a Volume Scatter does, in Cycles: a sun at 25 degrees through a box 700 m wide left an eighth of the light on the ground, while Eevee left it all.

## Lamps that are seen

- `rooms.practical(bulb, 'bulb', [table])`. Kinds: bulb, candle, fire, tube, neon, screen. A bulb of 5 cm that keeps its colour gives a fiftieth of the light it should, and nothing in Eevee, so a lamp in it does the work.
- `shown=` is how bright the thing itself looks: 1 to 4 keeps the colour, from 8 on it is white. `strength=` is the light it gives. Turn the first down and the second up, never the other way.
- A sign or a tube close to a wall burns the wall out before it lights the room: `strength=.2`, and let another lamp do the room.
- `shade=` a lampshade glows dimly and sends the light up and down. A picture on a screen glows as it is.
- `rooms.flicker` and `rooms.dusk` go together in either order: the lamp waits for the evening, then wavers. Keys of your own on a lamp stay, and it wavers on top of them.
- `rooms.dusk` has one exposure for the whole shot. From a high sun its steps lie close together under 10 degrees, where the light changes fast. Lamps of `studio` that you pass in `lamps=` stay from then on. `studio.daylight` at several heights of the sun does not: it brings each to the same level, which is right for a still and flares in a film.
- One lamp in the picture is seldom enough: a weak cool fill (`studio.world(strength=.05)`) keeps the rest of the room readable.

## Rooms

- `rooms.windows(panes, [subject], sun=(75, 32))` lights by all openings together, so the level stays whatever their number. The view outside is 2 stops brighter than a white card; `outside=3` for a hotter window, `studio.sky_override(picture)` after it for a real view.
- A pane of clear glass is hidden from the camera, or the window shows black. Glass that should be seen, with a tint or streaks, needs a second pane that you do not pass.
- In Eevee since Blender 5.2 a room has some two thirds of the light it has in Cycles, and less in the corners: `windows(..., fill=.15)` there. In 5.0 and 5.1, and in Cycles, leave it at 0. A second room: `add=True`; sun, view and fill are shared.
- Walls of grey .5 to .8: white ones at 1 never let the light die, dark ones eat it.
- Dusk indoors: a dim cool `windows(..., strength=.2)`, then warm lamps with `practical`.

## What goes wrong

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The subject is gone, or only a ghost | Too much air between it and the camera: under 5 % of its contrast is a must fix, under 20 % a should fix, and so is a bank that hides 40 % of it | `air.fog(objs, clear=.8)` | `shot_check.check` |
| Black, with a sun and air in the world | A world has no end, so no sunlight gets through it, in either engine | A box of air: `air.fog` | `shot_check.check` |
| Foggy scene dark in Cycles, bright in Eevee | Scattering air takes the light away on its way in | `air.fog` | `shot_check.check` |
| Fog in Eevee stops at a distance, or is missing near the camera | The volume range ends before the subject, or begins too late for a camera that came nearer | Call `air.fog` again once the camera has its keys | `shot_check.check` |
| Haze on the ground, a bare sky in Cycles | The air goes on past the clip end of the camera | `air.fog` raises the clip end; do so after a new camera | `shot_check.check` |
| A lamp that does nothing, inside a bulb or a wall | The mesh round it stops all its light | `rooms.past(lamp, [bulb])`, or `rooms.practical` | `shot_check.check` |
| A bulb or screen looks lit and lights nothing | What glows that little gives next to no light | `rooms.practical` | `shot_check.check` |
| A neon sign or flame is flat white | It glows with more than 10 | `shown=2.5` and more `strength` | `shot_check.check` |
| The window is black | The eye looks through glass into a world that gives no light | Pass the pane to `rooms.windows` | eye |
| A foggy room is a white-out | The fog has the colour of the view outside | `air.fog` after `rooms.windows`, no colour of your own | `shot_check.check` |
| Nothing is said about thick fog | A pattern sets its density, which cannot be worked out: a note says so | `air.fog(patches=...)` | `shot_check.check` |
| A strobe | More than three flashes in a second, of a lamp or of something that glows, by strength, colour or hiding, can set off a seizure | `rooms.flicker` keeps under it | `shot_check.check` |
| Two lamps where one was meant | A mesh that glows and a lamp in it both light, in Cycles | `rooms.practical` takes the light of the mesh away | eye |
| Speckled mist in Cycles | Patchy air with the default random steps | `air` sets `volume_biased`: a tenth of the grain in a quarter of the time | eye |
| No beam in Eevee | Shadows in air are off by default | `air.shafts` switches them on | eye |
| Dots of light along the corners of a room in Eevee | Walls that only touch leave a gap | Let walls overlap, or give them thickness | eye |
| Beams everywhere, a grey room | The whole room is in the sun, or the wall behind is bright | A smaller opening, `strength=.5` | eye |
| Corners of a room too dark | Four diffuse bounces, the default, leave out 8 % there | `rooms.windows` sets 8 | eye |
