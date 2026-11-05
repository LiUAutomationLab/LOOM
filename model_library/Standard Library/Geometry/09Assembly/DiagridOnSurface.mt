MT DiagridOnSurface {
  descriptor { usage Template; }
  naturalLanguage { summary "One alternating straight diagonal per sampled UV cell. Phase selects the retained checkerboard node parity; this explicitly declared pattern is not a LunchBox equivalence claim."; }
  methodSignature {
    input Surface surface source configuration.surface;
    input Integer uDivisions source configuration.uDivisions;
    input Integer vDivisions source configuration.vDivisions;
    input Integer phase source configuration.phase;
    output List<Line> lines source algorithm.lines;
    output List<Point> nodes source algorithm.nodes;
    output List<List<Integer>> cellAddresses source algorithm.cells.addresses;
    output List<List<Integer>> nodeAddresses source algorithm.nodeAddresses;
  }
  configuration {
    parameter Surface surface required;
    parameter Integer uDivisions domain [1,12] default 4;
    parameter Integer vDivisions domain [1,12] default 4;
    parameter Integer phase domain [0,1] default 0;
  }
  algorithm {
    module Geometry.Surfaces.SampleGrid grid;
    module Collections.Grids.CellCorners<Point> cells;
    grid.surface = inputs.surface;
    grid.rows = inputs.uDivisions + 1; grid.columns = inputs.vDivisions + 1;
    cells.grid = grid.points;
    let List<Line> lines = [];
    for each address in cells.addresses {
      if (address[0] + address[1] + inputs.phase) % 2 == 0 {
        module Geometry.Curves.TwoPointLine diagonal;
        diagonal.startPoint = grid.points[address[0]][address[1]];
        diagonal.endPoint = grid.points[address[0]+1][address[1]+1];
        append diagonal.line to lines;
      } else {
        module Geometry.Curves.TwoPointLine diagonal;
        diagonal.startPoint = grid.points[address[0]+1][address[1]];
        diagonal.endPoint = grid.points[address[0]][address[1]+1];
        append diagonal.line to lines;
      }
    }
    let List<Point> nodes = [];
    let List<List<Integer>> nodeAddresses = [];
    for each row in range(inputs.uDivisions + 1) {
      for each column in range(inputs.vDivisions + 1) {
        if (row + column + inputs.phase) % 2 == 0 {
          append grid.points[row][column] to nodes;
          append [row,column] to nodeAddresses;
        }
      }
    }
  }
}
