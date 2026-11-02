MT WeaveGrid {
  descriptor { usage Template; }
  naturalLanguage { summary "Generate opposite checkerboard displacements along matched local normals, then transpose the second family for crossing threads."; }
  methodSignature {
    value List<List<Point>> points source configuration.points;
    value List<List<List<Real>>> normals source configuration.normals;
    value Length offset source configuration.offset;
    value Integer phase source configuration.phase;
    output List<List<Point>> rowPoints source algorithm.firstRows;
    output List<List<Point>> columnPoints source algorithm.crossing.columns;
  }
  configuration {
    parameter List<List<Point>> points required;
    parameter List<List<List<Real>>> normals required;
    parameter Length offset domain [0 m,10 m] default 0.1 m;
    parameter Integer phase default 0;
  }

  algorithm {
    module Collections.Lists.Transpose<Point> crossing;

    check count(inputs.points) == count(inputs.normals);
    let List<List<Point>> firstRows = [];
    let List<List<Point>> secondRows = [];
    for each row in range(count(inputs.points)) {
      check count(inputs.points[row]) == count(inputs.normals[row]);
      let List<Point> firstRow = [];
      let List<Point> secondRow = [];
      for each column in range(count(inputs.points[row])) {
        let Real sign = if (row + column + inputs.phase) % 2 == 0 then 1 else -1;

        module Geometry.Points.OffsetAlongNormal first;
        module Geometry.Points.OffsetAlongNormal second;

        first.point = inputs.points[row][column];
        first.normal = inputs.normals[row][column];
        first.distance = sign * inputs.offset;
        second.point = inputs.points[row][column];
        second.normal = inputs.normals[row][column];
        second.distance = -sign * inputs.offset;
        append first.point to firstRow;
        append second.point to secondRow;
      }
      append firstRow to firstRows;
      append secondRow to secondRows;
    }
    crossing.rows = algorithm.secondRows;
  }
}
