MT Headlight {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "The headlight on the front of the head, in world coordinates around the hinge point (hx, hz): a bracket against the hinge base, a tapered housing, a glass lens, six LEDs on a ring (one CircularPattern about the lamp's axis) and two mounting screws."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter Length hx domain [0.1 m,2 m] default 0.80 m;
    parameter Length hz domain [0.1 m,1 m] default 0.30 m;
  }
  algorithm {
    let List<Solid> parts = [];
    let Length lz = inputs.hz - 0.022 m;
    module FoldingScooter.library.ScRoundBlock bracket;
    bracket.x1 = inputs.hx + 0.032 m;
    bracket.y1 = 0 m - 0.014 m;
    bracket.z1 = lz - 0.01 m;
    bracket.x2 = inputs.hx + 0.042 m;
    bracket.y2 = 0.014 m;
    bracket.z2 = inputs.hz - 0.008 m;
    bracket.radius = 0.002 m;
    bracket.material = "Aluminium 6061";
    module FoldingScooter.library.ScRoundTaper housing;
    housing.x1 = inputs.hx + 0.042 m;
    housing.y1 = 0 m;
    housing.z1 = lz;
    housing.x2 = inputs.hx + 0.078 m;
    housing.y2 = 0 m;
    housing.z2 = lz;
    housing.radius1 = 0.015 m;
    housing.radius2 = 0.025 m;
    housing.edge = 0.002 m;
    housing.material = "ABS Plastic";
    module FoldingScooter.library.ScStrut lens;
    lens.x1 = inputs.hx + 0.078 m;
    lens.y1 = 0 m;
    lens.z1 = lz;
    lens.x2 = inputs.hx + 0.0795 m;
    lens.y2 = 0 m;
    lens.z2 = lz;
    lens.radius = 0.0245 m;
    lens.material = "Glass";
    append bracket.solid to parts; append housing.solid to parts; append lens.solid to parts;
    module FoldingScooter.library.ScStrut ledSeed;
    ledSeed.x1 = inputs.hx + 0.0765 m;
    ledSeed.y1 = 0 m;
    ledSeed.z1 = lz + 0.015 m;
    ledSeed.x2 = inputs.hx + 0.0778 m;
    ledSeed.y2 = 0 m;
    ledSeed.z2 = lz + 0.015 m;
    ledSeed.radius = 0.0025 m;
    ledSeed.material = "Glass #f6ecd0";
    module Geometry.Points.PointXYZ lampA;
    lampA.x = inputs.hx;
    lampA.y = 0 m;
    lampA.z = lz;
    module Geometry.Points.PointXYZ lampB;
    lampB.x = inputs.hx + 1 m;
    lampB.y = 0 m;
    lampB.z = lz;
    module Geometry.Curves.TwoPointLine lampAxis; lampAxis.startPoint = lampA.point; lampAxis.endPoint = lampB.point;
    module Geometry.Operations.CircularPattern leds;
    leds.solid = ledSeed.solid;
    leds.axis = lampAxis.line;
    leds.count = 6;
    for each piece in leds.solids { append piece to parts; }
    module FoldingScooter.library.ScrewAt mount;
    mount.x = inputs.hx + 0.037 m;
    mount.y = 0 m - 0.005 m;
    mount.z = inputs.hz - 0.008 m;
    mount.nx = 0;
    mount.ny = 0;
    mount.nz = 1;
    mount.diameter = 0.003 m;
    mount.length = 0.008 m;
    mount.count = 2;
    mount.dy = 0.01 m;
    for each piece in mount.parts { append piece to parts; }
  }
}
