MT SimpleTable {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "Simple parametric table: a rectangular tabletop extruded upward and four circular legs placed near its corners."; }
  methodSignature {
    values configuration;
    output Solid top source algorithm.topWood.solid;
    output List<Solid> legs source algorithm.legs.solids;
    output Solid box source algorithm.boxPlastic.solid;
output Solid cup source algorithm.cupGlass.solid;
  }
  configuration {
    parameter Length tableLength domain [0.1 m,10 m] default 1.6 m;
    parameter Length tableWidth domain [0.1 m,10 m] default 0.9 m;
    parameter Length legHeight domain [0.1 m,3 m] default 0.72 m;
    parameter Length topThickness domain [0.01 m,0.5 m] default 0.04 m;
    parameter Length legRadius domain [0.005 m,0.3 m] default 0.04 m;
    parameter Length inset domain [0 m,1 m] default 0.08 m;
  }

  algorithm {
    module Geometry.Solids.PlanarQuadPlate top;
    module Geometry.Points.RectangularGrid corners;
    module Collections.Lists.Flatten<Point> cornerList;
    module Geometry.Points.MovePoints raised;
    module Geometry.Assembly.SupportColumns legs;

    // Tabletop: plate on four corners at leg height, extruded upward by its thickness.
    top.ax = 0 m; top.ay = 0 m; top.az = inputs.legHeight;
    top.bx = inputs.tableLength; top.by = 0 m; top.bz = inputs.legHeight;
    top.cx = inputs.tableLength; top.cy = inputs.tableWidth; top.cz = inputs.legHeight;
    top.dx = 0 m; top.dy = inputs.tableWidth; top.dz = inputs.legHeight;
    top.thickness = inputs.topThickness;

    // Four leg tops: 2x2 grid inset from the tabletop corners, lifted to leg height.
    corners.rows = 2; corners.columns = 2;
    corners.stepX = inputs.tableLength - 2 * inputs.inset;
    corners.stepY = inputs.tableWidth - 2 * inputs.inset;
    cornerList.rows = corners.points;
    raised.points = cornerList.items;
    raised.dx = inputs.inset; raised.dy = inputs.inset; raised.dz = inputs.legHeight;
    legs.nodes = raised.points;
    legs.groundZ = 0 m;
    legs.radius = inputs.legRadius;
    module Geometry.Points.PointXYZ boxCorner;
    boxCorner.x = 0.5 m;
    boxCorner.y = 0.3 m;
    boxCorner.z = inputs.legHeight + inputs.topThickness;
    module Geometry.Solids.Box box_1;
    box_1.corner = boxCorner.point;
    box_1.sizeX = 0.2 m;
    box_1.sizeY = 0.2 m;
    box_1.sizeZ = 0.1 m;
    module Geometry.Points.PointXYZ cupCenter;
    cupCenter.x = 1.1 m;
    cupCenter.y = 0.45 m;
    cupCenter.z = inputs.legHeight + inputs.topThickness;
    module Geometry.Points.PointXYZ cupTop;
    cupTop.x = 1.1 m;
    cupTop.y = 0.45 m;
    cupTop.z = inputs.legHeight + inputs.topThickness + 0.1 m;
module Geometry.Curves.TwoPointLine cupAxis;
cupAxis.startPoint = cupCenter.point; cupAxis.endPoint = cupTop.point;
module Geometry.Solids.Cylinder cupOuter;
cupOuter.axis = cupAxis.line; cupOuter.radius = 0.04 m;
module Geometry.Points.PointXYZ cupFloor;
cupFloor.x = 1.1 m; cupFloor.y = 0.45 m; cupFloor.z = inputs.legHeight + inputs.topThickness + 0.005 m;
module Geometry.Points.PointXYZ cupMouth;
cupMouth.x = 1.1 m; cupMouth.y = 0.45 m; cupMouth.z = inputs.legHeight + inputs.topThickness + 0.11 m;
module Geometry.Curves.TwoPointLine cupBoreAxis;
cupBoreAxis.startPoint = cupFloor.point; cupBoreAxis.endPoint = cupMouth.point;
module Geometry.Solids.Cylinder cupBore;
cupBore.axis = cupBoreAxis.line; cupBore.radius = 0.035 m;
module Geometry.Boolean.BooleanDifference cupHollow;
cupHollow.target = cupOuter.solid; cupHollow.tool = cupBore.solid;
module Geometry.Operations.AssignMaterial cupGlass;
cupGlass.solid = cupHollow.solid; cupGlass.material = "Glass";
module Geometry.Operations.AssignMaterial topWood;
topWood.solid = top.solid; topWood.material = "Oak";
module Geometry.Operations.AssignMaterial boxPlastic;
boxPlastic.solid = box_1.solid; boxPlastic.material = "ABS Plastic";
  }
}
