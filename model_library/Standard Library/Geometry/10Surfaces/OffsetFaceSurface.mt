MT OffsetFaceSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Offset surface (Open CASCADE BRepOffset_MakeSimpleOffset): a copy of one face of a solid (at, a point on it), distance off it along its outward normal; its edges follow the offset surface, with no trimming against the neighbours. A skin, a coating line, a clearance or tool surface. area is the area of the new surface in square metres. Several points in at offset several faces as one joined surface (BRepOffsetAPI_MakeOffsetShape, rounded across convex edges); chain adds every face joined to them across a smooth (tangent) edge, so a filleted skin goes as one; tolerance is the offset's tolerance (0: as fine as Open CASCADE goes)."; useWhen "Use it to create a parallel copy of one face of a solid at a specific distance."; }
  methodSignature {
    values configuration;
    output Surface surface;
    output Real area;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Length distance domain [-10 m,10 m] default 1 mm;
    parameter Boolean chain default false;
    parameter Length tolerance domain [0 m,0.001 m] default 0 m;
  }
  algorithm {
    operation offsetFaceSurface;
  }
}
