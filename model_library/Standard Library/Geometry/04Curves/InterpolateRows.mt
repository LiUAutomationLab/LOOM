MT InterpolateRows {
  descriptor { usage Template; }
  about { summary "Build one native curve through each ordered row; preserve row and point order."; useWhen "Use it to create one curve for each row of points in a grid, preserving the order of both rows and points."; }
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
      module Geometry.Curves.InterpolatedCurve curve;
      curve.points = row;
      append curve.curve to curves;
    }
  }
}
