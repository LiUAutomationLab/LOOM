MT RelievedPinLocatorUnitFactory {
  descriptor { usage Template; }
  naturalLanguage { summary "Typed adapter for RelievedPinLocatorUnit; all geometry remains in the reusable unit MT."; }
  methodSignature {
    implements Geometry.Fixtures.Interfaces.LocatorFactory {
      item source configuration.item;
      result source algorithm.result;
    }
  }
  configuration {
    parameter FixtureRequest item required;
  }
  algorithm {
    replaceable module Geometry.Fixtures.Units.RelievedPinLocatorUnit unit;
    unit.contact = inputs.item.contact; unit.baseTop = inputs.item.baseTop;
    unit.reach = inputs.item.reach; unit.open = inputs.item.open;
    let FixtureUnitResult result = {solids: unit.solids,contactTip: unit.contactTip,foot: unit.foot};
  }
}
