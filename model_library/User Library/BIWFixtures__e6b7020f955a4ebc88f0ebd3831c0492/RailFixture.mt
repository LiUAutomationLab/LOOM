MT RailFixture {
  descriptor { usage Template; }
  naturalLanguage { summary "Shared fixture units instantiated around a dimension-driven RailAssembly. Open clamps and independent named overrides are saved in MT."; }
  methodSignature {
    input Length length source configuration.length;
    input Length width source configuration.width;
    input Length bend source configuration.bend;
    input Length height source configuration.height;
    input Length railHeight source configuration.railHeight;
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
    parameter Length length default 1.8 m;
    parameter Length width default 0.18 m;
    parameter Length bend default 0.3 m;
    parameter Length height default 0.6 m;
    parameter Length railHeight default 0.12 m;
    parameter Length reach default 180 mm;
    parameter Boolean open default false;
    parameter List<FixtureOverride> overrides default [
      {name: "rail_support_00",reach: [],open: []},
      {name: "rail_support_01",reach: [],open: []},
      {name: "rail_support_02",reach: [],open: []},
      {name: "rail_locator_03",reach: [],open: []},
      {name: "rail_locator_04",reach: [],open: []},
      {name: "rail_clamp_05",reach: [],open: []},
      {name: "rail_clamp_06",reach: [],open: []}
    ];
    parameter Method<FixtureRequest,FixtureUnitResult> supportMethod default Geometry.Fixtures.Factories.SupportUnitFactory;
    parameter Method<FixtureRequest,FixtureUnitResult> locatorMethod default Geometry.Fixtures.Factories.PinLocatorUnitFactory;
    parameter Method<FixtureRequest,FixtureUnitResult> clampMethod default Geometry.Fixtures.Factories.SwingClampFactory;
  }
  algorithm {
    module BIWFixtures.library.RailAssembly part;
    part.length = inputs.length;
    part.width = inputs.width;
    part.bend = inputs.bend;
    part.height = inputs.height;
    part.railHeight = inputs.railHeight;
    module Geometry.Fixtures.FixtureAssembly fixture;
    fixture.contacts = part.contacts;
    fixture.minimum = {coordinates: [-inputs.reach - 100 mm,-inputs.width / 2 - inputs.reach - 100 mm,0 m]};
    fixture.maximum = {coordinates: [inputs.length + inputs.reach + 100 mm,inputs.bend + inputs.width / 2 + inputs.reach + 150 mm,0 m]};
    fixture.reach = inputs.reach; fixture.open = inputs.open; fixture.overrides = inputs.overrides;
    fixture.supportMethod = inputs.supportMethod; fixture.locatorMethod = inputs.locatorMethod; fixture.clampMethod = inputs.clampMethod;
  }
  annotation {
    parameterChoices supportMethod implements Geometry.Fixtures.Interfaces.SupportFactory;
    parameterChoices locatorMethod implements Geometry.Fixtures.Interfaces.LocatorFactory;
    parameterChoices clampMethod implements Geometry.Fixtures.Interfaces.ClampFactory;
  }
}
