MT LineExample {
  configuration {
    parameter Length length domain [100 mm, 10000 mm] default 2000 mm;
    parameter Length rise domain [0 mm, 10000 mm] default 500 mm;
  }
  geometry {
    frame CoordinateFrame local { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Points.PointXYZ a { x = 0 m; y = 0 m; z = 0 m; };
    module Geometry.Points.PointXYZ b { x = configuration.length; y = 0 m; z = configuration.rise; };
    module Geometry.Curves.TwoPointLine edge { startPoint = geometry.a; endPoint = geometry.b; };
  }
}
