---
name: curved-product
description: Design a product with a free, flowing outside (a mouse, grip, hair dryer, bottle, helmet, kettle, earbud, car body): choose how to make the skin, draw few good curves, make one outer form, check it by its reflections, then cut shells, covers and buttons from it. Use when the shape is organic, ergonomic, sculpted or smooth all over, or somebody asks for surfaces, a loft that looks lumpy, G1 or G2. Not for a box with rounded edges (moulded-part, solid-fillet-edges), one section along a path (part-modelling) or planning many parts (design-architecture).
when: [curved, sculpted, organic, ergonomic, surface, surfacing, patch layout, patches, control points, mirror housing, smooth shape, computer mouse, hair dryer, hand grip, helmet, bottle, kettle, earbud, car body, curvature, zebra, loft lumpy, curved body, curved shell]
says: [flowing shape, free form, free-form, class a, looks lumpy, fits the hand, fit the hand, smooth all over]
unless: [surface finish, surface roughness, sheet metal, surface area]
tools: [mt.find_class, mt.describe_class, sketch.solve, draft.insert, draft.verify, draft.measure, view.look, skill.read]
checks: [model.builds, surface.joints, surface.faults]
kinds: [part]
uses: [sketch-language]
---
# A curved product: one form, then its parts

Good looks like this: light runs over the whole product in unbroken bands, and every shell, cover and button lies on the same skin. Both
come from making the outside once, as one form, and cutting late.

## The method

1. **Read the form.** Name its big volumes, its middle plane and its hard lines: the few edges meant to be seen. Everything else is smooth.
   Set the scale from a size you know.
2. **Choose how to make the skin**, before the first curve:
   - one flowing body (grip, bottle, mouse): a loft through a few sections, with guides only if the side outline matters. `part_loft`
     draws the section sketches, their planes, the rails and the loft in one call;
   - soft, pinched, hand-shaped (earbud, saddle): a SubD body with very few faces;
   - clear volumes that run together (kettle and spout): the big surfaces first, blends between them last;
   - a thin open part (chair shell, visor): a surface, then thicken it;
   - a form no single loft or SubD body makes (a mirror housing, a car panel, a hood with a feature line): a few four-sided patches,
     planned edge by edge, built too large and trimmed. `reference=patches` says how.
   `skill_read curved-product` with `reference=skins` says how to do each well.
3. **Few curves, drawn alike.** Every section has the same number of pieces in the same order and starts at the same side. An oval or one
   smooth spline, not lines and arcs: each corner in a section becomes a crease along the whole body. Put sections where the form is
   widest, narrowest and at its ends. Add another only to fix something you can point at.
4. **Judge the form before cutting it.** `view_look` from four sides, then with `stripes=true`. Bands that run on across an edge are right;
   a band with a corner means only tangent; a band that jumps is a crease. `curvature="radius"` colours the tightest bends red, and
   `surface.comb` with a plane says where a section line has a bump. Then measure (below). Fix the curves, never the skin.
5. **Cut the parts from the form**, late: the parting plane, then the wall, then gaps, lips and buttons. Both sides of a cut come from the
   same skin. `reference=parts` has the order and what to do when a wall fails.
6. **Rounds last**, small ones on the cut edges.

## Mistakes to avoid

- Cutting, shelling or rounding a form you have not looked at. Each later step makes it harder to change.
- Ten sections where three would do: the skin follows every wobble between them.
- Drawing the cover and the body as two shapes that should match. They never do.
- A wall thicker than the tightest bend of the skin: it folds over itself. Find that bend first.
- Mending a lump with a blend. The lump is in a curve.

## Worked example

`examples/grip_half.mt`: the upper half of a hand grip. Three ovals, one smooth loft, cut at the parting plane, 2 mm wall, open below.

From a picture or a scan, read `reference=pictures-and-scans` first.

## Check before you finish

Run each with `draft_measure`, or `measure` in the Chat; a person reruns any with `/check <id>`.

- `surface.joints`: `near_creases` is 0, or you can say why each is there. G1 is enough for most products; ask for G2 where the part is
  glossy or large.
- `surface.faults`: nothing open (a skin is not a body yet), nothing crossing, not made of strips.
- `surface.radius` before the wall; `surface.draft` along the way the mould opens, if it is moulded.
- `surface.distance` to what it should match: the form it was cut from, the older version, the scan.
- `view_look` with `stripes=true` once more, and a section through the thinnest place.
