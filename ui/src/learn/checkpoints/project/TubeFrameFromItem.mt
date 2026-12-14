MT TubeFrameFromItem {
  descriptor { usage Template; }
  naturalLanguage { summary "Adapter that lets Collections.Maps.Map make TubeFrames. Each item is the ordered Length triple [station, thickness, depth]; the shared context is the fuselage's section lists [positions, radii, heights]."; }
  methodSignature {
    value List<Length> item source configuration.item;
    value List<List<Length>> context source configuration.context;
    output Solid result source algorithm.frame.solid;
  }
  configuration {
    parameter List<Length> item default [6 m, 0.04 m, 0.08 m];
    parameter List<List<Length>> context default [[0 m, 2.5 m, 8 m, 12 m], [0.25 m, 1 m, 1 m, 0.2 m], [0 m, 0 m, 0 m, 0.6 m]];
  }
  algorithm {
    check count(inputs.item) == 3;
    check count(inputs.context) == 3;
    module FuselageTutorial.TubeFrame frame;
    frame.positions = inputs.context[0];
    frame.radii = inputs.context[1];
    frame.heights = inputs.context[2];
    frame.station = inputs.item[0];
    frame.thickness = inputs.item[1];
    frame.depth = inputs.item[2];
  }
}
