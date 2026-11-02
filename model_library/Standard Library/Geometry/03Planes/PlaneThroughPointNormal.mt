MT PlaneThroughPointNormal {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Creates a plane through a point with a directed normal vector.";
    concepts { Geometry.Plane; Geometry.Point3D; }
  }
  methodSignature {
    input Point point cardinality [1, 1];
    value Real nx source configuration.nx;
    value Real ny source configuration.ny;
    value Real nz source configuration.nz;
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
