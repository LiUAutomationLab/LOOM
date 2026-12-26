MT Emboss {
  descriptor { version "0.2"; usage Template; }
  about { summary "Raise a closed profile out of a face: logos, labels, pads and lettering that stand proud. The profile lies in the plane of the face and the plane's normal points out of the part; the shape is extruded that far along the normal and joined to the part (ExtrudeClosedProfile, then Union). follow true lays it onto a curved face instead (a cylinder, a dome, a fillet, a loft or a SubD body): the profile is projected along the plane normal onto the face and stands height proud of the face everywhere, following its shape; on a free form its sides stand square to the skin; reach is how far below the plane (into the part) the face is followed: put the plane on or above the face, and keep reach short of the far side of the part. To cut it into the face instead use Engrave. wrap true wraps the outline round a cylinder face instead of projecting it: it keeps its true lengths round the face and along its axis (not stretched where the face turns away) and stands height proud following the face; the plane must touch the cylinder; reach as for follow."; useWhen "Raise a closed profile out of a flat face to create a logo, label, or pad that stands proud."; }
  outputs {
    output Solid solid source steps.joined.solid;
  }
  parameters {
    parameter Solid solid required;
    parameter ClosedProfile profile required;
    parameter Plane plane required;
    parameter Length height domain [0.000001 m,1000 m] default 1 mm;
    parameter Boolean follow default false;
    parameter Boolean wrap default false;
    parameter Length reach domain [0.000001 m,1000 m] default 10 mm;
  }
  steps {
    let List<Solid> raised = [];
    if inputs.wrap {
      module Geometry.Profiles.WrapProfile laid;
      laid.solid = inputs.solid; laid.profile = inputs.profile;
      module Geometry.Solids.ExtrudeClosedProfile shape;
      shape.profile = laid.profile;
      shape.plane = inputs.plane;
      shape.startOffset = inputs.height;
      shape.distance = 0 m - inputs.reach - inputs.height;
      module Geometry.Operations.SkinBand skin;
      skin.solid = inputs.solid; skin.within = shape.solid; skin.plane = inputs.plane;
      skin.thickness = inputs.height; skin.side = "outside";
      append skin.solid to raised;
    } else {
    if inputs.follow {
      module Geometry.Solids.ExtrudeClosedProfile shape;
      shape.profile = inputs.profile;
      shape.plane = inputs.plane;
      shape.startOffset = inputs.height;
      shape.distance = 0 m - inputs.reach - inputs.height;
      module Geometry.Operations.SkinBand skin;
      skin.solid = inputs.solid; skin.within = shape.solid; skin.plane = inputs.plane;
      skin.thickness = inputs.height; skin.side = "outside";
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
