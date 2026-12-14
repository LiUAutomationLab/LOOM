MT ExtrudeToBody {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Extrudes a closed profile from its plane along its normal until it meets a body (Up To Body): the extrusion ends on the first face of the body it reaches, flat or curved, so the end follows the body's skin. solid is the body to stop at. reverse extrudes the other way. The body must lie ahead of every part of the profile, or an error says so; to stop at a chosen face use Extrude to face, at a vertex Extrude to point. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step. offset ends it that far past the faces of the body it meets (negative: short of them)."; useWhen "Use it when the extrusion must stop on the first face of a specific body, rather than a fixed distance or plane."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Boolean reverse default false;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
    parameter Length offset domain [-1000 m,1000 m] default 0 mm;
  }
  algorithm {
    operation extrudeToBody;
  }
}
