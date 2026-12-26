MT WeldJoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Weld joint: two parts of an assembly held together for good by fillet welds. The beads follow every free edge where the parts touch, with a leg of size, and nothing is moved: mates put the parts in place first. In Simulation the beads move with the parts they join. An assembly whose parts are all welded together is one item in the assembly above it, with its own parts list inside. In a file it is one line: weld tube to plate size 4 mm;. The build says so when the parts do not touch."; useWhen "Use it in an assembly to weld two parts that keep files of their own. For beads inside one part, use Weld at contact."; }
  outputs {
    output List<Solid> beads;
    output Integer count;
  }
  parameters {
    parameter List<Solid> solidsA required;
    parameter List<Solid> solidsB required;
    parameter Length size domain [0.0005 m,0.05 m] default 0.004 m;
    parameter String process domain ["MAG", "MIG", "TIG", "MMA", "Laser"] default "MAG";
    parameter List<Solid> avoid default [];
    parameter String material default "Steel";
    parameter String colour default "";
    parameter Boolean simple default false;
  }
  steps {
    operation weldJoint;
  }
}
