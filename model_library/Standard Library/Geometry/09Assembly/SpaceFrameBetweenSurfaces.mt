MT SpaceFrameBetweenSurfaces {
  descriptor { usage Template; }
  naturalLanguage { summary "Square-pyramidal space-frame axes. Upper nodes are UV grid vertices; lower nodes are lower-surface cell centres. Each lower node connects to its four upper cell corners. This is an explicit MT topology, not a LunchBox equivalence claim."; }
  methodSignature {
    input Surface upperSurface source configuration.upperSurface;
    input Surface lowerSurface source configuration.lowerSurface;
    input Integer uDivisions source configuration.uDivisions;
    input Integer vDivisions source configuration.vDivisions;
    output List<Line> upperLines source algorithm.upperEdges.lines;
    output List<Line> lowerLines source algorithm.lowerEdges.lines;
    output List<Line> webLines source algorithm.flatWeb.items;
    output List<List<Line>> cellWebs source algorithm.webGroups;
    output List<List<Point>> upperNodes source algorithm.upper.points;
    output List<List<Point>> lowerNodes source algorithm.lower.points;
    output List<Point> supportNodes source algorithm.corners.items;
    output List<List<Integer>> cellAddresses source algorithm.cells.addresses;
  }
  configuration {
    parameter Surface upperSurface required;
    parameter Surface lowerSurface required;
    parameter Integer uDivisions domain [2,12] default 4;
    parameter Integer vDivisions domain [2,12] default 4;
  }
  algorithm {
    module Geometry.Surfaces.SampleGrid upper;
    module Geometry.Surfaces.SampleCellCenters lower;
    module Collections.Grids.CellCorners<Point> cells;
    module Collections.Grids.CornerItems<Point> corners;
    module Geometry.Curves.GridEdges upperEdges;
    module Geometry.Curves.GridEdges lowerEdges;
    module Collections.Lists.Flatten<Line> flatWeb;
    upper.surface = inputs.upperSurface;
    upper.rows = inputs.uDivisions + 1; upper.columns = inputs.vDivisions + 1;
    lower.surface = inputs.lowerSurface;
    lower.uDivisions = inputs.uDivisions; lower.vDivisions = inputs.vDivisions;
    cells.grid = upper.points; corners.grid = upper.points;
    upperEdges.grid = upper.points; lowerEdges.grid = lower.points;
    let List<List<Line>> webGroups = [];
    for each address in cells.addresses {
      module Geometry.Assembly.PyramidalCellWeb web;
      web.lower = lower.points[address[0]][address[1]];
      web.corner00 = upper.points[address[0]][address[1]];
      web.corner10 = upper.points[address[0]+1][address[1]];
      web.corner01 = upper.points[address[0]][address[1]+1];
      web.corner11 = upper.points[address[0]+1][address[1]+1];
      append web.lines to webGroups;
    }
    flatWeb.rows = algorithm.webGroups;
  }
}
