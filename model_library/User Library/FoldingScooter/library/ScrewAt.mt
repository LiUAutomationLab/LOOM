MT ScrewAt {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Screws placed on a part: one screw, or a straight row of them. The head sits at (x, y, z) on a surface whose outward normal is (nx, ny, nz) and the shank goes into the part. A row repeats the screw count times by (dx, dy, dz). Every fastener in the scooter is one of these, so the whole bill of screws is a list of lines."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.row.solids;
  }
  configuration {
    parameter Length x default 0 m;
    parameter Length y default 0 m;
    parameter Length z default 0 m;
    parameter Real nx default 0;
    parameter Real ny default 0;
    parameter Real nz default 1;
    parameter Length diameter domain [0.001 m,0.05 m] default 0.005 m;
    parameter Length length domain [0.002 m,0.3 m] default 0.016 m;
    parameter Integer count domain [1,64] default 1;
    parameter Length dx default 0 m;
    parameter Length dy default 0 m;
    parameter Length dz default 0 m;
  }
  algorithm {
    module FoldingScooter.library.ScScrew screw; screw.diameter = inputs.diameter; screw.length = inputs.length;
    module Geometry.Points.PointXYZ zero;
    zero.x = 0 m;
    zero.y = 0 m;
    zero.z = 0 m;
    module Geometry.Points.PointXYZ spot;
    spot.x = inputs.x;
    spot.y = inputs.y;
    spot.z = inputs.z;
    module Geometry.Assembly.MateSolid placed;
    placed.solid = screw.solid;
    placed.fromPoint = zero.point;
    placed.fromNx = 0;
    placed.fromNy = 0;
    placed.fromNz = 1;
    placed.toPoint = spot.point;
    placed.toNx = inputs.nx;
    placed.toNy = inputs.ny;
    placed.toNz = inputs.nz;
    module Geometry.Operations.LinearPattern row;
    row.solid = placed.solid;
    row.dx = inputs.dx;
    row.dy = inputs.dy;
    row.dz = inputs.dz;
    row.count = inputs.count;
  }
}
