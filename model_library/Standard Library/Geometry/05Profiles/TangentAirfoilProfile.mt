MT TangentAirfoilProfile {
  descriptor { usage Template; }
  naturalLanguage { summary "Simple two-spline airfoil in an XZ section at station Y. Independent leading-edge tangent strengths control the upper/lower bulges. Both splines run leading edge to trailing edge; they share endpoints. This is a geometric profile, not an aerodynamic airfoil specification."; }
  methodSignature {
    input Length chord source configuration.chord;
    input Length leadingEdgeX source configuration.leadingEdgeX;
    input Length station source configuration.station;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    output SplineCurve upper source algorithm.upper.spline;
    output SplineCurve lower source algorithm.lower.spline;
  }
  configuration {
    parameter Length chord domain [0.01 m, 100 m] default 2 m;
    parameter Length leadingEdgeX default 0 m;
    parameter Length station default 0 m;
    parameter Real upperStrength domain [0.05, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.05, 1.5] default 0.35;
  }
  algorithm {
    module Geometry.Points.PointXYZ leadingEdge;
    leadingEdge.x = inputs.leadingEdgeX;
    leadingEdge.y = inputs.station;
    leadingEdge.z = 0 m;
    module Geometry.Points.PointXYZ trailingEdge;
    trailingEdge.x = inputs.leadingEdgeX + inputs.chord;
    trailingEdge.y = inputs.station;
    trailingEdge.z = 0 m;

    // A vertical tangent rounds the leading edge. The positive X tangent
    // flattens the trailing edge. Strength is scaled by the endpoint chord.
    module Geometry.Curves.SplineCurve upper;
    upper.points = [leadingEdge.point, trailingEdge.point];
    upper.startTangentX = 0;
    upper.startTangentY = 0;
    upper.startTangentZ = 1;
    upper.endTangentX = 1;
    upper.endTangentY = 0;
    upper.endTangentZ = 0;
    upper.startTangencyStrength = inputs.upperStrength;
    upper.endTangencyStrength = 0.35;

    module Geometry.Curves.SplineCurve lower;
    lower.points = [leadingEdge.point, trailingEdge.point];
    lower.startTangentX = 0;
    lower.startTangentY = 0;
    lower.startTangentZ = -1;
    lower.endTangentX = 1;
    lower.endTangentY = 0;
    lower.endTangentZ = 0;
    lower.startTangencyStrength = inputs.lowerStrength;
    lower.endTangencyStrength = 0.35;
  }
}
