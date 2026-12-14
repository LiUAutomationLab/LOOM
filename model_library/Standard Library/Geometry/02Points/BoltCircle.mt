MT BoltCircle {
  descriptor { usage Template; }
  naturalLanguage { summary "Points evenly round a circle in a horizontal plane: the centre, the radius of the circle, how many, and the angle of the first from the X axis. Put the centre's Z on the face the holes go into and feed the points to a hole series."; useWhen "Use it to place points evenly around a circle in a horizontal plane, for points along a straight line use LinePoints.";
  }
  methodSignature {
    values configuration;
    output List<Point> points source algorithm.points;
  }
  configuration {
    parameter Length centerX domain [-1000 m,1000 m] default 0 m;
    parameter Length centerY domain [-1000 m,1000 m] default 0 m;
    parameter Length centerZ domain [-1000 m,1000 m] default 0 m;
    parameter Length radius domain [0.001 m,100 m] default 0.05 m;
    parameter Integer count domain [1,256] default 6;
    parameter Angle startAngle domain [-360 deg,360 deg] default 0 deg;
  }
  algorithm {
    let List<Point> points = [];
    for each k in range(inputs.count) {
      module Geometry.Points.PointXYZ spot;
      spot.x = inputs.centerX + inputs.radius * cos(inputs.startAngle + 360 deg * k / inputs.count);
      spot.y = inputs.centerY + inputs.radius * sin(inputs.startAngle + 360 deg * k / inputs.count);
      spot.z = inputs.centerZ;
      append spot.point to points;
    }
  }
}
