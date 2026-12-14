MT IntermittentWeldAtFaces {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Intermittent fillet weld placed by the two faces it joins: click the two flat faces (a column's side, then the plate it stands on), then give the leg size, the length of each bead (segment) and the distance from one bead's start to the next (pitch): a 50-100 weld is segment 50 mm, pitch 100 mm. The beads lie on the seam where the two faces meet, over the length both faces share, centred so both ends are left alike. Or click the seam edge itself (seam, instead of or as well as the faces): the beads then lie along that edge's length. count 0 (the default) fits as many beads as the seam takes; a count that does not fit is refused. solid is the body with the first face (or the edge); other is the body with the second face when it is a different one. A bead that would land in a body listed in avoid (a gusset in the corner) is shortened to the part left free, or left out when less than half of it is. A gusset whose clip leaves room for the bead stops nothing unless alwaysStop is on: then any body standing in the corner (within 20 mm of the seam) stops it. Each bead is a WeldBead with Weld size, Weld length and Process, and Weld table groups them. (By a line and two side points: IntermittentWeld in All modules.)"; useWhen "Place intermittent beads by clicking the two faces they join, rather than defining a path line."; }
  methodSignature {
    values configuration;
    value Point faceA source configuration.faceA optional;
    value Point faceB source configuration.faceB optional;
    value Solid other source configuration.other optional;
    value Point seam source configuration.seam optional;
    output List<Solid> beads;
  }
  configuration {
    parameter Solid solid required;
    parameter Point faceA optional;
    parameter Point faceB optional;
    parameter Solid other optional;
    parameter Point seam optional;
    parameter List<Solid> avoid default [];
    parameter Boolean alwaysStop default false;
    parameter Length size domain [0.0005 m,0.05 m] default 0.005 m;
    parameter Length segment domain [0.001 m,100 m] default 0.05 m;
    parameter Length pitch domain [0.001 m,100 m] default 0.1 m;
    parameter Integer count domain [0,200] default 0;
    parameter String process domain ["MAG", "MIG", "TIG", "MMA", "Laser"] default "MAG";
    parameter String material default "Steel";
    parameter String colour default "";
  }
  algorithm {
    operation intermittentWeldAtFaces;
  }
}
