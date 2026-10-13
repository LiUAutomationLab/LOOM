MT PlaneThroughPoint {
  naturalLanguage {
    summary "Creates a plane through an input point while preserving the input plane orientation.";
    concepts {
      Geometry.Plane;
      Geometry.Point3D;
    }
  }

  methodSignature {
    input Point point cardinality [1, 1];
    input Plane referencePlane cardinality [1, 1];
    output Plane plane;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.PointPlaneInterface reference;
    module Geometry.Interfaces.PlaneInterface resultInterface;
    require interface reference.contract as referencePort cardinality [1, 1];
    expose interface resultInterface.contract as planePort cardinality [0, 64];
    output Plane plane {
      requires {
        referencePort;
      }
      realization auto;
    }


    operation planeThroughPoint;
    arguments {
      point = reference.contract.point;
      plane = reference.contract.plane;
    }
    bindings {
      resultInterface.contract.plane = plane;
    }

  }

}
