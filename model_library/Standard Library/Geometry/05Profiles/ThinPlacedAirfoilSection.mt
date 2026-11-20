MT ThinPlacedAirfoilSection {
  descriptor { usage Template; }
  naturalLanguage { summary "Place a unit airfoil using native curve transformations; all placement and thickness scaling is explicit MT."; }
  methodSignature {
    implements Geometry.Interfaces.PlacedAirfoilConstructor {
      profile source configuration.profile; chord source configuration.chord;
      leadingEdgeX source configuration.leadingEdgeX; station source configuration.station;
      upper source algorithm.upper.spline; lower source algorithm.lower.spline;
    }
  }
  configuration {
    parameter List<SplineCurve> profile required;
    parameter Length chord default 1 m;
    parameter Length leadingEdgeX default 0 m;
    parameter Length station default 0 m;
  }
  algorithm {
    check count(inputs.profile) == 2;
    let List<Real> factors = [inputs.chord / 1 m, 1 / 1, 0.5 * inputs.chord / 1 m];
    let Point origin = {coordinates: [inputs.leadingEdgeX, inputs.station, 0 m]};
    module Geometry.Curves.TransformSpline upper;
    upper.curve = inputs.profile[0]; upper.factors = factors; upper.origin = origin;
    module Geometry.Curves.TransformSpline lower;
    lower.curve = inputs.profile[1]; lower.factors = factors; lower.origin = origin;
  }
}
