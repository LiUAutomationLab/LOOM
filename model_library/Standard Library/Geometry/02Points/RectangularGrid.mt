MT RectangularGrid {
  descriptor { usage Template; }
  naturalLanguage { summary "Construct an ordered point grid. Rows and columns count points, not cells; row advances X and column advances Y."; }
  methodSignature {
    value Integer rows source configuration.rows;
    value Integer columns source configuration.columns;
    value Length stepX source configuration.stepX;
    value Length stepY source configuration.stepY;
    output List<List<Point>> points source algorithm.points;
  }
  configuration {
    parameter Integer rows domain [2,32] default 4;
    parameter Integer columns domain [2,32] default 5;
    parameter Length stepX domain [0.001 m,100 m] default 1 m;
    parameter Length stepY domain [0.001 m,100 m] default 1 m;
  }
  algorithm {
    let List<List<Point>> points = [];
    for each row in range(inputs.rows) {
      let List<Point> rowPoints = [];
      for each column in range(inputs.columns) {
        module Geometry.Points.PointXYZ point;
        point.x = row * inputs.stepX;
        point.y = column * inputs.stepY;
        point.z = 0 m;
        append point.point to rowPoints;
      }
      append rowPoints to points;
    }
  }
}
