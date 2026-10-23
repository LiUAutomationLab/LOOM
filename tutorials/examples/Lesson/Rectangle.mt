MT Rectangle {
  methodSignature {
    value Length width source configuration.width;
    value Length height source configuration.height;
    value Length station source configuration.station;
    output GeometryCollection frame;
  }
  configuration {
    parameter Length width default 2000 mm;
    parameter Length height default 1500 mm;
    parameter Length station default 0 m;
  }
  geometry {
    frame CoordinateFrame local { translation [0 m, 0 m, 0 m]; rotation [0, 0, 0, 1]; scale [1, 1, 1]; }
    module Geometry.Points.PointXYZ a { x = 0 m; y = configuration.station; z = 0 m; };
    module Geometry.Points.PointXYZ b { x = configuration.width; y = configuration.station; z = 0 m; };
    module Geometry.Points.PointXYZ c { x = configuration.width; y = configuration.station; z = configuration.height; };
    module Geometry.Points.PointXYZ d { x = 0 m; y = configuration.station; z = configuration.height; };
    module Geometry.Curves.TwoPointLine ab { startPoint = geometry.a; endPoint = geometry.b; };
    module Geometry.Curves.TwoPointLine bc { startPoint = geometry.b; endPoint = geometry.c; };
    module Geometry.Curves.TwoPointLine cd { startPoint = geometry.c; endPoint = geometry.d; };
    module Geometry.Curves.TwoPointLine da { startPoint = geometry.d; endPoint = geometry.a; };
    module Geometry.Assembly.GeometryGroup frame { members = [geometry.ab, geometry.bc, geometry.cd, geometry.da]; };
  }
}
