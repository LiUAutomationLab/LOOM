MT NewModesdfdl {
  descriptor { version "0.4"; usage Instance; }
  configuration { parameter Length length default 1 m; }
  geometry {

    conventions { lengthUnit m; angleUnit rad; handedness Right; }
    frame CoordinateFrame world {
      translation [0.0, 0.0, 0.0];
      rotation [0, 0, 0, 1];
      scale [1.0, 1.0, 1.0];
    }
    module Geometry.Points.PointXYZ start {
      label "Start";
      x = 0.0;
      y = 0.0;
      z = 0.0;
    };
    module NewModesdfdl.library.sda sda {
      label "sda";
      length = configuration.length;
      input_start = geometry.start;
    };
    relationships {
    }
  }
  annotation {

    diagram {
    
      place geometry_axis x 560 y 0;
      place geometry_end x 280 y 0;
      place geometry_length x 0 y 0;
      place geometry_start x 0 y 224;
    }

  }
}