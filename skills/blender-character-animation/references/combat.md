# Combat: weapons and magic

How well-liked combat animations are timed and posed, by weapon, and how magic is added. Taken on 31 December 2026 from videos chosen by likes, likes per view and what the comments praise, then stepped through on screen. Timings are in frames at 24 a second, good to about one frame where a row says "stepped" and to two or three where it says "sampled". Nothing from the videos is copied: no file, rig or motion data. Running with a sword is in `sword-runs.md`.

Lines marked (own) are this skill's advice and were not seen in a video. There is no builder for these yet. Key them with `motion.pose`, in the order given in SKILL.md.

## What every good strike has

1. **Four poses: wind-up, swing, hit, settle.** If the four read as silhouettes, the attack works before any in-between exists.
2. **The strike itself is 1 to 4 frames, whatever the weapon.** Weight is not a slow swing. It is a long wind-up, a fast strike and a long hold after it.
3. **Hold the hit pose.** It is where the eye reads what happened. The holds measured here run from 5 frames to 31.
4. **Smear the blade on the swing frames.** Stretch it along its arc for 1 or 2 frames, then back to its true shape.
5. **The weapon travels on an arc** and the body leads it: hips, chest, arm, weapon.
6. **For a player's own attack, jump into the wind-up on the first frame.** A smooth start feels like lag. An enemy's wind-up is the opposite: long and clear, so that it can be dodged.
7. **Stop on impact.** Freeze both fighters for a few frames when a hit lands. This belongs in the game, not in the clip: a clip with the stop baked in also stops when it misses (own).
8. **Let the hold be cut short.** Keep the settle at the end of the clip, so that a game can cancel it into a step, a dodge or the next attack (own).

## By weapon

| Weapon | Wind-up | Strike | After | What gives it its character | Read |
|---|---|---|---|---|---|
| One-handed sword | 3 | 3, smeared | Settles in 4, holds 5 to 9 | Low crouch on one hit, tall stretch on the next: the change of height does the work. The shield arm swings against the sword | Stepped |
| Greatsword | About 10 | 2 to 4 through the target | Holds about 8 | The blade makes a full circle and the body turns under it. Hits land 0.7 to 1.1 s apart | Sampled |
| Axe, sweep | 14, a dip and then a lifted leg | 3 | Holds about 15, low | The step falls into the swing | Stepped |
| Axe, overhead slam | About 30, most of it a held crouch and hop | 2 | Holds about 31, then 30 to haul it back up | Longest hold of all: the axe is stuck and has to be pulled out | Stepped |
| Hammer | 7 for a quick hit, 17 for a big one | 1 to 2 | The head rebounds and drags the wielder | The hammer moves the person. Between hits they hang from it, brace against it or climb it | Stepped, 2D |
| Spear | 2 to 6 | 1 to 2 | Almost none until the last hit | Slashes and thrusts mixed. The gaps between hits shorten and then open: 12, 8, 5, 5, 10 | Stepped, 2D |
| Scythe | Runs into the last swing | 2 to 3 | 1.2 s of settling after the last hit | It never stops: every follow-through is the next wind-up, in circles round the body | Sampled, 2D |
| Two weapons | Held cross-body pose, about 14 | 2 to 3 each | Short | The second blade lands while the first still follows through. Both together on the finisher | Sampled |
| Dagger | Short | Short | Short | Low, wide stance, spins and leaps past the target. Too small on screen to time | Seen only |
| Sword and shield | | | | The shield stays between the fighter and the enemy, even in the attacks | Seen only |
| Bow | About 14 to reach, nock and draw | 1: the string hand flies back | Holds the open pose | The release is one frame. The drama is in the still draw before it and the open arms after it | Sampled |
| Fists | 2 | 2 | 3 to 4 back to guard | A jab leaves and returns. The heavy hook is slowed at contact, and the other fighter's head and trunk go with it | Stepped |

Kicks and acrobatics (capoeira): the hands reach the ground before the legs leave it, and the hips stay on one smooth path. One long pose at the end.

## Magic

- **A cast is a strike without a weapon.** Same four poses. The gesture throws, lifts or pulls, and the effect appears on the hit pose, not before it.
- **Quick casts release 5 to 8 frames after they start; big ones about 12.** Seen in a game with seven casters: a dip or a turn, then the release.
- **The body finishes early and the effect goes on.** After the release the caster holds a calm pose for a second or more while the effect plays. That contrast reads as power.
- **Give each caster one gesture and one floating thing (own).** An orb or a book that lags behind the hand (`motion.follow`) moves in the idle too, so that the magic is there before the cast.
- **Big spells change the light of the whole picture** for a frame or two: a flash, then the colour of the element.

## The magic swordsman

Sword timing for the body, magic timing for the effect. In the clip stepped through here, the hits land 0.33, 0.40, 0.40, 0.40 and 0.47 s apart: an even beat with a slightly longer gap before the last one.

