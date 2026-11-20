MT HollowRectangularTubeBetween {
  descriptor { usage Template; }
  naturalLanguage { summary "A hollow rectangular tube on an arbitrary 3D segment. MT defines its frame, wall thickness and subtraction."; }
  methodSignature {
    input Point first source configuration.first;
    input Point last source configuration.last;
    input Length width source configuration.width;
    input Length height source configuration.height;
    input Length wall source configuration.wall;
    output Solid solid source algorithm.tube.solid;
  }
  configuration {
    parameter Point first required;
    parameter Point last required;
    parameter Length width default 0.05 m;
    parameter Length height default 0.04 m;
    parameter Length wall default 0.006 m;
  }
  algorithm {
    check inputs.width > 2 * inputs.wall and inputs.height > 2 * inputs.wall and inputs.wall > 0 m;
    let List<Length> a = inputs.first.coordinates;
    let List<Length> delta = [inputs.last.coordinates[k] - a[k] for k in range(3)];
    module Collections.Math.SquareRootReal distance;
    distance.value = (delta[0] / 1 m) * (delta[0] / 1 m) + (delta[1] / 1 m) * (delta[1] / 1 m) + (delta[2] / 1 m) * (delta[2] / 1 m);
    check distance.root > 0.000001;
    let Length length = distance.root * 1 m;
    let List<Real> n = [v / length for v in delta];
    let List<Real> reference = if n[2] * n[2] > 0.81 then [0 / 1,1 / 1,0 / 1] else [0 / 1,0 / 1,1 / 1];
    let List<Real> u0 = [reference[1] * n[2] - reference[2] * n[1],reference[2] * n[0] - reference[0] * n[2],reference[0] * n[1] - reference[1] * n[0]];
    module Collections.Math.SquareRootReal norm;
    norm.value = u0[0] * u0[0] + u0[1] * u0[1] + u0[2] * u0[2];
    let List<Real> u = [v / norm.root for v in u0];
    let List<Real> v = [n[1] * u[2] - n[2] * u[1],n[2] * u[0] - n[0] * u[2],n[0] * u[1] - n[1] * u[0]];
    let List<List<Real>> signs = [[-1 / 1,-1 / 1],[1 / 1,-1 / 1],[1 / 1,1 / 1],[-1 / 1,1 / 1]];
    module Geometry.Profiles.ClosedPolygonProfile outer;
    outer.points = [{coordinates: [a[k] + u[k] * corner[0] * inputs.width / 2 + v[k] * corner[1] * inputs.height / 2 for k in range(3)]} for corner in signs];
    module Geometry.Profiles.ClosedPolygonProfile inner;
    inner.points = [{coordinates: [a[k] - n[k] * 0.0001 m + u[k] * corner[0] * (inputs.width / 2 - inputs.wall) + v[k] * corner[1] * (inputs.height / 2 - inputs.wall) for k in range(3)]} for corner in signs];
    module Geometry.Solids.ExtrudeClosedProfile outside;
    outside.profile = outer.profile; outside.plane = {origin: a,normal: n}; outside.distance = length;
    module Geometry.Solids.ExtrudeClosedProfile inside;
    inside.profile = inner.profile; inside.plane = {origin: [a[k] - n[k] * 0.0001 m for k in range(3)],normal: n}; inside.distance = length + 0.0002 m;
    module Geometry.Boolean.BooleanDifference tube;
    tube.target = outside.solid; tube.tool = inside.solid;
  }
}
