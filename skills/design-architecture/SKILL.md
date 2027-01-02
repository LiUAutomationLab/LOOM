---
name: design-architecture
description: Plan a product of many parts before anything is drawn: turn a short request into a parts list with real detail, find where the request contradicts itself, lay a skeleton of shared sizes and places, say what joins what, agree the plan with the person, then build each part in its own file and put it in the assembly. Use when the task is a whole product or machine of more than about four different parts (an aircraft, a vehicle, landing gear, a gearbox, a robot arm, furniture with fittings), or asks for all the parts, a skeleton, or what to build first. Not for one part (part-modelling), a few simple parts (assembly-structure) or how two parts touch (assembly-mating).
when: [design architecture, product architecture, skeleton, parts breakdown, build order, all the parts, every part, all its parts, landing gear, fighter jet, jet fighter, gearbox, robot arm, whole machine, whole product]
says: [what to build first, what should I build first, whole aircraft, complete aircraft, complete vehicle, whole vehicle, with all the parts, parts first, then assemble]
tools: [product.plan, product.part, product.finish, product.state, calc.evaluate, calc.gear_train, part.sketch, part.extrude, part.cut, part.join, assembly.state, assembly.attach, assembly.repeat, draft.measure, view.look, skill.read]
checks: [model.builds, assembly.mates, geometry.interference, assembly.order]
kinds: [assembly]
uses: [assembly-structure, part-modelling, shape-recipes]
---
# Planning a product, then building it part by part

A product drawn straight into one file comes out as blocks: nobody decided what its parts are. Decide first, agree it, then give each
part the whole of your attention in a file of its own.

## The method

1. **What is it made of?** Name the parts as a workshop would: what is made or bought as one piece. For each, what it does and what it
   has: every flange, bore, lug, rib, hole, groove and rounding a maker would need. Three or more for most parts; one means a block.
   Too much for one go (an aircraft)? Plan the main structure first and say what comes later.
   Think of the real one, not of boxes that stand for it. What is each part's true shape? What sits inside what, and which pocket, slot or
   bore makes room for it? Put that room in `has` of the part around it, or the parts will run into each other.
   **Do several parts share one skin** (a mouse, a drill, a car body, a kettle)? Then the skin comes first: one part marked `form`, the whole
   outer shape drawn once as a smooth closed solid. Every shell, cover and button names it in `needs` and is cut out of it, so they all line up.
   Then tell its use in `use`: from picking it up to putting it away, and which part does each thing. A part the story does not need goes out, unless
   the request asks for it: a click pen hides its own point, so it has no cap. What the story needs and nobody listed comes in.
   **How is each made?** Give every part `made:` as the real one is made: `sheet` (bent from sheet: a case, a bracket, a tray), `weldment` (a frame welded from sections), `moulded`, `cast` or `printed`, `machined`, `turned`, or `bought` (a motor, a heating element, a bearing, a switch: drawn as its outside with what the other parts meet). One product mixes them: a heater is a sheet case, moulded end caps and feet, a moulded knob and a bought element. The process decides the shape (one sheet thickness and bends, draft and even walls, a revolved section), so `product_part` names the skill to read for it and the parts list says it. Screws, nuts and washers are not parts of the plan: `assembly_fasten` puts them through the holes at the end.
2. **Does the request agree with itself?** Work out each thing that is given twice (an angle and its coordinates, a total and its
   pieces) as a line in `checks`: a sum of size names on each side, no words in the sum. An overall size read on a page (a lamp 170 cm
   high, an arm reaching 1067 mm) is given too: make it a size and check that the parts add up to it in the pose you draw. What differs, or a size that shapes everything and is missing, goes to the person in `questions`,
   with choices. Anything smaller you decide, and list in `assumed`.
3. **The skeleton.** `sizes`: only the sizes that two parts share, later ones worked out from earlier ones. `places`: the named points
   where parts stand, worked out from those sizes and never typed twice. Look at the walls the sizes leave: a cap of 11 mm over a pen of 10 mm has
   a wall of 0.5 mm at most, too thin to mould. The parts hang on these, so changing one size moves everything together.
   **One table of heights.** For parts that stack (a dial, a gear train, a battery, a circuit board) give every level a size before any part is
   drawn, from the base up, each from the one below: "plate_top = 3 mm", "dial_z = plate_top + 0.5 mm", "hand_z = dial_z + 1.2 mm". Axes the same:
   every distance between two shafts is a size. Each part takes its places from there, so moving one level later is one line. Gaps between parts
   that meet are sizes too: `skill_read tolerances-and-fits` with `reference=starting-sizes`.
   **Gears?** `calc_gear_train(ratio="1/12", module="0.5 mm", one_axis=true)` gives the teeth, distances, profile shifts and the way it turns. Never
   choose teeth yourself. Put the teeth in `joins` ("Pinion (12) meshes with Wheel (48)") and what has to turn how in `motion`
   ("HourHand = MinuteHand / 12"): a wrong ratio, or a hand that runs backwards, is then found before anything is drawn.
   **Bought parts first.** Look up the seal, bearing, spring or screw and build round its real size.
