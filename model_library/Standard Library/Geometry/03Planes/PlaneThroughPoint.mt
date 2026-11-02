MT PlaneThroughPoint {
  descriptor { implementation Primitive; }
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

  algorithm {
    operation planeThroughPoint;
    arguments {
      point = inputs.point;
      plane = inputs.referencePlane;
    }
  }

}
