MT SheetFromDxf {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A base flange from a DXF drawing kept in the model library (lines, arcs, circles and polylines; units millimetres unless scale, metres per drawing unit, says otherwise). The loop with the largest extent is the outline and every other closed loop is a hole or cut-out. The drawing is laid on the plane from its origin, x along the plane's first axis. thickness, bendRadius, kFactor and rule work as in Base flange. An open outline is refused with the place it fails to close."; useWhen "Use it to create a base flange from a DXF file in the library, when you have a 2D drawing instead of a sketch."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter String path required;
    parameter Plane plane required;
    parameter Real scale domain [0.000001,1000] default 0.001;
    parameter Length thickness domain [0.00005 m,0.1 m] default 0.002 m;
    parameter Length bendRadius domain [0.00005 m,0.5 m] default 0.002 m;
    parameter Real kFactor domain [0,1] default 0.44;
    parameter String rule default "";
  }
  algorithm {
    operation sheetFromDxf;
  }
}
