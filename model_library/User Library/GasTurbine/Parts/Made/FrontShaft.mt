MT FrontShaft {
  descriptor { role Part; version "0.1"; usage Template; }
  about { summary "Front stub shaft of the GasTurbine: coupling flange for the gearbox (the cold end drives), thrust collar, front journal and the flange that clamps the compressor discs. Bored through the middle."; }
  outputs { output Solid solid source steps.shaft.solid; }
  parameters {
    parameter Integer boltCount domain [6,24] default 12;
    parameter Length boltCircle domain [100 mm,240 mm] default 205 mm;
    parameter Length boltHole domain [20 mm,64 mm] default 41 mm;
    parameter Integer couplingBolts domain [6,36] default 16;
  }
  steps {
    module GasTurbine.Parts.Made.Turned body;
    body.x = [-900 mm, -850 mm, -850 mm, -580 mm, -580 mm, -540 mm, -540 mm, -430 mm, -430 mm, -170 mm, -170 mm, 60 mm, 120 mm, 180 mm, 180 mm, 219.5 mm, 219.5 mm, -900 mm];
    body.r = [230 mm, 230 mm, 120 mm, 120 mm, 192 mm, 192 mm, 125 mm, 125 mm, 130 mm, 130 mm, 140 mm, 150 mm, 165 mm, 165 mm, 285 mm, 297.14 mm, 60 mm, 60 mm];
    module GasTurbine.Parts.Made.HoleRing holes(x: 170 mm, length: 60 mm, circle: inputs.boltCircle, diameter: inputs.boltHole, count: inputs.boltCount);
    module GasTurbine.Parts.Made.HoleRing couplingHoles(x: -910 mm, length: 70 mm, circle: 190 mm, diameter: 34 mm, count: inputs.couplingBolts);
    module Geometry.Boolean.BooleanDifference bored(target: body.solid, tool: holes.all[0], tools: holes.all);
    module Geometry.Boolean.BooleanDifference drilled(target: bored.solid, tool: couplingHoles.all[0], tools: couplingHoles.all);
    module Geometry.Operations.AssignMaterial shaft(solid: drilled.solid, material: "Steel 4340", colour: "#9aa1a8");
  }
}
