MT RadiateSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Radiate surface, as in other CAD programs: a surface that radiates out from the edge of solid nearest at, distance wide, square to the edge within the reference plane whose normal is nx, ny, nz (Z by default) and away from the solid; flip turns it inward. Use it for a parting surface of a mould, or a flange to thicken."; useWhen "Use it to make a flat parting or flange surface that runs out from a part edge, for mould tooling or to thicken into a lip."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Length distance domain [0.000001 m,10 m] default 20 mm;
    parameter Real nx default 0;
    parameter Real ny default 0;
    parameter Real nz default 1;
    parameter Boolean flip default false;
  }
  algorithm {
    operation radiateSurface;
  }
}
