MT Table {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "Simple parametric table: a rectangular tabletop extruded upward and four circular legs placed near its corners."; }
  methodSignature {
    value Length tableLength source configuration.tableLength;
    value Length tableWidth source configuration.tableWidth;
    value Length legHeight source configuration.legHeight;
    value Length topThickness source configuration.topThickness;
    value Length legRadius source configuration.legRadius;
    value Length inset source configuration.inset;
    output Solid top source algorithm.top.solid;
    output List<Solid> legs source algorithm.legs.solids;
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
  }
}
