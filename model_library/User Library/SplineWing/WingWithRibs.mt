MT WingWithRibs {
  descriptor { usage Template; }
  naturalLanguage { summary "One shared left wing and an ordered collection of solid ribs. LengthSeries supplies interior stations; Loop invokes the two-plane Rib MT at each station. All spacing, thickness and wing intent is authored here."; }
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
    output List<Solid> ribs source algorithm.ribs.results;
    output List<Length> stations source algorithm.stations.values;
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

    // Interior stations: leave one equal gap at both root and tip.
    let Length stationSpacing = inputs.span / 2 / (inputs.ribCount + 1);
    check inputs.ribThickness < algorithm.stationSpacing;
    module Collections.LengthSeries stations;
    stations.start = -algorithm.stationSpacing;
    stations.step = -algorithm.stationSpacing;
    stations.count = inputs.ribCount;

    // Each pair names one rib's station and thickness. The wing is shared.
    let List<List<Length>> ribParameters = [
      [station, inputs.ribThickness] for station in stations.values
    ];
    module Collections.Loop<List<Length>, Solid> ribs;
    ribs.items = algorithm.ribParameters;
    ribs.method = bind(SplineWing.library.RibFromStationThickness, wing.solid);

    outputs.wing.visibility = false;
    outputs.ribs.visibility = true;
  }
}
