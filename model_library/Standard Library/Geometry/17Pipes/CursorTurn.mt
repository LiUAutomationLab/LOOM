MT CursorTurn {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Turn a cursor left or right (about its up) or up or down by an angle between 0 and 180 degrees. Its position does not change; the next Cursor go leaves in the new direction."; useWhen "Use it to change a cursor's direction by a specific angle while building a pipe route step-by-step."; }
  methodSignature {
    values configuration;
    output Cursor cursor;
  }
  configuration {
    parameter Cursor cursor required;
    parameter String turn domain ["left", "right", "up", "down"] default "left";
    parameter Angle angle domain [0.1 deg,179 deg] default 90 deg;
  }
  algorithm {
    operation cursorTurn;
  }
}
