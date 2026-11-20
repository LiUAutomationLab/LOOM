MT CappedSplineLoft {
  descriptor { usage Template; }
  naturalLanguage { summary "Join corresponding spline edges of ordered sections with native ruled faces, cap both ends, and sew a checked closed solid. Longitudinal continuity is piecewise ruled, not a smooth multi-section loft."; }
  methodSignature {
    input List<List<SplineCurve>> sections source configuration.sections;
    input List<Boolean> reversed source configuration.reversed;
    output Solid solid source algorithm.volume.solid;
  }
  configuration {
    parameter List<List<SplineCurve>> sections required;
    parameter List<Boolean> reversed required;
  }
  algorithm {
    check count(inputs.sections) >= 2;
    let Integer edges = count(inputs.sections[0]);
    check edges >= 2 and count(inputs.reversed) == edges;
    check (count(inputs.sections) - 1) * edges + 2 <= 128;
    let List<Surface> faces = [];
    for each station in range(count(inputs.sections) - 1) {
      check count(inputs.sections[station]) == edges and count(inputs.sections[station + 1]) == edges;
      for each edge in range(edges) {
        module Geometry.Surfaces.RuledSplineSurface skin;
        skin.first = inputs.sections[station][edge];
        skin.second = inputs.sections[station + 1][edge];
        append skin.surface to faces;
      }
    }
    module Geometry.Surfaces.PlanarSplineFace first;
    first.boundaryCurves = inputs.sections[0]; first.reversed = inputs.reversed;
    module Geometry.Surfaces.PlanarSplineFace last;
    last.boundaryCurves = inputs.sections[count(inputs.sections) - 1]; last.reversed = inputs.reversed;
    append first.surface to faces;
    append last.surface to faces;
    module Geometry.Solids.ClosedSurfaceSolid volume;
    volume.surfaces = faces;
  }
}
