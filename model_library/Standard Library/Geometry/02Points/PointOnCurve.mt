MT PointOnCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The point a fraction of the way along any curve (a polyline, a spline, an arc, a section or intersection curve, a route): fraction 0 is its start, 1 its end, measured along its length. direction is the curve's direction there and distance how far along it the point is. Use it to place a feature part way along a path that follows the parameters."; useWhen "Pick it to place a point at a specific fraction of a curve's length, for a point defined by U and V parameters on a face use PointOnFace."; }
  methodSignature {
    values configuration;
    output Point point;
    output List<Real> direction;
    output Length distance;
  }
  configuration {
    parameter Curve curve required;
    parameter Real fraction domain [0,1] default 0.5;
  }
  algorithm {
    operation pointOnCurve;
  }
}
