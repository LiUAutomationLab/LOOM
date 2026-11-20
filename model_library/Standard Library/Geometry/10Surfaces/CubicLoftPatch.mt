MT CubicLoftPatch {
  descriptor { usage Template; }
  naturalLanguage { summary "MT builds a bicubic patch between two section edges using shape-preserving longitudinal derivatives from their neighbours."; }
  methodSignature {
    input List<SplineCurve> neighbours source configuration.neighbours;
    input List<Length> parameters source configuration.parameters;
    output Surface surface source algorithm.patch.surface;
    output List<List<Point>> controlPoints source algorithm.net;
  }
  configuration {
    parameter List<SplineCurve> neighbours required;
    parameter List<Length> parameters required;
  }
  algorithm {
    check count(inputs.neighbours) == 4 and count(inputs.parameters) == 4;
    let Length h = inputs.parameters[2] - inputs.parameters[1];
    check h > 0 m;
    let List<Point> p1 = [];
    let List<Point> p2 = [];
    let List<List<Point>> polygons = [curve.controlPoints for curve in inputs.neighbours];
    let Length leftStep = inputs.parameters[1] - inputs.parameters[0];
    let Length rightStep = inputs.parameters[3] - inputs.parameters[2];
    check leftStep >= 0 m and rightStep >= 0 m;
    // These interval weights are shared by all twelve control-point coordinates.
    let Length startWeight = 3 * (h + leftStep);
    let Length startLeft = 2 * h + leftStep;
    let Length startMiddle = h + 2 * leftStep;
    let Length endWeight = 3 * (h + rightStep);
    let Length endMiddle = 2 * rightStep + h;
    let Length endRight = rightStep + 2 * h;
    let Length thirdStep = h / 3;
    for each pole in range(4) {
      let List<Length> a = [];
      let List<Length> b = [];
      let List<Length> p0 = polygons[0][pole].coordinates;
      let List<Length> pa = polygons[1][pole].coordinates;
      let List<Length> pb = polygons[2][pole].coordinates;
      let List<Length> p3 = polygons[3][pole].coordinates;
      for each axis in range(3) {
        let Length before = p0[axis];
        let Length first = pa[axis];
        let Length last = pb[axis];
        let Length after = p3[axis];
        let Real middle = (last - first) / h;
        let Real left = if leftStep > 0 m then (first - before) / leftStep else middle;
        let Real right = if rightStep > 0 m then (after - last) / rightStep else middle;
        // A weighted harmonic derivative avoids overshooting section extrema.
        let Real startSlope = if left * middle <= 0 then 0 else startWeight / (startLeft / left + startMiddle / middle);
        let Real endSlope = if middle * right <= 0 then 0 else endWeight / (endMiddle / middle + endRight / right);
        append first + thirdStep * startSlope to a;
        append last - thirdStep * endSlope to b;
      }
      append {coordinates: a} to p1;
      append {coordinates: b} to p2;
    }
    let List<List<Point>> net = [inputs.neighbours[1].controlPoints, p1, p2, inputs.neighbours[2].controlPoints];
    module Geometry.Surfaces.BezierSurface patch;
    patch.controlPoints = net;
  }
}
