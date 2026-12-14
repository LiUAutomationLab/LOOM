MT DrilledPlate {
  descriptor { usage Template; }
  naturalLanguage { summary "A plate with a bolt circle of clearance holes, cut as one series."; }
  methodSignature {
    value Integer boltCount source configuration.boltCount;
    value Length boltRadius source configuration.boltRadius;
    value Length thickness source configuration.thickness;
    output Solid plate source algorithm.bolts.solid;
  }
  configuration {
    parameter Integer boltCount domain [3,12] default 6;
    parameter Length boltRadius domain [10 mm,38 mm] default 25 mm;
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
    module Geometry.Points.BoltCircle ring;
    ring.centerX = 60 mm;
    ring.centerY = 40 mm;
    ring.centerZ = inputs.thickness;
    ring.radius = inputs.boltRadius;
    ring.count = inputs.boltCount;
    module Geometry.Hardware.IsoHoleSeries bolts;
    bolts.solid = blank.solid;
    bolts.at = ring.points;
    bolts.size = "M6";
  }
}
