MT SaddleSurface {
  descriptor { usage Template; }
  naturalLanguage { summary "Native four-corner saddle: the 00 and 11 corners rise above the 10 and 01 corners. Dimensions, elevation and the corner law are declared in MT."; }
  methodSignature {
    input Length width source configuration.width;
    input Length depth source configuration.depth;
    input Length elevation source configuration.elevation;
    input Length rise source configuration.rise;
    output Surface surface source algorithm.patch.surface;
  }
  configuration {
    parameter Length width domain [0.01 m,100 m] default 20 m;
    parameter Length depth domain [0.01 m,100 m] default 20 m;
    parameter Length elevation default 8 m;
    parameter Length rise domain [0 m,100 m] default 4 m;
  }
  algorithm {
    module Geometry.Points.PointXYZ p00;
    module Geometry.Points.PointXYZ p10;
    module Geometry.Points.PointXYZ p01;
    module Geometry.Points.PointXYZ p11;
    module Geometry.Surfaces.BilinearPatch patch;
    p00.x = 0 m; p00.y = 0 m; p00.z = inputs.elevation + inputs.rise;
    p10.x = inputs.width; p10.y = 0 m; p10.z = inputs.elevation;
    p01.x = 0 m; p01.y = inputs.depth; p01.z = inputs.elevation;
    p11.x = inputs.width; p11.y = inputs.depth; p11.z = inputs.elevation + inputs.rise;
    patch.p00 = p00.point; patch.p10 = p10.point;
    patch.p01 = p01.point; patch.p11 = p11.point;
  }
}
