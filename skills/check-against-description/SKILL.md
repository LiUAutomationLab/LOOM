---
name: check-against-description
description: Before calling a part done, check it feature by feature against what was asked: probe a solid and an empty point per feature, and each hole's axis, with one part.probe call. Use after a part built from a description passes its Brief, and whenever a hole may run the wrong way or a wall, step or slot may be missing. Not for assemblies (assembly-checks) or for looking at the model (check-by-looking).
when: [check against the description, check the part, validate the part, matches the description, probe, missing feature, finished part matches]
says: [missing from what, what i asked for, what was asked, did you build everything, my description, confirm each feature]
unless: [not what i asked for]
tools: [part.probe, draft.validate, draft.measure, draft.verify]
checks: [model.builds]
---
# Check the part against what was asked

A brief that passes is not a finished part. The brief of a part from a description holds only the overall size, the number of holes and
one body. A solid block the size of an L-bracket passes it, and so does a hole drilled top to bottom where the task said front to back
(create bench, 2026-12-07: both happened, and the agent stopped). The words of the task are the real check.

## The method
1. **List the features the task states**, each with where it is: every block, wall, step, slot, rib, gusset and hole. Write the numbers
   from the task, not from your model.
2. **Two points per feature**, in mm: one that must be solid (the middle of the wall, the middle of the step) and one next to it that
   must be empty (just past the wall's end, above the step, the open side of an L). For a hole: its centre must be empty and a point
   just outside its radius solid. Keep each point a few mm inside a face, never on it.
3. **One `part_probe` call** with all the points. It answers `material`, `empty` or `on a face` for each, and lists every round hole with
   its diameter, its axis (x, y or z) and `axis_through_mm`, the point of its axis line nearest the origin (a hole along y at x 44,
   z 16 reads [44, 0, 16]).
4. **Compare** each answer with the task. Say which ones fail, by feature.
5. **Fix and probe again.** A wrong-way hole: cut it from a sketch on the plane the hole runs through (front to back means the XZ plane).
   A block where an L should be: the outline was drawn on the wrong plane or the wrong way round; sketch the L's section on the plane
   that shows it and extrude along the third axis. Two bodies: `part_join`.

6. **Sizes, not only places.** List every dimension the description states; validate (`draft_validate`, with a spec or with your list:
   name, value, a point inside the feature, the axis); fix the mismatches. A probe says a slot is there, not that it is 10 mm wide.

## Reading the axes
Front to back is along y, left to right along x, up and down along z. A sketch on XY extrudes along z, on XZ along y, on YZ along x.
If the task says "seen from the front", the outline is on XZ.

## Mistakes this catches
- A hole on the wrong axis: the right count and diameter, the wrong `axis`.
- A wall the full depth of the base when the task gave it less: the "just past the wall" point comes back `material`.
- A missing gusset, rib or socket: its "must be solid" (or "must be empty") point says otherwise.
- An outline on the wrong plane: the open side of an L is `material`.

## When the probe cannot settle it

`part.probe` answers points and round holes only. For a question it cannot answer (which step makes this face, is this wall really
6 mm), ask the helper sub-agent (`agent_delegate` in a run, `ask_helper` in the Chat) one narrow question, or look (skill
check-by-looking). A person can rerun the measurements with `/check` and `/measure`.

## Report
End with the list: feature, point, expected, got. Every row should match before you stop.
