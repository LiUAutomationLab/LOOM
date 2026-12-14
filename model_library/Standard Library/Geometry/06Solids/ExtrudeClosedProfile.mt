MT ExtrudeClosedProfile {
  descriptor {
    version "0.12"; usage Template;  implementation Primitive;
  }
  naturalLanguage { summary "Native capped extrusion of a closed profile along its plane's normal by distance. The profile may be a polygon or a sketch with lines, arcs, circles and splines, and inner loops become holes. Direction: the plane normal (XY: +Z, XZ front plane: -Y toward the viewer, YZ: +X); reverse = true extrudes the other way, and so does a negative distance. startOffset starts the extrusion that far off the profile plane along its normal (the distance is still measured from that start). operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step."; useWhen "Use it to extrude a closed profile a fixed distance along its plane normal, for a variable end use ExtrudeToBody."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Length distance domain [-1000 m,1000 m] default 1 m;
    parameter List<Plane> fromPlane default [];
    parameter Boolean reverse default false;
    parameter Length startOffset domain [-1000 m,1000 m] default 0 mm;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
  }
  algorithm {
    operation extrudeClosedProfile;
  }
}
