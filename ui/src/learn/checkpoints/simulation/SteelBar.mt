MT SteelBar {
  descriptor { usage Template; }
  outputs {
    output Solid body source steps.finished.solid;
  }
  parameters {
    parameter Length barLength domain [50 mm, 1000 mm] default 200 mm;
    parameter Length barSide domain [5 mm, 100 mm] default 20 mm;
  }
  steps {
    module Geometry.Points.PointXYZ corner;
    corner.x = 0 m;
    corner.y = 0 m;
    corner.z = 0 m;
    module Geometry.Solids.Box bar;
    bar.corner = corner.point;
    bar.sizeX = inputs.barLength;
    bar.sizeY = inputs.barSide;
    bar.sizeZ = inputs.barSide;
    module Geometry.Operations.AssignMaterial finished;
    finished.solid = bar.solid;
    finished.material = "Steel S355";
  }
}
