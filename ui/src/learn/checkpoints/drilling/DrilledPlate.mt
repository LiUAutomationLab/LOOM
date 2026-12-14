MT DrilledPlate {
  descriptor { usage Template; }
  naturalLanguage { summary "A plate with a bolt circle of clearance holes, each spot drilled, and a reamed H7 pin hole in the middle that stops short of the back."; }
  methodSignature {
    value Integer boltCount source configuration.boltCount;
    value Length boltRadius source configuration.boltRadius;
    value Length thickness source configuration.thickness;
    output Solid plate source algorithm.pin.solid;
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
    bolts.spot = "90";
    module Geometry.Points.PointXYZ middle;
    middle.x = 60 mm;
    middle.y = 40 mm;
    middle.z = inputs.thickness;
    module Geometry.Hardware.HoleWizard pin;
    pin.solid = bolts.solid;
    pin.at = middle.point;
    pin.size = "M8";
    pin.fit = "H7";
    pin.depth = 9 mm;
    pin.point = "118";
  }
}
