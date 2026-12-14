MT ProjectCurveToSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A curve laid on a surface: each point of the curve to its nearest point of the surface, or, with a direction dx, dy, dz, straight along it (as light casts a shadow). Use it to carry a sketched path onto a curved skin."; useWhen "Use it to lay an open path (a line, a spline) on a surface."; }
  methodSignature {
    values configuration;
    output Curve curve;
    output Length length;
    output Integer loops;
  }
  configuration {
    parameter Curve curve required;
    parameter Surface surface required;
    parameter Real dx domain [-1000,1000] default 0;
    parameter Real dy domain [-1000,1000] default 0;
    parameter Real dz domain [-1000,1000] default 0;
  }
  algorithm {
    operation projectCurveToSurface;
  }
}
