MT LongSwingClampFactory {
  descriptor { usage Template; }
  naturalLanguage { summary "Typed adapter for LongSwingClamp; all geometry remains in the reusable unit MT."; }
  methodSignature {
    implements Geometry.Fixtures.Interfaces.ClampFactory {
      item source configuration.item;
      result source algorithm.result;
    }
  }
  configuration {
    parameter FixtureRequest item required;
  }
  algorithm {
    replaceable module Geometry.Fixtures.Units.LongSwingClamp unit;
    unit.contact = inputs.item.contact; unit.baseTop = inputs.item.baseTop;
    unit.reach = inputs.item.reach; unit.open = inputs.item.open;
    let FixtureUnitResult result = {solids: unit.solids,contactTip: unit.contactTip,foot: unit.foot};
  }
}
