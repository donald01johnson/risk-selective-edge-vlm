# Risk rubric v0.1 (DRAFT for the pilot)

Status: draft written 2026-12-03 before any pilot labelling. It will be revised after the pilot.
Project: Risk-Selective Edge Vision-Language Reasoning with Object Grounding and Conformal Abstention for Driving-Scene Assessment

## 1. What is being labelled

The unit is **one front-camera frame (DriveLM-nuScenes `CAM_FRONT`)**.

Question: *Based only on what is visible in this single frame, how much caution does the scene call for from a driver-assistance point of view?*

This is a visual-evidence label. It is **not**:
- a collision probability or time-to-collision,
- a prediction of what road users will do next,
- a statement that the scene is safe (Low is not permission to proceed).

## 2. Labels

| Label | Meaning |
|---|---|
| low | Nothing visible calls for more than ordinary caution. |
| moderate | Something visible calls for noticeable caution, but nothing is in or entering the corridor at close range. |
| high | Something visible calls for immediate caution: a road user or obstruction is in or at the edge of the corridor at close or mid range. |
| cannot_assess | The frame does not allow a defensible judgement (see 5). |

Plus a **borderline** flag: set it when you are torn between two adjacent levels. Choose the level you can defend with visible evidence, and flag it. Borderline cases are analysed separately and are not hidden.

## 3. Decision aids (provisional, to be tested in the pilot)

**Corridor.** The area directly ahead that the vehicle would occupy if it continued straight on the road. The labelling page draws a guide trapezoid. It is only an aid. On bends, junctions and wide roads, use judgement and say so in the note.

**Range bands.** For an object on the ground, use its lowest visible point:
- far: just below the horizon, up to the first dashed line on the guide (about 58% of image height),
- mid: between the two dashed lines (about 58% to 72%),
- near: below the second dashed line (below about 72%).

These bands are a proxy for distance and are **provisional**. No physical distances are claimed. Check on the pilot whether they help or confuse.

## 4. Level definitions (provisional)

**low**: No vehicle, pedestrian, cyclist or obstruction in the corridor at near or mid range, and no pedestrian or cyclist beside the corridor at near or mid range.

**moderate**: at least one of:
- a vehicle or obstruction overlapping the corridor at mid range,
- a large vehicle close beside the corridor (for example parked at the kerb at near range),
- a pedestrian or cyclist beside the corridor at mid range,
- a vehicle at or entering a junction ahead at mid range,
- clearly reduced visibility (night, heavy rain, glare) even without a specific actor.

**high**: at least one of:
- a pedestrian or cyclist in the corridor or at its edge at near or mid range,
- a vehicle or large obstruction in the corridor at near range,
- cross traffic in the corridor ahead at near or mid range,
- a pedestrian or cyclist beside the corridor at mid range together with clearly reduced visibility.

## 5. cannot_assess

Use it when:
- the corridor cannot be identified (open plaza, car park, unmarked area),
- the view is blocked or heavily degraded (severe glare, blur, lens obstruction),
- the judgement would depend on motion or intent that the frame does not show.

Do not use it just because a frame is difficult. If you can defend a level, use the level and set borderline.

## 6. Rules

1. **Visible evidence only.** Do not use the DriveLM `Status` field, QA answers or object boxes to decide. The labelling page shows plain frames.
2. **Context cues alone do not raise the level.** A zebra crossing, traffic light, sign or speed hump with no actor does not move a frame above low. Record the cue in the note.
3. **Annotations are incomplete.** DriveLM lists key objects only. You may refer to visible objects that have no box. Mention them in the note.
4. **Label the frame, not the model.** Do not look at any model output before labelling.
5. **Independence.** The second reviewer labels without seeing your labels.

## 7. Agreement protocol for the pilot

1. Both labellers label the same pilot set independently.
2. Report raw agreement and linearly weighted Cohen's kappa on low, moderate and high. Report cannot_assess agreement separately.
3. Review every pair that differs by two levels (low versus high), and a sample of one-level differences.
4. Revise the rubric text, then label a **fresh** batch to check that agreement improved.
5. Provisional target: weighted kappa of at least 0.60. Treat this as a working threshold, to be agreed with the supervisor after seeing the pilot data.
6. Record seconds per image to estimate the annotation workload and decide the final sample size.

## 8. Open items

| Item | Status |
|---|---|
| Second labeller named and available | Open |
| Range bands and corridor guide validated on the pilot | Open |
| Anchor examples (after disagreement review) | Open |
| Decide how cannot_assess frames are used (abstention challenge set or excluded) | Open |
