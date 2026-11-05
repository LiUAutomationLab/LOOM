MT RectangularPatch {
  descriptor { usage Template; }
  naturalLanguage { summary "Four MT-authored corners define a reusable native bilinear patch. RiseX and riseY tilt it; twist lifts its far corner."; }
  methodSignature {
    input Length width source configuration.width;
    input Length depth source configuration.depth;
    input Length riseX source configuration.riseX;
    input Length riseY source configuration.riseY;
    input Length twist source configuration.twist;
    output Surface surface source algorithm.patch.surface;
  }
  configuration {
    parameter Length width domain [0.001 m,100 m] default 8 m;
    parameter Length depth domain [0.001 m,100 m] default 6 m;
    parameter Length riseX default 0 m;
    parameter Length riseY default 0 m;
    parameter Length twist default 0 m;
  }

  algorithm {
    module Geometry.Points.PointXYZ p00;
    module Geometry.Points.PointXYZ p10;
    module Geometry.Points.PointXYZ p01;
    module Geometry.Points.PointXYZ p11;
    module Geometry.Surfaces.BilinearPatch patch;

    p00.x = 0 m; p00.y = 0 m; p00.z = 0 m;
    p10.x = inputs.width; p10.y = 0 m; p10.z = inputs.riseX;
    p01.x = 0 m; p01.y = inputs.depth; p01.z = inputs.riseY;
    p11.x = inputs.width; p11.y = inputs.depth; p11.z = inputs.riseX + inputs.riseY + inputs.twist;
    patch.p00 = algorithm.p00.point;
    patch.p10 = algorithm.p10.point;
    patch.p01 = algorithm.p01.point;
    patch.p11 = algorithm.p11.point;
  }
}
