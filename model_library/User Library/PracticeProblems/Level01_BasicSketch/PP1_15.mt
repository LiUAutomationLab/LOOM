MT PP1_15 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.15 (basic sketch and extrusion): a 20 mm deep stepped body 65 high with a 30 degree chamfered shoulder, a 5 mm upper lug in front (R7 end, 6 mm hole, underside at 25 degrees) and a 5 mm lower lug behind (R7 end, 7 mm hole). Origin at the back-left-bottom corner of the body. Expected volume 45867 mm3."; }
  methodSignature {
    output Solid solid source algorithm.body.solid;
  }
  configuration { }
  algorithm {
    // Front plane: u = +X, v = +Z, normal -Y. The body runs from its back face (Y = 0) 20 mm towards the front (-Y).
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch body_sketch;
    body_sketch.plane = plane_xz.plane;
    body_sketch.entities = [
      "point p1 0mm 0mm",
      "point p2 40mm 0mm",
      "point p3 40mm 65mm",
      "point p4 27.320508mm 65mm",
      "point p5 10mm 35mm",
      "point p6 10mm 14mm",
      "point p7 0mm 14mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p5",
      "line l5 p5 p6",
      "line l6 p6 p7",
      "line l7 p7 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l5",
      "horizontal l6",
      "vertical l7",
      "coincident O p1",
      "dim dx p1 p2 #0",
      "dim dy p1 p3 #1",
      "dim dx p1 p5 #2",
      "dim dy p1 p5 #3",
      "dim dy p1 p7 #4",
      "dim angle l4 60"
    ];
    body_sketch.dimensions = [40 mm, 65 mm, 10 mm, 35 mm, 14 mm];
    module Geometry.Solids.ExtrudeClosedProfile body_block;
    body_block.profile = body_sketch.profile;
    body_block.plane = body_sketch.plane;
    body_block.distance = 20 mm;
    // Upper lug: on a plane on the body's front face (Y = -20), 5 mm further forward. Its underside leaves the R7 end
    // tangentially at 25 degrees below horizontal (65 degrees from vertical) and runs back to the shoulder's top corner line.
    module Geometry.Planes.OffsetPlane front_face;
    front_face.plane = plane_xz.plane;
    front_face.distance = 20 mm;
    module Geometry.Sketches.Sketch upper_sketch;
    upper_sketch.plane = front_face.plane;
    upper_sketch.entities = [
      "point u1 27.320508mm 65mm",
      "point u2 72.320508mm 65mm",
      "point uc 72.320508mm 58mm",
      "point u3 75.278836mm 51.655845mm",
      "point u4 27.320508mm 29.29251mm",
      "line top u1 u2",
      "arc end uc u3 u2",
      "line under u3 u4",
      "line back u4 u1",
      "horizontal top",
      "vertical back",
      "vertical u2 uc",
      "dim angle under 25",
      "dim dx u1 uc #0",
      "dim dy O u1 #1",
      "dim radius end #2",
      "circle pin uc 3mm",
      "dim radius pin #3"
    ];
    upper_sketch.dimensions = [45 mm, 65 mm, 7 mm, 3 mm];
    module Geometry.Solids.ExtrudeClosedProfile upper_lug;
    upper_lug.profile = upper_sketch.profile;
    upper_lug.plane = upper_sketch.plane;
    upper_lug.distance = 5 mm;
    // Lower lug: behind the body (Y 0..+5), from X 10 out to an R7 end round the 7 mm hole 55 from the left.
    module Geometry.Sketches.Sketch lower_sketch;
    lower_sketch.plane = plane_xz.plane;
    lower_sketch.entities = [
      "point w1 10mm 0mm",
      "point w2 55mm 0mm",
      "point wc 55mm 7mm",
      "point w3 55mm 14mm",
      "point w4 10mm 14mm",
      "line bottom w1 w2",
      "arc end wc w2 w3",
      "line top w3 w4",
      "line back w4 w1",
      "horizontal bottom",
      "horizontal top",
      "vertical back",
      "vertical w2 wc",
      "vertical wc w3",
      "dim dx O w1 #0",
      "dim dx O wc #1",
      "dim dy O wc #2",
      "dim radius end #2",
      "circle pin wc 3.5mm",
      "dim radius pin #3"
    ];
    lower_sketch.dimensions = [10 mm, 55 mm, 7 mm, 3.5 mm];
    module Geometry.Solids.ExtrudeClosedProfile lower_lug;
    lower_lug.profile = lower_sketch.profile;
    lower_lug.plane = lower_sketch.plane;
    lower_lug.distance = -5 mm;
    module Geometry.Boolean.BooleanUnion body;
    body.target = body_block.solid;
    body.tool = upper_lug.solid;
    body.tools = [lower_lug.solid];
  }
}
