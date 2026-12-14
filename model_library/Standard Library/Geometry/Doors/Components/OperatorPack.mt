MT OperatorPack {
  descriptor { usage Template; }
  naturalLanguage { summary "Simplified motor and conduit envelopes. No torque sizing, wiring, electrical safety or manufacturer mechanism is claimed."; }
  methodSignature {
    input Length width source configuration.width;
    input Length height source configuration.height;
    input Boolean motorized source configuration.motorized;
    input Boolean electrical source configuration.electrical;
    output List<Solid> solids source algorithm.solids;
  }
  configuration {
    parameter Length width default 4 m;
    parameter Length height default 4 m;
    parameter Boolean motorized default false;
    parameter Boolean electrical default false;
  }
  algorithm {
    let List<Solid> solids = [];
    if inputs.motorized {
      for each side in range(2) {
        module Geometry.Solids.BoxSolid motor;
        motor.minimum = {coordinates:[side*(inputs.width-250 mm),-180 mm,inputs.height+150 mm]};
        motor.maximum = {coordinates:[side*(inputs.width-250 mm)+250 mm,0 m,inputs.height+330 mm]};
        append labelGeometry(motor.solid,indexedName("operator_",side+1)) to solids;
      }
    }
    if inputs.electrical {
      module Geometry.Solids.BoxSolid conduit;
      conduit.minimum = {coordinates:[inputs.width+150 mm,-50 mm,1 m]}; conduit.maximum = {coordinates:[inputs.width+175 mm,-25 mm,inputs.height+200 mm]};
      append labelGeometry(conduit.solid,"electrical/conduit") to solids;
    }
  }
}