1. **The body does not wait for the magic.** The swing is an ordinary sword swing of 2 to 3 frames.
2. **The arc is brightest on its first frame** and gone in about 6. It follows the path of the blade, but larger.
3. **Something stays behind:** a glowing cut on the ground that outlasts the swing by a second or more.
4. **Each hit is bigger than the last,** and the target rises with it. Then a pause in the air of about 3 frames.
5. **The finisher changes colour,** here from blue to white, and its shape: one large slash instead of arcs. Then the fighter holds still while it fades.

(own) Keep the effect on objects of its own, bound to the `sword` bone or left in the scene, never in the body's mesh: a game replaces it with its own effect, and the clip must read without it.

## What the comments praise

Most top comments on fight videos are jokes, so these are the points that the ones about the animation make:

- **Impact.** That a cut or a heavy weapon is felt.
- **Clarity at speed.** The boxing clip is liked because every blow can be followed.
- **Weight that obeys itself.** An absurd hammer is believed because it drags its owner.
- **Opponents who fight back,** and armour that matters.

What they fault: a fighter who looks at nothing, and motion that turns against the direction the action is going.

## Videos

Likes per view is the fairer measure: 3 % and more is high for these. Counts are from the day of viewing.

| Video | Channel | Likes | Per view | Used for |
|---|---|---|---|---|
| [Breaking Down Attack Animations](https://www.youtube.com/watch?v=LewXWM7HDd8) | Masahiro Sakurai | 13.1K | 7.7 % | The four parts of an attack, the hit stop, the first-frame jump, cancelling |
| [sword fighting animation studies](https://www.youtube.com/watch?v=xNrBfqMQ5ZY) | Dicky Jiang | 3.9K | 7.6 % | Two sword fighters who never stop circling (2D) |
| [Hard Blade](https://www.youtube.com/watch?v=XePMSVqhgig) | Zen | 24.1K | 6.2 % | 3D sword and bow against armour (sampled) |
| [Scythe combo](https://www.youtube.com/watch?v=nGpFa9dzpcU) | Hexal | 53.8K | 5.5 % | Scythe (2D) |
| [Workflow Breakdown - Attack Animation (Zelda)](https://www.youtube.com/watch?v=qi2SCAOuSM8) | Adam Turnbull | 9.3K | 4.8 % | One-handed sword: poses, arcs, spacing, smears. The best single lesson here |
| [Capoeira Animation](https://www.youtube.com/watch?v=mftIi9QWW_4) | AsaToshi_2nd | 7.9K | 4.1 % | Kicks and acrobatics, made in Blender |
| [Raichi vs Anne](https://www.youtube.com/watch?v=G6amQUnOPss) | AsaToshi_2nd | 105K | 4.0 % | Fists, made in Blender |
| [Mage VS Psychic](https://www.youtube.com/watch?v=dTSXf0SZ6_g) | Grimazure | 77.9K | 3.7 % | Casting by gesture (2D) |
| [A spear combo](https://www.youtube.com/watch?v=wC7emEuWaWY) | Hexal | 3.7K | 3.2 % | Spear (2D) |
| [scythe combat animation](https://www.youtube.com/watch?v=0QTnQ0pJffU) | staek | 1.9K | 3.2 % | Scythe |
| [All Catalyst Fighting Styles](https://www.youtube.com/watch?v=kb-I1o04l3A) | GRZ NGT | 14.2K | 3.2 % | Casters in Genshin Impact |
| [Hammer combo](https://www.youtube.com/watch?v=6hQUg0_BdfE) | Hexal | 11.9K | 3.1 % | Hammer (2D) |
| [ANIMATION Bow Combat](https://www.youtube.com/watch?v=0_6nmcIB-xI) | Synty Studios | 143 | 2.2 % | Bow. Few views: nothing better liked was found |
| [Heavy Axe Swing - Combo Animation](https://www.youtube.com/watch?v=V3y59lpob34) | Richard Oud | 999 | 2.1 % | Axe |
| [Powerful Sword Pack](https://www.youtube.com/watch?v=kH2pYY680rY) | Grruzam | 1.5K | 1.6 % | Greatsword |
| [Sword and Shield Animations](https://www.youtube.com/watch?v=UFFB8xD4j8I) | RamsterZ | 257 | 1.4 % | Sword and shield |
| [ARPG Dual Wield Animations](https://www.youtube.com/watch?v=Ou_g2Mo7yAE) | Kevin Animation | 415 | 1.4 % | Two weapons |
| [Dagger Animation Pack](https://www.youtube.com/watch?v=3vws_rAuutk) | 9CG | 208 | 1.4 % | Dagger |
| [[VFX] Lightning Slash Combo](https://www.youtube.com/watch?v=MA-ItIlakIM) | gyu | 5.1K | 1.1 % | The magic swordsman. Low per view, but the comments praise its impact |
