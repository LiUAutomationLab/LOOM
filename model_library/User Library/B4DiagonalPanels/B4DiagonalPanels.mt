MT B4DiagonalPanels {
  descriptor { usage Template; }
  about { summary "Grid, diagonal neighbors and native triangular faces. Counts specify grid points; each valid diagonal produces one panel."; }
  outputs {
    output List<Surface> panels source steps.faces.panels;
    output List<List<Point>> grid source steps.grid.points;
    output List<List<Integer>> addresses source steps.diagonals.addresses;
    output List<List<Integer>> neighborAddresses source steps.diagonals.neighborAddresses;
  }
  parameters {
    parameter Integer rows domain [2,32] default 4;
    parameter Integer columns domain [2,32] default 5;
    parameter Length stepX domain [0.001 m,100 m] default 1 m;
    parameter Length stepY domain [0.001 m,100 m] default 1 m;
    parameter Length offset default 0.25 m;
  }

  steps {
    module Geometry.Points.RectangularGrid grid;
    module Collections.Grids.RelativePairs<Point> diagonals;
    module Geometry.Surfaces.OffsetTriangles faces;

    grid.rows = inputs.rows; grid.columns = inputs.columns;
    grid.stepX = inputs.stepX; grid.stepY = inputs.stepY;
    diagonals.grid = steps.grid.points;
    diagonals.rowOffset = 1; diagonals.columnOffset = 1;
    faces.first = steps.diagonals.first;
    faces.second = steps.diagonals.second;
    faces.addresses = steps.diagonals.addresses;
    faces.offset = inputs.offset;
  }
}
