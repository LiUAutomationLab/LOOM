MT MovePoints {
  descriptor {
    version "0.13"; usage Template;
  }
  about { summary "Translate every ordered point by one explicitly shared displacement, through actual PointOffset MT instances."; useWhen "Use it to shift a list of points by the same dx, dy, dz values."; }
  outputs {
    output List<Point> points source steps.moved;
  }
  parameters {
    parameter List<Point> points required;
    parameter Length dx default 0 m;
    parameter Length dy default 0 m;
    parameter Length dz default 0 m;
  }
  steps {
    let List<Point> moved = [];
    for each point in inputs.points {

      module Geometry.Points.PointOffset movedPoint;


      movedPoint.referencePoint = point;
      movedPoint.dx = inputs.dx;
      movedPoint.dy = inputs.dy;
      movedPoint.dz = inputs.dz;

      append movedPoint.point to moved;
    }
  }
}

