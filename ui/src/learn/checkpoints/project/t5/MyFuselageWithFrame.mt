MT MyFuselageWithFrame {
  descriptor { usage Template; }
  naturalLanguage { summary "My fuselage with the same frame made twice at one station: cut from the skin (RingFrame) and as a library tube (TubeFrame)."; }
  methodSignature {
    value Length station source configuration.station;
    value Length thickness source configuration.thickness;
    value Length depth source configuration.depth;
    output Solid fuselage source algorithm.fuselage.solid;
    output Solid frame source algorithm.frame.solid;
    output Solid tube source algorithm.tube.solid;
  }
  configuration {
    parameter Length station domain [0.1 m, 11.9 m] default 6 m;
    parameter Length thickness domain [0.001 m, 1 m] default 0.04 m;
    parameter Length depth domain [0.001 m, 1 m] default 0.08 m;
  }
  algorithm {
    module FuselageTutorial.MyFuselage fuselage;
    module FuselageTutorial.RingFrame frame;
    frame.positions = fuselage.positions;
    frame.radii = fuselage.radii;
    frame.heights = fuselage.heights;
    frame.station = inputs.station;
    frame.thickness = inputs.thickness;
    frame.depth = inputs.depth;

    module FuselageTutorial.TubeFrame tube;
    tube.positions = fuselage.positions;
    tube.radii = fuselage.radii;
    tube.heights = fuselage.heights;
    tube.station = inputs.station;
    tube.thickness = inputs.thickness;
    tube.depth = inputs.depth;
  }
}
