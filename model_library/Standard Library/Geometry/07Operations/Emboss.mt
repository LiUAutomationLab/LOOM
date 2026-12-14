MT Emboss {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "Raise a closed profile out of a face: logos, labels, pads and lettering that stand proud. The profile lies in the plane of the face and the plane's normal points out of the part; the shape is extruded that far along the normal and joined to the part (ExtrudeClosedProfile, then Union). follow true lays it onto a curved face instead (a cylinder, a dome, a fillet): the profile is projected along the plane normal onto the face and stands height proud of the face everywhere, following its shape (the part grown by height with OffsetSolid, cut to the projected outline); reach is how far below the plane (into the part) the face is followed: put the plane on or above the face, and keep reach short of the far side of the part. To cut it into the face instead use Engrave. wrap true wraps the outline round a cylinder face instead of projecting it: it keeps its true lengths round the face and along its axis (not stretched where the face turns away) and stands height proud following the face; the plane must touch the cylinder; reach as for follow."; useWhen "Raise a closed profile out of a flat face to create a logo, label, or pad that stands proud."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.joined.solid;
  }
  configuration {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Length height domain [0.000001 m,1000 m] default 1 mm;
    parameter Boolean follow default false;
    parameter Boolean wrap default false;
    parameter Length reach domain [0.000001 m,1000 m] default 10 mm;
  }
  algorithm {
    let List<Solid> raised = [];
    if inputs.wrap {
      module Geometry.Profiles.WrapProfile laid;
      laid.solid = inputs.solid; laid.profile = inputs.profile;
      module Geometry.Solids.ExtrudeClosedProfile shape;
      shape.profile = laid.profile;
      shape.plane = inputs.plane;
      shape.startOffset = inputs.height;
      shape.distance = 0 m - inputs.reach - inputs.height;
      module Geometry.Operations.OffsetSolid grown;
      grown.solid = inputs.solid;
      grown.distance = inputs.height;
      grown.corners = "sharp";
      module Geometry.Boolean.BooleanIntersection skin;
      skin.target = shape.solid;
      skin.tool = grown.solid;
      append skin.solid to raised;
    } else {
    if inputs.follow {
      module Geometry.Solids.ExtrudeClosedProfile shape;
      shape.profile = inputs.profile;
      shape.plane = inputs.plane;
      shape.startOffset = inputs.height;
      shape.distance = 0 m - inputs.reach - inputs.height;
      module Geometry.Operations.OffsetSolid grown;
      grown.solid = inputs.solid;
      grown.distance = inputs.height;
      grown.corners = "sharp";
      module Geometry.Boolean.BooleanIntersection skin;
      skin.target = shape.solid;
      skin.tool = grown.solid;
      append skin.solid to raised;
    } else {
      module Geometry.Solids.ExtrudeClosedProfile shape;
      shape.profile = inputs.profile;
      shape.plane = inputs.plane;
      shape.distance = inputs.height;
      append shape.solid to raised;
    }
    }
    module Geometry.Boolean.BooleanUnion joined;
    joined.target = inputs.solid;
    joined.tool = raised[0];
  }
}
