MT sda {
  naturalLanguage { summary "Reusable extracted geometry."; }
  descriptor { version "0.4"; usage Template; }
  methodSignature {
    input Point input_start cardinality [1, 1];
    value Length length source configuration.length;
    output GeometryCollection classGeometry;
    expose Line axis source geometry.axis;
    expose Point end source geometry.end;
  }
  configuration {

    parameter Length length default 1 m;
  
  }
  geometry {

    conventions { lengthUnit m; angleUnit rad; handedness Right; }
    frame CoordinateFrame world {
      translation [0.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    object Point input_start { origin Provided; state Placeholder; }
    object Point end {
       label "End"; origin Derived; state Resolved; frame world;
      method Geometry.Points.PointXYZ {
        x = configuration.length;
        y = 0.0;
        z = 0.0;
      };
    }
    object Line axis {
       label "Axis"; origin Derived; state Resolved; frame world;
      method Geometry.Curves.TwoPointLine {
        startPoint = geometry.input_start;
        endPoint = geometry.end;
      };
    }
    relationships {
    }
    object GeometricAssembly classGeometry { origin Derived; state Resolved; members [axis, end]; }

    output GeometryCollection classGeometry { realization auto; }
    operation compositePointLine;

  }
  annotation {

    diagram {
    
      place axis x 360 y 80;
      place end x 80 y 80;
    }

  }
}
