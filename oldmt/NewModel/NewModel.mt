MT NewModel {
  descriptor { version "0.4"; usage Instance; }
  configuration { parameter Length length default 1 m; }
  geometry {
    frame CoordinateFrame world { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Points.PointXYZ start { x = 0 m; y = 0 m; z = 0 m; };
    module Geometry.Points.PointXYZ end { x = configuration.length; y = 0 m; z = 0 m; };
    module Geometry.Curves.TwoPointLine axis { startPoint = geometry.start; endPoint = geometry.end; };
  }
}