MT Hand_PP1_02 {
  descriptor { usage Template; }
  naturalLanguage { summary "A new model: one point at the origin. Sketch or build from the Origin section of the Browser."; }
  methodSignature {
    output Point origin source algorithm.origin.point;
    output Solid extrude1 source algorithm.union_1.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Sketches.Sketch sketch_1;
    sketch_1.plane = plane_xz.plane;
    sketch_1.entities = [
      "point p1 78mm 0mm",
      "line l1 O p1",
      "horizontal l1",
      "point p2 78mm 45.499187mm",
      "line l2 p1 p2",
      "vertical l2",
      "point p3 51.191mm 58mm",
      "line l3 p2 p3",
      "point p4 40mm 34mm",
      "line l4 p3 p4",
      "point p5 24mm 34mm",
      "line l5 p4 p5",
      "horizontal l5",
      "point p6 24mm 16mm",
      "line l6 p5 p6",
      "vertical l6",
      "point p7 0mm 16mm",
      "line l7 p6 p7",
      "horizontal l7",
      "line l8 p7 O",
      "vertical l8",
      "dim dx O p1 #0",
      "dim dy O p7 #1",
      "dim dx p7 p6 #2",
      "dim dy p6 p5 #3",
      "dim dx p5 p4 #4",
      "dim dx p4 p3 #5",
      "dim dy O p3 #6",
      "perpendicular l4 l3"
    ];
    sketch_1.dimensions = [
      78 mm,
      16 mm,
      24 mm,
      18 mm,
      16 mm,
      11.191 mm,
      58 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_1;
    extrude_1.profile = sketch_1.profile;
    extrude_1.plane = sketch_1.plane;
    extrude_1.distance = 28 mm;
    module Geometry.Planes.OffsetPlane plane_1;
    plane_1.plane = plane_xz.plane;
    plane_1.distance = 18 mm;
    module Geometry.Sketches.Sketch sketch_2;
    sketch_2.plane = plane_1.plane;
    sketch_2.entities = [
      "point p1 -5mm 8mm",
      "point p2 27.876mm 8mm",
      "line l1 p1 p2",
      "horizontal l1",
      "point p3 40mm 34mm",
      "line l2 p2 p3",
      "point p4 -5mm 34mm",
      "line l3 p3 p4",
      "horizontal l3",
      "line l4 p4 p1",
      "vertical l4",
      "dim dx O p2 #0",
      "dim dy O p1 #1",
      "dim dy O p3 #2",
      "dim dx O p3 #3"
    ];
    sketch_2.dimensions = [
      27.876 mm,
      8 mm,
      34 mm,
      40 mm
    ];
    module Geometry.Operations.ExtrudeCut cut_1;
    cut_1.solid = extrude_1.solid;
    cut_1.profile = sketch_2.profile;
    cut_1.plane = sketch_2.plane;
    cut_1.distance = 10 mm;
    module Geometry.Sketches.Sketch sketch_3;
    sketch_3.plane = plane_xz.plane;
    sketch_3.entities = [
      "point p1 64.786mm 51.661mm",
      "point p2 69.318mm 49.548mm",
      "line l1 p1 p2",
      "point p3 54.103mm 16.921mm",
      "line l2 p2 p3",
      "point p4 49.572mm 19.034mm",
      "line l3 p3 p4",
      "line l4 p4 p1"
    ];
    module Geometry.Operations.ExtrudeCutThroughAll cut_2;
    cut_2.solid = cut_1.solid;
    cut_2.profile = sketch_3.profile;
    cut_2.plane = sketch_3.plane;
    module Geometry.Planes.PlaneFromFace plane_from_face1;
    plane_from_face1.solid = cut_2.solid;
    plane_from_face1.at = [Pick(52.0796 mm, -17.552 mm, 57.5857 mm, 0.4226, 0, 0.9063)];
    plane_from_face1.origin = "picked point";
    module Geometry.Sketches.Sketch sketch_4;
    sketch_4.plane = plane_from_face1.plane;
    sketch_4.entities = [
      "point p1 -10.448009mm -28.599932mm fixed",
      "point p2 17.551991mm -28.599932mm fixed",
      "line l1 p1 p2",
      "point p3 17.551991mm -19.020187mm fixed",
      "line l2 p2 p3",
      "point p4 -10.448009mm -19.020187mm fixed",
      "line l3 p3 p4",
      "line l4 p4 p1",
      "point p5 -10.448009mm -14.019808mm fixed",
      "point p6 17.551991mm -14.019808mm fixed",
      "line l5 p5 p6",
      "point p7 17.551991mm 0.980424mm fixed",
      "line l6 p6 p7",
      "point p8 -10.448009mm 0.980424mm fixed",
      "line l7 p7 p8",
      "line l8 p8 p5",
      "point p9 -3.448009mm -6.519576mm",
      "circle c1 p9 3mm",
      "point p10 10.551991mm -6.519576mm",
      "circle c2 p10 3mm",
      "dim dx p8 p9 #0",
      "dim dy p9 p7 #1",
      "dim dx p10 p6 #2",
      "dim dy p10 p7 #3",
      "dim radius c1 #4",
      "dim radius c2 #5",
      "construction l7",
      "construction l6",
      "construction l5",
      "construction l8",
      "construction l3",
      "construction l2",
      "construction l1",
      "construction l4"
    ];
    sketch_4.dimensions = [
      7 mm,
      7.5 mm,
      7 mm,
      7.5 mm,
      3 mm,
      3 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile extrude_2;
    extrude_2.profile = sketch_4.profile;
    extrude_2.plane = sketch_4.plane;
    extrude_2.distance = 6 mm;
    module Geometry.Boolean.BooleanUnion union_1;
    union_1.target = extrude_2.solid;
    union_1.tool = cut_2.solid;
  }
}