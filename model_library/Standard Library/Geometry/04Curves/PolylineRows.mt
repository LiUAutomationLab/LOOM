MT PolylineRows {
  descriptor { usage Template; }
  about { summary "Build one native curve through each ordered row; preserve row and point order."; }
  outputs {
    value List<List<Point>> rows source parameters.rows;
    output List<Curve> curves source steps.curves;
  }
  parameters {
    parameter List<List<Point>> rows required;
  }
  steps {
    let List<Curve> curves = [];
    for each row in inputs.rows {
      module Geometry.Curves.Polyline curve;
      curve.points = row;
      append curve.curve to curves;
    }
  }
}
