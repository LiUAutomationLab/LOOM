MT IndexToPoint {
  descriptor {
    version "0.7"; usage Template;
  }
  about { summary "Typed Integer-to-Point adapter with an MT-configured spacing."; useWhen "Use it to place a point at a specific index along a sequence with a fixed spacing."; }
  outputs {
    value Integer item source parameters.item;
    output Point result source steps.point.point;
  }
  parameters {
    parameter Integer item required;
    parameter Length spacing default 1 m;
  }

  steps {
    module Geometry.Points.PointXYZ point;

    point.x = inputs.item * parameters.spacing;
    point.y = 0 m;
    point.z = 0 m;
  }
}
