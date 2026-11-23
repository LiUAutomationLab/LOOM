MT HollowCylinderBetween {
  descriptor { usage Template; }
  naturalLanguage { summary "A round hollow tube along an explicit 3D segment, with through-bore subtraction in MT."; }
  methodSignature {
    input Point first source configuration.first;
    input Point last source configuration.last;
    input Length radius source configuration.radius;
    input Length wall source configuration.wall;
    output Solid solid source algorithm.tube.solid;
  }
  configuration {
    parameter Point first required;
    parameter Point last required;
    parameter Length radius default 0.025 m;
    parameter Length wall default 0.006 m;
  }
  algorithm {
    check inputs.radius > inputs.wall and inputs.wall > 0 m;
    let List<Length> delta = [inputs.last.coordinates[k] - inputs.first.coordinates[k] for k in range(3)];
    module Collections.Math.SquareRootReal norm;
    norm.value = (delta[0] / 1 m) * (delta[0] / 1 m) + (delta[1] / 1 m) * (delta[1] / 1 m) + (delta[2] / 1 m) * (delta[2] / 1 m);
    check norm.root > 0.001;
    let List<Real> axis = [v / (norm.root * 1 m) for v in delta];
    module Geometry.Solids.Cylinder outside;
    outside.axis = {startPoint: inputs.first, endPoint: inputs.last}; outside.radius = inputs.radius;
    module Geometry.Solids.Cylinder inside;
    inside.axis = {startPoint: {coordinates: [inputs.first.coordinates[k] - axis[k] * 0.0001 m for k in range(3)]}, endPoint: {coordinates: [inputs.last.coordinates[k] + axis[k] * 0.0001 m for k in range(3)]}};
    inside.radius = inputs.radius - inputs.wall;
    module Geometry.Boolean.BooleanDifference tube;
    tube.target = outside.solid; tube.tool = inside.solid;
  }
}
