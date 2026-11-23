MT LongSwingClamp {
  descriptor { usage Template; }
  naturalLanguage { summary "Alternative clamp with 40 mm extra reach; the same supplied contact remains fixed."; }
  methodSignature {
    implements Geometry.Fixtures.Interfaces.ClampConstructor {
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
    module Geometry.Fixtures.Units.SwingClamp body;
    body.contact = inputs.contact; body.baseTop = inputs.baseTop; body.reach = inputs.reach + 40 mm; body.open = inputs.open;
    let List<Solid> solids = body.solids;
    let Point contactTip = body.contactTip;
  }
}
