MT PrismaticSkeleton {
  descriptor {
    version "0.13"; usage Template;
  }
  naturalLanguage { summary "The axis lines of a prism-shaped frame: the base ring through its corners, the same ring at a height, and the uprights between them. Reusable for frames and towers."; useWhen "Use it to generate the axis lines of a prism-shaped frame from base corners and a height."; }
  methodSignature {
    values configuration;
    output List<Line> lines source algorithm.ordered.results;
    output List<Point> topCorners source algorithm.upper.points;
  }
  configuration {
    parameter List<Point> baseCorners required;
    parameter Length height required;
  }

  algorithm {
    module Collections.Lists.Interleave3<Line> ordered;
    module Geometry.Points.MovePoints upper;
    module Geometry.Curves.PolylineSegments bottom;
    module Geometry.Curves.PolylineSegments top;
    module Geometry.Curves.ConnectPointPairs vertical;

    ordered.first = algorithm.bottom.lines;
    ordered.second = algorithm.top.lines;
    ordered.third = algorithm.vertical.lines;
    upper.points = inputs.baseCorners;
    upper.dz = inputs.height;
    bottom.points = inputs.baseCorners;
    bottom.closed = true;
    top.points = algorithm.upper.points;
    top.closed = true;
    vertical.startPoints = inputs.baseCorners;
    vertical.endPoints = algorithm.upper.points;
  }

}

