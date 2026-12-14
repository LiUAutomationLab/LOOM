MT VerticalHinges {
  descriptor { usage Template; }
  naturalLanguage { summary "Three simplified native hinge pins at a supplied joint. These are geometric envelopes, not a certified hardware selection."; }
  methodSignature {
    input Point joint source configuration.joint;
    input Length height source configuration.height;
    output List<Solid> solids source algorithm.solids;
  }
  configuration {
    parameter Point joint default {coordinates:[0 m,0 m,0 m]};
    parameter Length height default 4 m;
  }
  algorithm {
    let List<Solid> solids = [];
    let List<Length> levels = [200 mm,inputs.height/2,inputs.height-200 mm];
    for each z in levels {
      module Geometry.Solids.Cylinder pin;
      pin.axis = {startPoint:{coordinates:[inputs.joint.coordinates[0],inputs.joint.coordinates[1],z-35 mm]},endPoint:{coordinates:[inputs.joint.coordinates[0],inputs.joint.coordinates[1],z+35 mm]}};
      pin.radius = 10 mm;
      append pin.solid to solids;
    }
  }
}
