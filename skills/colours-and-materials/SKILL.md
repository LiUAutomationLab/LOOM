---
name: colours-and-materials
description: Give each part its material and a colour that fits what it is, so an assembly can be read at a glance - real materials first, a painted or moulded part in its own colour, two touching parts never alike, few colours, one named accent, see-through covers. Use when building an assembly of different parts, or when asked for a colour, a finish, paint or a better look. Not for choosing a material by strength or weight, or for a photo-real picture's light and angle.
when: [colour, color, colours, colors, coloured, colored, paint, painted, repaint, finish, appearance, look nicer, see-through, transparent, transparent cover, see-through cover, chrome, anodised, material, materials]
says: [red, blue, black, white, yellow, orange, dark green, light green, brushed steel, look real, all grey]
unless: [strongest material, lightest material, material properties]
tools: [part.material, mt.describe_class, draft.insert, draft.apply, draft.state, view.look]
checks: [model.builds]
---
# Colours and materials

A colour tells the person which part is which. An assembly in one grey hides its own parts, and one in ten bright colours looks like
a toy. Do this without being asked when an assembly has different parts; say in one line what you chose.

## The method

1. **Material first.** Give every part what it is made of with `Geometry.Operations.AssignMaterial` (`solid`, `material`). It sets the
   mass and a fitting colour: Steel, Stainless Steel, Aluminium 6061, Brass, Copper, Rubber, ABS Plastic, Nylon, Oak, Glass ... Not told
   the material? Pick the usual one for the part, and say that you did.
2. **Bare stays bare.** A part that is used unpainted (a steel pin, an oak shelf, a brass bush) keeps its material's colour. Add nothing.
3. **Painted, moulded or anodised parts get a colour** with `Geometry.Operations.BodyAppearance` after the material: `colour` (`"#rrggbb"`
   or a name) and `finish` ("gloss paint", "matte paint", "satin", "anodised", "chrome", "brushed metal"). It never changes the mass.
4. **Two parts that touch must not look alike.** If they have the same material, give one a different shade or a different finish.
5. **Few colours.** One quiet colour for the body, one darker for what carries it, one accent for what a hand takes hold of or what
   moves (a knob, a lever). Same kind of part, same colour: four legs are one colour, all screws are one colour.
6. **See-through on purpose.** A cover or window in front of something to be seen: `opacity` about 0.35.
7. **A colour used twice, or that the person may change, is a parameter**: `parameter String accent default "#c8452f";`.

Quiet colours that work: graphite `#2f3437`, warm grey `#8a8f94`, off-white `#e9e6df`, deep blue `#2c5a85`, green `#3f7055`, red `#c8452f`,
amber `#d99a2b`.

## Where it goes

One look for the whole part: set `material` and `colour` on its `Geometry.Assembly.Component` (or in `part_component`); every solid in it gets
them. `part_material(part="bracket", material="Aluminium 6061")` does it for one part in a step. Different looks inside one part: colour the body **before** it becomes a Component, so every copy of the part has it:
body -> AssignMaterial -> BodyAppearance -> Component -> joint. Wire the next step to the painted solid, not to the bare body.
Later cuts and fillets keep the colour; a union keeps the first part's colour, so paint parts, not pieces you are about to join.

An operation that has its own `material` and `colour` inputs (a fastener, a tube, a frame member) takes them there: no extra step.

## Some faces polished, others brushed

What makes a metal product look made, not modelled, is the contrast between its faces: a thin polished bevel beside a brushed side, a sunray
dial under a polished ring. `Geometry.Operations.FaceAppearance` gives chosen faces a `finish`, after the material:
- `polished`; `brushed metal` (lines along the face, or round it on a round part); `sunray brushed` (rays from the middle: a dial, a knob's
  top); `circular brushed` (rings: a turned face).
- Choose the faces with `selector` ("all", "planar", "cylindrical", "vertical", "top", "normal:+z" ..., several with commas): it still finds
  them when a size changes. `at` (a point on each face) is for one face no word names.
- Leave `colour = ""` and the faces keep the part's colour. A `colour` alone paints them.
- The later step wins: first `selector = "all"; finish = "polished"`, then `selector = "vertical, cylindrical"; finish = "brushed metal"`.
It shows in the 3D view and in a render. STEP and 3MF carry the colour of a face, not its finish, and the roughness a maker must reach is a
separate thing: `Geometry.Operations.SurfaceFinish`. Wire the next step to the last of these.

## Asked for a colour only

Change the colour and nothing else: the parameter if there is one, else the BodyAppearance that is there, else add one to that part. Never
change the material to get a colour: that changes the weight.

## Mistakes to avoid

- Every part left grey, or every part the same colour.
- A colour on a part whose real material already has the right one (steel painted "silver").
- Pure `red`, `blue`, `yellow` side by side.
- The bare body still wired to the output, so the paint is not seen.

## Check before you finish

- `view.look` once: can each part be told from the next one?
- `model.builds`: no warnings.
