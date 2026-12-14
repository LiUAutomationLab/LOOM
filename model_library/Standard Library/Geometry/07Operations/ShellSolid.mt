MT ShellSolid {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native shell: hollows a solid to a constant wall thickness and removes faces so the cavity is accessible. By default the horizontal face named by open (top, bottom or both) is removed; at names any faces to remove instead (points on them, picked in the 3D view: a side, a slanted or a curved face, several faces). side puts the wall inside the skin (the default: the outside size is kept), outside it (the inside size is the solid) or half each way (both). thicknessAt and thicknesses give some faces a wall of their own (a thicker floor), one thickness per point or one for all. tangent also removes the faces joined smoothly to the removed ones (a filleted rim goes with its face). Use it for enclosures, trays and cups. The wall must be thinner than half of the smallest wall-to-wall distance. Material is kept."; useWhen "Use it to hollow a solid to a constant wall thickness, removing the faces you choose as the openings."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Length thickness domain [0.000001 m,100 m] default 0.002 m;
    parameter String open domain ["top", "bottom", "both"] default "top";
    parameter List<Point> at default [];
    parameter String side domain ["inside", "outside", "both"] default "inside";
    parameter List<Point> thicknessAt default [];
    parameter List<Length> thicknesses default [];
    parameter Boolean tangent default false;
  }
  algorithm {
    operation shellSolid;
  }
}
