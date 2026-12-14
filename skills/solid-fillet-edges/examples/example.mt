// expected volume: 121948 mm3
// A 50 mm cube with all 12 edges rounded at 5 mm: 125000 mm3 less about 3050 mm3 taken off the edges and corners (checked by hand, 2026-11-25).
MT FilletDemo {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (solid-fillet-edges): a 50 mm cube with every edge rounded at 5 mm by one FilletEdges."; }
  methodSignature {
    output Solid solid source algorithm.filleted.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch baseOutline;
    baseOutline.plane = top.plane;
    baseOutline.entities = ["point a 0mm 0mm", "point b 50mm 0mm", "point c 50mm 50mm", "point d 0mm 50mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d a"];
    module Geometry.Solids.ExtrudeClosedProfile base;
    base.profile = baseOutline.profile;
    base.plane = baseOutline.plane;
    base.distance = 50 mm;
    module Geometry.Operations.FilletEdges filleted;
    filleted.solid = base.solid;
    filleted.radius = 5 mm;
    filleted.selector = "all";
  }
}
