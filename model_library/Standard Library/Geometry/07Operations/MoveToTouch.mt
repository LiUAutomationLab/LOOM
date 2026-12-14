MT MoveToTouch {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Move to touch: move a solid along a direction (nx, ny, nz; down, 0 0 -1, by default) until it touches the target solid, then on into it by overlap. Placing by contact, for any shapes, flat or curved: a ball dropped onto a dome, a bar slid against a turned body, a part set down on another. With overlap above zero the two overlap by that much, ready to be joined (BooleanUnion); a cutter moved with overlap sinks into the body by that much, ready to cut (BooleanDifference). Only a shift is made, along the direction: give the direction from the solid towards the target."; useWhen "Use it to place a piece so it touches or sinks into another when you know which way it should go, not the exact coordinates: a ball or finial on top of a turned piece, a bar or handle against a curved body, an eye or notch cutter into a face."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Solid target required;
    parameter Real nx default 0;
    parameter Real ny default 0;
    parameter Real nz default -1;
    parameter Length overlap default 0 m;
  }
  algorithm {
    operation moveToTouch;
  }
}
