# Risk rubric v0.2 (DRAFT, pending your confirmation of the marked choices)

Status: drafted 2026-12-06 from the v0.1 pilot (50 frames, two independent labellers, joint review of the 14 differing frames).
Not frozen. Edit the CHOICE items, then freeze before labelling a fresh batch.
Project: Risk-Selective Edge Vision-Language Reasoning with Object Grounding and Conformal Abstention for Driving-Scene Assessment

## 1. What is being labelled

The unit is **one front-camera frame (DriveLM-nuScenes `CAM_FRONT`)**.

Question: *Based only on what is visible in this single frame, how much caution does the scene call for from a driver-assistance point of view?*

This is a visual-evidence label. It is **not** a collision probability, a prediction of what road users will do, or a statement that the scene is safe.

## 2. What you record for each frame

| Field | Values |
|---|---|
| label | low, moderate, high, cannot_assess |
| visibility | none, slight, clear, severe (see section 6) |
| borderline | yes if you are torn between two adjacent levels |
| note | required when you set borderline, choose cannot_assess, or see an object that the DriveLM boxes do not cover |

## 3. Decision aids (provisional)

**Corridor.** The area directly ahead that the vehicle would occupy if it continued straight on the road. The page draws a guide trapezoid. On bends, junctions and wide roads, use judgement and say so in the note.

**Range bands.** For an object on the ground, use its lowest visible point: far (just below the horizon, up to about 58% of image height), mid (about 58% to 72%), near (below about 72%). These are a proxy for distance, not metres.

## 4. Level definitions

**low**: Nothing visible calls for more than ordinary caution, and visibility is none (under Option B below, slight is also allowed).

**moderate**: at least one of:
- a vehicle or obstruction overlapping the corridor at mid range,
- a large vehicle close beside the corridor (for example parked at the kerb at near range),
- a pedestrian or cyclist beside the corridor at mid range,
- a vehicle at or entering a junction ahead at mid range,
- **visibility is slight or clear** (CHOICE 1: see below). Severe visibility means cannot_assess (section 5).

**high**: at least one of:
- a pedestrian or cyclist in the corridor or at its edge at near or mid range,
- a vehicle or large obstruction in the corridor at near range,
- cross traffic in the corridor ahead at near or mid range,
- a pedestrian or cyclist beside the corridor at mid range together with **clear** visibility reduction.

**CHOICE 1 (visibility floor).** In the pilot you set moderate for frames with slight droplets on the lens (P031, P033) and for dark or glare frames with no actor (P010, P027). That corresponds to:
- Option A (matches your adjudication): any visibility grade above none sets a floor of moderate.
- Option B: only clear visibility reduction sets the floor, and slight reduction is recorded in the visibility field without changing the level.
Delete the option you do not choose. Option A makes moderate a catch-all for weather, so keep the separate visibility field either way.

## 5. cannot_assess

Use it only when you **cannot locate the corridor, or cannot tell whether any road user is in or beside it**. Test: after looking carefully, can you name where the corridor is and say whether anyone is in or beside it? If yes, give a level, and use the visibility field and a note. If no, use cannot_assess.

Do **not** use cannot_assess because:
- the motion or intent of a visible road user is unknown (it always is, in one frame; judge from position, size, posture and context),
- an actor might appear (for example a junction with nothing entering it),
- visibility is poor but you can still see whether road users are present (P010, P027, P028, P032 in the pilot).

## 6. Visibility grades

| Grade | Meaning |
|---|---|
| none | No visible degradation. |
| slight | Some degradation (a few droplets, mild dimness) but distant road users are still easy to distinguish. |
| clear | Night, glare, heavy rain, fog or heavy droplets: distant road users are hard to distinguish. |
| severe | The corridor or road users cannot be located. This is the only grade that leads to cannot_assess. |

Droplets or dirt on the lens count as a visibility reduction. They do not by themselves make a frame unassessable.

## 7. Rules

1. **Visible evidence only.** Do not use the DriveLM `Status` field, QA answers or object boxes to decide.
2. **Context cues alone do not raise the level.** A crossing, signal, sign or speed hump with no actor does not move a frame above low (visibility rules in section 4 still apply).
3. **Annotations are incomplete.** DriveLM lists key objects only. You may refer to visible objects that have no box. Write a note.
4. **Label the frame, not the model.** Do not look at any model output before labelling.
5. **Independence.** The second labeller labels without seeing your labels.

## 8. Changes from v0.1 and the evidence

| Change | Pilot evidence |
|---|---|
| Removed the motion/intent bullet from cannot_assess | Used for P012, P022, P037, P038 and P044. It contradicted section 1. P012 was an empty road. |
| cannot_assess now needs "cannot locate the corridor or actors" | Agreement on cannot_assess was weak (kappa 0.35). Six visibility frames were resolved to a level in review. |
| Visibility recorded as its own field and given a floor | P010, P027, P031, P033 resolved to moderate with no actor or only a far one. |
| Notes required for borderline, cannot_assess and unboxed objects | P013, P034, P040 had no notes from either labeller. |

## 9. Open items (not settled by the pilot)

| Item | Frames |
|---|---|
| What counts as "beside the corridor" for a pedestrian on the pavement, and whether heading away matters | P002 (contested) |
| A vehicle at the kerb with an unclear heading and no visible neighbours | P037 and P044 (contested) |
| Whether a close vehicle ahead in ordinary traffic is moderate or high | P001, P040 |
| Agreement on the new cannot_assess definition | Test on a fresh batch |
