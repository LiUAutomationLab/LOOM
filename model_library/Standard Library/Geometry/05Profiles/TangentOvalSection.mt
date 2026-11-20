MT TangentOvalSection {
  descriptor { usage Template; }
  naturalLanguage { summary "Four tangent splines form an oval cross-section on a constant-X plane. This is a spline oval, not an exact analytic ellipse."; }
  methodSignature {
    implements Geometry.Interfaces.BodySectionConstructor {
      x source configuration.x; width source configuration.width; height source configuration.height;
      curves source algorithm.outline.curves;
    }
  }
  configuration {
    parameter Length x default 0 m;
    parameter Length width domain [0.001 m, 100 m] default 3 m;
    parameter Length height domain [0.001 m, 100 m] default 3 m;
  }
  algorithm {
    let Length y = inputs.width / 2;
    let Length z = inputs.height / 2;
    let Length major = if inputs.width > inputs.height then inputs.width else inputs.height;
    let Real w = inputs.width / major;
    let Real h = inputs.height / major;
    module Collections.Math.SquareRootReal norm;
    norm.value = w * w + h * h;
    let Real sy = 1.65685424949238 * w / norm.root;
    let Real sz = 1.65685424949238 * h / norm.root;
    module Geometry.Curves.TangentSplineLoop outline;
    outline.points = [{coordinates: [inputs.x, 0 m, z]}, {coordinates: [inputs.x, y, 0 m]},
                      {coordinates: [inputs.x, 0 m, -z]}, {coordinates: [inputs.x, -y, 0 m]}];
    outline.tangents = [[0, 1, 0], [0, 0, -1], [0, -1, 0], [0, 0, 1]];
    outline.strengths = [sy, sz, sy, sz];
  }
}
