MT PP1_01 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.1 (basic sketch and extrusion): a 60 x 28 x 30 mm block with a stepped back wall (20 deep, 75 / 50 / 38 mm high) and a 12 mm hole through the front. Expected volume 72593 mm3."; }
  methodSignature {
    output Solid solid source algorithm.hole.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch base_sketch;
    base_sketch.plane = plane_xz.plane;
    base_sketch.entities = [
      "point p1 0mm 0mm",
      "point p2 60mm 0mm",
      "point p3 60mm 30mm",
      "point p4 0mm 30mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "coincident O p1",
      "dim dx p1 p2 #0",
      "dim dy p2 p3 #1"
    ];
    base_sketch.dimensions = [
      60 mm,
      30 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile base;
    base.profile = base_sketch.profile;
    base.plane = base_sketch.plane;
    base.distance = 28 mm;
    module Geometry.Sketches.Sketch wall_sketch;
    wall_sketch.plane = plane_xz.plane;
    wall_sketch.entities = [
      "point q1 0mm 30mm",
      "point q2 48mm 30mm",
      "point q3 48mm 38mm",
      "point q4 32mm 38mm",
      "point q5 32mm 50mm",
      "point q6 20mm 50mm",
      "point q7 20mm 75mm",
      "point q8 0mm 75mm",
      "line m1 q1 q2",
      "line m2 q2 q3",
      "line m3 q3 q4",
      "line m4 q4 q5",
      "line m5 q5 q6",
      "line m6 q6 q7",
      "line m7 q7 q8",
      "line m8 q8 q1"
    ];
    module Geometry.Solids.ExtrudeClosedProfile wall;
    wall.profile = wall_sketch.profile;
    wall.plane = wall_sketch.plane;
    wall.distance = 20 mm;
    module Geometry.Boolean.BooleanUnion body;
    body.target = base.solid;
    body.tool = wall.solid;
    module Geometry.Sketches.Sketch hole_sketch;
    hole_sketch.plane = plane_xz.plane;
    hole_sketch.entities = [
      "point c 44mm 16mm",
      "circle h c 6mm"
    ];
    module Geometry.Operations.ExtrudeCutThroughAll hole;
    hole.solid = body.solid;
    hole.profile = hole_sketch.profile;
    hole.plane = hole_sketch.plane;
  }
}
