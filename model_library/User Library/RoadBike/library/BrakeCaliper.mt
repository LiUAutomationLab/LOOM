MT BrakeCaliper {
  // A part of the RoadBike: drawn with the middle of the rotor's braking band on the origin, the rotor in the XZ plane, z out from the hub.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A two-piston hydraulic disc caliper: a body sketched in section as a U over the rotor (0.6 mm pad clearance each side), 40 mm long, its edges rounded, two M5 post-mount threads in its outboard face, and a mounting foot reaching outboard (-Y) where it is fixed to a fork blade instead."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.ported.solid;
  }

  configuration {
    parameter Length footReach domain [0 m,0.03 m] default 0.012 m;
  }

  algorithm {
    module Geometry.Planes.StandardPlane side;
    side.orientation = "YZ";
    module Geometry.Sketches.Sketch section;
    section.plane = side.plane;
    section.entities = [
      "point a -14mm -14mm", "point b -1.5mm -14mm", "point c -1.5mm 12mm", "point d 1.5mm 12mm",
      "point e 1.5mm -14mm", "point f 9.5mm -14mm", "point g 9.5mm 20mm", "point h -14mm 20mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e f", "line l6 f g", "line l7 g h", "line l8 h a"
    ];
    module Geometry.Solids.ExtrudeClosedProfile bodyBlank;
    bodyBlank.profile = section.profile; bodyBlank.plane = side.plane;
    bodyBlank.startOffset = -0.02 m; bodyBlank.distance = 0.04 m;
    module Geometry.Operations.FilletEdges body;
    body.solid = bodyBlank.solid; body.radius = 0.001 m;

    // mounting foot: a block on the inboard half reaching footReach further inboard
    module Geometry.Sketches.Sketch footOutline;
    footOutline.plane = side.plane;
    footOutline.entities = [
      "point p -10mm -10mm", "dim dx O p #0", "dim dy O p -10mm",
      "rectangle foot p #1 18mm"
    ];
    footOutline.dimensions = [-0.012 m - inputs.footReach, inputs.footReach + 0.002 m];
    module Geometry.Solids.ExtrudeClosedProfile foot;
    foot.profile = footOutline.profile; foot.plane = side.plane;
    foot.startOffset = -0.018 m; foot.distance = 0.036 m;

    module Geometry.Boolean.BooleanUnion assembled;
    assembled.target = body.solid; assembled.tool = foot.solid;
    // post-mount threads: two M5 tap drills (4.2 mm, 9 mm deep) in the outboard half's face, 24 mm apart, for the screws through the frame
    let List<Solid> taps = [];
    for each lx in [-0.012 m, 0.012 m] {
      module Geometry.Points.PointXYZ tapMouth;
      tapMouth.x = lx; tapMouth.y = -0.015 m; tapMouth.z = 0.003 m;
      module Geometry.Points.PointXYZ tapEnd;
      tapEnd.x = lx; tapEnd.y = -0.006 m; tapEnd.z = 0.003 m;
      module Geometry.Curves.TwoPointLine tapAxis;
      tapAxis.startPoint = tapMouth.point; tapAxis.endPoint = tapEnd.point;
      module Geometry.Solids.Cylinder tapDrill;
      tapDrill.axis = tapAxis.line; tapDrill.radius = 0.0021 m;
      append tapDrill.solid to taps;
    }
    module Geometry.Boolean.BooleanDifference tapped;
    tapped.target = assembled.solid; tapped.tool = taps[0]; tapped.tools = [taps[1]];
    module Geometry.Operations.AssignMaterial caliper;
    caliper.solid = tapped.solid; caliper.material = "Aluminium 6061"; caliper.colour = "#26272a";

    // the hose port: the banjo on the outboard half's top, the hose leaving outward (out from the hub)
    module Geometry.Points.DirectedPoint banjo;
    banjo.x = -0.018 m; banjo.y = -0.008 m; banjo.z = 0.02 m; banjo.dx = 0; banjo.dy = 0; banjo.dz = 1;
    module Geometry.Pipes.PortAt ported;
    ported.solid = caliper.solid; ported.at = banjo.point; ported.name = "hose"; ported.kind = "hose"; ported.size = 0.005 m;
  }
}
