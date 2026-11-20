MT TangentAirfoilThroughPoints {
  descriptor { usage Template; }
  naturalLanguage { summary "Two open tangent splines between supplied leading/trailing points. A unitless normal sets the thickness direction, allowing horizontal or vertical section planes."; }
  methodSignature {
    input Point leading source configuration.leading;
    input Point trailing source configuration.trailing;
    input List<Real> normal source configuration.normal;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    output List<SplineCurve> curves source algorithm.curves;
  }
  configuration {
    parameter Point leading required;
    parameter Point trailing required;
    parameter List<Real> normal default [0, 0, 1];
    parameter Real upperStrength domain [0.05, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.05, 1.5] default 0.35;
  }
  algorithm {
    check count(inputs.normal) == 3;
    let List<Real> chord = [(inputs.trailing.coordinates[i] - inputs.leading.coordinates[i]) / 1 m for i in range(3)];
    module Geometry.Curves.SplineCurve upper;
    upper.points = [inputs.leading, inputs.trailing];
    upper.startTangentX = inputs.normal[0]; upper.startTangentY = inputs.normal[1]; upper.startTangentZ = inputs.normal[2];
    upper.endTangentX = chord[0]; upper.endTangentY = chord[1]; upper.endTangentZ = chord[2];
    upper.startTangencyStrength = inputs.upperStrength; upper.endTangencyStrength = 0.35;
    module Geometry.Curves.SplineCurve lower;
    lower.points = [inputs.leading, inputs.trailing];
    lower.startTangentX = -inputs.normal[0]; lower.startTangentY = -inputs.normal[1]; lower.startTangentZ = -inputs.normal[2];
    lower.endTangentX = chord[0]; lower.endTangentY = chord[1]; lower.endTangentZ = chord[2];
    lower.startTangencyStrength = inputs.lowerStrength; lower.endTangencyStrength = 0.35;
    let List<SplineCurve> curves = [upper.spline, lower.spline];
  }
}
