MT WeldBead {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native fillet weld bead: a triangular section run along the line path, lying in the corner between two surfaces. sideA and sideB are points on each of the two surfaces (anywhere on them, off the line): they give the directions the two legs of the weld run, square to the line. size is the leg length. With segment the bead is only that long and starts offset along the line (an intermittent weld is beads at a pitch: see IntermittentWeld); segment 0 runs the bead the whole line. The bead is its own solid carrying Weld size, Weld length and Process, and a material, so Weldments > Weld table lists and totals it. It is not fused into the members."; useWhen "Use it when you have a specific line path and two points defining the corner, rather than selecting faces."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Line path required;
    parameter Point sideA required;
    parameter Point sideB required;
    parameter Length size domain [0.0005 m,0.05 m] default 0.004 m;
    parameter Length segment domain [0 m,100 m] default 0 m;
    parameter Length offset domain [0 m,100 m] default 0 m;
    parameter String process domain ["MAG", "MIG", "TIG", "MMA", "Laser"] default "MAG";
    parameter String material default "Steel";
    parameter String colour default "";
  }
  algorithm {
    operation weldBead;
  }
}
