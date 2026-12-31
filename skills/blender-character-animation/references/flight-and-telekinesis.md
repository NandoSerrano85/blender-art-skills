# Levitation, flight and telekinesis

Three ways to show a power that has no visible cause, taken on 31 December 2026 from videos chosen by likes, likes per view and comments, and looked at frame by frame or sampled. Times are to about a tenth of a second. Nothing from the videos is copied. Lines marked (own) are this skill's advice and were not seen in a video. There is no builder for these: key them with `motion.pose` and `motion.follow`.

**The one idea:** nothing pushes the character, so something else has to show the force. In levitation it is the hanging limbs, in flight the line of the body and the cloth, in telekinesis the caster's own weight.

## Levitation

- **Hang from the chest, not the feet.** Chest up, legs loose, one knee a little higher than the other, toes pointing down, arms a little away from the body as if for balance. Straight legs side by side look like a figure on a stand.
- **Going up:** the feet leave last. A short dip, then the chest rises and the legs trail.
- **Hovering (own):** rise and fall 2 to 4 % of the height over 2 to 3 seconds, with a slower sideways drift of another length, so that the two do not repeat together. The chest leads, the hips follow 3 to 5 frames later, the feet 3 to 5 after that. Then `follow` on hair and cloth with a low `hang`.
- **Coming down is a choice.** Gentle: toes first, then the knees take the weight. As an attack: in the game stepped through, the drop from hover to impact takes about half a second, against a much slower rise.
- **Shadow:** without one on the ground nobody can tell how high the character is.

## Flight without wings

- **One line from the fists to the toes,** slightly arched, head up. One fist or both ahead, or arms swept back for speed (own).
- **Bank before the turn.** The body rolls toward the inside, then the path bends.
- **Cloth and hair carry the speed.** The body hardly moves, so a cape that ripples does the work.
- **Add a little turbulence.** Commenters single out small shakes and corrections as what makes it real. A perfectly smooth path looks like a model on a wire.
- **Pass close to the camera** once. Speed is only seen against something near.
- **Hover to flight (own):** gather, tilt until the head points where it is going, then go. The tilt comes before the travel, or it looks pulled.

## Flight with wings

- **Four poses: up, halfway down, down, halfway up.** On the way down the wing is spread and flat. On the way up it folds and slips through the air.
- **The tip arrives late.** The root of the wing turns first and the feathers follow, bending up on the way down and down on the way up. `motion.follow` along the wing does this.
- **From the side the wing goes round, not up and down:** a slanted loop or a figure of eight.
- **The body moves against the wings:** up on the downstroke, down on the upstroke.
- **Small wings beat faster than large ones.** The best-liked clip here shows a child and an adult side by side, and a top comment is about exactly that.
- **Glides follow curves:** down and forward, then up and slower.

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

## Videos

| Video | Channel | Likes | Per view | Used for |
|---|---|---|---|---|
| [How to animate FLIGHT](https://www.youtube.com/watch?v=yRwpCkQzd4U) | Kuzillon | 9.3K | 9.2 % | Wings: the poses and the late tip (2D lesson) |
| [Flight Practice](https://www.youtube.com/watch?v=i2C6iGjM9ZU) | Hyperventilating | 100K | 9.2 % | Winged people, two sizes of wing (2D) |
| [Mage VS Psychic 2](https://www.youtube.com/watch?v=u726fCGpidE) | Grimazure | 21.2K | 6.7 % | Telekinesis as character (2D, sampled) |
| [Character Demo - "Wanderer"](https://www.youtube.com/watch?v=NHEE_-87mNE) | Genshin Impact | 363K | 4.5 % | A fighter who hovers in combat (3D, sampled) |
| [Levitation Animation Package Showcase](https://www.youtube.com/watch?v=G44WW_4GoeA) | Conor3D | 1.8K | 1.8 % | Hovering idle (3D) |
| [CONTROL - ALL Weapons and Powers Showcase](https://www.youtube.com/watch?v=4Kh5UWEawXg) | PC Gaming Videos | 1.3K | 1.6 % | Telekinesis timing, hover and slam (3D, stepped) |
| [Superman Flight Test](https://www.youtube.com/watch?v=d7M98F_HZJQ) | Mike Habjan | 7.0K | 0.2 % | Flight without wings (3D). Few likes per view, but its comments name what works |
