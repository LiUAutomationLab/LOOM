MT DrilledPlate {
  descriptor { usage Template; }
  naturalLanguage { summary "A plain plate, 120 by 80 millimetres, ready to be drilled."; }
  methodSignature {
    value Length thickness source configuration.thickness;
    output Solid plate source algorithm.blank.solid;
  }
  configuration {
    parameter Length thickness domain [6 mm,30 mm] default 12 mm;
  }
  algorithm {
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
