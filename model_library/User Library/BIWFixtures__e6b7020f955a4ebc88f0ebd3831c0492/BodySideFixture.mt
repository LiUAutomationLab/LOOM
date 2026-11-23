MT BodySideFixture {
  descriptor { usage Template; }
  naturalLanguage { summary "Shared fixture units instantiated around a dimension-driven BodySideAssembly. Open clamps and independent named overrides are saved in MT."; }
  methodSignature {
    input Length length source configuration.length;
    input Length roofHeight source configuration.roofHeight;
    input Length height source configuration.height;
    input Length reach source configuration.reach;
    input Boolean open source configuration.open;
    input List<FixtureOverride> overrides source configuration.overrides;
    input Method<FixtureRequest,FixtureUnitResult> supportMethod source configuration.supportMethod;
    input Method<FixtureRequest,FixtureUnitResult> locatorMethod source configuration.locatorMethod;
    input Method<FixtureRequest,FixtureUnitResult> clampMethod source configuration.clampMethod;
    output List<Solid> product source algorithm.part.solids;
    output List<Solid> base source algorithm.fixture.base;
    output List<Solid> units source algorithm.fixture.units;
    output List<FixtureContact> contacts source algorithm.part.contacts;
    output List<Point> tips source algorithm.fixture.tips;
    output List<Point> feet source algorithm.fixture.feet;
    output List<FixtureSetting> settings source algorithm.fixture.settings;
  }
  configuration {
    parameter Length length default 3 m;
    parameter Length roofHeight default 1.15 m;
    parameter Length height default 0.35 m;
    parameter Length reach default 180 mm;
    parameter Boolean open default false;
    parameter List<FixtureOverride> overrides default [
      {name: "side_support_1",reach: [],open: []},
      {name: "side_support_2",reach: [],open: []},
      {name: "side_support_3",reach: [],open: []},
      {name: "side_support_4",reach: [],open: []},
      {name: "side_support_5",reach: [],open: []},
      {name: "side_locator_1",reach: [],open: []},
      {name: "side_locator_2",reach: [],open: []},
      {name: "side_clamp_1",reach: [],open: []},
      {name: "side_clamp_2",reach: [],open: []},
      {name: "side_clamp_3",reach: [],open: []}
    ];
    parameter Method<FixtureRequest,FixtureUnitResult> supportMethod default Geometry.Fixtures.Factories.SupportUnitFactory;
    parameter Method<FixtureRequest,FixtureUnitResult> locatorMethod default Geometry.Fixtures.Factories.PinLocatorUnitFactory;
    parameter Method<FixtureRequest,FixtureUnitResult> clampMethod default Geometry.Fixtures.Factories.SwingClampFactory;
  }
  algorithm {
    module BIWFixtures.library.BodySideAssembly part;
    part.length = inputs.length;
    part.roofHeight = inputs.roofHeight;
    part.height = inputs.height;
    module Geometry.Fixtures.FixtureAssembly fixture;
    fixture.contacts = part.contacts;
    fixture.minimum = {coordinates: [-inputs.reach - 120 mm,-inputs.reach - 250 mm,0 m]};
    fixture.maximum = {coordinates: [inputs.length + inputs.reach + 120 mm,250 mm,0 m]};
    fixture.reach = inputs.reach; fixture.open = inputs.open; fixture.overrides = inputs.overrides;
    fixture.supportMethod = inputs.supportMethod; fixture.locatorMethod = inputs.locatorMethod; fixture.clampMethod = inputs.clampMethod;
  }
  annotation {
    parameterChoices supportMethod implements Geometry.Fixtures.Interfaces.SupportFactory;
    parameterChoices locatorMethod implements Geometry.Fixtures.Interfaces.LocatorFactory;
    parameterChoices clampMethod implements Geometry.Fixtures.Interfaces.ClampFactory;
  }
}
