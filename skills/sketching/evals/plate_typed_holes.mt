// expected volume: 35321.4 mm3
// The start of the sketching flex eval: a 100 x 60 x 6 mm plate whose outline follows its parameters but whose four 6 mm holes are
// placed at typed coordinates (40, 25 mm). At a width 10 % smaller (54 mm) the holes break out of the long edges; the task is to tie
// them to the edges so the sketch survives. Volume = 100*60*6 - 4*pi*3^2*6 = 36000 - 678.6 = 35321.4 mm3.
MT HolePlate {
  descriptor { usage Template; }
  about { summary "Eval start (sketching): a plate whose holes are typed numbers, so the sketch breaks when the width changes."; }
  outputs {
    output Solid solid source steps.plate.solid;
  }
  parameters {
    parameter Length length domain [0.04 m,1 m] default 100 mm;
    parameter Length width domain [0.03 m,1 m] default 60 mm;
    parameter Length thickness domain [0.002 m,0.05 m] default 6 mm;
  }
  steps {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = top.plane;
    outline.entities = [
      "rectangle r centre O #0 #1",
      "point p1 -40mm -25mm", "point p2 40mm -25mm", "point p3 40mm 25mm", "point p4 -40mm 25mm",
      "circle h1 p1 3mm", "circle h2 p2 3mm", "circle h3 p3 3mm", "circle h4 p4 3mm"
    ];
    outline.dimensions = [inputs.length, inputs.width];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = outline.profile;
    plate.plane = outline.plane;
    plate.distance = inputs.thickness;
  }
}
