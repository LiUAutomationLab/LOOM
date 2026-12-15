MT PolylineSegments {
  descriptor {
    version "0.13"; usage Template;
  }
  about { summary "Ordered straight segments between neighboring points. Closure is an explicit Boolean input."; useWhen "Use it to get individual line objects from a list of points, for a single line use TwoPointLine."; }
  outputs {
    output List<Line> lines source steps.connected.lines;
  }
  parameters {
    parameter List<Point> points required;
    parameter Boolean closed default false;
  }

  steps {
    module Collections.Lists.ConsecutivePairs<Point> neighbors;
    module Geometry.Curves.ConnectPointPairs connected;

    neighbors.items = inputs.points;
    neighbors.closed = inputs.closed;
    connected.startPoints = steps.neighbors.first;
    connected.endPoints = steps.neighbors.second;
  }

}

