MT LongitudinalMembers {
  descriptor { usage Template; }
  naturalLanguage { summary "Reuse the selected fuselage's exact surface rails for longitudinal L-section stiffeners. Nose and tail tip segments are excluded."; }
  methodSignature {
    input List<List<SplineCurve>> paths source configuration.paths;
    input Length depth source configuration.depth;
    input Length width source configuration.width;
    input Length thickness source configuration.thickness;
    input String prefix source configuration.prefix;
    input Boolean trimEnds source configuration.trimEnds;
    output List<Solid> solids source algorithm.solids;
  }
  configuration {
    parameter List<List<SplineCurve>> paths required;
    parameter Length depth default 0.04 m;
    parameter Length width default 0.025 m;
    parameter Length thickness default 0.003 m;
    parameter String prefix default "stringer_";
    parameter Boolean trimEnds default true;
  }
  algorithm {
    let List<Solid> solids = [];
    for each index in range(count(inputs.paths)) {
      let List<SplineCurve> path = [];
      for each i in range(count(inputs.paths[index])) {
        if not inputs.trimEnds or count(inputs.paths[index]) <= 4 or (i >= 2 and i < count(inputs.paths[index]) - 2) {
          append inputs.paths[index][i] to path;
        }
      }
      module Geometry.Solids.AngleStringer stringer;
      stringer.path = path; stringer.depth = inputs.depth; stringer.width = inputs.width; stringer.thickness = inputs.thickness;
      append labelGeometry(stringer.solid, indexedName(inputs.prefix, index + 1)) to solids;
    }
  }
}
