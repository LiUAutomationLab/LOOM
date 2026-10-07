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

  geometryObjects {
    module Geometry.Interfaces.PointPlaneInterface reference;
    require interface reference.contract as referencePort cardinality [1, 1];
    output Plane plane {
      requires {
        referencePort;
      }
      realization auto;
    }
  }
  geometryMethods {
    operation planeThroughPoint;
    arguments {
      point = reference.contract.point;
      plane = reference.contract.plane;
    }
  }
}
