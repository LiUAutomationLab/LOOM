MT FrameStructure {
  configuration {
    parameter Length width domain [100 mm, 10000 mm] default 2000 mm;
    parameter Length height domain [100 mm, 10000 mm] default 1500 mm;
    parameter Length spacing domain [100 mm, 10000 mm] default 1000 mm;
  }
  geometry {
    frame CoordinateFrame local { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Lesson.Rectangle r0 { width = configuration.width; height = configuration.height; station = 0 m; };
    module Lesson.Rectangle r1 { width = configuration.width; height = configuration.height; station = configuration.spacing; };
    module Lesson.Rectangle r2 { width = configuration.width; height = configuration.height; station = configuration.spacing * 2; };
    module Geometry.Curves.TwoPointLine rail0a { startPoint = geometry.r0.a; endPoint = geometry.r1.a; };
    module Geometry.Curves.TwoPointLine rail0b { startPoint = geometry.r0.b; endPoint = geometry.r1.b; };
    module Geometry.Curves.TwoPointLine rail0c { startPoint = geometry.r0.c; endPoint = geometry.r1.c; };
    module Geometry.Curves.TwoPointLine rail0d { startPoint = geometry.r0.d; endPoint = geometry.r1.d; };
    module Geometry.Curves.TwoPointLine rail1a { startPoint = geometry.r1.a; endPoint = geometry.r2.a; };
    module Geometry.Curves.TwoPointLine rail1b { startPoint = geometry.r1.b; endPoint = geometry.r2.b; };
    module Geometry.Curves.TwoPointLine rail1c { startPoint = geometry.r1.c; endPoint = geometry.r2.c; };
    module Geometry.Curves.TwoPointLine rail1d { startPoint = geometry.r1.d; endPoint = geometry.r2.d; };
    module Geometry.Assembly.GeometryGroup structure { members = [geometry.r0, geometry.r1, geometry.r2, geometry.rail0a, geometry.rail0b, geometry.rail0c, geometry.rail0d, geometry.rail1a, geometry.rail1b, geometry.rail1c, geometry.rail1d]; };
  }
}
