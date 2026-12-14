MT ExtendCurveToFace {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Lengthens a curve at one end until it meets a face of a solid, the face you pick with at: a straight end runs on along its line, an arc round its own circle, a spline straight on along its end tangent. Give near to say which end; extension is the length added."; useWhen "Lengthen a curve at one end until it meets a specific face of a solid, not a general surface."; }
  methodSignature {
    values configuration;
    output Curve curve;
    output Length extension;
  }
  configuration {
    parameter Curve curve required;
    parameter Solid solid required;
    parameter List<Point> at default [];
    parameter List<Point> near default [];
  }
  algorithm {
    operation extendCurveToFace;
  }
}
