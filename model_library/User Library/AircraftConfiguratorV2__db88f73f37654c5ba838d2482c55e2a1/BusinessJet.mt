MT BusinessJet {
  descriptor { usage Template; }
  naturalLanguage { summary "G650-inspired proportions, aft engine placement and T-tail, reusing the common aircraft and structural builders."; }
  methodSignature {
    input Length length source configuration.length;
    input Length width source configuration.width;
    input Length height source configuration.height;
    input Length span source configuration.span;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Integer ribCount source configuration.ribCount;
    output Solid fuselage source algorithm.aircraft.fuselage;
    output List<Solid> wings source algorithm.aircraft.wings;
    output List<Solid> ribs source algorithm.aircraft.ribs;
    output List<Solid> spars source algorithm.aircraft.spars;
    output List<Solid> frames source algorithm.aircraft.frames;
    output List<Solid> longerons source algorithm.aircraft.longerons;
    output List<Solid> stringers source algorithm.aircraft.stringers;
    output List<Solid> tailRibs source algorithm.aircraft.tailRibs;
    output List<Solid> tailSpars source algorithm.aircraft.tailSpars;
    output List<Solid> tail source algorithm.aircraft.tail;
    output List<Solid> engines source algorithm.aircraft.engines;
    output List<Solid> pylons source algorithm.aircraft.pylons;
  }
  configuration {
    parameter Length length default 30.4 m;
    parameter Length width default 2.9 m;
    parameter Length height default 2.95 m;
    parameter Length span default 30.35 m;
    parameter Angle sweep default 36 deg;
    parameter Length rootChord default 4.8 m;
    parameter Length tipChord default 1.1 m;
    parameter Integer ribCount default 8;
  }
  algorithm {
    module AircraftConfiguratorV2.library.Assembly.BusinessAircraft aircraft;
    aircraft.length = inputs.length;
    aircraft.width = inputs.width;
    aircraft.height = inputs.height;
    aircraft.span = inputs.span;
    aircraft.sweep = inputs.sweep;
    aircraft.rootChord = inputs.rootChord;
    aircraft.tipChord = inputs.tipChord;
    aircraft.ribCount = inputs.ribCount;
  }
}
