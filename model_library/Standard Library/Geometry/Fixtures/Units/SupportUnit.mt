MT SupportUnit {
  descriptor { usage Template; }
  naturalLanguage { summary "Pad end face lies on the supplied contact. Plate, riser and finger follow the contact frame."; }
  methodSignature {
    implements Geometry.Fixtures.Interfaces.SupportConstructor {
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
    let List<Solid> solids = [body.solids[0],body.solids[1],body.solids[2],placed.solid];
    let Point contactTip = inputs.contact.frame.origin;
  }
}
