MT GrooveWeld {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "Native groove weld between two plates butted edge to edge: click the plates' top face beside the seam (face, on solid, one of the plates) and give the seam as path, a line along that face. The section is a V (shape) of included angle (0 makes a square groove, which needs a rootGap), or a bevel, U or J; U and J are round at the root (rootRadius), and a bevel or J opens into the clicked plate only, its angle the lean of that side; the groove runs over depth (0: the whole plate, measured from the clicked face to the face opposite it), rootGap wide at the root, with a cap reinforcement high above the face. The weld is its own solid carrying Weld type, Weld size (the depth), Weld length and Process, so Weldments > Weld table lists it by type; it is not fused into the plates. cut takes the groove out of both plates, so they have the shape and mass of the prepared parts: give the second plate as other; plate and otherPlate are the two plates after the cut (with no other given, otherPlate is the clicked plate)."; useWhen "Use it to weld two plates butted edge to edge; for a corner or tee joint use WeldBead or WeldBeadAtFaces."; }
  outputs {
    output Solid solid;
    output Solid plate;
    output Solid otherPlate;
  }
  parameters {
    parameter Line path required;
    parameter Solid solid required;
    parameter Point face required;
    parameter Length depth domain [0 m,0.2 m] default 0 m;
    parameter Angle angle domain [0 deg,120 deg] default 60 deg;
    parameter Length rootGap domain [0 m,0.02 m] default 0 m;
    parameter Length reinforcement domain [0 m,0.01 m] default 0 m;
    parameter String shape domain ["V", "bevel", "U", "J"] default "V";
    parameter Length rootRadius domain [0 m,0.05 m] default 0 m;
    parameter Boolean cut default false;
    parameter Solid other optional;
    parameter String process domain ["MAG", "MIG", "TIG", "MMA", "Laser", "SAW"] default "MAG";
    parameter String material default "Steel";
  }
  steps {
    operation grooveWeld;
  }
}
