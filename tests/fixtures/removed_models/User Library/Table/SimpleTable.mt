MT SimpleTable {
  descriptor { version "0.1"; usage Instance; }
  about { summary "Simple parametric table: an oak tabletop on four round legs inset from its corners, with a plastic storage box and a hollow glass cup standing on the top."; }
  outputs {
    output Solid top source steps.topWood.solid;
    output List<Solid> legs source steps.legs.solids;
    output Solid box source steps.boxPlastic.solid;
    output Solid cup source steps.cupGlass.solid;
  }
  parameters {
    parameter Length tableLength domain [0.1 m,10 m] default 1.6 m;
    parameter Length tableWidth domain [0.1 m,10 m] default 0.9 m;
    parameter Length legHeight domain [0.1 m,3 m] default 0.72 m;
    parameter Length topThickness domain [0.01 m,0.5 m] default 0.04 m;
    parameter Length legRadius domain [0.005 m,0.3 m] default 0.04 m;
    parameter Length inset domain [0 m,1 m] default 0.08 m;
  }

  steps {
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

    // Storage box: 0.2 x 0.2 x 0.1 m, standing on the top 0.5 m in from the left end.
    module Geometry.Points.PointXYZ boxCorner;
    boxCorner.x = 0.5 m;
    boxCorner.y = inputs.tableWidth / 2 - 0.15 m;
    boxCorner.z = inputs.legHeight + inputs.topThickness;
    module Geometry.Solids.Box boxBody;
    boxBody.corner = boxCorner.point;
    boxBody.sizeX = 0.2 m; boxBody.sizeY = 0.2 m; boxBody.sizeZ = 0.1 m;

    // Glass cup: 80 mm across and 100 mm tall, 0.5 m in from the right end on the middle line,
    // hollowed by a 70 mm bore that leaves a 5 mm floor.
    module Geometry.Points.PointXYZ cupCenter;
    cupCenter.x = inputs.tableLength - 0.5 m; cupCenter.y = inputs.tableWidth / 2;
    cupCenter.z = inputs.legHeight + inputs.topThickness;
    module Geometry.Points.PointXYZ cupTop;
    cupTop.x = inputs.tableLength - 0.5 m; cupTop.y = inputs.tableWidth / 2; cupTop.z = inputs.legHeight + inputs.topThickness + 0.1 m;
    module Geometry.Curves.TwoPointLine cupAxis;
    cupAxis.startPoint = cupCenter.point; cupAxis.endPoint = cupTop.point;
    module Geometry.Solids.Cylinder cupOuter;
    cupOuter.axis = cupAxis.line; cupOuter.radius = 0.04 m;
    module Geometry.Points.PointXYZ cupFloor;
    cupFloor.x = inputs.tableLength - 0.5 m; cupFloor.y = inputs.tableWidth / 2; cupFloor.z = inputs.legHeight + inputs.topThickness + 0.005 m;
    module Geometry.Points.PointXYZ cupMouth;
    cupMouth.x = inputs.tableLength - 0.5 m; cupMouth.y = inputs.tableWidth / 2; cupMouth.z = inputs.legHeight + inputs.topThickness + 0.11 m;
    module Geometry.Curves.TwoPointLine cupBoreAxis;
    cupBoreAxis.startPoint = cupFloor.point; cupBoreAxis.endPoint = cupMouth.point;
    module Geometry.Solids.Cylinder cupBore;
    cupBore.axis = cupBoreAxis.line; cupBore.radius = 0.035 m;
    module Geometry.Boolean.BooleanDifference cupHollow;
    cupHollow.target = cupOuter.solid; cupHollow.tool = cupBore.solid;

    // Materials: oak top, ABS box, glass cup (the legs are left bare).
    module Geometry.Operations.AssignMaterial topWood;
    topWood.solid = top.solid; topWood.material = "Oak";
    module Geometry.Operations.AssignMaterial boxPlastic;
    boxPlastic.solid = boxBody.solid; boxPlastic.material = "ABS Plastic";
    module Geometry.Operations.AssignMaterial cupGlass;
    cupGlass.solid = cupHollow.solid; cupGlass.material = "Glass";
  }
}
