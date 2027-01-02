---
name: check-by-looking
description: Look at what you built before calling it done: turn, zoom and cut the model with the view tools, check paths run where meant, name what you see. Use before calling any model done, and whenever a path, a direction or an inside face must be seen to be believed, or the person says "this" or "here". Not a replacement for the numbers: measure with the evaluators too (check-against-description, assembly-checks).
when: [check by looking, look at the model, look inside, orbit, zoom in, which way round, wrong side, path direction, route direction, take picture, rotate model, screenshot]
says: [the right way, take a picture, see whether, look at it]
unless: [take a picture of the drawing]
tools: [web.search, web.open, view.look, view.move, view.pick, view.from_window]
checks: [model.builds]
---
# Check it by looking

The kernel's numbers (volume, box, one body) miss things a picture shows at once: a path that runs the wrong way round, a cut on the
wrong face, a hole that misses the part, a rib inside where it should be outside. After a change that places or moves something, look.

## The view tools
- `view_look`: set up a view and get its picture. `side` iso, front, top ... or `angle` with `azimuth` (0 front, 90 right) and
  `elevation` (90 from straight above). `fit` fills the picture with a body or path; `zoom` comes closer after fitting. `hide`, `only`
  and `highlight` take body names (the reply's `in_view` lists them). `section_axis` x, y or z cuts the model open (`section_at_mm`
  where; `section_flip` keeps the other side). Paths and curves are drawn on top as P1, P2 ..., with a small circle where each starts;
  `stripes` draws the skin as a mirror of light and dark bands: a band that jumps at an edge is a crease, one with a corner is only tangent.
  `marks` draws points you name ("x, y, z" in mm) as M1, M2 ...
- `view_move`: move the last view: `orbit_right` and `orbit_up` in degrees, `pan_right` and `pan_up` in shares of the picture height,
  `zoom` (towards `zoom_at_x`, `zoom_at_y` when given, as the mouse wheel), `fit` a body, a path or "all".
- `view_pick`: what a pixel of the last picture shows: the body, its face number, the point in mm and the way the face points.
- `view_from_window`: what the person sees in their Studio window: its picture, camera and the bodies they selected. Use it when they
  say "this" or "here". It needs Follow agent on in their 3D view; then they also watch each view you take.
- `view_select`: select faces, edges, points or bodies by what `view_pick` named, so the person sees what you mean.
- `view_person_selection`: what the person has selected in their Studio window now (faces, edges, bodies): use it for "this face".

## How to look
1. After the build passes, `view_look` the whole model from iso. Read `in_view`: is every body you made there, and nothing extra?
2. Look at what you changed from two sides at least 60 degrees apart (`view_move orbit_right=90`): one view hides depth.
3. For a path or route: is it P-numbered where you meant it, does it start (the circle) at the right end, does its length in `paths`
   match what you expect? Fit it (`fit="<path id>"`) and orbit round it.
4. For anything inside (a pocket, a bore, a channel): `section_axis` through it.
5. Before you change a face, `view_pick` it: use the body and face the reply names, not a guess from the picture.
6. Say what you saw in numbers the tools gave (`point_mm`, `length_mm`, `in_view`), not in impressions.

## Beside the real thing

A product can pass every check and still look like a toy. When it is a whole product, before you call it done:
1. `view_look` it from iso, from the side people see first, and close up on one joint.
2. Look at photos of two real ones of that kind: `web_search`, then `web_open` with `look=true`, or the pictures the person gave. Without the web,
   go by what you know of real ones and say so.
3. Write down what differs: the outline from above and from the side; edges that catch light; seals, gaps and screws left open to view; parts that are
   one flat plate; proportions, and parts that stop short; gaps of uneven width; one finish all over; what is printed, sewn or engraved.
4. Mend it (`skill_read shape-recipes` has the shapes), look again, and name what you left. Copy no name, logo or protected design.

## When it looks wrong
- A body missing from `in_view`: it is hidden by another (orbit or `only` it) or it was not made (build the model and read its warnings).
- A path starts at the wrong end: reverse its points or the flip input of the class that made it.
- A cut on the wrong side: its direction or plane normal is reversed.
