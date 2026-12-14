MT CursorGo {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Move a cursor forward by distance along the way it faces. The new position is a corner of the route that Cursor route makes."; useWhen "Use it to advance a cursor a set distance along its current direction, after setting its orientation with CursorTurn."; }
  methodSignature {
    values configuration;
    output Cursor cursor;
  }
  configuration {
    parameter Cursor cursor required;
    parameter Length distance domain [0.0001 m,1000 m] default 0.1 m;
  }
  algorithm {
    operation cursorGo;
  }
}
