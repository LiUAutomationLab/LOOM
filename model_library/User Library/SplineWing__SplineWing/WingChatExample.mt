MT WingChatExample {
  descriptor { usage Template; }
  naturalLanguage { summary "Chat construction starting point: one left HalfWing exposes four surfaces. No solid is declared yet. Ask chat to build a solid using HalfWing, reuse algorithm.left, then review and save the generated MT connections."; }
  methodSignature {
    input Length span source configuration.span;
    input Angle sweep source configuration.sweep;
    input Length rootChord source configuration.rootChord;
    input Length tipChord source configuration.tipChord;
    input Real upperStrength source configuration.upperStrength;
    input Real lowerStrength source configuration.lowerStrength;
    output List<Surface> skin source algorithm.skin;
  }
  configuration {
    parameter Length span domain [0.1 m, 100 m] default 10 m;
    parameter Angle sweep domain [-45 deg, 60 deg] default 30 deg;
    parameter Length rootChord domain [0.01 m, 100 m] default 3 m;
    parameter Length tipChord domain [0.01 m, 100 m] default 2 m;
    parameter Real upperStrength domain [0.05, 1.5] default 0.5;
    parameter Real lowerStrength domain [0.05, 1.5] default 0.35;
  }
  algorithm {
    module SplineWing.library.HalfWing left;
    left.fullSpan = inputs.span;
    left.sweep = inputs.sweep;
    left.rootChord = inputs.rootChord;
    left.tipChord = inputs.tipChord;
    left.side = -1;
    left.upperStrength = inputs.upperStrength;
    left.lowerStrength = inputs.lowerStrength;
    let List<Surface> skin = [left.upperSkin, left.lowerSkin, left.rootCap, left.tipCap];
  }
}
