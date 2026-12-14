---
name: fasteners-and-standard-parts
description: Join parts with ISO bolts, screws, washers and nuts: pick the fastener, size the clearance or tapped hole, one hole series and one fastener series on sketched points, check fasteners.fit. Use when parts are bolted or screwed together, or when bolts, screws, nuts, washers or tapped holes are asked for.
when: [fastener, fasteners, bolted joint, bolt together, bolted together, nut, nuts, washer, washers, hex bolt, cap screw, socket head screw, thread engagement, bolt length, screw length, standard hardware, hardware, socket head screws, bolts tapped holes, screws tapped holes]
tools: [mt.describe_class, mt.find_class, sketch.solve, draft.insert, draft.verify, draft.measure, skill.read]
checks: [model.builds, geometry.mass.volume, model.tree_style, sketch.validity, fasteners.fit]
uses: [assembly-mating, part-modelling]
---
# Fasteners and standard parts: the hole first, then the fastener in it

An engineer does not draw a bolt. They pick one from the standard (ISO 4017 hex bolt M6x30), make the hole that standard asks for in
each part, and put the catalogue part in the hole. The model should hold the same three facts: the fastener's standard and size (so the
bill of materials and `fasteners.fit` can read it), the holes as hole features of the right size, and the fastener placed by the hole.

## The method

1. **Pick the joint** from the parts and the load:
   - **Through bolt + nut** (hex bolt ISO 4017, part `bolt`): both sides can be reached, thin parts, steel plates. Washers under the
     head and under the nut.
   - **Cap screw into a tapped hole** (socket head ISO 4762, part `screw`): one side only, or a thick part (a block, a housing).
     A washer under the head on soft or slotted parts.
   - **Size** from the load: a joint holds by its clamp force. Rough preload of an 8.8 bolt: M4 3.6 kN, M5 5.8, M6 8.2, M8 15, M10 24,
     M12 34 kN; a friction joint carries about 0.2 x preload per bolt per contact face. At least two fasteners so the part cannot
     turn; centres at least 1.5 d from an edge and 3 d apart.
2. **Size the holes** for the fastener (Geometry.Hardware tables, ISO 273 clearance):

   Clearance holes: `fit = "normal"` (ISO 273 medium, M6 6.6 mm) unless the parts must line up closely (`close`, M6 6.4 mm); a tapped hole drills the tap drill (M6 5.0 mm). The full table by size is the reference file sizes (`skill_read fasteners-and-standard-parts` with `reference=sizes`).
3. **Make the holes as hole features on each part** (skill part-modelling): the fastener centres as `point` statements in ONE sketch,
   `Geometry.Sketches.SketchPoints`, then `Geometry.Hardware.IsoHoleSeries` (`at = points.points`, `size`, `kind`, `fit`) on each part
   that the joint passes through, and `Geometry.Hardware.IsoTappedHoleSeries` (`size`, `depth`, `point = "118"`) for blind tapped holes.
   Drill both parts at the same points and the holes line up by construction. A point names the face nearest it, so points on a part's
   underside drill it from there.
