MT PlateFromCorners {
  descriptor { usage Template; }
  naturalLanguage { summary "A compact four-point port for the ordinary PlanarQuadPlate MT. Corner order determines the extrusion side."; }
  methodSignature {
    input List<Point> corners source configuration.corners;
    input Length thickness source configuration.thickness;
    output Solid solid source algorithm.plate.solid;
  }
  configuration {
    parameter List<Point> corners required;
    parameter Length thickness domain [0.0001 m, 10 m] default 0.02 m;
  }
  algorithm {
    check count(inputs.corners) == 4;
    module Geometry.Solids.PlanarQuadPlate plate;
    plate.ax = inputs.corners[0].coordinates[0]; plate.ay = inputs.corners[0].coordinates[1]; plate.az = inputs.corners[0].coordinates[2];
    plate.bx = inputs.corners[1].coordinates[0]; plate.by = inputs.corners[1].coordinates[1]; plate.bz = inputs.corners[1].coordinates[2];
    plate.cx = inputs.corners[2].coordinates[0]; plate.cy = inputs.corners[2].coordinates[1]; plate.cz = inputs.corners[2].coordinates[2];
    plate.dx = inputs.corners[3].coordinates[0]; plate.dy = inputs.corners[3].coordinates[1]; plate.dz = inputs.corners[3].coordinates[2];
    plate.thickness = inputs.thickness;
  }
}
