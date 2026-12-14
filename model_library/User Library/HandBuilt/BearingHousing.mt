MT BearingHousing {
  descriptor { usage Template; }
  naturalLanguage { summary "A new model: one point at the origin. Sketch or build from the Origin section of the Browser."; }
  methodSignature {
    output Point origin source algorithm.origin.point;
    output Solid extrude1 source algorithm.fillet_1.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Sketches.Sketch sketch_1;
    sketch_1.plane = plane_xy.plane;
    sketch_1.entities = [
      "point p1 -70mm -22.5mm",
      "point p2 70mm -22.5mm",
      "point p3 70mm 22.5mm",
      "point p4 -70mm 22.5mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "point p5 0mm -22.5mm",
      "point p6 -70mm 0mm",
      "midpoint p5 l1",
      "vertical O p5",
      "midpoint p6 l4",
      "horizontal O p6",
      "dim dx p4 p3 #0",
      "dim dy p2 p3 #1"
    ];
    sketch_1.dimensions = [
      140 mm,
      45 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 15 mm;
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_xz.plane;
    sketch_2.entities = [
      "point p1 0mm 55mm",
      "circle c1 p1 25mm",
      "dim radius c1 #0",
      "dim dy O p1 #1",
      "dim dx O p1 #2"
    ];
    sketch_2.dimensions = [
      25 mm,
      55 mm,
      0 mm
    ];
    module Geometry.Solids.ExtrudeSymmetric extrude_2;
    extrude_2.profile = sketch_2.profile;
    extrude_2.plane = sketch_2.plane;
    extrude_2.distance = 45 mm;
    module Geometry.Solids.Box box_1;
    box_1.corner = Pick(-25 mm, -22.5 mm, 15 mm);
    box_1.sizeX = 50 mm;
    box_1.sizeY = 45 mm;
    box_1.sizeZ = 40 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = box_1.solid;
    union_1.tool = extrude_2.solid;
    module Geometry.Boolean.BooleanUnion union_2;
    union_2.target = union_1.solid;
    union_2.tool = extrude_1.solid;
    module Geometry.Sketches.Sketch sketch_3;
    sketch_3.plane = plane_xz.plane;
    sketch_3.entities = [
      "point p1 0mm 55mm",
      "circle c1 p1 12.5mm",
      "dim radius c1 #0",
      "dim dy O p1 #1",
      "dim dx O p1 #2"
    ];
    sketch_3.dimensions = [
      12.5 mm,
      55 mm,
      0 mm
    ];
    module Geometry.Operations.ExtrudeCutThroughAll cut_1;
    cut_1.solid = union_2.solid;
    cut_1.profile = sketch_3.profile;
    cut_1.plane = sketch_3.plane;
    module Geometry.Hardware.HoleWizard hole_1;
    hole_1.solid = cut_1.solid;
    hole_1.diameter = 6 mm;
    hole_1.at = Pick(52.5 mm, 0 mm, 15 mm, 0, 0, 1);
    hole_1.size = "M10";
    hole_1.kind = "simple";
    hole_1.slotLength = 10 mm;
    module Geometry.Hardware.HoleWizard hole_2;
    hole_2.solid = hole_1.solid;
    hole_2.diameter = 6 mm;
    hole_2.size = "M10";
    hole_2.kind = "simple";
    hole_2.slotLength = 10 mm;
    hole_2.at = Pick(-52.5 mm, 0 mm, 15 mm, 0, 0, 1);
    module Geometry.Operations.FilletEdges fillet_1;
    fillet_1.solid = hole_2.solid;
    fillet_1.radius = 3 mm;
    fillet_1.selector = "parallel-z";
  }
}