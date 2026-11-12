MT ThinAirfoilSection {
  descriptor { usage Template; }
  naturalLanguage {
    summary "A section with the same chord and placement as AirfoilSection and reduced tangency strengths, giving a thinner upper and lower profile.";
    concepts { Language.MethodInterface; Geometry.AirfoilSection; }
  }
  methodSignature {
    input Length chord source configuration.chord;
    input Length leadingEdgeX source configuration.leadingEdgeX;
    input Length station source configuration.station;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    output SplineCurve upper source algorithm.section.upper;
    output SplineCurve lower source algorithm.section.lower;
  }
  configuration {
    parameter Length chord domain [0.05 m, 50 m] default 2 m;
    parameter Length leadingEdgeX default 0 m;
    parameter Length station default 0 m;
    parameter Real upperStrength domain [0.05, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.05, 1.5] default 0.35;
  }
  algorithm {
    module Geometry.Profiles.TangentAirfoilProfile section;
    section.chord = inputs.chord;
    section.leadingEdgeX = inputs.leadingEdgeX;
    section.station = inputs.station;
    section.upperStrength = 0.05 + 0.6 * (inputs.upperStrength - 0.05);
    section.lowerStrength = 0.05 + 0.6 * (inputs.lowerStrength - 0.05);
  }
}