4. **Place the parts** (skill assembly-mating): each part drawn at its own origin, named as a component, and mated onto a frame its
   neighbour gives (a JointOrigin on the base's top face, joined by an OriginJoint). The fasteners need no mate: their hole points place them.
5. **Put the fasteners in the holes**, one series per kind on the same points (`Geometry.Points.MovePoints` lifts the points to the
   face where each one starts):
   - `Geometry.Hardware.IsoFastenerSeries` (`at`, `part` bolt / screw / washer / nut, `size`, `length`, direction `dx dy dz`): a bolt
     or screw has its head bearing on its point and the shank running the way (dx, dy, dz) points; a washer or nut starts on its
     point and extends that way. Head side: washer series on the top face pointing out, bolt series on top of the washers (one washer
     thickness further out: M6 1.6 mm, ISO 7089) pointing in. Nut side: washer series on the far face pointing out, nut series one
     washer thickness further.
   - One joint through a stack: `Geometry.Hardware.IsoFastenerStack` (`axis` starting on the top face, `grip` = stack thickness,
     `head` stack-bolt / stack-screw) makes bolt, two washers and nut and picks the shortest standard length itself.
   - One screw into a hole of a part already placed: `Geometry.Hardware.FastenerInHole` (`solid` the part, `at` a point on the hole
     wall, `opening` a point at the end the head goes, `standOff` the thickness of what the head clamps): it finds the hole's axis,
     so it follows the hole when the part moves (RoadBike uses it for every frame screw).
   - Single parts on a line: `IsoHexBolt`, `IsoScrew`, `IsoNut`, `IsoWasher` (`axis`, or `axisSolid` + `axisAt` a click on the
     hole rim).
   - `detail = "cosmetic"` (the default): a plain shank with the thread recorded. Use `modeled` only for a picture: it is slow.
6. **Length** (standard lengths 6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50 ... mm):
   - Through bolt: grip + 2 washers + nut + at least one pitch beyond the nut, rounded UP to the next standard length.
   - Screw in a tapped hole: clamped part + thread engagement, rounded to a standard length. Engagement about 1 x d in steel,
     1.25-1.5 x d in cast iron, 1.5-2 x d in aluminium; plastic takes inserts. Thread the hole deeper than the tip reaches (2-3 pitches)
     and keep the tip inside the part: a screw longer than the thread bottoms out or pokes out of the far side.
7. **Check**: `draft.verify` with `fasteners.fit` (every bolt clear of its clearance holes, tapped hole of the same thread, at least
   one diameter engaged, tip at least one pitch beyond the nut, nut on the threaded part of the shank) and `model.tree_style`.

## What not to do

- **A bolt modelled as a cylinder** (or a Box-and-Cylinder "nut"): no standard, size or thread, no bill-of-materials line, and
  `fasteners.fit` finds nothing to check ("The model has no ISO screws, bolts or nuts"). Use the fastener classes.
- **A hole that does not fit the fastener**: an M5 hole for an M6 bolt fails `fasteners.fit` (overlaps by ... mm3: no clearance hole,
  or one too small); an M5 tapped hole for an M6 screw fails the thread check. Take the hole size from the fastener, as the same
  `size` string in the hole series and the fastener series.
- **A hole made by cutting a cylinder**: a model.tree_style sin, and the part records no Holes property, so a tapped hole is not seen
  as tapped. Use IsoHoleSeries / IsoTappedHoleSeries / HoleWizard.
- **Fasteners copied one by one** (bolt1, bolt2, bolt3 with the same settings, or a hand-written point per bolt): one series on the
  sketch points; changing the bolt pattern then moves every hole and every fastener together.
- **Too short**: a tip that stops inside the nut (`fasteners.fit` warns: needs at least one pitch) or a screw held by less thread than
  its host's material needs (warns: steel 1 d, cast iron and brass 1.25 d, aluminium 1.5 d, plastics 2 d, read from the host's material,
  so assign it). **Too long**: a bolt far past its nut, or a screw whose tip runs past a blind thread (fails: it bottoms out) or out of
  the part's far face (fails).
- **Mates on fasteners**: a fastener in a series or FastenerInHole is placed by its hole. Mates are for the parts.
- **Fasteners unioned into the part**: each fastener is its own body (the bill of materials counts them).

## Worked examples

- `examples/bolted_plates.mt`: a 80 x 50 x 6 cover bolted to a 100 x 50 x 10 base with four M6 hex bolts, eight washers and four
  nuts. One sketch of the four bolt centres; one M6 normal-fit hole series (6.6 mm) on each plate at those points; the base a grounded
  component, the cover mated onto a JointOrigin frame on its top face by an OriginJoint; four fastener series (head washers, bolts, nut washers, nuts). Bolt length 16 grip + 3.2 washers +
  5.2 nut + 1 pitch = 25.4, so M6x30 (M6x25 leaves 0.6 mm and fasteners.fit warns). Volume 78838.1 mm3; fasteners.fit 16 checks, 0 fail,
  0 warn.
- `examples/screwed_bracket.mt`: a 6 mm clamp plate held to an aluminium block by two M6 socket head cap screws in blind tapped holes,
  M6x20: 6 mm plate + 14 mm (2.3 d) engagement; the thread runs 16 mm deep with a 118 degree drill point. Volume 45880.6 mm3;
  fasteners.fit 4 checks, 0 fail, 0 warn.

## Checks before finishing

- It builds with no warnings; each part, each bolt, washer and nut is its own body.
- `fasteners.fit`: 0 failures and 0 warnings.
- The volume matches the hand estimate: parts minus holes, plus fasteners (hex prism area 0.866 s^2 x head height + pi d^2/4 x length;
  washer pi/4 (d2^2 - d1^2) h; nut 0.866 s^2 m - pi d^2/4 m).
- `model.tree_style` shows 0 issues: holes as hole features, fasteners as one series per kind.
