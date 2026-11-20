MT BlendedTransport {
  descriptor { usage Template; }
  naturalLanguage { summary "X-48-inspired planform with a lifting centre-body and dorsal engines. This is a conceptual full-scale configuration."; }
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
    parameter Length length default 24 m;
    parameter Length width default 5 m;
    parameter Length height default 3.2 m;
    parameter Length span default 50 m;
    parameter Angle sweep default 40 deg;
    parameter Length rootChord default 13.2 m;
    parameter Length tipChord default 1.5 m;
    parameter Integer ribCount default 12;
  }
  algorithm {
    module AircraftConfiguratorV2.library.Assembly.BlendedAircraft aircraft;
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
