MT FitSectionCurve {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A smooth B-spline fitted through the section a plane cuts through a faceted body (a scanned or triangulated part): reverse engineering from a mesh section. deviation is how far the section strays from the fitted curve."; useWhen "Use it to fit a smooth B-spline to a plane section of a faceted solid, for a mesh file use FitMeshFileSection."; }
  outputs {
    output Curve curve;
    output Length length;
    output Length deviation;
  }
  parameters {
    parameter Solid solid required;
    parameter Plane plane required;
  }
  steps {
    operation fitSectionCurve;
  }
}
