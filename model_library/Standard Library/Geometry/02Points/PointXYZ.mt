MT PointXYZ {
  descriptor { implementation Primitive; }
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
    implements Geometry.Interfaces.PointConstructor {
      x source configuration.x;
      y source configuration.y;
      z source configuration.z;
      point;
    }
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

  algorithm {
    operation pointXYZ;
    arguments {
      x = inputs.x;
      y = inputs.y;
      z = inputs.z;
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
