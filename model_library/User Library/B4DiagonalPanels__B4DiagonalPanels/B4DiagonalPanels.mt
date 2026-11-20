MT B4DiagonalPanels {
  descriptor { usage Template; }
  naturalLanguage { summary "Grid, diagonal neighbors and native triangular faces. Counts specify grid points; each valid diagonal produces one panel."; }
  methodSignature {
    input Integer rows source configuration.rows;
    input Integer columns source configuration.columns;
    input Length stepX source configuration.stepX;
    input Length stepY source configuration.stepY;
    input Length offset source configuration.offset;
    output List<Surface> panels source algorithm.faces.panels;
    output List<List<Point>> grid source algorithm.grid.points;
    output List<List<Integer>> addresses source algorithm.diagonals.addresses;
    output List<List<Integer>> neighborAddresses source algorithm.diagonals.neighborAddresses;
  }
  configuration {
    parameter Integer rows domain [2,32] default 4;
    parameter Integer columns domain [2,32] default 5;
    parameter Length stepX domain [0.001 m,100 m] default 1 m;
    parameter Length stepY domain [0.001 m,100 m] default 1 m;
    parameter Length offset default 0.25 m;
  }

  algorithm {
    module Geometry.Points.RectangularGrid grid;
    module Collections.Grids.RelativePairs<Point> diagonals;
    module Geometry.Surfaces.OffsetTriangles faces;

    grid.rows = inputs.rows; grid.columns = inputs.columns;
    grid.stepX = inputs.stepX; grid.stepY = inputs.stepY;
    diagonals.grid = algorithm.grid.points;
    diagonals.rowOffset = 1; diagonals.columnOffset = 1;
    faces.first = algorithm.diagonals.first;
    faces.second = algorithm.diagonals.second;
    faces.addresses = algorithm.diagonals.addresses;
    faces.offset = inputs.offset;
  }
}
