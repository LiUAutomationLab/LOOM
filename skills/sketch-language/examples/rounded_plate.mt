// expected volume: 29152.2 mm3
// A plate 10 mm thick on the XY plane: 60 x 40 mm with its right end rounded (R20, a half circle about (60, 20)), and a 12 mm hole
// at the centre of the round end. Outline: line a-b, arc about m from b to c (counter-clockwise, round the right side), line c-d,
// line d-a. Both arc ends are 20 mm from the centre m, and they are different points.
// Volume = (60*40 + pi*20^2/2 - pi*6^2) * 10 = (2400 + 628.32 - 113.10) * 10 = 29152.2 mm3.
MT RoundedPlate {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (sketch-language): a plate with a rounded end and a hole, from lines, one arc and a circle."; }
  methodSignature {
    output Solid solid source algorithm.plate.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch outline;
    outline.plane = top.plane;
    outline.entities = [
      "point a 0 0",
      "point b 0.06 0",
      "point c 0.06 0.04",
      "point d 0 0.04",
      "point m 0.06 0.02",
      "line l1 a b",
      "arc r m b c",
      "line l3 c d",
      "line l4 d a",
      "circle hole m 0.006"
    ];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = outline.profile;
    plate.plane = outline.plane;
    plate.distance = 10 mm;
  }
}
