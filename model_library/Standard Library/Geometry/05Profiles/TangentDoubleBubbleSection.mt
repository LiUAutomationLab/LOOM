MT TangentDoubleBubbleSection {
  descriptor { usage Template; }
  naturalLanguage { summary "An eight-spline twin-lobed cross-section, with an explicit upper/lower centre waist and two rounded outer lobes. No overlapping cylinder approximation is used."; }
  methodSignature {
    implements Geometry.Interfaces.BodySectionConstructor {
      x source configuration.x; width source configuration.width; height source configuration.height;
      curves source algorithm.outline.curves;
    }
  }
  configuration {
    parameter Length x default 0 m;
    parameter Length width domain [0.001 m, 100 m] default 4 m;
    parameter Length height domain [0.001 m, 100 m] default 3 m;
  }
  algorithm {
    let Real zero = 0;
    let List<Real> ys = [zero, 0.28, 0.5, 0.28, zero, -0.28, -0.5, -0.28];
    let List<Real> zs = [0.32, 0.5, zero, -0.5, -0.32, -0.5, zero, 0.5];
    let List<Point> points = [{coordinates: [inputs.x, inputs.width * ys[i], inputs.height * zs[i]]} for i in range(8)];
    module Geometry.Curves.TangentSplineLoop outline;
    outline.points = points;
    let Length minor = if inputs.width < inputs.height then inputs.width else inputs.height;
    let Length major = if inputs.width > inputs.height then inputs.width else inputs.height;
    outline.strength = 0.7 * minor / major;
    outline.tangents = [[0, 1, 0], [0, 1, 0], [0, 0, -1], [0, -1, 0],
                        [0, -1, 0], [0, -1, 0], [0, 0, 1], [0, 1, 0]];
  }
}
