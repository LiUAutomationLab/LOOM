MT HO_10 {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A held-out practice part for the step agent (docs/harness/20)."; }
  methodSignature {
    output Solid solid source algorithm.chamfer.solid;
  }
  configuration { }
  algorithm {
    module Geometry.Points.PointXYZ p1; p1.x = 0 mm; p1.y = 0 mm; p1.z = 0 mm;
    module Geometry.Solids.Box block;
    block.corner = p1.point; block.sizeX = 80 mm; block.sizeY = 50 mm; block.sizeZ = 30 mm;
    module Geometry.Operations.FilletEdges round;
    round.solid = block.solid; round.radius = 8 mm; round.selector = "parallel-z";
    module Geometry.Operations.ChamferEdges chamfer;
    chamfer.solid = round.solid; chamfer.distance = 2 mm; chamfer.selector = "top";
  }
}
