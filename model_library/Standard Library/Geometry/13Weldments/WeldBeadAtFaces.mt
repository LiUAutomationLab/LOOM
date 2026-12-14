MT WeldBeadAtFaces {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Fillet weld placed the way a CAD user places one: click the two flat faces it joins (a column's side, then the plate it stands on) and give the leg size. The weld runs along the line where the two faces meet, over the length both faces share there (an 80 mm column side on a wider plate: 80 mm), each leg running size along its face. Or click the seam edge itself (seam: the corner line where the two parts meet, instead of or as well as the faces): the weld then runs that edge's length, a partial weld, with its legs on the faces either side. solid is the body with the first face (or the edge); other is the body with the second face when it is a different one. Bodies listed in avoid (the gussets and other parts of the model) stop the weld where they stand in the corner, the way a welder stops at a gusset and carries on beyond it; a gusset whose clip leaves room for the bead does not, unless alwaysStop is on: then any body standing in the corner (within 20 mm of the seam) stops the weld. The bead is a WeldBead: its own solid carrying Weld size, Weld length and Process, and a material, so Weldments > Weld table lists it. It is not fused into the parts. (By a line and two side points: WeldBead in All modules.)"; useWhen "Use it to add a continuous fillet weld by clicking the two faces it joins, for intermittent beads use IntermittentWeldAtFaces."; }
  methodSignature {
    values configuration;
    value Point faceA source configuration.faceA optional;
    value Point faceB source configuration.faceB optional;
    value Solid other source configuration.other optional;
    value Point seam source configuration.seam optional;
    output Solid solid;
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
    parameter String process domain ["MAG", "MIG", "TIG", "MMA", "Laser"] default "MAG";
    parameter String material default "Steel";
    parameter String colour default "";
  }
  algorithm {
    operation weldBeadAtFaces;
  }
}
