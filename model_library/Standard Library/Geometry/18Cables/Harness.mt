MT Harness {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "A wiring harness in one module, written as nodes, segments and wires: every segment as a bundle solid in a list. parts takes the connectors and clips of the assembly (Connector, Cable clip, or any part with a port of kind connector or cable): each is a node with its own name and the harness follows it when it moves; partNames gives other names when two are the same. nodes and nodeNames add points, such as a branch. Segments are written FROM>TO (ECU>CLIP1). Wires are written label|FROM|TO|cable type|colour|from pin|to pin|signal. path smooth runs the bundles as curves along the clips and out of the connectors; auto is smooth as soon as parts are given. A wire to a pin of a Connector runs on to that pin (wireEnds). connectors is for a connector with no part: NODE|housing|pins|part number. coverings gives a segment its own covering: A>S|tape|0.2 mm. splices names the nodes where wires are joined. twists winds wires round each other: CAN_H+CAN_L|30 mm, the length of one turn. minBendRadius is for wires whose table has no least bend radius. The parts list shows the harness as one line that weighs what its wires weigh."; useWhen "Use it to model a multi-segment wiring harness with connectors, clips, branches and wires; for one cable between two ports use SplineCable or CableRun."; }
  outputs {
    output List<Solid> bundles;
    output List<Solid> wireEnds;
  }
  parameters {
    parameter List<Solid> parts default [];
    parameter List<String> partNames default [];
    parameter List<Point> nodes default [];
    parameter List<String> nodeNames default [];
    parameter List<String> segments required;
    parameter List<String> wires default [];
    parameter String path domain ["auto", "smooth", "straight"] default "auto";
    parameter Length slack domain [0 m,10 m] default 0 m;
    parameter String covering default "none";
    parameter String name default "harness";
    parameter List<String> boardAngles default [];
    parameter List<String> connectors default [];
    parameter List<String> coverings default [];
    parameter List<String> splices default [];
    parameter List<String> twists default [];
    parameter Length minBendRadius domain [0 m,1 m] default 0 m;
  }
  steps {
    operation harnessBundles;
  }
}
