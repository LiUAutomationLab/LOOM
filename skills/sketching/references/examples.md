# Sketching examples, each with the principle it shows

Read with `skill_read sketching` and `reference=examples`. Every model below and in `examples/` builds to the volume on its first line
(tests/test_skill_batch1.py builds them). Copy the pattern, not the numbers.

## In examples/

- **plate_symmetric_slots.mt** (principles 4 and 7): the outline is `rectangle r centre O #0 #1`, so the origin is the centre and
  both centre lines are symmetry lines. The four slot ends are points tied by `symmetric a1 a2 H`, `symmetric a1 b1 V`,
  `symmetric a2 b2 V`; two dimensions (spacing and centre distance) then place all four, and one slot width serves both slots.
  Fully defined with five numbers, every one a parameter.
- **revolve_flanged_hub.mt** (principle 5): half the section above the axis, one closed loop, the bore as its lower edge kept off the
  axis; the axis is `axis centre o x1` through two points held on the X line. Diameters come in as parameters and are halved with
  `#i*0.5`.
- **sleeve_offset_wall.mt** (principle 4): a constant wall is the outline and `offset inner -#2 r.s1 r.s2 r.s3 r.s4` (negative:
  inward on a closed chain). One wall value, never two rectangles that must agree.
- **two_parts_layout.mt** (principle 3): one layout sketch holds the footprint and the bolt pattern; the base and the lid are
  both extruded from its profile (the lid with `startOffset`), so their holes line up whatever the sizes.

## A loft between two sections (principle 5)

Each section on its own plane, drawn with the same shape tool and the same start corner, so their entities match one to one. The top
plane is a datum (`OffsetPlane`) at the height, not a face. `geometry.mass` reads 98000 mm3: between the prisms of the two sections.

```mt
// expected volume: 98000 mm3
MT LoftTwoSections {
  descriptor { usage Template; }
  about { summary "Sketching reference example: a loft between two square sections with the same entity count and start corner."; }
  outputs {
    output Solid solid source steps.transition.solid;
  }
  parameters {
    parameter Length bottom domain [0.01 m,1 m] default 50 mm;
    parameter Length top domain [0.01 m,1 m] default 30 mm;
    parameter Length height domain [0.01 m,1 m] default 60 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane base;
    base.orientation = "XY";
    module Geometry.Sketches.Sketch bottomSection;
    bottomSection.plane = base.plane;
    bottomSection.entities = ["rectangle s centre O #0 #0"];
    bottomSection.dimensions = [inputs.bottom];
    module Geometry.Planes.OffsetPlane topPlane;
    topPlane.plane = base.plane;
    topPlane.distance = inputs.height;
    module Geometry.Sketches.Sketch topSection;
    topSection.plane = topPlane.plane;
    topSection.entities = ["rectangle s centre O #0 #0"];
    topSection.dimensions = [inputs.top];
    module Geometry.Solids.LoftSketches transition;
    transition.profiles = [bottomSection.profile, topSection.profile];
  }
}
```

## Editing a sketch and keeping its names (principle 2)

Task: "make the slots of plate_symmetric_slots 40 mm long overall and 12 mm wide". The slots are already driven: the change is two
parameter values, `slotCentres` 20 -> 28 mm (overall length = centre distance + width) and `slotWidth` 10 -> 12 mm. The sketch keeps
its module name `outline`, its slots keep `left` and `right`, and the extrude still reads `outline.profile`. Not a new sketch with
new names, and not a cut over the old slots.

When the size is typed in a statement instead (`"slot left a1 a2 10mm"`), change that statement in place and, since it will change
again, make it a parameter (`parameter.add`, then `#i` in the statement and the parameter in `dimensions`).

## Tying holes to the edges so the sketch survives (principle 9)

A hole typed at `point p1 -40mm -25mm` on a 60 mm wide plate breaks out of the edge when the width drops to 54 mm (the flex test
reports holes 4 -> 0). Held by the edges instead, it follows them:

```mt
// expected volume: 35321.4 mm3
MT EdgeHeldHoles {
  descriptor { usage Template; }
  about { summary "Sketching reference example: four holes held 5 mm from the long edges and 10 mm from the short ones."; }
  outputs {
    output Solid solid source steps.plate.solid;
  }
  parameters {
    parameter Length length domain [0.04 m,1 m] default 100 mm;
    parameter Length width domain [0.03 m,1 m] default 60 mm;
    parameter Length thickness domain [0.002 m,0.05 m] default 6 mm;
    parameter Length edgeInset domain [0.003 m,0.05 m] default 5 mm;
    parameter Length endInset domain [0.003 m,0.1 m] default 10 mm;
    parameter Length holeDiameter domain [0.002 m,0.02 m] default 6 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = top.plane;
    outline.entities = [
      "rectangle r centre O #0 #1",
      "point p1 -40mm -25mm", "point p2 40mm -25mm", "point p3 40mm 25mm", "point p4 -40mm 25mm",
      "symmetric p1 p2 V", "symmetric p4 p3 V", "symmetric p1 p4 H",
      "dim gap p1 r.s1 #2", "dim gap p1 r.s4 #3",
      "circle h1 p1 3mm", "circle h2 p2 3mm", "circle h3 p3 3mm", "circle h4 p4 3mm",
      "dim diameter h1 #4", "equal h1 h2", "equal h1 h3", "equal h1 h4"
    ];
    outline.dimensions = [inputs.length, inputs.width, inputs.edgeInset, inputs.endInset, inputs.holeDiameter];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = outline.profile;
    plate.plane = outline.plane;
    plate.distance = inputs.thickness;
  }
}
```

The points are drawn near where they belong; the relations and the two `dim gap` statements decide where they are.
