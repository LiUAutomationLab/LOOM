MT ConvertToNurbs {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Converts every face of a surface to a B-spline (NURBS) surface, the form other programs and some exports want; the shape does not change."; useWhen "Use it when you need to export a surface to a program that requires B-spline format, without changing the shape."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Surface surface required;
  }
  algorithm {
    operation convertToNurbs;
  }
}
