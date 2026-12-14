MT IntermittentWeld {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "Intermittent fillet weld: count beads of segment length along the line path, one every pitch from its start (a 50-100 weld is segment 50 mm, pitch 100 mm). sideA and sideB name the two surfaces as in WeldBead. Every bead must fit on the line: count x pitch less the gap after the last bead may not run past its end. Each bead is its own solid with Weld size, Weld length and Process, and Weld table groups them."; useWhen "Use it to place discrete beads along a line path with a specific segment length and pitch."; }
  methodSignature {
    values configuration;
    output List<Solid> beads source algorithm.beads;
  }
  configuration {
    parameter Line path required;
    parameter Point sideA required;
    parameter Point sideB required;
    parameter Length size domain [0.0005 m,0.05 m] default 0.004 m;
    parameter Length segment domain [0.001 m,100 m] default 0.05 m;
    parameter Length pitch domain [0.001 m,100 m] default 0.1 m;
    parameter Integer count domain [1,200] default 4;
    parameter String process domain ["MAG", "MIG", "TIG", "MMA", "Laser"] default "MAG";
    parameter String material default "Steel";
    parameter String colour default "";
  }
  algorithm {
    let List<Solid> beads = [];
    for each i in range(inputs.count) {
      module Geometry.Weldments.WeldBead bead;
      bead.path = inputs.path;
      bead.sideA = inputs.sideA;
      bead.sideB = inputs.sideB;
      bead.size = inputs.size;
      bead.segment = inputs.segment;
      bead.offset = i * inputs.pitch;
      bead.process = inputs.process;
      bead.material = inputs.material; bead.colour = inputs.colour;
      append bead.solid to beads;
    }
  }
}
