MT MidSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Mid-surface, as in other CAD programs: the surface half way through a thin wall of solid. at picks a face of the wall; the wall thickness is measured straight through from there to the opposite face, and the picked face is offset inward by half of it (with chain on, the faces joined smoothly to it too). The result is a surface for shell simulation or for sheet-like parts."; useWhen "Use it to get the middle surface of a plate, rib or moulded wall, for a shell mesh in simulation or to rebuild the part as a sheet."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Boolean chain default false;
  }
  algorithm {
    operation midSurface;
  }
}
