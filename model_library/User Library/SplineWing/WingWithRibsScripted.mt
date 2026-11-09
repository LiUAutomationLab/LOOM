MT WingWithRibsScripted {
  descriptor { usage Template; }
  naturalLanguage { summary "A shared left wing with solid ribs instantiated directly inside an MT for-each algorithm. Station generation and result collection are scripted here, without Collections.Loop or a method adapter."; }
  methodSignature {
    input Length span source configuration.span;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    input Integer ribCount source configuration.ribCount;
    input Length ribThickness source configuration.ribThickness;
    output Solid wing source algorithm.wing.solid;
    output List<Solid> ribs source algorithm.ribs;
    output List<Length> stations source algorithm.stations;
  }
  configuration {
    parameter Length span domain [0.1 m, 100 m] default 10 m;
    parameter Angle sweep domain [-45 deg, 60 deg] default 30 deg;
    parameter Length rootChord domain [0.01 m, 100 m] default 3 m;
    parameter Length tipChord domain [0.01 m, 100 m] default 2 m;
    parameter Real upperStrength domain [0.05, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.05, 1.5] default 0.35;
    parameter Integer ribCount domain [1, 40] default 6;
    parameter Length ribThickness domain [0.001 m, 1 m] default 0.04 m;
  }
  algorithm {
    module SplineWing.SplineWing wing;
    wing.span = inputs.span;
    wing.sweep = inputs.sweep;
    wing.rootChord = inputs.rootChord;
    wing.tipChord = inputs.tipChord;
    wing.upperStrength = inputs.upperStrength;
    wing.lowerStrength = inputs.lowerStrength;

    // Divide the half-span into equal gaps, leaving space at root and tip.
    let Length stationSpacing = inputs.span / 2 / (inputs.ribCount + 1);
    check inputs.ribThickness < stationSpacing;
    let List<Solid> ribs = [];
    let List<Length> stations = [];

    // Instantiate the actual Rib MT once per station and collect its solid.
    for each ribIndex in range(inputs.ribCount) {
      let Length station = -(ribIndex + 1) * stationSpacing;
      module SplineWing.library.Rib rib;
      rib.wing = wing.solid;
      rib.station = station;
      rib.thickness = inputs.ribThickness;
      append rib.solid to ribs;
      append station to stations;
    }

    outputs.wing.visibility = false;
    outputs.ribs.visibility = true;
  }
}
