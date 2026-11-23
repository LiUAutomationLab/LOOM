MT FloorFixture {
  descriptor { usage Template; }
  naturalLanguage { summary "Shared fixture units instantiated around a dimension-driven FloorAssembly. Open clamps and independent named overrides are saved in MT."; }
  methodSignature {
    input Length length source configuration.length;
    input Length width source configuration.width;
    input Length height source configuration.height;
    input Length tunnelHeight source configuration.tunnelHeight;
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
    parameter Length length default 2.4 m;
    parameter Length width default 1.45 m;
    parameter Length height default 0.65 m;
    parameter Length tunnelHeight default 0.22 m;
    parameter Length reach default 180 mm;
    parameter Boolean open default false;
    parameter List<FixtureOverride> overrides default [
      {name: "floor_support_1",reach: [],open: []},
      {name: "floor_support_2",reach: [],open: []},
      {name: "floor_support_3",reach: [],open: []},
      {name: "floor_support_4",reach: [],open: []},
      {name: "floor_support_5",reach: [],open: []},
      {name: "floor_locator_1",reach: [],open: []},
      {name: "floor_locator_2",reach: [],open: []},
      {name: "floor_clamp_1",reach: [],open: []},
      {name: "floor_clamp_2",reach: [],open: []},
      {name: "floor_clamp_3",reach: [],open: []}
    ];
    parameter Method<FixtureRequest,FixtureUnitResult> supportMethod default Geometry.Fixtures.Factories.SupportUnitFactory;
    parameter Method<FixtureRequest,FixtureUnitResult> locatorMethod default Geometry.Fixtures.Factories.PinLocatorUnitFactory;
    parameter Method<FixtureRequest,FixtureUnitResult> clampMethod default Geometry.Fixtures.Factories.SwingClampFactory;
  }
  algorithm {
    module BIWFixtures.library.FloorAssembly part;
    part.length = inputs.length;
    part.width = inputs.width;
    part.height = inputs.height;
    part.tunnelHeight = inputs.tunnelHeight;
    module Geometry.Fixtures.FixtureAssembly fixture;
    fixture.contacts = part.contacts;
    fixture.minimum = {coordinates: [-inputs.reach - 100 mm,-inputs.width / 2 - inputs.reach - 100 mm,0 m]};
    fixture.maximum = {coordinates: [inputs.length + inputs.reach + 100 mm,inputs.width / 2 + inputs.reach + 100 mm,0 m]};
    fixture.reach = inputs.reach; fixture.open = inputs.open; fixture.overrides = inputs.overrides;
    fixture.supportMethod = inputs.supportMethod; fixture.locatorMethod = inputs.locatorMethod; fixture.clampMethod = inputs.clampMethod;
  }
  annotation {
    parameterChoices supportMethod implements Geometry.Fixtures.Interfaces.SupportFactory;
    parameterChoices locatorMethod implements Geometry.Fixtures.Interfaces.LocatorFactory;
    parameterChoices clampMethod implements Geometry.Fixtures.Interfaces.ClampFactory;
  }
}
