MT MyFuselageWithFrame {
  descriptor { usage Template; }
  naturalLanguage { summary "One hollow frame, built face by face (HandBuiltFrame), in my fuselage."; }
  methodSignature {
    input Length station source configuration.station;
    input Length thickness source configuration.thickness;
    input Length depth source configuration.depth;
    output Solid fuselage source algorithm.fuselage.solid;
    output Solid frame source algorithm.frame.solid;
    output Solid band source algorithm.band.solid;
  }
  configuration {
    parameter Length station domain [0.05 m, 11.95 m] default 6 m;
    parameter Length thickness domain [0.001 m, 1 m] default 0.04 m;
    parameter Length depth domain [0.001 m, 1 m] default 0.08 m;
  }
  algorithm {
    module FuselageTutorial.MyFuselage fuselage;
    module FuselageTutorial.HandBuiltFrame frame;
    frame.positions = fuselage.positions;
    frame.radii = fuselage.radii;
    frame.heights = fuselage.heights;
    frame.station = inputs.station;
    frame.thickness = inputs.thickness;
    frame.depth = inputs.depth;
    outputs.fuselage.visibility = false;

    module FuselageTutorial.BandFrame band;
    band.positions = fuselage.positions;
    band.radii = fuselage.radii;
    band.heights = fuselage.heights;
    band.station = inputs.station;
    band.thickness = inputs.thickness;
    band.depth = inputs.depth;
    
  }
  annotation {

    diagram {
    
      place "body:@inputs" x 0 y 0;
      place "body:@outputs" x 0 y 178;
      place "body:algorithm.centre" x 0 y 89;
    }

  }
}