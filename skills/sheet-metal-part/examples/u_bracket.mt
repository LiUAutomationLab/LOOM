// expected volume: 14118.3 mm3
// Volume = folded part + flat pattern. Folded: 30*2*(60 + 2*25) + 2*(pi/4)*(4^2-2^2)*30 (bends) - 2*pi*2.75^2*2 (M5 holes) = 7070.5;
// flat: 30*2*(60 + 2*25 + 2*(pi/2)*(2+0.44*2)) - 95.0 = 7047.9; together 14118.3 mm3 (the flat is shorter: bend allowance on the K-factor line).
MT SheetBracket {
  descriptor { usage Template; }
  naturalLanguage { summary "Skill example (sheet-metal-part): a U bracket folded from 2 mm sheet. A base flange from one sketch, two edge flanges picked by sketch points on the base's top edges, two holes as one hole series, and the flat pattern for cutting."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.bracket.solid;
    output Solid flat source algorithm.flat.solid;
  }
  configuration {
    parameter Length length domain [0.02 m,1 m] default 60 mm;
    parameter Length width domain [0.01 m,1 m] default 30 mm;
    parameter Length height domain [0.005 m,0.5 m] default 25 mm;
    parameter Length thickness domain [0.0005 m,0.01 m] default 2 mm;
    parameter Length bendRadius domain [0.0005 m,0.05 m] default 2 mm;
    parameter Length holeSpacing domain [0.005 m,1 m] default 36 mm;
  }
  algorithm {
    // Base flange: the flat blank of the base, sketched once; it carries thickness, bend radius and K-factor
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch baseOutline;
    baseOutline.plane = top.plane;
    baseOutline.entities = ["rectangle edge centre O #0 #1"];
    baseOutline.dimensions = [inputs.length, inputs.width];
    module Geometry.SheetMetal.BaseFlange base;
    base.profile = baseOutline.profile; base.plane = top.plane;
    base.thickness = inputs.thickness; base.bendRadius = inputs.bendRadius; base.kFactor = 0.44;

    // Two walls: each edge is picked by a point on it, on the base's top face (the side the flange bends toward)
    module Geometry.Planes.OffsetPlane topFace;
    topFace.plane = top.plane; topFace.distance = inputs.thickness;
    module Geometry.Points.PointXYZ rightEdge;
    rightEdge.x = inputs.length / 2; rightEdge.y = 0 m; rightEdge.z = inputs.thickness;
    module Geometry.Points.PointXYZ leftEdge;
    leftEdge.x = -inputs.length / 2; leftEdge.y = 0 m; leftEdge.z = inputs.thickness;
    module Geometry.SheetMetal.EdgeFlange walls;
    walls.sheet = base.solid; walls.at = [rightEdge.point, leftEdge.point]; walls.length = inputs.height;

    // Two M5 clearance holes in the base, one hole series at sketched centres
    module Geometry.Sketches.Sketch holeCentres;
    holeCentres.plane = topFace.plane;
    holeCentres.entities = ["point h1 0.018 0", "point h2 -0.018 0", "dim dx O h1 #0", "dim dx h2 O #0", "dim dy O h1 0mm", "dim dy O h2 0mm"];
    holeCentres.dimensions = [inputs.holeSpacing / 2];
    module Geometry.Sketches.SketchPoints holePoints;
    holePoints.plane = holeCentres.plane;
    module Geometry.Hardware.IsoHoleSeries bracket;
    bracket.solid = walls.solid; bracket.at = holePoints.points; bracket.size = "M5";

    // The blank as cut from the sheet
    module Geometry.SheetMetal.FlatPattern flat;
    flat.sheet = bracket.solid;
  }
}
