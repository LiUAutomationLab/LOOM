MT GridEdges {
  descriptor { usage Template; }
  about { summary "Straight axes along rectangular grid neighbors. Row-direction members precede column-direction members; each undirected edge occurs once."; useWhen "Use it to create straight lines connecting adjacent points in a rectangular grid of points."; }
  outputs {
    value List<List<Point>> grid source parameters.grid;
    output List<Line> lines source steps.all.items;
  }
  parameters { parameter List<List<Point>> grid required; }
  steps {
    module Collections.Grids.RelativePairs<Point> rowPairs;
    module Collections.Grids.RelativePairs<Point> columnPairs;
    module Geometry.Curves.ConnectPointPairs rowLines;
    module Geometry.Curves.ConnectPointPairs columnLines;
    module Collections.Lists.Flatten<Line> all;
    rowPairs.grid = inputs.grid; rowPairs.rowOffset = 1; rowPairs.columnOffset = 0;
    columnPairs.grid = inputs.grid; columnPairs.rowOffset = 0; columnPairs.columnOffset = 1;
    rowLines.startPoints = rowPairs.first; rowLines.endPoints = rowPairs.second;
    columnLines.startPoints = columnPairs.first; columnLines.endPoints = columnPairs.second;
    all.rows = [rowLines.lines,columnLines.lines];
  }
}
