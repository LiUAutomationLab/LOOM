MT RelievedPinLocatorUnit {
  descriptor { usage Template; }
  naturalLanguage { summary "Locator pin enters a supplied real hole with 0.2 mm radial clearance. One relieved side is explicitly cut; this is a simplified relieved pin, not a certified diamond pin."; }
  methodSignature {
    implements Geometry.Fixtures.Interfaces.LocatorConstructor {
      contact source configuration.contact;
      baseTop source configuration.baseTop;
      reach source configuration.reach;
      open source configuration.open;
      solids source algorithm.solids;
      contactTip source algorithm.contactTip;
      foot source algorithm.body.foot;
    }
  }
  configuration {
    parameter FixtureContact contact required;
    parameter Length baseTop default 30 mm;
    parameter Length reach default 180 mm;
    parameter Boolean open default false;
  }
  algorithm {
    module Geometry.Fixtures.Components.UnitBody body;
    body.contact = inputs.contact; body.reach = inputs.reach; body.baseTop = inputs.baseTop;
    module Geometry.Solids.CylinderAlongZ pad;
    pad.radius = 18 mm; pad.start = -25 mm; pad.end = 0 m;
    module Geometry.Solids.PlaceSolidInFrame placed;
    placed.solid = pad.solid; placed.origin = inputs.contact.frame.origin; placed.axes = inputs.contact.frame.axes;

    let Point contactTip = inputs.contact.frame.origin;
    check inputs.contact.holeRadius > 2 mm;
    module Geometry.Solids.CylinderAlongZ pin;
    pin.radius = inputs.contact.holeRadius - 0.2 mm; pin.start = -1 mm; pin.end = 10 mm;
    module Geometry.Solids.BoxSolid relief;
    relief.minimum = {coordinates: [-inputs.contact.holeRadius,-inputs.contact.holeRadius,-2 mm]};
    relief.maximum = {coordinates: [inputs.contact.holeRadius,inputs.contact.holeRadius * 0.45,11 mm]};
    module Geometry.Boolean.BooleanIntersection flat;
    flat.target = pin.solid; flat.tool = relief.solid;
    module Geometry.Solids.PlaceSolidInFrame inserted;
    inserted.solid = flat.solid; inserted.origin = inputs.contact.frame.origin; inserted.axes = inputs.contact.frame.axes;
    let List<Solid> solids = [body.solids[0],body.solids[1],body.solids[2],placed.solid,inserted.solid];
  }
}
