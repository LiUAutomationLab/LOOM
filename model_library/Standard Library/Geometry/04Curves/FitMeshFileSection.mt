MT FitMeshFileSection {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A smooth B-spline fitted through the section a plane cuts through an STL mesh file: reverse engineering a scan. deviation is how far the mesh section strays from the fitted curve."; useWhen "Use it to fit a smooth B-spline to a plane section of an STL mesh file, for a faceted body use FitSectionCurve."; }
  outputs {
    output Curve curve;
    output Length length;
    output Length deviation;
  }
  parameters {
    parameter String file required;
    parameter Plane plane required;
  }
  steps {
    operation fitMeshFileSection;
  }
}
