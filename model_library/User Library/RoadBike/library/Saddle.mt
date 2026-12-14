MT Saddle {
  // A part of the RoadBike: drawn with the rail clamp point (under the rails) on the origin, x forward, z up.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A road saddle: an 8 mm shell extruded from a spline outline (narrow nose, wide rear) and rounded, on two bent 7 mm rails 43 mm apart that run under it from the nose to the tail."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.saddle.solid;
  }

  configuration { }

  algorithm {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch shellOutline;
    shellOutline.plane = top.plane;
    shellOutline.entities = [
      "point n 145mm 0mm", "point n1 115mm 24mm", "point m1 20mm 30mm", "point r1 -70mm 62mm", "point t1 -125mm 66mm",
      "point t -140mm 0mm", "point t2 -125mm -66mm", "point r2 -70mm -62mm", "point m2 20mm -30mm", "point n2 115mm -24mm",
      "spline edge n n1 m1 r1 t1 t t2 r2 m2 n2 n"
    ];
    module Geometry.Solids.ExtrudeClosedProfile shellBlank;
    shellBlank.profile = shellOutline.profile; shellBlank.plane = top.plane;
    shellBlank.startOffset = 0.03 m; shellBlank.distance = 0.008 m;
    module Geometry.Operations.FilletEdges shell;
    shell.solid = shellBlank.solid; shell.radius = 0.003 m;

    // rails: bent rods from the tail down under the clamp and up into the nose
    let List<Solid> rails = [];
    for each s in [-1, 1] {
      module Geometry.Points.PointXYZ tail;
      tail.x = -0.105 m; tail.y = s * 0.03 m; tail.z = 0.034 m;
      module Geometry.Points.PointXYZ rearBend;
      rearBend.x = -0.06 m; rearBend.y = s * 0.0215 m; rearBend.z = 0.0035 m;
      module Geometry.Points.PointXYZ frontBend;
      frontBend.x = 0.05 m; frontBend.y = s * 0.0215 m; frontBend.z = 0.0035 m;
      module Geometry.Points.PointXYZ nose;
      nose.x = 0.115 m; nose.y = s * 0.012 m; nose.z = 0.034 m;
      module Geometry.Weldments.BentTube rail;
      rail.points = [tail.point, rearBend.point, frontBend.point, nose.point];
      rail.diameter = 0.007 m; rail.wall = 0 m; rail.radius = 0.02 m; rail.material = "Steel";
      append rail.solid to rails;
    }

    module Geometry.Boolean.BooleanUnion assembled;
    assembled.target = shell.solid; assembled.tool = shell.solid; assembled.tools = rails;
    module Geometry.Operations.AssignMaterial saddle;
    saddle.solid = assembled.solid; saddle.material = "Nylon"; saddle.colour = "#5a3b2a";
  }
}
