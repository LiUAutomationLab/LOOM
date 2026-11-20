MT SmoothSplineLoft {
  descriptor { usage Template; }
  naturalLanguage { summary "Capped native bicubic section loft. MT computes every control net and longitudinal rail; the backend only translates supplied nets."; }
  methodSignature {
    input List<List<SplineCurve>> sections source configuration.sections;
    input List<Length> parameters source configuration.parameters;
    input List<Boolean> reversed source configuration.reversed;
    input Integer railSamples source configuration.railSamples;
    output Solid solid source algorithm.volume.solid;
    output List<List<SplineCurve>> rails source algorithm.rails;
  }
  configuration {
    parameter List<List<SplineCurve>> sections required;
    parameter List<Length> parameters required;
    parameter List<Boolean> reversed required;
    parameter Integer railSamples domain [0, 4] default 0;
  }
  algorithm {
    let Integer n = count(inputs.sections);
    check n >= 2 and n == count(inputs.parameters);
    let Integer edges = count(inputs.sections[0]);
    check count(inputs.reversed) == edges;
    check (n - 1) * edges + 2 <= 128;
    let List<Surface> faces = [];
    let List<List<List<List<Point>>>> nets = [];
    for each i in range(n - 1) {
      let Integer before = if i > 0 then i - 1 else i;
      let Integer after = if i + 2 < n then i + 2 else i + 1;
      let List<List<List<Point>>> row = [];
      for each edge in range(edges) {
        module Geometry.Surfaces.CubicLoftPatch patch;
        patch.neighbours = [inputs.sections[before][edge], inputs.sections[i][edge], inputs.sections[i + 1][edge], inputs.sections[after][edge]];
        patch.parameters = [inputs.parameters[before], inputs.parameters[i], inputs.parameters[i + 1], inputs.parameters[after]];
        append patch.surface to faces;
        append patch.controlPoints to row;
      }
      append row to nets;
    }
    module Geometry.Surfaces.PlanarSplineFace first;
    first.boundaryCurves = inputs.sections[0]; first.reversed = inputs.reversed;
    module Geometry.Surfaces.PlanarSplineFace last;
    last.boundaryCurves = inputs.sections[n - 1]; last.reversed = inputs.reversed;
    append first.surface to faces; append last.surface to faces;
    module Geometry.Solids.ClosedSurfaceSolid volume;
    volume.surfaces = faces;
    let List<List<SplineCurve>> rails = [];
    for each edge in range(edges) {
      for each sample in range(inputs.railSamples) {
        let List<SplineCurve> rail = [];
        let Real u = sample / inputs.railSamples;
        let Real v = 1 - u;
        let List<Real> w = [v * v * v, 3 * v * v * u, 3 * v * u * u, u * u * u];
        for each i in range(n - 1) {
          let List<Point> poles = [];
          let List<List<Point>> net = nets[i][edge];
          for each row in range(4) {
            let List<Point> p = net[row];
            let List<Length> a = p[0].coordinates;
            let List<Length> b = p[1].coordinates;
            let List<Length> c = p[2].coordinates;
            let List<Length> d = p[3].coordinates;
            append {coordinates: [w[0] * a[k] + w[1] * b[k] + w[2] * c[k] + w[3] * d[k] for k in range(3)]} to poles;
          }
          module Geometry.Curves.BezierCurve curve;
          curve.controlPoints = poles;
          append curve.spline to rail;
        }
        append rail to rails;
      }
    }
  }
}
