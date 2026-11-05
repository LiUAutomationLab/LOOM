MT PlaneThroughPointNormal {
  descriptor { implementation Primitive; }
  naturalLanguage {
    summary "Creates a plane through a point with a directed normal vector.";
    concepts { Geometry.Plane; Geometry.Point3D; }
  }
  methodSignature {
    input Point point cardinality [1, 1];
    input Real nx source configuration.nx;
    input Real ny source configuration.ny;
    input Real nz source configuration.nz;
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
