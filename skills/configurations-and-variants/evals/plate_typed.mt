// expected volume: 37595.8 mm3
// The start of the configurations eval: a 120 x 40 x 8 mm plate with two 8 mm holes 10 mm in from its ends, every size a typed number
// and no parameter, so it cannot be made in other lengths. Volume = 120*40*8 - 2*pi*4^2*8 = 38400 - 804.2 = 37595.8 mm3.
MT PlateTyped {
  descriptor { usage Template; }
  about { summary "Eval start (configurations-and-variants): a plate whose sizes are typed numbers, to become one design in three lengths."; }
  outputs {
    output Solid solid source steps.plate.solid;
  }
  parameters { }
  steps {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = top.plane;
    outline.entities = [
      "rectangle r centre O 120mm 40mm",
      "point p1 -50mm 0mm", "point p2 50mm 0mm",
      "circle h1 p1 4mm", "circle h2 p2 4mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = outline.profile;
    plate.plane = outline.plane;
    plate.distance = 8 mm;
  }
}
