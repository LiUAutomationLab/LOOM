MT RectangularGrid {
  descriptor { usage Template; }
  naturalLanguage { summary "A grid of points in rows and columns with a step in each direction: hole patterns, supports and fixtures. all is the same points in one list, row by row, ready for a hole or fastener series (its at)."; useWhen "Use it to create a rectangular array of points for hole patterns or fixtures, for a single row of points use LinePoints."; }
  methodSignature {
    values configuration;
    output List<List<Point>> points source algorithm.points;
    output List<Point> all source algorithm.all;
  }
  configuration {
    parameter Integer rows domain [2,32] default 4;
    parameter Integer columns domain [2,32] default 5;
    parameter Length stepX domain [0.001 m,100 m] default 1 m;
    parameter Length stepY domain [0.001 m,100 m] default 1 m;
  }
  algorithm {
    let List<List<Point>> points = [];
    let List<Point> all = [];   // tool guide TG-116 (2026-12-09): one flat list, what a hole series takes
    for each row in range(inputs.rows) {
      let List<Point> rowPoints = [];
      for each column in range(inputs.columns) {
        module Geometry.Points.PointXYZ point;
        point.x = row * inputs.stepX;
        point.y = column * inputs.stepY;
        point.z = 0 m;
        append point.point to rowPoints;
        append point.point to all;
      }
      append rowPoints to points;
    }
  }
}
