MT PointXYZ {
  naturalLanguage {
    summary "Creates a three-dimensional Cartesian point from configurable coordinates.";
    aliases {
      "point";
      "Cartesian point";
    }
    concepts {
      Geometry.Point3D;
    }
  }

  methodSignature {
    value Length x source configuration.x;
    value Length y source configuration.y;
    value Length z source configuration.z;
    output Point point;
    objectMapping {
      x = coordinates[0];
      y = coordinates[1];
      z = coordinates[2];
    }
  }

  configuration {
    parameter Length x domain [-1000 m, 1000 m] default 0 m;
    parameter Length y domain [-1000 m, 1000 m] default 0 m;
    parameter Length z domain [-1000 m, 1000 m] default 0 m;
  }

  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Interfaces.PointInterface resultInterface;
    expose interface resultInterface.contract as pointPort cardinality [0, 64];
    output Point3D point {
      realization auto;
    }


    operation pointXYZ;
    arguments {
      x = configuration.x;
      y = configuration.y;
      z = configuration.z;
    }
    bindings {
      resultInterface.contract.point = point;
    }

  }


  annotation {
    diagram {
      canvas width 600 height 360;
      place resultInterface x 430 y 150;
    }
    parameterView x tab "Position" group "Coordinates";
    parameterView y tab "Position" group "Coordinates";
    parameterView z tab "Position" group "Coordinates";
    preferredView diagram;
  }
}
