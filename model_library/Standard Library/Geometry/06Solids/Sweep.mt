MT Sweep {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "Native sweep of a planar profile along an open path (a polyline, or a smooth interpolated curve). The profile is moved to the start of the path and turned square to it, wherever it was drawn. Orientation follow turns the profile with the path; parallel keeps its direction. Twist spins it about the path. A positive wall makes a hollow section (the profile outline offset inward); holes in a sketch profile are swept out too. End scale tapers the section: 1 keeps it the same size, 0.5 makes the end half the size of the start. End twist turns the section steadily by that angle over the whole path (twist only sets where it starts). Guide is an optional curve beside the path (a list of one): the section turns to keep the guide on the same side of it all along, as a rail that sets which way the section faces (for a steady twist use End twist). Use it for bent bars, rails, channels and ducts; Pipe is the round special case. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step. pathAt (picks on edges of pathSolid) takes the path straight from body edges, chained end to end, instead of a path curve. rails (one or two curves beside the path, running its whole length; draw the profile at the path start) size and turn the section at every station so it meets them: fit scale grows it evenly, stretch only across the rails. One rail sizes it by its distance from the path, two by their distance apart; the outer outline is swept. mergeTangent merges the swept faces that meet smoothly on one surface into one face (Merge tangent faces), on the sweep before it is joined or cut. startTangency path tangent (the default) turns the profile square to the path at its start; none keeps the plane it is drawn in, so a slanted profile sweeps a slanted section. endTangency path tangent (the default) ends the sweep square to the path (a slanted sweep is cut square there); none leaves the end in the section's plane. Orientation follow path and guide follows the path and keeps the guide curve on the same side of the section (it needs the guide). To sweep a tool body (a ball, an end mill or any other body) along a path, use Solid sweep."; useWhen "Use it to sweep a single closed profile along an open path, for multiple profiles use SweepSections."; }
  outputs {
    value ClosedProfile profile source parameters.profile;
    value Curve path source parameters.path optional;
    value String orientation source parameters.orientation;
    value Angle twist source parameters.twist;
    value Length wall source parameters.wall;
    value Real endScale source parameters.endScale;
    value Angle endTwist source parameters.endTwist;
    value List<Curve> guide source parameters.guide;
    value String operation source parameters.operation;
    value List<Solid> targets source parameters.targets;
    value Solid pathSolid source parameters.pathSolid optional;
    value List<Point> pathAt source parameters.pathAt;
    value List<Curve> rails source parameters.rails;
    value String fit source parameters.fit;
    value Boolean mergeTangent source parameters.mergeTangent;
    value String startTangency source parameters.startTangency;
    value String endTangency source parameters.endTangency;
    value List<Point> contours source parameters.contours;
    output Solid solid;
  }
  parameters {
    parameter ClosedProfile profile required;
    parameter Curve path optional;
    parameter String orientation domain ["follow", "parallel", "follow path and guide"] default "follow";
    parameter Angle twist domain [-360 deg,360 deg] default 0 deg;
    parameter Length wall domain [0 m,100 m] default 0 m;
    parameter Real endScale domain [0.01,100] default 1;
    parameter Angle endTwist domain [-3600 deg,3600 deg] default 0 deg;
    parameter List<Curve> guide default [];
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
    parameter Solid pathSolid optional;
    parameter List<Point> pathAt default [];
    parameter List<Curve> rails default [];
    parameter String fit domain ["scale", "stretch"] default "scale";
    parameter Boolean mergeTangent default false;
    parameter String startTangency domain ["path tangent", "none"] default "path tangent";
    parameter String endTangency domain ["path tangent", "none"] default "path tangent";
    parameter List<Point> contours default [];
  }
  steps {
    operation sweepProfile;
  }
}
