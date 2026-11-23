MT URToolFlange {
  descriptor { usage Template; }
  naturalLanguage { summary "Tool interface with published 50-4-M6 or 80-6-M8 pattern. Threads, locating pin, sensor and exact shoulder detail are omitted; the back thickness is a modelling approximation."; }
  methodSignature {
    input URRobotSpec model source configuration.model;
    input RigidFrame frame source configuration.frame;
    output Solid solid source algorithm.placed.solid;
  }
  configuration {
    parameter URRobotSpec model required;
    parameter RigidFrame frame required;
  }
  algorithm {
    module Geometry.Solids.DrilledFlange face;
    face.outerRadius = inputs.model.toolRadius; face.innerRadius = inputs.model.toolBore;
    face.start = -18 mm; face.end = 0 m;
    face.boltRadius = inputs.model.toolBoltRadius; face.holeRadius = inputs.model.toolHoleRadius; face.holeCount = inputs.model.toolHoleCount; face.phase = 0 deg;
    module Geometry.Solids.PlaceSolidInFrame placed;
    placed.solid = face.solid; placed.origin = inputs.frame.origin; placed.axes = inputs.frame.axes;
  }
}
