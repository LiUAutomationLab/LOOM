MT LongitudinalMembers {
  descriptor { usage Template; }
  naturalLanguage { summary "Sweep L-section members on supplied surface rails. End trimming is optional; caller-supplied reference directions orient planar paths and an optional solid envelope clips the final members."; }
  methodSignature {
    input List<List<SplineCurve>> paths source configuration.paths;
    input Length depth source configuration.depth;
    input Length width source configuration.width;
    input Length thickness source configuration.thickness;
    input String prefix source configuration.prefix;
    input Boolean trimEnds source configuration.trimEnds;
    input List<List<Real>> references source configuration.references;
    input List<Solid> envelopes source configuration.envelopes;
    output List<Solid> solids source algorithm.solids;
  }
  configuration {
    parameter List<List<SplineCurve>> paths required;
    parameter Length depth default 0.04 m;
    parameter Length width default 0.025 m;
    parameter Length thickness default 0.003 m;
    parameter String prefix default "stringer_";
    parameter Boolean trimEnds default true;
    parameter List<List<Real>> references default [];
    parameter List<Solid> envelopes default [];
  }
  algorithm {
    check count(inputs.references) == 0 or count(inputs.references) == count(inputs.paths);
    check count(inputs.envelopes) <= 1;
    let List<Solid> solids = [];
    for each index in range(count(inputs.paths)) {
      let List<SplineCurve> path = [];
      for each i in range(count(inputs.paths[index])) {
        if not inputs.trimEnds or count(inputs.paths[index]) <= 4 or (i >= 2 and i < count(inputs.paths[index]) - 2) {
          append inputs.paths[index][i] to path;
        }
      }
      let List<Real> reference = [];
      if count(inputs.references) > 0 { for each value in inputs.references[index] { append value to reference; } }
      module Geometry.Solids.AngleStringer stringer;
      stringer.path = path; stringer.depth = inputs.depth; stringer.width = inputs.width; stringer.thickness = inputs.thickness;
      stringer.reference = reference;
      if count(inputs.envelopes) == 1 {
        module Geometry.Boolean.BooleanIntersection clipped;
        clipped.target = stringer.solid; clipped.tool = inputs.envelopes[0];
        append labelGeometry(clipped.solid, indexedName(inputs.prefix, index + 1)) to solids;
      } else { append labelGeometry(stringer.solid, indexedName(inputs.prefix, index + 1)) to solids; }
    }
  }
}
