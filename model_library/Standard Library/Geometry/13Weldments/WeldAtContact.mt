MT WeldAtContact {
  descriptor { version "0.1"; usage Template; }
  about { summary "Fillet weld laid where two solids touch face to face, found for you: the flat contact between them (a tube end on a plate, a gusset on a deck) is located, and a bead of leg size is run round every free edge of it, following straight and curved edges alike (the ellipse an inclined tube leaves on a plate) and lying along the wall of the standing part at each point. An edge that is flush on both parts has no corner and gets no bead. Each bead is its own solid carrying Weld size, Weld length and Process, so Weldments > Weld table lists it. Beads that would cut into a solid listed in avoid (a surface the welder cannot reach past) are left out. Seams where the two parts meet flush, as at a mitred corner or a butt joint, get a cap across a flat seam, a cap over an outside corner or a fillet in an inside corner. Use WeldBead or IntermittentWeld when you want to choose the seam yourself."; useWhen "Use it to weld two solids that touch face-to-face, like a tube end on a plate, without picking specific faces."; }
  outputs {
    output List<Solid> beads source steps.beads;
  }
  parameters {
    parameter Solid solidA required;
    parameter Solid solidB required;
    parameter Length size domain [0.0005 m,0.05 m] default 0.004 m;
    parameter List<Solid> avoid default [];
    parameter String process domain ["MAG", "MIG", "TIG", "MMA", "Laser"] default "MAG";
    parameter String material default "Steel";
    parameter String colour default "";
    parameter Boolean simple default false;
  }
  steps {
    let List<Solid> beads = [];
    module Geometry.Weldments.ContactWeldBead first;
    first.solidA = inputs.solidA;
    first.solidB = inputs.solidB;
    first.size = inputs.size;
    first.index = 0;
    first.avoid = inputs.avoid;
    first.process = inputs.process;
    first.simple = inputs.simple;
    first.material = inputs.material; first.colour = inputs.colour;
    for each i in range(first.count) {
      module Geometry.Weldments.ContactWeldBead bead;
      bead.solidA = inputs.solidA;
      bead.solidB = inputs.solidB;
      bead.size = inputs.size;
      bead.index = i;
      bead.avoid = inputs.avoid;
      bead.process = inputs.process;
      bead.simple = inputs.simple;
      bead.material = inputs.material; bead.colour = inputs.colour;
      append bead.solid to beads;
    }
  }
}
