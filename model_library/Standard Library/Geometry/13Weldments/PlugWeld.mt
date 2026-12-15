MT PlugWeld {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "Native plug weld: a round hole through the top plate filled with weld metal to join it to the part below. Click at the hole's centre on the top plate's face (solid is that plate); diameter is the hole across and depth how deep the plug runs (0: the plate's thickness at the click, to the face opposite it). The weld is its own solid carrying Weld type, Weld size (the diameter), Weld length (the depth) and Process, so Weldments > Weld table lists it by type; it is not fused into the plates. slotEnd, a second click on the face, makes a slot weld from the first click to it, diameter wide. cut takes the hole or slot out of the top plate; plate is that plate after the cut."; useWhen "Use it to join a lapped plate to the one beneath through holes in the top plate, where a fillet weld along its edge is not wanted."; }
  outputs {
    output Solid solid;
    output Solid plate;
  }
  parameters {
    parameter Solid solid required;
    parameter Point at required;
    parameter Length diameter domain [0.003 m,0.1 m] default 0.012 m;
    parameter Length depth domain [0 m,0.1 m] default 0 m;
    parameter Point slotEnd optional;
    parameter Boolean cut default false;
    parameter String process domain ["MAG", "MIG", "TIG", "MMA", "Laser"] default "MAG";
    parameter String material default "Steel";
  }
  steps {
    operation plugWeld;
  }
}
