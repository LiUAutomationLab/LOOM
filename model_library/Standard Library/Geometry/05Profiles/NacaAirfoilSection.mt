MT NacaAirfoilSection {
  descriptor { usage Template; }
  naturalLanguage { summary "Native spline fit through the existing MT NACA samples; symmetric NACA 0012 by default. Cambered variants retain that library law's thickness perpendicular to the chord, rather than the camber normal. Sampling is explicit; the curves are fitted approximations."; }
  methodSignature {
    implements Geometry.Interfaces.AirfoilProfileConstructor {
      chord source configuration.chord; leadingEdgeX source configuration.leadingEdgeX; station source configuration.station;
      upper source algorithm.upper.spline; lower source algorithm.lower.spline;
    }
    input Real maxCamber source configuration.maxCamber;
    input Real camberPosition source configuration.camberPosition;
    input Real thickness source configuration.thickness;
    input Integer pointsPerSide source configuration.pointsPerSide;
  }
  configuration {
    parameter Length chord default 1 m;
    parameter Length leadingEdgeX default 0 m;
    parameter Length station default 0 m;
    parameter Real maxCamber domain [0, 0.095] default 0;
    parameter Real camberPosition domain [0.1, 0.9] default 0.4;
    parameter Real thickness domain [0.03, 0.3] default 0.12;
    parameter Integer pointsPerSide domain [12, 60] default 24;
  }
  algorithm {
    module Geometry.Profiles.NacaSampledSides samples;
    samples.chord = inputs.chord; samples.leadingEdgeX = inputs.leadingEdgeX; samples.leadingEdgeY = inputs.station;
    samples.maxCamber = inputs.maxCamber; samples.camberPosition = inputs.camberPosition;
    samples.thickness = inputs.thickness; samples.pointsPerSide = inputs.pointsPerSide;
    module Geometry.Curves.InterpolatingSpline upper;
    upper.points = samples.upperPoints;
    module Geometry.Curves.InterpolatingSpline lower;
    lower.points = samples.lowerPoints;
  }
}
