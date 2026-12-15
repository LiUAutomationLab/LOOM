// expected volume: 57643.8 mm3
// A 100 x 60 x 10 mm plate with three 10 mm holes on one row, measured the way the shop measures it: every hole from the left edge and
// the bottom edge (the datums, through O), never hole to hole. The holes are one size (equal), the row is level (horizontal), and the
// span from the first hole to the last is a reference size: shown, never driving. Every driving size is a named parameter.
// Volume = 100*60*10 - 3*pi*5^2*10 = 60000 - 2356.19 = 57643.8 mm3.
MT DatumHolePlate {
  descriptor { usage Template; }
  about { summary "Skill example (sketching): baseline dimensions from the datum edges, equal holes, a reference size."; }
  outputs {
    output Solid solid source steps.plate.solid;
  }
  parameters {
    parameter Length length domain [0.04 m,1 m] default 100 mm;
    parameter Length width domain [0.02 m,1 m] default 60 mm;
    parameter Length thickness domain [0.002 m,0.05 m] default 10 mm;
    parameter Length hole1 domain [0.005 m,1 m] default 20 mm;
    parameter Length hole2 domain [0.005 m,1 m] default 50 mm;
    parameter Length hole3 domain [0.005 m,1 m] default 80 mm;
    parameter Length rowHeight domain [0.005 m,1 m] default 30 mm;
    parameter Length holeDiameter domain [0.002 m,0.05 m] default 10 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = top.plane;
    outline.entities = [
      "rectangle edge O #0 #1",
      "point h1 20mm 30mm", "point h2 50mm 30mm", "point h3 80mm 30mm",
      "dim dx O h1 #2", "dim dx O h2 #3", "dim dx O h3 #4",
      "dim dy O h1 #5", "horizontal h1 h2", "horizontal h2 h3",
      "circle c1 h1 5mm", "circle c2 h2 5mm", "circle c3 h3 5mm",
      "dim diameter c1 #6", "equal c1 c2 c3",
      "ref dx h1 h3"
    ];
    outline.dimensions = [inputs.length, inputs.width, inputs.hole1, inputs.hole2, inputs.hole3, inputs.rowHeight, inputs.holeDiameter];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = outline.profile;
    plate.plane = outline.plane;
    plate.distance = inputs.thickness;
  }
}
