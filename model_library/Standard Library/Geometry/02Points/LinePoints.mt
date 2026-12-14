MT LinePoints {
  descriptor { usage Template; }
  naturalLanguage { summary "Points evenly spaced along a straight line: the first point, the step to the next in X, Y and Z, and how many. Feed them to a hole series for a row of holes."; useWhen "Use it to generate a straight row of points with equal spacing, for a circular arrangement use BoltCircle.";
  }
  methodSignature {
    values configuration;
    output List<Point> points source algorithm.points;
  }
  configuration {
    parameter Length startX domain [-1000 m,1000 m] default 0 m;
    parameter Length startY domain [-1000 m,1000 m] default 0 m;
    parameter Length startZ domain [-1000 m,1000 m] default 0 m;
    parameter Length stepX domain [-1000 m,1000 m] default 0.02 m;
    parameter Length stepY domain [-1000 m,1000 m] default 0 m;
    parameter Length stepZ domain [-1000 m,1000 m] default 0 m;
    parameter Integer count domain [1,256] default 4;
  }
  algorithm {
    let List<Point> points = [];
    for each k in range(inputs.count) {
      module Geometry.Points.PointXYZ spot;
      spot.x = inputs.startX + k * inputs.stepX;
      spot.y = inputs.startY + k * inputs.stepY;
      spot.z = inputs.startZ + k * inputs.stepZ;
      append spot.point to points;
    }
  }
}
