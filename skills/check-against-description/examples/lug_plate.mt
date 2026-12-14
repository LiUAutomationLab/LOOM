// expected volume: 40393.8 mm3
// Plate 31500 + lug 15 x 30 x 25 = 11250, less the hole pi x 5^2 x 30 = 2356.2.
// The task: "A plate 70 along x, 30 deep (y -30 to 0), 15 thick. At its right end a lug 15 wide (x 55 to 70), the full depth, from the top of
// the plate up to z 40. A 10 mm hole through the lug from front to back, its centre at x 62.5, z 30."
// The probes that check it against those words (part_probe):
//   plate      "35, -15, 7.5"  material     "35, -15, 16"   empty (nothing above the plate left of the lug)
//   lug        "62.5, -15, 36" material     "50, -15, 36"   empty (the lug starts at x 55)
//   lug depth  "62.5, -29, 36" material     "62.5, 1, 36"   empty (it is the full 30 deep, no more)
//   hole       "62.5, -15, 30" empty        "62.5, -15, 24" material (below the hole: a 10 mm hole leaves the lug under it)
//   hole axis  holes: one, diameter 10, axis y, axis_through_mm [62.5, 0, 30]
MT LugPlateCheck {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (check-against-description): a plate with a lug and a cross hole, with the probes that check each stated feature."; }
  methodSignature {
    output Solid solid source algorithm.hole.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Sketches.Sketch plate_sketch;
    plate_sketch.plane = plane_xy.plane;
    plate_sketch.entities = [
      "point a 0mm -30mm",
      "point b 70mm -30mm",
      "point c 70mm 0mm",
      "point d 0mm 0mm",
      "line l1 a b",
      "line l2 b c",
      "line l3 c d",
      "line l4 d a"
    ];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = plate_sketch.profile;
    plate.plane = plate_sketch.plane;
    plate.distance = 15 mm;
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch lug_sketch;
    lug_sketch.plane = plane_xz.plane;
    lug_sketch.entities = [
      "point p 55mm 15mm",
      "point q 70mm 15mm",
      "point r 70mm 40mm",
      "point s 55mm 40mm",
      "line m1 p q",
      "line m2 q r",
      "line m3 r s",
      "line m4 s p"
    ];
    module Geometry.Solids.ExtrudeClosedProfile lug;
    lug.profile = lug_sketch.profile;
    lug.plane = lug_sketch.plane;
    lug.distance = 30 mm;
    module Geometry.Boolean.BooleanUnion body;
    body.target = plate.solid;
    body.tool = lug.solid;
    module Geometry.Sketches.Sketch hole_sketch;
    hole_sketch.plane = plane_xz.plane;
    hole_sketch.entities = [
      "point c 62.5mm 30mm",
      "circle h c 5mm"
    ];
    module Geometry.Operations.ExtrudeCutThroughAll hole;
    hole.solid = body.solid;
    hole.profile = hole_sketch.profile;
    hole.plane = hole_sketch.plane;
  }
}
