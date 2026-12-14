MT PlaneThroughPointNormal {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Creates a plane through a point with a directed normal vector."; useWhen "Use it when you have a specific point and a normal vector direction to define a plane.";
    concepts { Geometry.Plane; Geometry.Point3D; }
  }
  methodSignature {
    input Point point cardinality [1, 1];
    values configuration;
    output Plane plane;
  }
  configuration {
    parameter Real nx default 0;
    parameter Real ny default 0;
    parameter Real nz default -1;
  }
  algorithm {
    operation planeThroughPointNormal;
    arguments {
      point = inputs.point;
      normal = [inputs.nx, inputs.ny, inputs.nz];
    }
  }
}
