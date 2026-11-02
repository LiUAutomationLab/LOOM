MT MovePoints {
  descriptor { version "0.16"; usage Template; execution Ordered; }
  methodSignature {
    value List<Point> points source configuration.points;
    value Length dx source configuration.dx;
    value Length dy source configuration.dy;
    value Length dz source configuration.dz;
    output List<Point> points source algorithm.moved;
  }
  configuration {
    parameter List<Point> points required;
    parameter Length dx default 0 m;
    parameter Length dy default 0 m;
    parameter Length dz default 0 m;
  }
  algorithm {
    let List<Point> moved = [];
    for each point in inputs.points {
      components {
        module Geometry.Points.PointOffset movedPoint;
      }
      expressions {
        movedPoint.referencePoint = point;
        movedPoint.dx = inputs.dx;
        movedPoint.dy = inputs.dy;
        movedPoint.dz = inputs.dz;
      }
      append movedPoint.point to moved;
    }
  }
}
