MT PointsFromLists {
  descriptor { usage Template; }
  naturalLanguage { summary "Points from three short lists of numbers: the i-th point is (xs[i], ys[i], zs[i]). Use it where a model has many places (a skin's grid, the holes of a product, a survey) instead of one point module for each."; useWhen "Use it to give many points at once as three lists of coordinates."; }
  methodSignature {
    values configuration;
    output List<Point> points source algorithm.points;
  }
  configuration {
    parameter List<Length> xs required;
    parameter List<Length> ys required;
    parameter List<Length> zs required;
  }
  algorithm {
    let List<Point> points = [];
    for each i in range(count(inputs.xs)) {
      module Geometry.Points.PointXYZ spot;
      spot.x = inputs.xs[i];
      spot.y = inputs.ys[i];
      spot.z = inputs.zs[i];
      append spot.point to points;
    }
  }
}
