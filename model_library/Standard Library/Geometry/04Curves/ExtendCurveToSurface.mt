MT ExtendCurveToSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Lengthens a curve at one end until it meets a surface: a straight end runs on along its line, an arc round its own circle, a spline straight on along its end tangent (joined smoothly). Give near to say which end; with no point the end that meets the surface sooner is extended. extension is the length added."; useWhen "Use it to lengthen a curve until it meets a surface, for a solid face use ExtendCurveToFace."; }
  methodSignature {
    values configuration;
    output Curve curve;
    output Length extension;
  }
  configuration {
    parameter Curve curve required;
    parameter Surface surface required;
    parameter List<Point> near default [];
  }
  algorithm {
    operation extendCurveToSurface;
  }
}
