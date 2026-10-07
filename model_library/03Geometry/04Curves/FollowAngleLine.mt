MT FollowAngleLine {
  naturalLanguage {
    summary "Creates a line from an input point using a reference plane, length, and in-plane angle.";
    concepts {
      Geometry.Line3D;
    }
  }

  configuration {
    parameter Length length domain [0.001 m, 1000 m] default 1 m;
    parameter Angle angle domain [-360 deg, 360 deg] default 0 deg;
  }

  geometryObjects {
    module Geometry.Interfaces.PointPlaneInterface reference;
    module Geometry.Interfaces.CurveInterface resultInterface;
    require interface reference.contract as referencePort cardinality [1, 1];
    expose interface resultInterface.contract as curvePort cardinality [0, 64];
    output Line3D line {
      requires {
        referencePort;
      }
      realization auto;
    }
  }
  geometryMethods {
    operation followAngleLine;
    arguments {
      start = reference.contract.point;
      direction = reference.contract.plane;
      length = configuration.length;
      angle = configuration.angle;
    }
    bindings {
      resultInterface.contract.curve = line;
    }
  }
}

