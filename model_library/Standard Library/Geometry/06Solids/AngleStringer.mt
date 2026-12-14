MT AngleStringer {
  descriptor { usage Template; }
  naturalLanguage { summary "Sweep an MT-authored L section along an ordered spline path. An optional reference sets the across direction; projected radial geometry determines inward depth. Native cubic and B-spline paths are supported."; }
  methodSignature {
    input List<SplineCurve> path source configuration.path;
    input Length depth source configuration.depth;
    input Length width source configuration.width;
    input Length thickness source configuration.thickness;
    input List<Real> reference source configuration.reference;
    output Solid solid source algorithm.sweep.solid;
  }
  configuration {
    parameter List<SplineCurve> path required;
    parameter Length depth default 0.04 m;
    parameter Length width default 0.025 m;
    parameter Length thickness default 0.003 m;
    parameter List<Real> reference default [];
  }
  algorithm {
    check count(inputs.path) > 0 and inputs.thickness > 0 m and inputs.thickness < inputs.depth and inputs.thickness < inputs.width;
    let Point p = inputs.path[0].controlPoints[0];
    let List<Real> tangent = [(inputs.path[0].controlPoints[1].coordinates[k] - p.coordinates[k]) / 1 m for k in range(3)];
    check count(inputs.reference) == 0 or count(inputs.reference) == 3;
    let List<Real> radial = [0 / 1, p.coordinates[1] / 1 m, p.coordinates[2] / 1 m];
    // An explicit reference is the section's across direction. It lets callers
    // turn the flange inward at a planar body's outboard boundary.
    let List<Real> cross = if count(inputs.reference) == 3 then inputs.reference else [tangent[1] * radial[2] - tangent[2] * radial[1], tangent[2] * radial[0] - tangent[0] * radial[2], tangent[0] * radial[1] - tangent[1] * radial[0]];
    module Collections.Math.SquareRootReal crossNorm;
    crossNorm.value = cross[0] * cross[0] + cross[1] * cross[1] + cross[2] * cross[2];
    check crossNorm.root > 0.00000001;
    let List<Real> across = [v / crossNorm.root for v in cross];
    let List<Real> normal = [across[1] * tangent[2] - across[2] * tangent[1], across[2] * tangent[0] - across[0] * tangent[2], across[0] * tangent[1] - across[1] * tangent[0]];
    module Collections.Math.SquareRootReal norm;
    norm.value = normal[0] * normal[0] + normal[1] * normal[1] + normal[2] * normal[2];
    check norm.root > 0.00000001;
    let Real orientation = if normal[0] * radial[0] + normal[1] * radial[1] + normal[2] * radial[2] < 0 then -1 else 1;
    let List<Real> outward = [orientation * v / norm.root for v in normal];
    let List<List<Length>> outline = [[0 m, 0 m], [inputs.width, 0 m], [inputs.width, inputs.thickness], [inputs.thickness, inputs.thickness], [inputs.thickness, inputs.depth], [0 m, inputs.depth]];
    let List<Point> section = [{coordinates: [p.coordinates[k] + corner[0] * across[k] - (corner[1] + inputs.thickness) * outward[k] for k in range(3)]} for corner in outline];
    module Geometry.Solids.SweepSection sweep;
    sweep.path = inputs.path; sweep.section = section;
  }
}
