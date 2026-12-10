# Risk rubric v0.2.2 (rules frozen 2026-12-06; anchors extended 2026-12-10)

Status: v0.2.2 (anchors extended after the dev adjudication; rules unchanged). The rules in sections 1 to 7 are word-for-word identical to v0.2, which both labellers used on batch 1 (agreement measured on that text). Only the anchor examples (section 8), the evidence table (section 9) and the open items (section 10) were extended after the pilot and batch-1 adjudications.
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

**low**: Nothing visible calls for more than ordinary caution. Visibility is none or slight.

**moderate**: at least one of:
- a vehicle or obstruction overlapping the corridor at mid range,
- a vehicle close beside the corridor at near range, whether parked or not (widened from "large vehicle" because pilot frame P001 matched no bullet),
- a pedestrian or cyclist beside the corridor at mid range. A pedestrian on a separate pavement or path, walking along or away from the road, is not "beside the corridor",
- a vehicle at or entering a junction ahead at mid range,
- visibility is **clear** (night, glare, heavy rain, fog, heavy droplets), even with no actor,
- the ego vehicle is at or approaching a junction or turn where the view of cross traffic is blocked.

**high**: at least one of:
- a pedestrian or cyclist in the corridor or at its edge at near or mid range,
- a vehicle or large obstruction in the corridor at near range,
- cross traffic in the corridor ahead at near or mid range,
- a pedestrian or cyclist beside the corridor at mid range together with **clear** visibility.

**Slight visibility** (a few droplets, mild dimness, distant road users still easy to distinguish) is recorded in the visibility field. It does **not** change the level.

## 5. cannot_assess

Use it only when you **cannot locate the corridor, or cannot tell whether any road user is in or beside it**. Test: after looking carefully, can you name where the corridor is and say whether anyone is in or beside it? If yes, give a level and use the visibility field and a note. If no, use cannot_assess.

Do **not** use cannot_assess because:
- the motion or intent of a visible road user is unknown (it always is, in one frame; judge from position, size, posture and context),
- an actor might appear (for example a junction with nothing entering it),
- visibility is poor but you can still see whether road users are present.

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
2. **Context cues alone do not raise the level.** A crossing, signal, sign or speed hump with no actor does not move a frame above low. The visibility and sight-line rules in section 4 still apply.
3. **Annotations are incomplete.** DriveLM lists key objects only. You may refer to visible objects that have no box. Write a note.
4. **Label the frame, not the model.** Do not look at any model output before labelling.
5. **Independence.** The second labeller labels without seeing your labels.

## 8. Anchor examples (frame ids: pilot P..., batch 1 Q...; the images stay in the local data folder)

| Frame | Label (visibility) | Why |
|---|---|---|
| P013 | high | A man is crossing at near range. |
| Q026 | high | A pedestrian at the corridor's edge at near range, trying to cross. No DriveLM box. |
| P028 | high (clear) | Night, people at mid range. |
| P032 | high (clear) | Dark, two people at near and mid range. |
| Q009 | high (clear) | Many rain droplets on the lens. |
| P010 | moderate (clear) | Dark, no actors. |
| P027 | moderate (clear) | Glare on an empty road. Grade the glare as clear. |
| Q043 | moderate (clear) | Many rain droplets on the lens. |
| P040 | moderate | A truck is crossing a junction and a van is approaching it. |
| Q027 | moderate | A vehicle at mid range is entering the corridor. |
| Q004 | moderate | Vehicles beside the corridor at near and mid range. |
| P001 | moderate (slight) | A vehicle very close beside the corridor at near range, not in it. Same treatment as Q004. |
| Q037 | moderate | A vehicle in the corridor straddles the far and mid bands. The lowest visible point decides, so mid. |
| P037, P044, Q021, Q036, Q039 | moderate | The ego vehicle is approaching or at a junction and cannot see cross traffic. This is moderate, not cannot_assess. |
| Q025 | cannot_assess | The ego corridor lies on a pavement or pathway, so the corridor cannot be located. |
| Q048 | low | A roadside tree overlaps the guide trapezoid. It is not on the drivable surface, so it is not an obstruction. |
| P012 | low | Empty road, nothing entering the junction. |
| P034 | low | Empty road. |
| P002 | low | A pedestrian on a pathway and a car in the far range. |
| P031 | low (slight) | Trailer crossing a junction at far range, droplets on the lens. |
| P033 | low (slight) | Empty road and signal, droplets on the lens. |
| Q001 | low (slight) | A few water droplets, little blur. |
| D012, D014, D020, D030, D035, D047, D052, D061, D068, D069 | moderate | Decided by the sight-line bullet: the ego vehicle is at or approaching a junction or turn and the view of cross traffic is blocked. |
| D056 | high (clear) | A pedestrian beside the corridor at mid range with clear visibility. |
| D049 | moderate (clear) | Clear visibility alone, no actor needed. |
| D046 | low (slight) | Visibility judged slight, so no floor. |
| D090 | moderate | A vehicle overlapping the corridor at mid range (not high). |

## 9. Changes from v0.1 and the evidence

| Change | Evidence |
|---|---|
| Removed the motion/intent bullet from cannot_assess | Pilot: used for P012, P022, P037, P038 and P044. It contradicted section 1. |
| cannot_assess needs "cannot locate the corridor or road users" | Pilot kappa 0.35; batch 1 kappa 0.66 with one agreed use (Q025). |
| Visibility is its own field. Only clear reduction raises the level. | Batch 1 visibility agreement 94%, weighted kappa 0.92. |
| Notes required for borderline, cannot_assess and unboxed objects | Pilot: P013, P034 and P040 had no notes from either labeller. |
| Sight-line bullet and pavement definition added | P037, P044, P002. Batch 1: the bullet covers Q021, Q036 and Q039. |
| "Large vehicle close beside the corridor" widened to "vehicle" | P001 matched no bullet. Batch 1: Q004 supports moderate for vehicles beside the corridor. |
| v0.2.1: anchors extended, rules unchanged | Batch-1 adjudication: all 8 differing labels were already decided by the rule text. Q048 follows the corridor definition (a roadside tree is not on the road). P001 was changed to moderate for consistency with Q004. |
| v0.2.2: dev anchors added, rules unchanged | Dev adjudication (100 frames, 23 reviewed): the sight-line bullet decided 15 frames and the clear-versus-slight visibility line decided 10. |

## 10. Open items

| Item | Status |
|---|---|
| The guide trapezoid is straight, so on bends it can overlap roadside objects (Q048). The corridor definition ("on the road") decides these cases. | Monitor in the main labelling. |
| Moderate versus high for a close vehicle ahead in ordinary traffic | No disagreement on batch 1: all 7 of Donald's highs were also high for Magdalene. Keep watching. |
| Slight versus clear for rain droplets | Set by the anchors Q001, Q009 and Q043. |
| How often DriveLM boxes miss a visible road user | Q004 and Q026 name an unboxed pedestrian. Other "unboxed" answers did not name an object. |
