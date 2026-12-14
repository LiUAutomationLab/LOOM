MT PolylineSegments {
  descriptor {
    version "0.13"; usage Template;
  }
  naturalLanguage { summary "Ordered straight segments between neighboring points. Closure is an explicit Boolean input."; useWhen "Use it to get individual line objects from a list of points, for a single line use TwoPointLine."; }
  methodSignature {
    values configuration;
    output List<Line> lines source algorithm.connected.lines;
  }
  configuration {
    parameter List<Point> points required;
    parameter Boolean closed default false;
  }

  algorithm {
    module Collections.Lists.ConsecutivePairs<Point> neighbors;
    module Geometry.Curves.ConnectPointPairs connected;

    neighbors.items = inputs.points;
    neighbors.closed = inputs.closed;
    connected.startPoints = algorithm.neighbors.first;
    connected.endPoints = algorithm.neighbors.second;
  }

}

