MT FitSectionCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A smooth B-spline fitted through the section a plane cuts through a faceted body (a scanned or triangulated part): reverse engineering from a mesh section. deviation is how far the section strays from the fitted curve."; useWhen "Use it to fit a smooth B-spline to a plane section of a faceted solid, for a mesh file use FitMeshFileSection."; }
  methodSignature {
    values configuration;
    output Curve curve;
    output Length length;
    output Length deviation;
  }
  configuration {
    parameter Solid solid required;
    parameter Plane plane required;
  }
  algorithm {
    operation fitSectionCurve;
  }
}
