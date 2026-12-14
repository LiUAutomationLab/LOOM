MT WicketDoor {
  descriptor { usage Template; }
  naturalLanguage { summary "Pedestrian door leaf, handle and hinge pins. Its own opening angle and handedness are explicit MT inputs."; }
  methodSignature {
    input Length width source configuration.width;
    input Length height source configuration.height;
    input Length thickness source configuration.thickness;
    input Boolean rightHinged source configuration.rightHinged;
    input Angle angle source configuration.angle;
    output List<Solid> solids source algorithm.solids;
  }
  configuration {
    parameter Length width default 750 mm;
    parameter Length height default 2100 mm;
    parameter Length thickness default 40 mm;
    parameter Boolean rightHinged default true;
    parameter Angle angle default 0 deg;
  }
  algorithm {
    check inputs.angle >= 0 deg and inputs.angle <= 90 deg;
    module Geometry.Solids.BoxSolid leaf;
    leaf.minimum = {coordinates:[4 mm,-inputs.thickness/2+4 mm,4 mm]};
    leaf.maximum = {coordinates:[inputs.width-4 mm,inputs.thickness/2-4 mm,inputs.height-4 mm]};
    module Geometry.Solids.BoxSolid handle;
    handle.minimum = {coordinates:[if inputs.rightHinged then 70 mm else inputs.width-110 mm,-inputs.thickness/2-30 mm,1 m]};
    handle.maximum = {coordinates:[if inputs.rightHinged then 110 mm else inputs.width-70 mm,-inputs.thickness/2+4 mm,1050 mm]};
    let Length px = if inputs.rightHinged then inputs.width else 0 m;
    let Length py = inputs.thickness/2+5 mm;
    let Angle heading = if inputs.rightHinged then -inputs.angle else inputs.angle;
    let Point origin = {coordinates:[px-px*cos(heading)+py*sin(heading),py-px*sin(heading)-py*cos(heading),0 m]};
    let List<Solid> solids = [];
    for each part in [leaf.solid,handle.solid] {
      module Geometry.Solids.PlaceSolidInXY opened;
      opened.solid = part; opened.origin = origin; opened.heading = heading;
      append opened.solid to solids;
    }
    module Geometry.Doors.Components.VerticalHinges hinges;
    hinges.joint = {coordinates:[px,py,0 m]}; hinges.height = inputs.height;
    for each pin in hinges.solids { append pin to solids; }
  }
}
