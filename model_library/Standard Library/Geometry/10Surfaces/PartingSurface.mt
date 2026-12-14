MT PartingSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Parting surfaces of a mould from a moulded part: the parting line is where the parting plane cuts the part. mode runoff offsets it outward along the parting plane by length, tilted by angle (0 is flat), the surface that runs from the part out to the edge of the mould block; mode draft sweeps it along the plane's normal (the pull direction) by length, tapered outward by angle (Open CASCADE BRepOffsetAPI_MakeDraft), a shut-off wall. Core and cavity splits a block at the parting plane."; useWhen "Use it to find the parting line where a plane cuts a moulded part, before creating the mould halves."; }
  methodSignature {
    values configuration;
    output Surface surface;
  }
  configuration {
    parameter Solid solid required;
    parameter Plane plane required;
    parameter String mode domain ["runoff", "draft"] default "runoff";
    parameter Angle angle domain [0 deg,80 deg] default 0 deg;
    parameter Length length domain [0.000001 m,10 m] default 20 mm;
  }
  algorithm {
    operation partingSurface;
  }
}
