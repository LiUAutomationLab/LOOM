MT TutorialWingSection {
  descriptor { usage Template; }
  naturalLanguage { summary "A reusable teaching section: two explicitly exposed airfoil splines, with chord, span station and independent upper/lower leading-edge tangency strengths. Reuses the Standard Library profile; no aerodynamic performance is implied."; }
  methodSignature {
    input Length chord source configuration.chord;
    input Length leadingEdgeX source configuration.leadingEdgeX;
    input Length station source configuration.station;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    output SplineCurve upper source algorithm.profile.upper;
    output SplineCurve lower source algorithm.profile.lower;
  }
  configuration {
    parameter Length chord domain [0.01 m, 100 m] default 2 m;
    parameter Length leadingEdgeX default 0 m;
    parameter Length station default 0 m;
    parameter Real upperStrength domain [0.05, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.05, 1.5] default 0.35;
  }
  algorithm {
    module Geometry.Profiles.TangentAirfoilProfile profile;
    profile.chord = inputs.chord;
    profile.leadingEdgeX = inputs.leadingEdgeX;
    profile.station = inputs.station;
    profile.upperStrength = inputs.upperStrength;
    profile.lowerStrength = inputs.lowerStrength;
  }
}
