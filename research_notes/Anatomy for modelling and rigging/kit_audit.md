# Audit of the kit's own figures against measured adults

Measured in this session with Blender 5.3.1 on `figure.body(1.7, 7.5)` and `figure.body(1.7, 6)` as they stand on the branch, and on a first trial body laid out from the measured data. Reference: ANSUR II means for 4,082 men and 1,986 women, as computed in `medical_anthropometry_and_joints.md`; joint positions are derived from those landmarks (shoulder joint about 0.02 H below the acromion, hip joint at about the top of the greater trochanter), so they are approximate. All values are a share of standing height; the percentage is against the mean of the men's and women's values. ANSUR II is a fit military population, so girths are on the muscular side: a slim figure can be 10 to 15 % under them and still be believable.

| Measure, as a share of height | Men | Women | kit, 7.5 heads | kit, 6 heads | trial |
|---|---|---|---|---|---|
| shoulder joint height (acromion less ~0.02) | 0.800 | 0.800 | 0.843 (+5 %) | 0.807 (+1 %) | 0.800 (+0 %) |
| hip joint height (about the top of the trochanter) | 0.513 | 0.519 | 0.479 (-7 %) | 0.441 (-15 %) | 0.505 (-2 %) |
| crotch height | 0.482 | 0.480 | 0.458 (-5 %) | 0.414 (-14 %) | 0.460 (-4 %) |
| knee height | 0.280 | 0.286 | 0.252 (-11 %) | 0.231 (-18 %) | 0.285 (+1 %) |
| ankle height | 0.042 | 0.039 | 0.019 (-54 %) | 0.025 (-39 %) | 0.042 (+4 %) |
| upper arm (shoulder joint to elbow) | 0.172 | 0.172 | 0.200 (+16 %) | 0.199 (+16 %) | 0.170 (-1 %) |
| forearm | 0.153 | 0.148 | 0.183 (+22 %) | 0.182 (+21 %) | 0.150 (-0 %) |
| hand | 0.110 | 0.111 | 0.094 (-15 %) | 0.093 (-16 %) | 0.108 (-2 %) |
| shoulder to fingertip | 0.435 | 0.431 | 0.477 (+10 %) | 0.475 (+10 %) | 0.429 (-1 %) |
| thigh (hip joint to knee) | 0.233 | 0.233 | 0.227 (-2 %) | 0.210 (-10 %) | 0.220 (-5 %) |
| shin | 0.238 | 0.248 | 0.233 (-4 %) | 0.206 (-15 %) | 0.244 (+0 %) |
| foot length | 0.154 | 0.151 | 0.080 (-48 %) | 0.102 (-33 %) | 0.143 (-6 %) |
| shoulder joints apart | 0.216 | 0.193 | 0.161 (-21 %) | 0.190 (-7 %) | 0.206 (+1 %) |
| widest at the shoulders | 0.291 | 0.277 | 0.261 (-8 %) | 0.290 (+2 %) | 0.306 (+8 %) |
| chest depth | 0.145 | 0.152 | 0.089 (-40 %) | 0.115 (-22 %) | 0.128 (-14 %) |
| waist breadth | 0.186 | 0.184 | 0.101 (-45 %) | 0.121 (-35 %) | 0.148 (-20 %) |
| waist depth | 0.135 | 0.131 | 0.076 (-43 %) | 0.095 (-28 %) | 0.111 (-16 %) |
| hip joints apart | 0.099 | 0.106 | 0.085 (-17 %) | 0.106 (+3 %) | 0.100 (-2 %) |
| hip breadth | 0.197 | 0.217 | 0.152 (-26 %) | 0.159 (-23 %) | 0.235 (+14 %) |
| buttock depth | 0.140 | 0.143 | 0.095 (-33 %) | 0.119 (-16 %) | 0.132 (-7 %) |
| thigh thickness (from girth) | 0.113 | 0.120 | 0.066 (-43 %) | 0.088 (-24 %) | 0.104 (-11 %) |
| calf thickness (from girth) | 0.071 | 0.073 | 0.046 (-36 %) | 0.065 (-10 %) | 0.076 (+5 %) |
| ankle breadth | 0.043 | 0.041 | 0.026 (-39 %) | 0.038 (-11 %) | 0.039 (-6 %) |

## What else the kit's body does, read from `figure.py` and measured

- **Side view is a straight tube.** Every layer of the trunk is centred on the same line (y = 0.01 head), so the front and back of the skin are mirror images: chest +0.32 / −0.35 head, waist +0.29 / −0.31, hips +0.33 / −0.35. There is no chest ahead of the pelvis, no hollow of the back, no buttock behind, no calf behind the shin.
- **Every joint is in the dead middle of its limb.** Measured from front to back, the neck, chest, waist, hips, shoulder, elbow, wrist, hip and knee joints all lie at 0.46 to 0.53; only the ankle is off-centre (0.69 to 0.73).
- **Limbs are round and evenly tapered.** Width equals depth at mid thigh, knee and calf (0.44, 0.33, 0.34 head at 7.5 heads). The upper arm is not deeper than wide, the forearm not wider than deep, the wrist not flat.
- **The skeleton has one bone per segment and no collar bone.** `body().bones` is root, hips, spine, chest, neck, head, and per side upper arm, forearm, hand, thigh, shin, foot. The upper arm is a child of the chest, so the shoulder point cannot rise or move forward; there is no toe bone and no twist bone.
- **Proportions are set by one stylisation dial.** `heads` drives leg share, limb thickness and shoulder width together, and even at 7.5 heads ("real adult" in the docstring) the result is the stylised build stretched, not a measured adult.

## The trial body

![The kit's 7.5-head body from the front and side, then the trial body from four sides](kit_now_and_trial.png)

The table is printed by `python trial/audit.py`, which needs the `bpy` module.

`trial/body2.py` beside this file lays the same fused volumes out from the table above (joints at measured heights, girths about 10 to 20 % under the soldiers' means, a trunk whose middle line moves forward at the waist and back at the shoulders and buttocks, a collar bone and shoulder cap, a calf that swells behind the shin, a foot of real length with the ankle near its back). It is a first pass built in one sitting to show the direction: after one round of correction its hips are still 14 % wide and its waist 16 to 20 % slim against the soldiers' means. It has not been rigged, bound or put through the kit's tests.
