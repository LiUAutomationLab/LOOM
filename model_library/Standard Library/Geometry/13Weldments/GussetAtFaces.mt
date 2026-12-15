MT GussetAtFaces {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Weldment gusset placed the way a CAD user places one: click the two faces it joins (a column's side, then its base plate; flat, or the outside of a round tube, which the edge of the gusset is then cut to fit), and, if you like, how far each leg runs along its face (0, the default, fits it: the leg on the second face runs to 5 mm short of its edge, the one on the first face twice that). The corner is where the two faces meet, level with the clicks; leg A runs along the first face, square to the corner line (up the column), leg B along the second (out across the plate). solid is the body with the first face; other is the body with the second face when it is a different one. The plate is a Gusset: thickness thick, its corner cut back by clip for the weld, its own plate in the cut list."; useWhen "Use it to add a gusset plate joining two parts at a corner, specifying leg lengths and thickness."; }
  outputs {
    value Solid other source parameters.other optional;
    output Solid solid;
  }
  parameters {
    parameter Solid solid required;
    parameter Point faceA required;
    parameter Point faceB required;
    parameter Solid other optional;
    parameter Length legA domain [0 m,5 m] default 0 m;
    parameter Length legB domain [0 m,5 m] default 0 m;
    parameter Length thickness domain [0.0005 m,0.1 m] default 0.006 m;
    parameter Length clip domain [0 m,1 m] default 0.01 m;
    parameter String material default "Steel";
    parameter String colour default "";
  }
  steps {
    operation gussetAtFaces;
  }
}
