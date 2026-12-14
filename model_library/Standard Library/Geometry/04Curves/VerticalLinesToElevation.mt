MT VerticalLinesToElevation {
  descriptor { usage Template; }
  naturalLanguage { summary "Downward axes from supplied nodes to a common ground elevation. Endpoints are constructed directly in MT, without manual trim or baked edits."; useWhen "Use it to drop vertical lines from a set of points down to a specific ground elevation."; }
  methodSignature {
    values configuration;
    output List<Line> lines source algorithm.lines;
  }
  configuration {
    parameter List<Point> nodes required;
    parameter Length groundZ default 0 m;
  }
  algorithm {
    let List<Line> lines = [];
    for each node in inputs.nodes {
      check node.coordinates[2] > inputs.groundZ;
      module Geometry.Points.PointXYZ foot;
      module Geometry.Curves.TwoPointLine column;
      foot.x = node.coordinates[0]; foot.y = node.coordinates[1]; foot.z = inputs.groundZ;
      column.startPoint = node; column.endPoint = foot.point;
      append column.line to lines;
    }
  }
}
