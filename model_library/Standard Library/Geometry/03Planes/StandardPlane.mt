MT StandardPlane {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Creates one of the standard XY, XZ, or YZ reference planes.";
    concepts {
      Geometry.Plane;
    }
  }

  methodSignature {
    value PlaneSelection orientation source configuration.orientation;
    output Plane plane;
  }

  configuration {
    parameter PlaneSelection orientation default "XY";
  }

  algorithm {
    operation standardPlane;
    arguments {
      orientation = inputs.orientation;
    }
  }

}
