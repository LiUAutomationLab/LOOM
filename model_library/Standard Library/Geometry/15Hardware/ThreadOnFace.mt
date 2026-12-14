MT ThreadOnFace {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A thread on an existing round face of a solid: at is a point on a cylinder face (pick it in the 3D view). A shaft gets an external thread, a bore an internal one. size auto takes the standard size that fits the face (the shaft is the major diameter, the bore the tap drill), or name it (M10, 1/4, Tr20, S20, 1/2 for Acme); pitch is coarse, fine or a pitch in mm. form standard (ISO metric, Unified inch), trapezoidal, acme or buttress; starts above 1 makes a multi-start thread. length 0 threads the whole face from its end, offset starts it that far in, reverse starts from the other end. detail cosmetic records the thread in the part's Thread property only; modeled cuts the real helix into the face (slower, heavier). hand is right, left or both. upToAt (a pick on a flat face of the solid, such as a shoulder) runs the thread from its start until it reaches that face: the length is worked out. With hand both and modeled detail, intersecting right- and left-hand grooves are cut into the same face. easeOut (modeled threads) fades the last turns of the thread over that length: the crests sink into the surface instead of stopping square."; useWhen "Add a thread to an existing cylindrical face by picking a point on it."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter String size default "auto";
    parameter String pitch default "coarse";
    parameter String form domain ["standard", "trapezoidal", "acme", "buttress"] default "standard";
    parameter Integer starts domain [1,8] default 1;
    parameter Length length domain [0 m,10 m] default 0 m;
    parameter Length offset domain [0 m,10 m] default 0 m;
    parameter Boolean reverse default false;
    parameter String hand domain ["right", "left", "both"] default "right";
    parameter String detail domain ["cosmetic", "modeled"] default "cosmetic";
    parameter List<Point> upToAt default [];
    parameter Length easeOut domain [0 m,10 m] default 0 m;
  }
  algorithm {
    operation threadOnFace;
  }
}
