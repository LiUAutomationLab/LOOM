MT ComposedWing {
  descriptor { usage Template; }
  naturalLanguage { summary "A left half wing with ribs, to be composed by the assistant from WingSkin and WingRib."; }
  methodSignature {
    input Length span source configuration.span;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    input Length ribThickness source configuration.ribThickness;
    output List<Solid> ribs source algorithm.ribs;
  }
  configuration {
    parameter Length span domain [1 m, 60 m] default 10 m;
    parameter Angle sweep domain [-30 deg, 60 deg] default 30 deg;
    parameter Length rootChord domain [0.2 m, 20 m] default 3 m;
    parameter Length tipChord domain [0.2 m, 20 m] default 2 m;
    parameter Real upperStrength domain [0.05, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.05, 1.5] default 0.35;
    parameter Length ribThickness domain [0.002 m, 0.2 m] default 0.02 m;
  }
  algorithm {
    let Length halfSpan = inputs.span / 2;
    let List<Solid> ribs = [];
  }
}
