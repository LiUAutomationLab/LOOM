MT UnitBody {
  descriptor { usage Template; }
  naturalLanguage { summary "Shared mounting plate, derived-height riser and cantilever. Contact frame and reach determine all placement."; }
  methodSignature {
    input FixtureContact contact source configuration.contact;
    input Length reach source configuration.reach;
    input Length baseTop source configuration.baseTop;
    input Length armOffset source configuration.armOffset;
    output List<Solid> solids source algorithm.solids;
    output Point foot source algorithm.foot;
  }
  configuration {
    parameter FixtureContact contact required;
    parameter Length reach default 180 mm;
    parameter Length baseTop default 30 mm;
    parameter Length armOffset default -40 mm;
  }
  algorithm {
    check inputs.reach >= 100 mm and inputs.reach <= 400 mm;
    module Geometry.Planes.ComposeFrame armFrame;
    armFrame.parent = inputs.contact.frame; armFrame.origin = {coordinates: [0 m,0 m,inputs.armOffset]};
    module Geometry.Planes.ComposeFrame pedestal;
    pedestal.parent = armFrame.frame; pedestal.origin = {coordinates: [-inputs.reach,0 m,0 m]};
    let Point foot = {coordinates: [pedestal.frame.origin.coordinates[0],pedestal.frame.origin.coordinates[1],inputs.baseTop]};
    module Geometry.Fixtures.Components.MountingPlate plate;
    plate.center = foot; plate.baseTop = inputs.baseTop;
    module Geometry.Fixtures.Components.Riser riser;
    riser.top = pedestal.frame.origin; riser.baseTop = inputs.baseTop;
    module Geometry.Fixtures.Components.OrientedBox arm;
    arm.minimum = {coordinates: [-inputs.reach - 22 mm,-18 mm,-12 mm]};
    arm.maximum = {coordinates: [25 mm,18 mm,15 mm]}; arm.frame = armFrame.frame;
    let List<Solid> solids = [plate.solid,riser.solid,arm.solid];
  }
}
