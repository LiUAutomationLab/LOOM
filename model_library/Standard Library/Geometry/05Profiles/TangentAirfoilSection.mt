MT TangentAirfoilSection {
  descriptor { usage Template; }
  naturalLanguage { summary "Neutral-contract adapter for the existing tangent airfoil MT."; }
  methodSignature {
    implements Geometry.Interfaces.AirfoilProfileConstructor {
      chord source configuration.chord; leadingEdgeX source configuration.leadingEdgeX; station source configuration.station;
      upper source algorithm.profile.upper; lower source algorithm.profile.lower;
    }
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
  }
  configuration {
    parameter Length chord default 1 m;
    parameter Length leadingEdgeX default 0 m;
    parameter Length station default 0 m;
    parameter Real upperStrength default 0.5;
    parameter Real lowerStrength default 0.35;
  }
  algorithm {
    module Geometry.Profiles.TangentAirfoilProfile profile;
    profile.chord = inputs.chord; profile.leadingEdgeX = inputs.leadingEdgeX; profile.station = inputs.station;
    profile.upperStrength = inputs.upperStrength; profile.lowerStrength = inputs.lowerStrength;
  }
}
