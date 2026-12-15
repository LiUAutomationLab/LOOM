// expected volume: 53143.4 mm3
// A 120 x 60 x 8 mm plate centred on the origin with two slots 10 mm wide and 30 mm long overall, 70 mm apart on their centres.
// One sketch: the outline is a rectangle centred on O; the slot centres are tied by symmetry rules to the built-in axes H and V, so
// two dimensions (spacing, centre distance) place all four points and the sketch is fully defined. Every size is a parameter.
// Volume = 120*60*8 - 2*(20*10 + pi*5^2)*8 = 57600 - 2*278.54*8 = 53143.4 mm3.
MT SymmetricSlottedPlate {
  descriptor { usage Template; }
  about { summary "Skill example (sketching): a plate symmetric about both centre lines with two slots, one fully defined sketch."; }
  outputs {
    output Solid solid source steps.plate.solid;
  }
  parameters {
    parameter Length length domain [0.05 m,1 m] default 120 mm;
    parameter Length width domain [0.03 m,1 m] default 60 mm;
    parameter Length thickness domain [0.002 m,0.05 m] default 8 mm;
    parameter Length slotSpacing domain [0.02 m,1 m] default 70 mm;
    parameter Length slotCentres domain [0.002 m,0.5 m] default 20 mm;
    parameter Length slotWidth domain [0.002 m,0.05 m] default 10 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = top.plane;
    outline.entities = [
      "rectangle r centre O #0 #1",
      "point a1 -35mm -10mm", "point a2 -35mm 10mm", "point b1 35mm -10mm", "point b2 35mm 10mm",
      "symmetric a1 a2 H", "symmetric a1 b1 V", "symmetric a2 b2 V",
      "dim dx a1 b1 #2", "dim dy a1 a2 #3",
      "slot left a1 a2 #4", "slot right b1 b2 #4"
    ];
    outline.dimensions = [inputs.length, inputs.width, inputs.slotSpacing, inputs.slotCentres, inputs.slotWidth];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = outline.profile;
    plate.plane = outline.plane;
    plate.distance = inputs.thickness;
  }
}
