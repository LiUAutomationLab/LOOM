MT PP2_01 {
  descriptor { usage Template; }
  naturalLanguage { summary "Complex tier 2.1 (create bench, docs/harness/17): a ribbed angle bracket. A base plate 80 x 50 x 8 mm with its two front corners rounded R10, an upright wall 80 wide, 8 thick and 60 high standing on the back of the base, two triangular ribs 6 mm thick joining the wall to the base, two 9 mm holes down through the base and two 9 mm holes through the wall."; }
  methodSignature {
    output Solid solid source algorithm.wallHoles.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Planes.StandardPlane planeXY;
    planeXY.orientation = "XY";
    module Geometry.Sketches.Sketch baseSketch;
    baseSketch.plane = planeXY.plane;
    baseSketch.entities = [
      "point p1 10mm 0mm fixed", "point p2 70mm 0mm fixed", "point c2 70mm 10mm fixed", "point p3 80mm 10mm fixed",
      "point p4 80mm 50mm fixed", "point p5 0mm 50mm fixed", "point p6 0mm 10mm fixed", "point c6 10mm 10mm fixed",
      "line l1 p1 p2", "arc a2 c2 p2 p3", "line l3 p3 p4", "line l4 p4 p5", "line l5 p5 p6", "arc a6 c6 p6 p1"
    ];
    module Geometry.Solids.ExtrudeClosedProfile base;
    base.profile = baseSketch.profile;
    base.plane = baseSketch.plane;
    base.distance = 8 mm;

    module Geometry.Points.PointXYZ wallCorner;
    wallCorner.x = 0 mm;
    wallCorner.y = 42 mm;
    wallCorner.z = 8 mm;
    module Geometry.Solids.Box wall;
    wall.corner = wallCorner.point;
    wall.sizeX = 80 mm;
    wall.sizeY = 8 mm;
    wall.sizeZ = 60 mm;
    module Geometry.Boolean.BooleanUnion angle;
    angle.target = base.solid;
    angle.tool = wall.solid;

    module Geometry.Planes.StandardPlane planeYZ;
    planeYZ.orientation = "YZ";
    module Geometry.Sketches.Sketch ribSketch;
    ribSketch.plane = planeYZ.plane;
    ribSketch.entities = ["point r1 12mm 8mm fixed", "point r2 42mm 8mm fixed", "point r3 42mm 38mm fixed", "line k1 r1 r2", "line k2 r2 r3", "line k3 r3 r1"];
    module Geometry.Solids.ExtrudeClosedProfile ribShape;
    ribShape.profile = ribSketch.profile;
    ribShape.plane = ribSketch.plane;
    ribShape.distance = 6 mm;
    module Geometry.Operations.TranslateSolid leftRib;
    leftRib.solid = ribShape.solid;
    leftRib.dx = 10 mm;
    leftRib.dy = 0 mm;
    leftRib.dz = 0 mm;
    module Geometry.Operations.TranslateSolid rightRib;
    rightRib.solid = ribShape.solid;
    rightRib.dx = 64 mm;
    rightRib.dy = 0 mm;
    rightRib.dz = 0 mm;
    module Geometry.Boolean.BooleanUnion withLeftRib;
    withLeftRib.target = angle.solid;
    withLeftRib.tool = leftRib.solid;
    module Geometry.Boolean.BooleanUnion ribbed;
    ribbed.target = withLeftRib.solid;
    ribbed.tool = rightRib.solid;

    module Geometry.Points.PointXYZ bh1Top;
    bh1Top.x = 25 mm;
    bh1Top.y = 22 mm;
    bh1Top.z = 9 mm;
    module Geometry.Points.PointXYZ bh1Bottom;
    bh1Bottom.x = 25 mm;
    bh1Bottom.y = 22 mm;
    bh1Bottom.z = -1 mm;
    module Geometry.Curves.TwoPointLine bh1Axis;
    bh1Axis.startPoint = bh1Top.point;
    bh1Axis.endPoint = bh1Bottom.point;
    module Geometry.Solids.Cylinder bh_1;
    bh_1.axis = bh1Axis.line;
    bh_1.radius = 4.5 mm;
    module Geometry.Points.PointXYZ bh2Top;
    bh2Top.x = 55 mm;
    bh2Top.y = 22 mm;
    bh2Top.z = 9 mm;
    module Geometry.Points.PointXYZ bh2Bottom;
    bh2Bottom.x = 55 mm;
    bh2Bottom.y = 22 mm;
    bh2Bottom.z = -1 mm;
    module Geometry.Curves.TwoPointLine bh2Axis;
    bh2Axis.startPoint = bh2Top.point;
    bh2Axis.endPoint = bh2Bottom.point;
    module Geometry.Solids.Cylinder bh_2;
    bh_2.axis = bh2Axis.line;
    bh_2.radius = 4.5 mm;
    module Geometry.Boolean.BooleanDifference baseHole_1;
    baseHole_1.target = ribbed.solid;
    baseHole_1.tool = bh_1.solid;
    module Geometry.Boolean.BooleanDifference baseHoles;
    baseHoles.target = baseHole_1.solid;
    baseHoles.tool = bh_2.solid;

    module Geometry.Points.PointXYZ wh1Front;
    wh1Front.x = 25 mm;
    wh1Front.y = 41 mm;
    wh1Front.z = 48 mm;
    module Geometry.Points.PointXYZ wh1Back;
    wh1Back.x = 25 mm;
    wh1Back.y = 51 mm;
    wh1Back.z = 48 mm;
    module Geometry.Curves.TwoPointLine wh1Axis;
    wh1Axis.startPoint = wh1Front.point;
    wh1Axis.endPoint = wh1Back.point;
    module Geometry.Solids.Cylinder wh_1;
    wh_1.axis = wh1Axis.line;
    wh_1.radius = 4.5 mm;
    module Geometry.Points.PointXYZ wh2Front;
    wh2Front.x = 55 mm;
    wh2Front.y = 41 mm;
    wh2Front.z = 48 mm;
    module Geometry.Points.PointXYZ wh2Back;
    wh2Back.x = 55 mm;
    wh2Back.y = 51 mm;
    wh2Back.z = 48 mm;
    module Geometry.Curves.TwoPointLine wh2Axis;
    wh2Axis.startPoint = wh2Front.point;
    wh2Axis.endPoint = wh2Back.point;
    module Geometry.Solids.Cylinder wh_2;
    wh_2.axis = wh2Axis.line;
    wh_2.radius = 4.5 mm;
    module Geometry.Boolean.BooleanDifference wallHole_1;
    wallHole_1.target = baseHoles.solid;
    wallHole_1.tool = wh_1.solid;
    module Geometry.Boolean.BooleanDifference wallHoles;
    wallHoles.target = wallHole_1.solid;
    wallHoles.tool = wh_2.solid;
  }
}
