MT Bearing {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A deep-groove ball bearing built along z, centred on z = 0: an outer ring and an inner ring (each a real ring with the bore through it), a ring of balls between them, and two side shields. Bore, outside diameter and width are parameters; the balls fill the gap between the rings."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter Length bore domain [0.002 m,0.3 m] default 0.008 m;
    parameter Length outer domain [0.006 m,0.4 m] default 0.022 m;
    parameter Length width domain [0.002 m,0.1 m] default 0.007 m;
    parameter Integer balls domain [4,24] default 7;
  }
  algorithm {
    let List<Solid> parts = [];
    let Length rIn = inputs.bore / 2;
    let Length rOut = inputs.outer / 2;
    let Length gap = (rOut - rIn) * 0.25;
    let Length mid = (rIn + rOut) / 2;
    let Length h = inputs.width / 2;
    module FoldingScooter.library.ScStrut outerBody;
    outerBody.x1 = 0 m;
    outerBody.y1 = 0 m;
    outerBody.z1 = 0 m - h;
    outerBody.x2 = 0 m;
    outerBody.y2 = 0 m;
    outerBody.z2 = h;
    outerBody.radius = rOut;
    outerBody.material = "Steel";
    module FoldingScooter.library.ScStrut outerHole;
    outerHole.x1 = 0 m;
    outerHole.y1 = 0 m;
    outerHole.z1 = 0 m - h - 0.0005 m;
    outerHole.x2 = 0 m;
    outerHole.y2 = 0 m;
    outerHole.z2 = h + 0.0005 m;
    outerHole.radius = rOut - gap;
    module Geometry.Boolean.BooleanDifference outerRing;
    outerRing.target = outerBody.solid;
    outerRing.tool = outerHole.solid;
    module FoldingScooter.library.ScStrut innerBody;
    innerBody.x1 = 0 m;
    innerBody.y1 = 0 m;
    innerBody.z1 = 0 m - h;
    innerBody.x2 = 0 m;
    innerBody.y2 = 0 m;
    innerBody.z2 = h;
    innerBody.radius = rIn + gap;
    innerBody.material = "Steel";
    module FoldingScooter.library.ScStrut innerHole;
    innerHole.x1 = 0 m;
    innerHole.y1 = 0 m;
    innerHole.z1 = 0 m - h - 0.0005 m;
    innerHole.x2 = 0 m;
    innerHole.y2 = 0 m;
    innerHole.z2 = h + 0.0005 m;
    innerHole.radius = rIn;
    module Geometry.Boolean.BooleanDifference innerRing;
    innerRing.target = innerBody.solid;
    innerRing.tool = innerHole.solid;
    module FoldingScooter.library.ScBall seed;
    seed.x = mid;
    seed.y = 0 m;
    seed.z = 0 m;
    seed.radius = gap * 0.95;
    seed.material = "Steel";
    module Geometry.Points.PointXYZ axisA;
    axisA.x = 0 m;
    axisA.y = 0 m;
    axisA.z = 0 m;
    module Geometry.Points.PointXYZ axisB;
    axisB.x = 0 m;
    axisB.y = 0 m;
    axisB.z = 1 m;
    module Geometry.Curves.TwoPointLine axis; axis.startPoint = axisA.point; axis.endPoint = axisB.point;
    module Geometry.Operations.CircularPattern ring;
    ring.solid = seed.solid;
    ring.axis = axis.line;
    ring.count = inputs.balls;
    append outerRing.solid to parts;
    append innerRing.solid to parts;
    for each piece in ring.solids { append piece to parts; }
  }
}
