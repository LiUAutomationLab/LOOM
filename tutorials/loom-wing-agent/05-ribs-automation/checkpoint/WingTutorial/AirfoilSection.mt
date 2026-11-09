MT AirfoilSection {
  descriptor { usage Template; }
  naturalLanguage { summary "One airfoil section built from two endpoints and two splines. The upper and lower splines leave the leading edge vertically, with their own strengths, and arrive at the trailing edge along +X. Placed at leadingEdgeX along X and at station along Y."; }
  methodSignature {
    input Length chord source configuration.chord;
    input Length leadingEdgeX source configuration.leadingEdgeX;
    input Length station source configuration.station;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    output SplineCurve upper source algorithm.upper.spline;
    output SplineCurve lower source algorithm.lower.spline;
    output Point leadingEdge source algorithm.leadingEdge.point;
    output Point trailingEdge source algorithm.trailingEdge.point;
  }
  configuration {
    parameter Length chord domain [0.05 m, 50 m] default 2 m;
    parameter Length leadingEdgeX default 0 m;
    parameter Length station default 0 m;
    parameter Real upperStrength domain [0.05, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.05, 1.5] default 0.35;
  }
  algorithm {
    // The two ends of the chord.
    module Geometry.Points.PointXYZ leadingEdge;
    leadingEdge.x = inputs.leadingEdgeX;
    leadingEdge.y = inputs.station;
    leadingEdge.z = 0 m;
    module Geometry.Points.PointXYZ trailingEdge;
    trailingEdge.x = inputs.leadingEdgeX + inputs.chord;
    trailingEdge.y = inputs.station;
    trailingEdge.z = 0 m;

    // Upper surface: leaves the leading edge straight up (+Z), ends along +X.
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

    // Lower surface: the same, but leaves the leading edge straight down (-Z).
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
