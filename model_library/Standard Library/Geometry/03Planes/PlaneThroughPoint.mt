MT PlaneThroughPoint {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Creates a plane through an input point while preserving the input plane orientation."; useWhen "Use it to place a plane at a specific point while keeping the same orientation as an existing reference plane.";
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
