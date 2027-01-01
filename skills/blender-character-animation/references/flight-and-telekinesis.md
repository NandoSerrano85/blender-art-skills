# Levitation, flight and telekinesis

Three ways to show a power that has no visible cause, taken on 31 December 2026 from videos chosen by likes, likes per view and comments, and looked at frame by frame or sampled. Times are to about a tenth of a second. Nothing from the videos is copied. Lines marked (own) are this skill's advice and were not seen in a video. There is no builder for these in this skill: key them with `motion.pose` and `motion.follow`.

**The one idea:** nothing pushes the character, so something else has to show the force. In levitation it is the hanging limbs, in flight the line of the body and the cloth, in telekinesis the caster's own weight.

## Levitation

- **Hang from the chest, not the feet.** Chest up, legs loose, one knee a little higher than the other, toes pointing down, arms a little away from the body as if for balance. Straight legs side by side look like a figure on a stand.
- **Going up:** the feet leave last. A short dip, then the chest rises and the legs trail.
- **Hovering (own):** rise and fall 2 to 4 % of the height over 2 to 3 seconds, with a slower sideways drift of another length, so that the two do not move together. A loop closes only when its length holds a whole number of both: 2 seconds up and down and 3 seconds of drift make a 6 second clip. The chest leads, the hips follow 3 to 5 frames later, the feet 3 to 5 after that. Then `follow` on hair and cloth with a low `hang`.
- **Coming down is a choice.** Gentle: toes first, then the knees take the weight. As an attack: in the game stepped through, the drop from hover to impact takes about half a second, against a much slower rise.
- **Shadow:** without one on the ground nobody can tell how high the character is.

## Flight without wings: magic and superheroes

This is the usual case for a hero, so it comes first. **The body flies itself, so the body is the whole performance:** one clear line in the air, and a clear change of shape between hanging, going and landing.

| Part | Time | What is seen |
|---|---|---|
| Gather on the ground | 0.3 s or longer | A deep crouch, arms drawn back, eyes already on the sky. In a film shot it is held for seconds |
| Leave | a few frames | Everything straightens at once, toes last. Fastest at the first moment, then slowing |
| Hover | loop | Upright, one knee higher, toes down, arms a little away. The chest is proud: a hero stands on air |
| Start | 0.4 s | A tuck with the knees up and the arms back, then the whole body snaps out into a line. The tuck is the wind-up |
| Fly | loop | Head up, one fist or both ahead, or both arms back. Legs together or one knee slightly bent |
| Turn | with the path | Lean: the body rolls into the turn, the trunk bends the same way, the legs swing out behind |
| Stop (own) | about 0.5 s | Chest up, legs swing under and ahead, arms out like a brake, then the hover |
| Land hard | 0.2 s down, 0.8 to 1 s held, 0.6 s up | One knee and one fist or hand on the ground, the other arm up behind. The held crouch is the point of it |

- **Fist forward:** bring it past the shoulder in front, as a punch goes. Swung straight from behind the back to overhead, the elbow whips round in two frames.
- **One timing, many styles.** The five in the reference below start and land together; the arms and the bent knee are what change. The arms say who the character is.
- **Steering is leaning.** Make four leans (left, right, up, down) of the flying loop and blend them by the turn. One well-made flight system seen here does exactly this.
- **Cloth and hair carry the speed,** since the body hardly moves. A long scarf or a cape is praised in the comments more than any pose.
- **A little turbulence.** Small shakes and corrections make it real. A perfectly smooth path looks like a model on a wire.
- **Pass close to the camera** once, and show a burst (a ring, a cone of mist) as the speed jumps.
- **How magic differs from strength.** A superhero pushes: straight lines, fists, sudden starts. A character carried by magic is *taken*: in the gravity-magic game sampled here she lifts first, limbs loose, then falls toward wherever she looks, turning over on the way. Mix the two on purpose: a trained mage flies like the hero, a beginner tumbles.
- **Where the magic shows (own):** around the hands and feet, brighter as speed rises, a ring on the ground at take-off and landing. Keep it out of the body's mesh.

## Telekinesis

Stepped through in a game whose heroine throws furniture:

| Beat | Time | What is seen |
|---|---|---|
| Reach | 0 to 0.7 s | The arm goes out toward the object. The object shakes and sheds dust before it moves |
| Pull | 0.7 to 1.6 s | It tears loose and flies in, turning as it comes |
| Hold | as long as wanted | It hangs beside the shoulder, still turning a little. She leans back against its weight |
| Throw | about 0.1 s | Trunk and arm whip forward together. The object leaves at full speed |
| Hit | about 0.4 s later | She is already back in her stance |

