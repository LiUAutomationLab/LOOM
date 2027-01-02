// expected volume: 2111.67 mm3
MT CurvedStrip {
  descriptor { usage Template; }
  about { summary "Skill example (shape-recipes): a flexible strip (a strap, a handle, a seal) drawn in the curve it is used in: arcs in the side view, then the width. Bending a finished flat strip with holes and seams fails more often."; }
  outputs {
    output Solid solid source steps.strip.solid;
  }
  parameters {
    parameter Length width default 20 mm;
    parameter Length thickness default 3 mm;
    parameter Length bend_r default 40 mm;   // inner face
    parameter Length reach_x default 30 mm;   // how far it reaches
  }
  steps {
    module Geometry.Planes.StandardPlane upright;
    upright.orientation = "XZ";
    module Geometry.Planes.OffsetPlane beside;
    beside.plane = upright.plane;
    beside.distance = 0 mm - inputs.width / 2;

    // Side view: two arcs about one middle, so the thickness is even
    module Geometry.Sketches.Sketch side;
    side.plane = beside.plane;
    side.entities = ["point m 0mm -40mm", "vertical O m", "dim dy O m down", "point a 0mm 0mm fixed", "point b 0mm 3mm", "vertical a b", "dim dy a b thick", "point c 30.47mm -7.13mm", "point d 32.58mm -5.10mm", "arc upper m d b", "arc lower m c a", "line near a b", "line far c d", "line ray m c", "construction ray", "parallel ray far", "dim dx O c reach"];
    side.sizes = [down = 0 mm - inputs.bend_r, thick = inputs.thickness, reach = inputs.reach_x];
    module Geometry.Solids.ExtrudeClosedProfile strip;
    strip.profile = side.profile;
    strip.plane = side.plane;
    strip.distance = inputs.width;
  }
}
