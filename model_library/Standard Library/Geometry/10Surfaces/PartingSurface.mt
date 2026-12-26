MT PartingSurface {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Parting surfaces of a mould from a moulded part: the parting line is where the parting plane cuts the part. mode runoff offsets it outward along the parting plane by length, tilted by angle (0 is flat), the surface that runs from the part out to the edge of the mould block; mode draft sweeps it along the plane's normal (the pull direction) by length, tapered outward by angle (Open CASCADE BRepOffsetAPI_MakeDraft), a shut-off wall. With curve in place of solid, the surface runs out from that closed line in space, such as the parting line Draft curve finds on a curved part; plane then gives the pull direction, and across covers the inside of the line too, so that Split by surface can cut the part there. Core and cavity splits a block at the parting plane."; useWhen "Use it to find the parting line where a plane cuts a moulded part, before creating the mould halves."; }
  outputs {
    output Surface surface;
  }
  parameters {
    parameter Solid solid optional;
    parameter Curve curve optional;
    parameter Plane plane required;
    parameter String mode domain ["runoff", "draft"] default "runoff";
    parameter Angle angle domain [0 deg,80 deg] default 0 deg;
    parameter Length length domain [0.000001 m,10 m] default 20 mm;
    parameter Boolean across default false;
  }
  steps {
    operation partingSurface;
  }
}
