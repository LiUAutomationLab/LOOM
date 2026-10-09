MT StandardPlane {
  naturalLanguage {
    summary "Creates one of the standard XY, YZ, or ZX reference planes.";
    concepts {
      Geometry.Plane;
    }
  }

  methodSignature {
    value PlaneOrientation orientation source configuration.orientation;
    output Plane plane;
  }

  configuration {
    parameter PlaneOrientation orientation default XY;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.PlaneInterface resultInterface;
    expose interface resultInterface.contract as planePort cardinality [0, 64];
    output Plane plane {
      realization auto;
    }


    operation standardPlane;
    arguments {
      orientation = configuration.orientation;
    }
    bindings {
      resultInterface.contract.plane = plane;
    }

  }

}
