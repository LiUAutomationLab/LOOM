MT RevolveProfile {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  about { summary "Native revolution of a planar closed polygon profile about an axis line through up to 360 degrees. The profile must lie on one side of the axis and may touch it. Use it for hubs, bottles, bearings, pulleys and turned parts. angle2 turns the profile that far the other way as well (angle and angle2 together at most 360 degrees); symmetric turns it half the angle each way from the profile. operation new (the default) makes a separate body; join fuses it with the targets, cut takes it out of them, intersect keeps only what it shares with them (targets: the bodies, picked in the 3D view), in the same step. axisAt (a pick on axisSolid) takes the axis straight from a straight edge, a circular edge (its axis) or a round face (its axis) instead of an axis line. upTo turns the profile until it reaches a vertex or point (the angle is worked out about the axis from the profile to the point); upToPlane turns it until it lies in a plane through the axis (a face plane); upToFaceAt (a pick on a face of upToSolid, curved or skew) turns the profile until the solid it sweeps first meets that face (found by stepping and bisecting, to 1e-7 rad); all of these replace angle, angle2 and symmetric. thin turns a wall instead of the whole profile (Thin feature): the outline made wall thick inside it (wallSide inside, the default), centred on it, outside it, or wall inside and wall2 outside (both); join, cut or intersect act on that wall. upToOffset turns the profile that much past an up-to end (upTo, upToPlane, upToFaceAt), or short of it when negative. For a revolved cut use operation cut with the bodies as targets (the ribbon's Revolve cut does)."; useWhen "Use it to create a solid by rotating a closed profile around an axis line, for a single straight path use Sweep."; }
  outputs {
    value ClosedProfile profile source parameters.profile;
    value Line axis source parameters.axis optional;
    value Angle angle source parameters.angle;
    value Angle angle2 source parameters.angle2;
    value Boolean symmetric source parameters.symmetric;
    value String operation source parameters.operation;
    value List<Solid> targets source parameters.targets;
    value Solid axisSolid source parameters.axisSolid optional;
    value List<Point> axisAt source parameters.axisAt;
    value List<Point> upTo source parameters.upTo;
    value List<Plane> upToPlane source parameters.upToPlane;
    value Solid upToSolid source parameters.upToSolid optional;
    value List<Point> upToFaceAt source parameters.upToFaceAt;
    value Boolean thin source parameters.thin;
    value Length wall source parameters.wall;
    value String wallSide source parameters.wallSide;
    value Length wall2 source parameters.wall2;
    value Angle upToOffset source parameters.upToOffset;
    value List<Point> contours source parameters.contours;
    output Solid solid;
  }
  parameters {
    parameter ClosedProfile profile required;
    parameter Line axis optional;
    parameter Angle angle domain [0.001 deg,360 deg] default 360 deg;
    parameter Angle angle2 domain [0 deg,360 deg] default 0 deg;
    parameter Boolean symmetric default false;
    parameter String operation domain ["new", "join", "cut", "intersect"] default "new";
    parameter List<Solid> targets default [];
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
    parameter List<Point> upTo default [];
    parameter List<Plane> upToPlane default [];
    parameter Solid upToSolid optional;
    parameter List<Point> upToFaceAt default [];
    parameter Boolean thin default false;
    parameter Length wall domain [0.000001 m,1000 m] default 2 mm;
    parameter String wallSide domain ["inside", "centre", "outside", "both"] default "inside";
    parameter Length wall2 domain [0 m,1000 m] default 0 mm;
    parameter Angle upToOffset domain [-360 deg,360 deg] default 0 deg;
    parameter List<Point> contours default [];
  }
  steps {
    operation revolveProfile;
  }
}
