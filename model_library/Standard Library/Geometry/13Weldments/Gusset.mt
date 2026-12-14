MT Gusset {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native weldment gusset: a triangular plate through three points: the corner where two members meet and a point out along each member (alongA, alongB). The plate is thickness thick, centred on that plane, so it lies between the faces of the two members. clip cuts the right-angle corner off by that much along both legs, leaving room for the weld inside the joint. It is its own solid with a plate Stock (PL thickness), a Cut length (its longest side) and a material, so it appears in the cut list."; useWhen "Use it when you have three specific points defining the corner and edges, rather than selecting faces."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Point corner required;
    parameter Point alongA required;
    parameter Point alongB required;
    parameter Length thickness domain [0.0005 m,0.1 m] default 0.006 m;
    parameter Length clip domain [0 m,1 m] default 0.01 m;
    parameter String material default "Steel";
    parameter String colour default "";
  }
  algorithm {
    operation gusset;
  }
}
