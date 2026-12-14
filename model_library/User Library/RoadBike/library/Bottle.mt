MT Bottle {
  // A part of the RoadBike: drawn standing on its base centre, its axis along Z.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A 750 ml cycling bottle (shorten takes height out of the straight above the grip: 18 mm makes a 620 ml bottle): a 74 mm body revolved from its section and shelled to 1 mm (open at the neck), and a push-pull cap with its nozzle revolved on the neck. Each body has its own material (solids)."; }

  methodSignature {
    values configuration;
    output List<Solid> solids source algorithm.parts;
  }

  configuration {
    parameter Length shorten domain [0 m,0.04 m] default 0 m;
  }

  algorithm {
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Points.PointXYZ axisLow;
    axisLow.x = 0 m; axisLow.y = 0 m; axisLow.z = -0.1 m;
    module Geometry.Points.PointXYZ axisHigh;
    axisHigh.x = 0 m; axisHigh.y = 0 m; axisHigh.z = 0.4 m;
    module Geometry.Curves.TwoPointLine axis;
    axis.startPoint = axisLow.point; axis.endPoint = axisHigh.point;

    // body: a waisted grip between the base and the shoulder, a rounded shoulder up to the 40 mm neck
    module Geometry.Sketches.Sketch bodySection;
    bodySection.plane = front.plane;
    bodySection.entities = [
      "point a 0mm 0mm", "point b 33mm 0mm", "point c 37mm 4mm", "point d 37mm 80mm", "point w 35mm 110mm",
      "point e 37mm 140mm", "point f 37mm 190mm", "point g 20mm 212mm", "point h 20mm 222mm", "point k 0mm 222mm",
      "line base a b", "line l1 b c", "line l2 c d", "spline grip d w e", "line l3 e f", "line l4 f g", "line l5 g h", "line top h k", "line centre k a",
      "fillet f1 f 12mm", "fillet f2 g 4mm", "fillet f3 c 2mm",
      "dim dx O f 37mm", "dim dy O f #0", "dim dx O g 20mm", "dim dy O g #1", "dim dx O h 20mm", "dim dy O h #2", "dim dx O k 0mm", "dim dy O k #2"
    ];
    bodySection.dimensions = [0.19 m - inputs.shorten, 0.212 m - inputs.shorten, 0.222 m - inputs.shorten];
    module Geometry.Solids.RevolveProfile bodyTurned;
    bodyTurned.profile = bodySection.profile; bodyTurned.axis = axis.line; bodyTurned.angle = 360 deg;
    module Geometry.Operations.ShellSolid bodyShell;
    bodyShell.solid = bodyTurned.solid; bodyShell.thickness = 0.001 m; bodyShell.open = "top";

    // cap: a ribbed collar over the neck, and the nozzle on top
    module Geometry.Sketches.Sketch capSection;
    capSection.plane = front.plane;
    capSection.entities = [
      "point a 20mm 212mm", "point b 22.5mm 212mm", "point c 22.5mm 236mm", "point d 7mm 240mm", "point e 6.5mm 256mm",
      "point f 0mm 256mm", "point g 0mm 222mm", "point h 20mm 222mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e f", "line l6 f g", "line l7 g h", "line l8 h a",
      "fillet f1 c 3mm", "fillet f2 e 2mm",
      "dim dx O a 20mm", "dim dy O a #0", "dim dx O b 22.5mm", "dim dy O b #0", "dim dx O c 22.5mm", "dim dy O c #1",
      "dim dx O d 7mm", "dim dy O d #2", "dim dx O e 6.5mm", "dim dy O e #3", "dim dx O f 0mm", "dim dy O f #3",
      "dim dx O g 0mm", "dim dy O g #4", "dim dx O h 20mm", "dim dy O h #4"
    ];
    capSection.dimensions = [0.212 m - inputs.shorten, 0.236 m - inputs.shorten, 0.24 m - inputs.shorten, 0.256 m - inputs.shorten,
      0.222 m - inputs.shorten];
    module Geometry.Solids.RevolveProfile capTurned;
    capTurned.profile = capSection.profile; capTurned.axis = axis.line; capTurned.angle = 360 deg;

    module Geometry.Operations.AssignMaterial body;
    body.solid = bodyShell.solid; body.material = "LDPE"; body.colour = "#f1f1ee";
    module Geometry.Operations.AssignMaterial cap;
    cap.solid = capTurned.solid; cap.material = "Polypropylene"; cap.colour = "#1b1c1e";
    let List<Solid> parts = [body.solid, cap.solid];
  }
}
