MT PP1_08 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.8 (basic sketch and extrusion): a 200 x 175 x 50 mm base with a right-angled ridge 125 mm high along its depth, and two 15 mm fins (top 100 mm) with a 15 mm floor between them running across it. Symmetric about the origin at the bottom centre. Expected volume 2928250 mm3."; }
  methodSignature {
    output Solid solid source algorithm.body.solid;
  }
  configuration { }
  algorithm {
    // Base and ridge: one profile on the front plane, extruded 175 mm symmetric about it
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch ridge_sketch;
    ridge_sketch.plane = plane_xz.plane;
    ridge_sketch.entities = [
      "point p1 -100mm 0mm",
      "point p2 100mm 0mm",
      "point p3 100mm 50mm",
      "point p4 75mm 50mm",
      "point p5 0mm 125mm",
      "point p6 -75mm 50mm",
      "point p7 -100mm 50mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p5",
      "line l5 p5 p6",
      "line l6 p6 p7",
      "line l7 p7 p1",
      "axis centre O p5",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "horizontal l6",
      "vertical l7",
      "vertical centre",
      "perpendicular l4 l5",
      "symmetric p1 p2 centre",
      "symmetric p4 p6 centre",
      "online O l1",
      "dim dx p1 p2 #0",
      "dim dy p2 p3 #1",
      "dim dy O p5 #2"
    ];
    ridge_sketch.dimensions = [200 mm, 50 mm, 125 mm];
    module Geometry.Solids.ExtrudeSymmetric ridge;
    ridge.profile = ridge_sketch.profile;
    ridge.plane = ridge_sketch.plane;
    ridge.distance = 175 mm;

    // Fins and the floor between them: one profile on the right plane, extruded 200 mm symmetric across the ridge
    module Geometry.Planes.StandardPlane plane_yz;
    plane_yz.orientation = "YZ";
    module Geometry.Sketches.Sketch fin_sketch;
    fin_sketch.plane = plane_yz.plane;
    fin_sketch.entities = [
      "point f1 -37.5mm 50mm",
      "point f2 37.5mm 50mm",
      "point f3 37.5mm 100mm",
      "point f4 22.5mm 100mm",
      "point f5 22.5mm 65mm",
      "point f6 -22.5mm 65mm",
      "point f7 -22.5mm 100mm",
      "point f8 -37.5mm 100mm",
      "line m1 f1 f2",
      "line m2 f2 f3",
      "line m3 f3 f4",
      "line m4 f4 f5",
      "line m5 f5 f6",
      "line m6 f6 f7",
      "line m7 f7 f8",
      "line m8 f8 f1",
      "horizontal m1",
      "vertical m2",
      "horizontal m3",
      "vertical m4",
      "horizontal m5",
      "vertical m6",
      "horizontal m7",
      "vertical m8",
      "dim dy O f1 #0",
      "dim dx f1 O #1",
      "dim dx O f2 #1",
      "dim dx f8 f7 #2",
      "dim dx f4 f3 #2",
      "dim dy f1 f8 #3",
      "dim dy f1 f6 #2",
      "dim dy f2 f3 #3"
    ];
    fin_sketch.dimensions = [50 mm, 37.5 mm, 15 mm, 50 mm];
    module Geometry.Solids.ExtrudeSymmetric fins;
    fins.profile = fin_sketch.profile;
    fins.plane = fin_sketch.plane;
    fins.distance = 200 mm;

    module Geometry.Boolean.BooleanUnion body;
    body.target = ridge.solid;
    body.tool = fins.solid;
  }
}
