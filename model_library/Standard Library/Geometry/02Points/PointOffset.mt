MT PointOffset {
  naturalLanguage {
    summary "Creates a point by displacing an existing point in a coordinate frame.";
    concepts { Geometry.Point3D; }
  }
  methodSignature {
    input Point referencePoint cardinality [1, 1];
    value Length dx source configuration.dx;
    value Length dy source configuration.dy;
    value Length dz source configuration.dz;
    output Point point;
    objectMapping {
      referencePoint = referencePoint;
      dx = offset[0];
      dy = offset[1];
      dz = offset[2];
    }
  }
  configuration {
    parameter Length dx default 0 m;
    parameter Length dy default 0 m;
    parameter Length dz default 0 m;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.PointInterface reference;
    module Geometry.Interfaces.PointInterface result;
    require interface reference.contract as referencePort cardinality [1, 1];
    expose interface result.contract as pointPort cardinality [0, 64];
    output Point3D point { realization auto; }


    operation pointOffset;
    arguments {
      referencePoint = reference.contract.point;
      dx = configuration.dx;
      dy = configuration.dy;
      dz = configuration.dz;
    }
    bindings {
      result.contract.point = point;
    }

  }

}
