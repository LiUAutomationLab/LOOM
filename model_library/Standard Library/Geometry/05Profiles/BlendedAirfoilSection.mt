MT BlendedAirfoilSection {
  descriptor { usage Template; }
  naturalLanguage { summary "Blend two placed airfoil pairs through explicit MT sample interpolation. The selected end section is returned unchanged at weight one."; }
  methodSignature {
    input List<SplineCurve> first source configuration.first;
    input List<SplineCurve> second source configuration.second;
    input Real weight source configuration.weight;
    output List<SplineCurve> curves source algorithm.curves;
  }
  configuration {
    parameter List<SplineCurve> first required;
    parameter List<SplineCurve> second required;
    parameter Real weight domain [0, 1] default 0.5;
  }
  algorithm {
    check count(inputs.first) == 2 and count(inputs.second) == 2;
    let List<SplineCurve> curves = [];
    if inputs.weight == 0 { for each c in inputs.first { append c to curves; } }
    else {
      if inputs.weight == 1 { for each c in inputs.second { append c to curves; } }
      else {
        for each edge in range(2) {
          let List<Point> points = [];
          for each i in range(25) {
            let Real t = i / 24;
            module Geometry.Points.CurvePoint first;
            first.curve = inputs.first[edge]; first.parameter = t;
            module Geometry.Points.CurvePoint second;
            second.curve = inputs.second[edge]; second.parameter = t;
            append {coordinates: [(1 - inputs.weight) * first.point.coordinates[k] + inputs.weight * second.point.coordinates[k] for k in range(3)]} to points;
          }
          module Geometry.Curves.InterpolatingSpline curve;
          curve.points = points;
          append curve.spline to curves;
        }
      }
    }
  }
}
