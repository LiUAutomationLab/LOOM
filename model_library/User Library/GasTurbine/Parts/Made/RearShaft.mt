MT RearShaft {
  descriptor { role Part; version "0.1"; usage Template; }
  about { summary "Rear stub shaft of the GasTurbine: the clamping flange behind the last turbine disc and the rear journal."; }
  outputs { output Solid solid source steps.shaft.solid; }
  parameters {
    parameter Integer boltCount domain [6,24] default 12;
    parameter Length boltCircle domain [250 mm,340 mm] default 300 mm;
    parameter Length boltHole domain [20 mm,64 mm] default 49 mm;
  }
  steps {
    module GasTurbine.Parts.Made.Turned body;
    body.x = [3540 mm, 3580 mm, 3580 mm, 3640 mm, 3760 mm, 3830 mm, 3830 mm, 4070 mm, 4070 mm, 4120 mm, 4120 mm, 3540 mm];
    body.r = [385 mm, 385 mm, 240 mm, 220 mm, 140 mm, 140 mm, 120 mm, 120 mm, 110 mm, 110 mm, 50 mm, 50 mm];
    module GasTurbine.Parts.Made.HoleRing holes(x: 3530 mm, length: 60 mm, circle: inputs.boltCircle, diameter: inputs.boltHole, count: inputs.boltCount);
    module Geometry.Boolean.BooleanDifference drilled(target: body.solid, tool: holes.all[0], tools: holes.all);
    module Geometry.Operations.AssignMaterial shaft(solid: drilled.solid, material: "Steel 4340", colour: "#9aa1a8");
  }
}
