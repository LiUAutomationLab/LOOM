MT ScWasher {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A flat washer built along z from z = 0: outside diameter twice the nominal diameter, a clearance hole, a fifth of the diameter thick. One solid, zinc-plated steel."; }
  methodSignature {
    value Length diameter source configuration.diameter;
    output Solid solid source algorithm.washer.solid;
  }
  configuration {
    parameter Length diameter domain [0.001 m,0.05 m] default 0.008 m;
  }
  algorithm {
    module FoldingScooter.library.ScStrut disc;
    disc.x1 = 0 m;
    disc.y1 = 0 m;
    disc.z1 = 0 m;
    disc.x2 = 0 m;
    disc.y2 = 0 m;
    disc.z2 = inputs.diameter * 0.2;
    disc.radius = inputs.diameter;
    module FoldingScooter.library.ScStrut hole;
    hole.x1 = 0 m;
    hole.y1 = 0 m;
    hole.z1 = 0 m - 0.0005 m;
    hole.x2 = 0 m;
    hole.y2 = 0 m;
    hole.z2 = inputs.diameter * 0.2 + 0.0005 m;
    hole.radius = inputs.diameter * 0.53;
    module Geometry.Boolean.BooleanDifference washer; washer.target = disc.solid; washer.tool = hole.solid;
  }
}
