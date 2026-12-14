MT Engrave {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "Cut a closed profile into a face: shallow pockets, recessed labels, engraved marks. The profile lies in the plane of the face and the plane's normal points out of the part; the shape is extruded that deep against the normal, into the part, and cut away (ExtrudeClosedProfile, then Cut). follow true cuts it into a curved face instead (a cylinder, a dome, a fillet): the profile is projected along the plane normal onto the face and cut depth deep everywhere, following its shape (down to the part shrunk by depth with OffsetSolid); reach is how far below the plane (into the part) the face is followed: put the plane on or above the face, and keep reach short of the far side of the part. To make it stand proud instead use Emboss. wrap true wraps the outline round a cylinder face instead of projecting it: it keeps its true lengths round the face and along its axis (not stretched where the face turns away) and stands depth deep following the face; the plane must touch the cylinder; reach as for follow."; useWhen "Use it to cut a closed profile into a face to a specific depth, for a pocket that stops at a face use CutToFace."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.cut.solid;
  }
  configuration {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Length depth domain [0.000001 m,1000 m] default 1 mm;
    parameter Boolean follow default false;
    parameter Boolean wrap default false;
    parameter Length reach domain [0.000001 m,1000 m] default 10 mm;
  }
  algorithm {
    let List<Solid> cutters = [];
    if inputs.wrap {
      module Geometry.Profiles.WrapProfile laid;
      laid.solid = inputs.solid; laid.profile = inputs.profile;
      module Geometry.Solids.ExtrudeClosedProfile shape;
      shape.profile = laid.profile;
      shape.plane = inputs.plane;
      shape.distance = 0 m - inputs.reach;
      module Geometry.Operations.OffsetSolid core;
      core.solid = inputs.solid;
      core.distance = 0 m - inputs.depth;
      core.corners = "sharp";
      module Geometry.Boolean.BooleanDifference band;
      band.target = shape.solid;
      band.tool = core.solid;
      band.bodies = "keep all";
      append band.solid to cutters;
    } else {
    if inputs.follow {
      module Geometry.Solids.ExtrudeClosedProfile shape;
      shape.profile = inputs.profile;
      shape.plane = inputs.plane;
      shape.distance = 0 m - inputs.reach;
      module Geometry.Operations.OffsetSolid core;
      core.solid = inputs.solid;
      core.distance = 0 m - inputs.depth;
      core.corners = "sharp";
      module Geometry.Boolean.BooleanDifference band;
      band.target = shape.solid;
      band.tool = core.solid;
      band.bodies = "keep all";
      append band.solid to cutters;
    } else {
      module Geometry.Solids.ExtrudeClosedProfile shape;
      shape.profile = inputs.profile;
      shape.plane = inputs.plane;
      shape.distance = 0 m - inputs.depth;
      append shape.solid to cutters;
    }
    }
    module Geometry.Boolean.BooleanDifference cut;
    cut.target = inputs.solid;
    cut.tool = cutters[0];
  }
}
