MT FrameAssembly {
  descriptor { usage Template; }
  naturalLanguage { summary "Three profile members around the clear opening. Frame section, depth and gauge are explicit MT inputs."; }
  methodSignature {
    input Length width source configuration.width;
    input Length height source configuration.height;
    input Length faceWidth source configuration.faceWidth;
    input Length depth source configuration.depth;
    input Length gauge source configuration.gauge;
    input String profile source configuration.profile;
    output List<Solid> solids source algorithm.solids;
  }
  configuration {
    parameter Length width default 4 m;
    parameter Length height default 4 m;
    parameter Length faceWidth default 140 mm;
    parameter Length depth default 90 mm;
    parameter Length gauge default 5 mm;
    parameter String profile default "Angle";
  }
  algorithm {
    check inputs.width > 0 m and inputs.height > 0 m;
    module Geometry.Doors.Components.SectionMember upright;
    upright.profile = inputs.profile; upright.width = inputs.faceWidth; upright.depth = inputs.depth; upright.gauge = inputs.gauge; upright.length = inputs.height;
    module Geometry.Doors.Components.SectionMember header;
    header.profile = inputs.profile; header.width = inputs.faceWidth; header.depth = inputs.depth; header.gauge = inputs.gauge; header.length = inputs.width+2*inputs.faceWidth;
    module Geometry.Solids.PlaceSolidInXY left;
    left.solid = upright.solid; left.origin = {coordinates:[-inputs.faceWidth,-inputs.depth/2,0 m]};
    module Geometry.Solids.PlaceSolidInXY right;
    right.solid = upright.solid; right.origin = {coordinates:[inputs.width+inputs.faceWidth,inputs.depth/2,0 m]}; right.heading = 180 deg;
    module Geometry.Solids.PlaceSolidInFrame top;
    top.solid = header.solid; top.origin = {coordinates:[-inputs.faceWidth,-inputs.depth/2,inputs.height+inputs.faceWidth]};
    top.axes = [[0,0,-1],[0,1,0],[1,0,0]];
    let List<Solid> solids = [labelGeometry(left.solid,"frame/left"),labelGeometry(right.solid,"frame/right"),labelGeometry(top.solid,"frame/header")];
  }
}
