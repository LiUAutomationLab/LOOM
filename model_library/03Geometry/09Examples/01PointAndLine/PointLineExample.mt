MT PointLineExample {
  naturalLanguage {
    summary "Demonstrates two configurable points and a line whose endpoints remain fixed to those points.";
    concepts {
      Geometry.Example;
    }
  }

  configuration {
    parameter Length startX domain [-10 m, 10 m] default 0 m;
    parameter Length startY domain [-10 m, 10 m] default 0 m;
    parameter Length startZ domain [-10 m, 10 m] default 0 m;
    parameter Length endX domain [-10 m, 10 m] default 4 m;
    parameter Length endY domain [-10 m, 10 m] default 2 m;
    parameter Length endZ domain [-10 m, 10 m] default 0 m;
  }

  geometryObjects {

    output Line3D line {
      realization auto;
    }
  
    object Point startPoint { origin Derived; state Placeholder; }

    object Point endPoint { origin Derived; state Placeholder; }

    object Line segment { origin Derived; state Placeholder; }
  }
  geometryMethods {

    geometryObjects.startPoint = module Geometry.Points.PointXYZ {
      x = configuration.startX;
      y = configuration.startY;
      z = configuration.startZ;
    };

    geometryObjects.endPoint = module Geometry.Points.PointXYZ {
      x = configuration.endX;
      y = configuration.endY;
      z = configuration.endZ;
    };

    geometryObjects.segment = module Geometry.Curves.TwoPointLine {
      startPoint = geometryObjects.startPoint;
      endPoint = geometryObjects.endPoint;
    };
  }

  annotation {
    diagram {
      canvas width 900 height 520;
      place startPoint x 100 y 180;
      place endPoint x 100 y 340;
      place segment x 520 y 250;
    }
    preferredView diagram;
  }
}
