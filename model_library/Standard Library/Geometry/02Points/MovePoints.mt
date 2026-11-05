MT MovePoints {
  descriptor {
    version "0.13"; usage Template;
  }
  naturalLanguage { summary "Translate every ordered point by one explicitly shared displacement, through actual PointOffset MT instances."; }
  methodSignature {
    input List<Point> points source configuration.points;
    input Length dx source configuration.dx;
    input Length dy source configuration.dy;
    input Length dz source configuration.dz;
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

      module Geometry.Points.PointOffset movedPoint;


      movedPoint.referencePoint = point;
      movedPoint.dx = inputs.dx;
      movedPoint.dy = inputs.dy;
      movedPoint.dz = inputs.dz;

      append movedPoint.point to moved;
    }
  }
}

