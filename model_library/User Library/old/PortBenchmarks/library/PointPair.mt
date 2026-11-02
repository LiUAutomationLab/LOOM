MT PointPair {
  descriptor { version "0.4"; usage Template; }
  naturalLanguage { summary "Two points and their axis, exposed as three independent named outputs."; }
  methodSignature {
    value Length x source configuration.x;
    value Length spacing source configuration.spacing;
    output Point near source geometry.startPoint;
    output Point far source geometry.endPoint;
    output Line axis source geometry.axisLine;
  }
  configuration {
    parameter Length x default 0 m;
    parameter Length spacing domain [0.001 m, 100 m] default 2 m;
  }
  geometry {
    frame CoordinateFrame localFrame { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    object Point startPoint { origin Derived; state Resolved;
      method Geometry.Points.PointXYZ { x = configuration.x; y = 0 m; z = 0 m; };
    }
    object Point endPoint { origin Derived; state Resolved;
      method Geometry.Points.PointXYZ { x = configuration.x + configuration.spacing; y = 0 m; z = 0 m; };
    }
    object Line axisLine { origin Derived; state Resolved;
      method Geometry.Curves.TwoPointLine { startPoint = geometry.startPoint; endPoint = geometry.endPoint; };
    }
    output Point startPoint { realization auto; }
    output Point endPoint { realization auto; }
    output Line axisLine { realization auto; }
    operation compositePointLine;
  }
}
