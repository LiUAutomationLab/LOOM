MT OakTableTop {
  // A part of the TableAssembly: drawn with its underside on the ground, one corner at the origin.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A rectangular oak tabletop: a flat plate extruded upward by its thickness."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.oak.solid;
  }

  configuration {
    parameter Length length domain [0.1 m,10 m] default 1.6 m;
    parameter Length width domain [0.1 m,10 m] default 0.9 m;
    parameter Length thickness domain [0.01 m,0.5 m] default 0.04 m;
  }

  algorithm {
    module Geometry.Solids.PlanarQuadPlate plate;
    plate.ax = 0 m; plate.ay = 0 m; plate.az = 0 m;
    plate.bx = inputs.length; plate.by = 0 m; plate.bz = 0 m;
    plate.cx = inputs.length; plate.cy = inputs.width; plate.cz = 0 m;
    plate.dx = 0 m; plate.dy = inputs.width; plate.dz = 0 m;
    plate.thickness = inputs.thickness;

    module Geometry.Operations.AssignMaterial oak;
    oak.solid = plate.solid;
    oak.material = "Oak";
  }
}
