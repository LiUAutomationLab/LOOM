MT TangentSplineLoop {
  descriptor { usage Template; }
  naturalLanguage { summary "Close an ordered point loop using ordinary two-point SplineCurve instances. Tangents are explicit unitless directions at each vertex; strength scales endpoint derivatives by each segment chord."; }
  methodSignature {
    input List<Point> points source configuration.points;
    input List<List<Real>> tangents source configuration.tangents;
    input Real strength source configuration.strength;
    input List<Real> strengths source configuration.strengths;
    output List<SplineCurve> curves source algorithm.curves;
  }
  configuration {
    parameter List<Point> points required;
    parameter List<List<Real>> tangents required;
    parameter Real strength domain [0.000001, 2] default 1;
    parameter List<Real> strengths default [];
  }
  algorithm {
    check count(inputs.points) >= 3;
    check count(inputs.points) == count(inputs.tangents);
    check count(inputs.strengths) == 0 or count(inputs.strengths) == count(inputs.points);
    let List<SplineCurve> curves = [];
    for each i in range(count(inputs.points)) {
      let Integer next = (i + 1) % count(inputs.points);
      check count(inputs.tangents[i]) == 3 and count(inputs.tangents[next]) == 3;
      module Geometry.Curves.SplineCurve segment;
      segment.points = [inputs.points[i], inputs.points[next]];
      segment.startTangentX = inputs.tangents[i][0]; segment.startTangentY = inputs.tangents[i][1]; segment.startTangentZ = inputs.tangents[i][2];
      segment.endTangentX = inputs.tangents[next][0]; segment.endTangentY = inputs.tangents[next][1]; segment.endTangentZ = inputs.tangents[next][2];
      segment.startTangencyStrength = if count(inputs.strengths) > 0 then inputs.strengths[i] else inputs.strength;
      segment.endTangencyStrength = if count(inputs.strengths) > 0 then inputs.strengths[next] else inputs.strength;
      append segment.spline to curves;
    }
  }
}
