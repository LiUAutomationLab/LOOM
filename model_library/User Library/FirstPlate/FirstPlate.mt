MT FirstPlate {
  descriptor { version "0.1"; usage Instance; }
  about { summary "A plate with a row of holes: the first model in the README."; }
  outputs {
    output Solid part source steps.holes.solid;
  }
  parameters {
    parameter Length width domain [40 mm, 400 mm] default 120 mm;
    parameter Length bore domain [2 mm, 20 mm] default 10 mm;
    parameter Integer count domain [1, 12] default 4;
  }
  steps {
    module Geometry.Points.PointXYZ corner;
    corner.x = 0 mm; corner.y = 0 mm; corner.z = 0 mm;

    module Geometry.Solids.Box plate;
    plate.corner = corner.point;
    plate.sizeX = inputs.width; plate.sizeY = 40 mm; plate.sizeZ = 8 mm;

    module Geometry.Operations.HoleSolid hole;
    hole.solid = plate.solid;
    hole.x = inputs.width / inputs.count / 2; hole.y = 20 mm; hole.z = 8 mm;
    hole.diameter = inputs.bore; hole.depth = 10 mm;

    module Geometry.Operations.LinearFeaturePattern holes;
    holes.feature = hole.solid;
    holes.count = inputs.count;
    holes.spacing = inputs.width / inputs.count;
  }
}
