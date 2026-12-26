MT CentreShaft {
  descriptor { role Part; version "0.1"; usage Template; }
  about { summary "Centre shaft of the GasTurbine: the rear clamping flange of the compressor rotor, a cone and tube through the middle of the combustor, and the front clamping flange of the turbine rotor."; }
  outputs { output Solid solid source steps.shaft.solid; }
  parameters {
    parameter Integer boltCount domain [6,24] default 12;
    parameter Length compressorBolts domain [100 mm,240 mm] default 205 mm;
    parameter Length compressorHole domain [20 mm,64 mm] default 41 mm;
    parameter Length turbineBolts domain [250 mm,340 mm] default 300 mm;
    parameter Length turbineHole domain [20 mm,64 mm] default 49 mm;
  }
  steps {
    module GasTurbine.Parts.Made.GasPath path;
    let Length front = path.compressorGapX[28];
    module GasTurbine.Parts.Made.Turned body;
    body.x = [front, 1662 mm, 1760 mm, 2400 mm, 2600 mm, 2725 mm, 2725 mm, 2765 mm, 2765 mm, 2700 mm, 2600 mm, 2400 mm, 1720 mm, 1662 mm, 1662 mm, front];
    body.r = [path.compressorHub[28], 436 mm, 290 mm, 290 mm, 250 mm, 250 mm, 385 mm, 385 mm, 180 mm, 180 mm, 210 mm, 250 mm, 250 mm, 330 mm, 110 mm, 110 mm];
    module GasTurbine.Parts.Made.HoleRing frontHoles(x: 1600 mm, length: 80 mm, circle: inputs.compressorBolts, diameter: inputs.compressorHole, count: inputs.boltCount);
    module GasTurbine.Parts.Made.HoleRing backHoles(x: 2715 mm, length: 80 mm, circle: inputs.turbineBolts, diameter: inputs.turbineHole, count: inputs.boltCount);
    module Geometry.Boolean.BooleanDifference bored(target: body.solid, tool: frontHoles.all[0], tools: frontHoles.all);
    module Geometry.Boolean.BooleanDifference drilled(target: bored.solid, tool: backHoles.all[0], tools: backHoles.all);
    module Geometry.Operations.AssignMaterial shaft(solid: drilled.solid, material: "Steel 4340", colour: "#a9b0b6");
  }
}
