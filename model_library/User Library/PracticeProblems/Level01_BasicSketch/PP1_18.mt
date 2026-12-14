MT PP1_18 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.18 (basic sketch and extrusion): two 155 x 32 x 20 mm rails with 10 mm raised blocks at one end, bridged by a 100 x 100 x 10 mm plate with a 45 mm hole. Expected volume 295296 mm3."; }
  methodSignature {
    output Solid solid source algorithm.body.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane plane_xz;
    plane_xz.orientation = "XZ";
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";

    // one rail: its side profile (front view) on a plane 26 mm in front of the XZ plane, extruded 32 mm outward
    module Geometry.Planes.OffsetPlane rail_plane;
    rail_plane.plane = plane_xz.plane;
    rail_plane.distance = 26 mm;
    module Geometry.Sketches.Sketch rail_sketch;
    rail_sketch.plane = rail_plane.plane;
    rail_sketch.entities = [
      "point p1 -58mm -20mm",
      "point p2 97mm -20mm",
      "point p3 97mm 10mm",
      "point p4 77mm 10mm",
      "point p5 77mm 0mm",
      "point p6 -58mm 0mm",
      "line l1 p1 p2",
      "line l2 p2 p3",
      "line l3 p3 p4",
      "line l4 p4 p5",
      "line l5 p5 p6",
      "line l6 p6 p1",
      "horizontal l1",
      "vertical l2",
      "horizontal l3",
      "vertical l4",
      "horizontal l5",
      "vertical l6",
      "online O l5",
      "dim dx p1 O #0",
      "dim dx p1 p2 #1",
      "dim dy p1 p6 #2",
      "dim dy p5 p4 #3",
      "dim dx p4 p3 #4"
    ];
    rail_sketch.dimensions = [
      58 mm,
      155 mm,
      20 mm,
      10 mm,
      20 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile rail;
    rail.profile = rail_sketch.profile;
    rail.plane = rail_sketch.plane;
    rail.distance = 32 mm;

    // the other rail: a mirrored copy across the XZ plane (MirrorSolid returns only the copy), joined to the first
    module Geometry.Points.PointXYZ origin_point;
    module Geometry.Operations.MirrorSolid rail_copy;
    rail_copy.solid = rail.solid;
    rail_copy.point = origin_point.point;
    rail_copy.ny = 1;

    // the 100 x 100 x 10 plate with its 45 mm hole, on top of the rails
    module Geometry.Sketches.Sketch plate_sketch;
    plate_sketch.plane = plane_xy.plane;
    plate_sketch.entities = [
      "point r1 -50mm -50mm",
      "point r2 50mm -50mm",
      "point r3 50mm 50mm",
      "point r4 -50mm 50mm",
      "line n1 r1 r2",
      "line n2 r2 r3",
      "line n3 r3 r4",
      "line n4 r4 r1",
      "horizontal n1",
      "vertical n2",
      "horizontal n3",
      "vertical n4",
      "dim dx r1 r2 #0",
      "dim dy r2 r3 #0",
      "dim dx r1 O #2",
      "dim dy r1 O #2",
      "point hc 0mm 0mm",
      "circle hole hc 22.5mm",
      "coincident O hc",
      "dim radius hole #1"
    ];
    plate_sketch.dimensions = [
      100 mm,
      22.5 mm,
      50 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile plate;
    plate.profile = plate_sketch.profile;
    plate.plane = plate_sketch.plane;
    plate.distance = 10 mm;

    module Geometry.Boolean.BooleanUnion plate_on_rail;
    plate_on_rail.target = rail.solid;
    plate_on_rail.tool = plate.solid;
    module Geometry.Boolean.BooleanUnion body;
    body.target = plate_on_rail.solid;
    body.tool = rail_copy.solid;
  }
}
