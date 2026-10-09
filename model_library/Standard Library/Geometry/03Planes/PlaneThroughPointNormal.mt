MT PlaneThroughPointNormal {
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
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.PointInterface anchor;
    module Geometry.Interfaces.PlaneInterface resultInterface;
    require interface anchor.contract as anchorPort cardinality [1, 1];
    expose interface resultInterface.contract as planePort cardinality [0, 64];
    output Plane plane { requires { anchorPort; } realization auto; }
    operation planeThroughPointNormal;
    arguments {
      point = anchor.contract.point;
      normal = [configuration.nx, configuration.ny, configuration.nz];
    }
    bindings { resultInterface.contract.plane = plane; }
  }
}
