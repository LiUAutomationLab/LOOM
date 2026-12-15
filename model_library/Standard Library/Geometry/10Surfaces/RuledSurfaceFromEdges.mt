MT RuledSurfaceFromEdges {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A ruled surface standing off edges of a solid (a parting surface, a flange skin, a run-off for a mould): for each edge nearest a point in at, the edge is joined by straight lines to a copy of it distance away. mode normal stands the surface square to the face beside the edge, tangent carries that face on past the edge, angle tilts it from the tangent toward the normal by angle, direction runs it along dx, dy, dz. face is a point on the face to measure from (the edge has a face on each side; unset: the first). flip turns it the other way. Several edges are sewn into one surface. corner closes the gap two strips leave at a convex corner of the edges: mitre runs their far edges on until they meet, round sweeps a quarter disc of radius distance about the corner (none: left open, as before)."; useWhen "Use it to create a parting surface or flange skin by joining solid edges to offset copies with straight lines."; }
  outputs {
    value Solid solid source parameters.solid;
    value List<Point> at source parameters.at;
    value Length distance source parameters.distance;
    value String mode source parameters.mode;
    value Angle angle source parameters.angle;
    value Real dx source parameters.dx;
    value Real dy source parameters.dy;
    value Real dz source parameters.dz;
    value Boolean flip source parameters.flip;
    value Point face source parameters.face optional;
    value String corner source parameters.corner;
    output Surface surface;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Length distance domain [0.00001 m,10 m] default 10 mm;
    parameter String mode domain ["normal", "tangent", "angle", "direction"] default "normal";
    parameter Angle angle domain [-180 deg,180 deg] default 45 deg;
    parameter Real dx domain [-1000,1000] default 0;
    parameter Real dy domain [-1000,1000] default 0;
    parameter Real dz domain [-1000,1000] default 1;
    parameter Boolean flip default false;
    parameter Point face optional;
    parameter String corner domain ["none", "mitre", "round"] default "none";
  }
  steps {
    operation ruledFromEdges;
  }
}