- **The caster carries the weight.** Lean away from a heavy object, brace the back foot, let the arm sink. A hand held out with no strain makes the object look like paper.
- **The object is late.** It starts after the hand and overshoots when the hand stops. Use `follow` or key it 3 to 6 frames behind (own).
- **Heavy things turn slowly, light things tumble.**
- **Lifting many things at once** starts near the caster and spreads outward, each with its own delay and height.
- **Two characters, one power.** An arrogant user barely moves: one finger, eyes only, a bored face. A desperate one uses the whole body. In the best-liked telekinesis animation here, the comments are about that contrast.
- **Lifting a person:** they rise by the chest, arms and legs hanging and kicking, not standing in the air (own).

In Blender, give the object its own bone or an empty that the clip moves. In a game, leave the object out of the character's clip: the game moves it, and the clip gives the ticks at which it is caught and released.

## Flight with wings

- **Four poses: up, halfway down, down, halfway up.** On the way down the wing is spread and flat. On the way up it folds and slips through the air.
- **The tip arrives late.** The root of the wing turns first and the feathers follow, bending up on the way down and down on the way up. `motion.follow` along the wing does this.
- **From the side the wing goes round, not up and down:** a slanted loop or a figure of eight.
- **The body moves against the wings:** up on the downstroke, down on the upstroke.
- **Small wings beat faster than large ones.** The best-liked clip here shows a child and an adult side by side, and a top comment is about exactly that.
- **Glides follow curves:** down and forward, then up and slower.

## Videos

| Video | Channel | Likes | Per view | Used for |
|---|---|---|---|---|
| ["invincible 3d Animation"](https://www.youtube.com/watch?v=P-9HOsBmdwg) | vyrent (a top comment credits Damien Sanchez) | 4.0K | 5.9 % | Superhero hover and flight, fist ahead (3D, sampled) |
| [Superman 2025, Flight (Blender)](https://www.youtube.com/watch?v=4e0ZAgaDxQE) | INKXO3D | 411 | 4.0 % | Kneeling start, burst, cape (3D, made in Blender, sampled) |
| [Superhero Flight Animations](https://www.youtube.com/watch?v=nmRzelo_HLc) | Indie-us Games | 1.8K | 2.8 % | **The best single reference:** five styles side by side of hover, start, fly, turn and land (3D, stepped) |
| [Kat Animation Comparison, Gravity Rush 1 and 2](https://www.youtube.com/watch?v=NFj5Ougjkw4) | Ziex Cee | 1.3K | 2.3 % | Flight by magic: loose, tumbling, a scarf that sells it (3D, sampled) |
| [Superhero Flight with GASP](https://www.youtube.com/watch?v=lhCjW4Ps5xM) | Haez | 399 | 2.0 % | Leaning in four directions, and the change from running to flying (3D, sampled) |
| [How to animate FLIGHT](https://www.youtube.com/watch?v=yRwpCkQzd4U) | Kuzillon | 9.3K | 9.2 % | Wings: the poses and the late tip (2D lesson) |
| [Flight Practice](https://www.youtube.com/watch?v=i2C6iGjM9ZU) | Hyperventilating | 100K | 9.2 % | Winged people, two sizes of wing (2D) |
| [Mage VS Psychic 2](https://www.youtube.com/watch?v=u726fCGpidE) | Grimazure | 21.2K | 6.7 % | Telekinesis as character (2D, sampled) |
| [Character Demo - "Wanderer"](https://www.youtube.com/watch?v=NHEE_-87mNE) | Genshin Impact | 363K | 4.5 % | A fighter who hovers in combat (3D, sampled) |
| [Levitation Animation Package Showcase](https://www.youtube.com/watch?v=G44WW_4GoeA) | Conor3D | 1.8K | 1.8 % | Hovering idle (3D) |
| [CONTROL - ALL Weapons and Powers Showcase](https://www.youtube.com/watch?v=4Kh5UWEawXg) | PC Gaming Videos | 1.3K | 1.6 % | Telekinesis timing, hover and slam (3D, stepped) |
| [Superman Flight Test](https://www.youtube.com/watch?v=d7M98F_HZJQ) | Mike Habjan | 7.0K | 0.2 % | Flight without wings (3D). Few likes per view, but its comments name what works |