4. **What joins what.** One line per joint, with the way it is joined: bolted, welded, pressed, turns on, slides in. Every part reaches
   the first one (the base) through these. A part you cannot join is a part you have not understood yet.
5. **`product_plan`.** It checks the plan, shows it to the person and waits. They may change it: send the whole plan again.
6. **One part at a time**, in the order it gives: `product_part(name)`, draw it at its own origin with its shared sizes
   (`parameters.name`), everything on its list (a plain block where the real one is not: `skill_read shape-recipes`), look at it, `product_finish()`. Never draw the next part in the same file.
7. **Put it together.** Every part is held for you on the part it joins, the way the join is written ("Shade fixed to Arm" holds the
   Shade on the Arm), whatever order they are finished in; write each join from the part that is held. A part that turns or slides is
   held fixed at first: change that joint to its hinge or slide (`assembly_attach`, or the joint's kind and axis), make the other
   side with `assembly_repeat(kind="mirror")`, and the repeated screws with `assembly_fasten`.

## Worked example: a bench vice

It shows the form and the level of detail. Your product has its own parts: never send this plan for something else.

    product_plan(
      product="Bench vice",
      sizes=["jaw_w = 120 mm", "jaw_h = 60 mm", "opening = 80 mm", "screw_d = 20 mm", "bar_w = 45 mm", "base_h = 70 mm",
             "screw_z = base_h / 2", "jaw_z = base_h + jaw_h / 2", "plate_t = 10 mm", "moving_x = opening + 2 * plate_t"],
      places=["screw_axis: 0, 0, screw_z", "plate_fixed: 0, 0, jaw_z", "plate_moving: opening + plate_t, 0, jaw_z", "moving_face: moving_x, 0, 0"],
      parts=[
        "FixedBody: holds the work and bolts to the bench | has: base with three bolt lugs, fixed jaw, square guide for the bar, ribs under the jaw, two screw holes for the plate | needs: jaw_w, jaw_h, base_h, bar_w | made: cast",
        "MovingJaw: closes on the work | has: jaw with rounded back, square bar with a slot, bore for the screw, two screw holes for the plate | needs: jaw_w, jaw_h, bar_w, screw_d | at: moving_face | made: cast",
        "LeadScrew: draws the jaw in | has: threaded shank, collar, head with a cross bore | needs: screw_d | at: screw_axis | made: turned",
        "HandleBar: turns the screw | has: bar, two end knobs | needs: screw_d | at: screw_axis | made: turned",
        "JawPlate: hard face that grips | has: plate with a grooved face, two countersunk holes, chamfered edges | needs: jaw_w, jaw_h, plate_t | at: plate_fixed, plate_moving | made: machined"],
      joins=["MovingJaw slides in FixedBody", "LeadScrew turns in MovingJaw", "HandleBar slides in LeadScrew", "JawPlate screwed to FixedBody"],
      checks=["jaw top above the bench: base_h + jaw_h = 130 mm"],
      assumed=["Shown open by 80 mm", "Bought screws are left out"])

A product with one skin starts its parts like this (a cordless drill):

        "DrillForm: the whole outside, handle and motor barrel in one | has: round barrel, leaning handle, flat foot | needs: barrel_d, grip_h | form",
        "LeftShell: left half of the case | has: hollow half, ribs that hold the motor, five screw posts, opening for the trigger | needs: DrillForm, wall | made: moulded",
        "Trigger: the switch under the finger | has: curved face that follows the handle, stem | needs: DrillForm | made: moulded"

Then `product_part(name="FixedBody")`, and so on. `skill_read design-architecture` with `examples` gives one finished part file, an axle:
that is the level of detail meant by `has`.

## Mistakes to avoid

- Drawing the outline of the whole product first and calling its pieces parts.
- "Wing", "engine", "cockpit" with one feature each: those are groups. Put them in `group` and list the parts in them.
- Typing a shared size as a number inside a part: it stops following.
- A plate or a block where the real part is curved, hollow or rounded. Look at each part before you finish it and ask what is missing.
- One solid for a product made of parts that are made differently (a sheet case, moulded caps, a bought element): plan them, each with its `made`.
- Guessing between two figures the request gives. Ask.
- Saying the product is done with parts left. `product_state` shows them; if one could not be built, say which and why.

## Check before you finish

Run each with `draft_measure`; a person can rerun them with `/mates` and `/clash`.
- `product_state`: nothing left. `assembly.mates`: one base, nothing placed and forgotten.
- `geometry.interference`: no parts inside each other, except a press fit you meant. `view_look`: it looks like the product,
  beside photos of two real ones (skill check-by-looking).
- `assembly.order`: it can be put together. A part with no straight way in is a seal that stretches or a spring bar, or a mistake.
- Change one shared size and see every part follow.
