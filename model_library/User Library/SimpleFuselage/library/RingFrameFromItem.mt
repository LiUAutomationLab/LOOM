MT RingFrameFromItem {
  descriptor { usage Template; }
  naturalLanguage { summary "Typed Loop adapter. Each item is the ordered Length triple [station, thickness, depth]; the shared context is the fuselage's section lists [positions, radii, heights]."; }
  methodSignature {
    input List<Length> item source configuration.item;
    input List<List<Length>> context source configuration.context;
    output Solid result source algorithm.frame.solid;
  }
  configuration {
    parameter List<Length> item required;
    parameter List<List<Length>> context required;
  }
  algorithm {
    check count(inputs.item) == 3;
    check count(inputs.context) == 3;
    module SimpleFuselage.library.RingFrame frame;
    frame.positions = inputs.context[0];
    frame.radii = inputs.context[1];
    frame.heights = inputs.context[2];
    frame.station = inputs.item[0];
    frame.thickness = inputs.item[1];
    frame.depth = inputs.item[2];
  }
}
