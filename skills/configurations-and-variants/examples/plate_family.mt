// expected volume: 37595.8 mm3
// One plate design in three lengths. length drives the outline; the holes sit holeInset in from each end, worked from length, so
// every row only sets length. The configuration table (descriptor) keeps the rows L80, L120 and L160 and a rule they must keep.
// At the default 120 mm: 120*40*8 - 2*pi*4^2*8 = 38400 - 804.2 = 37595.8 mm3 (L80 24795.8, L160 50395.8, built).
MT PlateFamily {
  descriptor {
    usage Template;
    configurations [
      "{\"name\": \"L80\", \"values\": {\"length\": \"80 mm\"}}",
      "{\"name\": \"L120\", \"values\": {\"length\": \"120 mm\"}}",
      "{\"name\": \"L160\", \"values\": {\"length\": \"160 mm\"}}"
    ];
    configuration_rules [
      "{\"rule\": \"length >= 4 * holeInset\", \"enabled\": true}"
    ];
  }
  about { summary "Skill example (configurations-and-variants): one plate design whose length drives the outline and the hole positions, saved as three configurations that set only the length."; }
  outputs {
    output Solid solid source steps.plate.solid;
  }
  parameters {
    parameter Length length domain [0.04 m,0.5 m] default 120 mm;
    parameter Length width domain [0.02 m,0.2 m] default 40 mm;
    parameter Length thickness domain [0.002 m,0.05 m] default 8 mm;
    parameter Length holeDiameter domain [0.002 m,0.03 m] default 8 mm;
    parameter Length holeInset domain [0.005 m,0.1 m] default 10 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = top.plane;
    outline.entities = [
      "rectangle r centre O #0 #1",
      "point p1 -0.05 0", "point p2 0.05 0", "dim dx p1 O #2", "dim dx O p2 #2", "dim dy O p1 0mm", "dim dy O p2 0mm",
      "circle h1 p1 4mm", "circle h2 p2 4mm", "dim diameter h1 #3", "equal h1 h2"
    ];
    outline.dimensions = [inputs.length, inputs.width, inputs.length / 2 - inputs.holeInset, inputs.holeDiameter];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = outline.profile;
    plate.plane = outline.plane;
    plate.distance = inputs.thickness;
  }
}
