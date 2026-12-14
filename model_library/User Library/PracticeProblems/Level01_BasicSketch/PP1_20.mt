MT PP1_20 {
  descriptor { usage Template; }
  naturalLanguage { summary "Practice problem 1.20 (basic sketch and extrusion): a 110 mm disc, 10 mm thick, with a 32 mm centre hole; two 12 x 20 mm bars on top and two crosswise below, each tangent to the hole and running out to the disc edge. Expected volume 177882 mm3."; }
  methodSignature {
    output Solid solid source algorithm.body.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane plane_xy;
    plane_xy.orientation = "XY";
    module Geometry.Points.PointXYZ origin_point;

    // disc with its centre hole
    module Geometry.Sketches.Sketch disc_sketch;
    disc_sketch.plane = plane_xy.plane;
    disc_sketch.entities = [
      "point c 0mm 0mm",
      "circle rim c 55mm",
      "circle bore c 16mm",
      "coincident O c",
      "dim radius rim #0",
      "dim radius bore #1"
    ];
    disc_sketch.dimensions = [
      55 mm,
      16 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile disc;
    disc.profile = disc_sketch.profile;
    disc.plane = disc_sketch.plane;
    disc.distance = 10 mm;

    // top bar: 12 wide, its inner side tangent to the 32 mm hole (x = 16 mm), its outer corners on the disc rim:
    // length 2 * sqrt(55^2 - 28^2) = 94.6784 mm (the sketch has no construction circle to snap the corners to)
    module Geometry.Planes.OffsetPlane top_plane;
    top_plane.plane = plane_xy.plane;
    top_plane.distance = 10 mm;
    module Geometry.Sketches.Sketch top_bar_sketch;
    top_bar_sketch.plane = top_plane.plane;
    top_bar_sketch.entities = [
      "point t1 16mm -47.3392mm",
      "point t2 28mm -47.3392mm",
      "point t3 28mm 47.3392mm",
      "point t4 16mm 47.3392mm",
      "line u1 t1 t2",
      "line u2 t2 t3",
      "line u3 t3 t4",
      "line u4 t4 t1",
      "horizontal u1",
      "vertical u2",
      "horizontal u3",
      "vertical u4",
      "dim dx O t1 #0",
      "dim dx t1 t2 #1",
      "dim dy t2 t3 #2",
      "dim dy t1 O #3"
    ];
    top_bar_sketch.dimensions = [
      16 mm,
      12 mm,
      94.6784 mm,
      47.3392 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile top_bar;
    top_bar.profile = top_bar_sketch.profile;
    top_bar.plane = top_bar_sketch.plane;
    top_bar.distance = 20 mm;
    module Geometry.Operations.MirrorSolid top_bar_copy;
    top_bar_copy.solid = top_bar.solid;
    top_bar_copy.point = origin_point.point;
    top_bar_copy.nx = 1;
    top_bar_copy.ny = 0;

    // bottom bar: the same bar turned 90 degrees, hanging 20 mm below the disc
    module Geometry.Sketches.Sketch bottom_bar_sketch;
    bottom_bar_sketch.plane = plane_xy.plane;
    bottom_bar_sketch.entities = [
      "point d1 -47.3392mm 16mm",
      "point d2 47.3392mm 16mm",
      "point d3 47.3392mm 28mm",
      "point d4 -47.3392mm 28mm",
      "line e1 d1 d2",
      "line e2 d2 d3",
      "line e3 d3 d4",
      "line e4 d4 d1",
      "horizontal e1",
      "vertical e2",
      "horizontal e3",
      "vertical e4",
      "dim dy O d1 #0",
      "dim dy d2 d3 #1",
      "dim dx d1 d2 #2",
      "dim dx d1 O #3"
    ];
    bottom_bar_sketch.dimensions = [
      16 mm,
      12 mm,
      94.6784 mm,
      47.3392 mm
    ];
    module Geometry.Solids.ExtrudeClosedProfile bottom_bar;
    bottom_bar.profile = bottom_bar_sketch.profile;
    bottom_bar.plane = bottom_bar_sketch.plane;
    bottom_bar.distance = -20 mm;
    module Geometry.Operations.MirrorSolid bottom_bar_copy;
    bottom_bar_copy.solid = bottom_bar.solid;
    bottom_bar_copy.point = origin_point.point;
    bottom_bar_copy.ny = 1;

    module Geometry.Boolean.BooleanUnion with_top;
    with_top.target = disc.solid;
    with_top.tool = top_bar.solid;
    module Geometry.Boolean.BooleanUnion with_top2;
    with_top2.target = with_top.solid;
    with_top2.tool = top_bar_copy.solid;
    module Geometry.Boolean.BooleanUnion with_bottom;
    with_bottom.target = with_top2.solid;
    with_bottom.tool = bottom_bar.solid;
    module Geometry.Boolean.BooleanUnion body;
    body.target = with_bottom.solid;
    body.tool = bottom_bar_copy.solid;
  }
}
