MT SlimTangentAirfoilProfile {
  descriptor { usage Template; }
  naturalLanguage { summary "An interchangeable tangent-spline section with half the supplied upper/lower derivative strengths. All construction is delegated to the ordinary tangent airfoil MT."; }
  methodSignature {
    implements Geometry.Interfaces.AirfoilSectionConstructor {
      chord source configuration.chord; leadingEdgeX source configuration.leadingEdgeX; station source configuration.station;
      upperStrength source configuration.upperStrength; lowerStrength source configuration.lowerStrength;
      upper source algorithm.profile.upper; lower source algorithm.profile.lower;
    }
  }
  configuration {
    parameter Length chord domain [0.01 m, 100 m] default 2 m;
    parameter Length leadingEdgeX default 0 m;
    parameter Length station default 0 m;
    parameter Real upperStrength domain [0.1, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.1, 1.5] default 0.35;
  }
  algorithm {
    module Geometry.Profiles.TangentAirfoilProfile profile;
    profile.chord = inputs.chord; profile.leadingEdgeX = inputs.leadingEdgeX; profile.station = inputs.station;
    profile.upperStrength = inputs.upperStrength / 2; profile.lowerStrength = inputs.lowerStrength / 2;
  }
}
