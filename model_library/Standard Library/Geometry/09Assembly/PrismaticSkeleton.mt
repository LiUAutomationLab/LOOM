MT PrismaticSkeleton {
  descriptor {
    version "0.13"; usage Template;
  }
  about { summary "The axis lines of a prism-shaped frame: the base ring through its corners, the same ring at a height, and the uprights between them. Reusable for frames and towers."; useWhen "Use it to generate the axis lines of a prism-shaped frame from base corners and a height."; }
  outputs {
    output List<Line> lines source steps.ordered.results;
    output List<Point> topCorners source steps.upper.points;
  }
  parameters {
    parameter List<Point> baseCorners required;
    parameter Length height required;
  }

  steps {
    module Collections.Lists.Interleave3<Line> ordered;
    module Geometry.Points.MovePoints upper;
    module Geometry.Curves.PolylineSegments bottom;
    module Geometry.Curves.PolylineSegments top;
    module Geometry.Curves.ConnectPointPairs vertical;

    ordered.first = steps.bottom.lines;
    ordered.second = steps.top.lines;
    ordered.third = steps.vertical.lines;
    upper.points = inputs.baseCorners;
    upper.dz = inputs.height;
    bottom.points = inputs.baseCorners;
    bottom.closed = true;
    top.points = steps.upper.points;
    top.closed = true;
    vertical.startPoints = inputs.baseCorners;
    vertical.endPoints = steps.upper.points;
  }

}

