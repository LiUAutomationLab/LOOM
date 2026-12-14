MT Harness {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A wiring harness in one module, written as nodes, segments and wires: every segment as a bundle solid in a list, each carrying the harness (see Harness segment for the notation). Cables > Wire list gives every wire's from, to, cable, colour and length with slack, Harness bill the cable by type and the segments, and Nailboard the tree laid flat at true lengths. A harness of fifty wires is one line in the tree."; useWhen "Use it to model a multi-segment wiring harness with named nodes, wire assignments, and bundle solids."; }
  methodSignature {
    values configuration;
    output List<Solid> bundles source algorithm.bundles;
  }
  configuration {
    parameter List<Point> nodes required;
    parameter List<String> nodeNames required;
    parameter List<String> segments required;
    parameter List<String> wires default [];
    parameter Length slack domain [0 m,10 m] default 0 m;
    parameter String covering default "none";
    parameter String name default "harness";
    parameter List<String> boardAngles default [];
    parameter List<String> connectors default [];
  }
  algorithm {
    let List<Solid> bundles = [];
    for each i in range(0, count(inputs.segments)) {
      module Geometry.Cables.HarnessSegment bundle;
      bundle.nodes = inputs.nodes;
      bundle.nodeNames = inputs.nodeNames;
      bundle.segments = inputs.segments;
      bundle.wires = inputs.wires;
      bundle.index = i;
      bundle.slack = inputs.slack;
      bundle.covering = inputs.covering;
      bundle.name = inputs.name;
      bundle.boardAngles = inputs.boardAngles;
      bundle.connectors = inputs.connectors;
      append bundle.solid to bundles;
    }
  }
}
