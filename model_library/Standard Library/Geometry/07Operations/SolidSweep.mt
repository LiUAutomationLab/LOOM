MT SolidSweep {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Solid sweep (a tool body moved along a path): the space the tool passes through as it travels along the path without turning, its axis kept as a cutter's on a machine. The tool sits where it is drawn at the start of the path. operation cut (the default) takes that space out of the targets: a ball tool cuts a round-bottomed groove, a flat-ended cylinder (an end mill) cuts a slot with round ends; new makes it a body; join and intersect as in Extrude. A ball (a sphere) or a flat-ended cylinder moving square to its axis is swept as a cutter shape; any other tool body (a drill with its point, a form cutter, a part), or an end mill climbing along its axis, is swept as a body: the tool at each corner of the path and the prism of each of its faces along each move, joined. The volume is exact for a polyline path, and a smooth path is followed through 64 even chords."; useWhen "Use it to cut grooves and slots the way a cutter would, or to see the volume a moving body sweeps through."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid tool required;
    parameter Curve path required;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "cut";
    parameter List<Solid> targets default [];
  }
  algorithm {
    operation sweepToolBody;
  }
}
