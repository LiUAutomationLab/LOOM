MT FuselageWithFrameBuilt {
  descriptor { usage Template; }
  naturalLanguage { summary "One hollow ring frame built face by face (RingFrameBuilt) in the saved SimpleFuselage, for comparison with FuselageWithFrame. The frame reads the fuselage's section lists, so it fits the skin anywhere from the nose to the tail. The fuselage is retained as a hidden public reference."; }
  methodSignature {
    input Length station source configuration.station;
    input Length thickness source configuration.thickness;
    input Length depth source configuration.depth;
    output Solid fuselage source algorithm.fuselage.solid;
    output Solid frame source algorithm.frame.solid;
  }
  configuration {
    parameter Length station domain [0.05 m, 11.95 m] default 6 m;
    parameter Length thickness domain [0.001 m, 1 m] default 0.04 m;
    parameter Length depth domain [0.001 m, 1 m] default 0.08 m;
  }
  algorithm {
    module SimpleFuselage.SimpleFuselage fuselage;
    module SimpleFuselage.library.RingFrameBuilt frame;
    frame.positions = fuselage.positions;
    frame.radii = fuselage.radii;
    frame.heights = fuselage.heights;
    frame.station = inputs.station;
    frame.thickness = inputs.thickness;
    frame.depth = inputs.depth;
    fuselage.visibility = false;
    frame.visibility = true;
    outputs.fuselage.visibility = false;
  }
}
