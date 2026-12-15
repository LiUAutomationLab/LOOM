MT DrilledPlate {
  descriptor { usage Template; }
  about { summary "A plain plate, 120 by 80 millimetres, ready to be drilled."; }
  outputs {
    value Length thickness source parameters.thickness;
    output Solid plate source steps.blank.solid;
  }
  parameters {
    parameter Length thickness domain [6 mm,30 mm] default 12 mm;
  }
  steps {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.Solids.Box blank;
    blank.corner = origin.point;
    blank.sizeX = 120 mm;
    blank.sizeY = 80 mm;
    blank.sizeZ = inputs.thickness;
  }
}
