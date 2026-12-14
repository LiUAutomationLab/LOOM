MT IndexToPoint {
  descriptor {
    version "0.7"; usage Template;
  }
  naturalLanguage { summary "Typed Integer-to-Point adapter with an MT-configured spacing."; useWhen "Use it to place a point at a specific index along a sequence with a fixed spacing."; }
  methodSignature {
    value Integer item source configuration.item;
    output Point result source algorithm.point.point;
  }
  configuration {
    parameter Integer item required;
    parameter Length spacing default 1 m;
  }

  algorithm {
    module Geometry.Points.PointXYZ point;

    point.x = inputs.item * configuration.spacing;
    point.y = 0 m;
    point.z = 0 m;
  }
}
