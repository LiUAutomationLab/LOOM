MT FuselageLongerons {
  descriptor { usage Template; }
  naturalLanguage { summary "Heavier primary L-section longerons on explicitly selected body rails; reuse the same path and section-sweep assembly as the stringers."; }
  methodSignature {
    input List<List<SplineCurve>> paths source configuration.paths;
    input List<List<Real>> references source configuration.references;
    input List<Solid> envelopes source configuration.envelopes;
    output List<Solid> solids source algorithm.members.solids;
  }
  configuration {
    parameter List<List<SplineCurve>> paths required;
    parameter List<List<Real>> references default [];
    parameter List<Solid> envelopes default [];
  }
  algorithm {
    module Geometry.Assembly.LongitudinalMembers members;
    members.paths = inputs.paths; members.depth = 0.12 m; members.width = 0.08 m; members.thickness = 0.008 m;
    members.prefix = "longeron_";
    members.trimEnds = false; members.references = inputs.references; members.envelopes = inputs.envelopes;
  }
}
