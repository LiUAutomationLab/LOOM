MT InterpolateRows {
  descriptor { usage Template; }
  naturalLanguage {
    summary "Build one interpolated curve per ordered row using a replaceable curve constructor.";
    concepts { Language.ReplaceableComponent; Geometry.Curve; }
  }
  methodSignature {
    input List<List<Point>> rows source configuration.rows;
    output List<Curve> curves source algorithm.curves;
  }
  configuration {
    parameter List<List<Point>> rows required;
  }
  algorithm {
    let List<Curve> curves = [];
    for each row in inputs.rows {
      replaceable module Geometry.Interfaces.CurveThroughPointsConstructor curve default Geometry.Curves.InterpolatedCurve;
      curve.points = row;
      append curve.curve to curves;
    }
  }
}
