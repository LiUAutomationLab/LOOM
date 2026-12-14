MT SnapHook {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "A cantilever snap hook standing up (+Z) from a flat face: a flexible arm with a ramped catch on its +Y side at the tip. The arm is width wide (X) and thickness thick (Y) and stands height; the catch sticks out hookDepth in +Y over the top hookHeight of the arm, ramped on top so a mating part slides over it and flat underneath so it holds. x, y, z is the middle of the base of the arm, on its -Y side. The arm starts 1% of its height inside the part so no coplanar faces remain. Rule of thumb for plastic: arm length about 5 to 10 times its thickness, catch depth no more than about 2 times the thickness. hookAngle tilts the underside of the catch up toward its tip (0 = flat underneath, a hook that holds for good; 30 to 45 degrees lets it be pulled off again). join false gives the hook as a body of its own (arm and catch), not joined to the part. at (a pick on any face of the solid) stands the hook on that face at the pick, along its outward normal, instead of on a +Z face at x, y, z; spin turns it about the normal, so the catch faces any way (0: the face plane's level direction is X, the catch on its Y side)."; useWhen "Add a cantilever snap hook standing up from a flat face to catch a lip on a mating part."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value Length x source configuration.x;
    value Length y source configuration.y;
    value Length z source configuration.z;
    values configuration;
    output Solid solid source algorithm.placed.solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Length x default 0 m; parameter Length y default 0 m; parameter Length z default 0 m;
    parameter Length width domain [0.0001 m,10 m] default 5 mm;
    parameter Length thickness domain [0.0001 m,10 m] default 1.5 mm;
    parameter Length height domain [0.0001 m,10 m] default 10 mm;
    parameter Length hookHeight domain [0.0001 m,10 m] default 2 mm;
    parameter Length hookDepth domain [0.0001 m,10 m] default 1 mm;
    parameter Angle hookAngle domain [0 deg,60 deg] default 0 deg;
    parameter Boolean join default true;
    parameter List<Point> at default [];
    parameter Angle spin domain [-360 deg,360 deg] default 0 deg;
  }
  algorithm {
    module Geometry.Operations.FaceFrame local;
    local.solid = inputs.solid;
    local.at = inputs.at;
    local.x = inputs.x;
    local.y = inputs.y;
    local.z = inputs.z;
    local.spin = inputs.spin;
    local.inverse = true;
    module Geometry.Points.PointXYZ armCorner;
    armCorner.x = inputs.x - inputs.width / 2; armCorner.y = inputs.y; armCorner.z = inputs.z - inputs.height * 0.01;
    module Geometry.Solids.Box arm;
    arm.corner = armCorner.point;
    arm.sizeX = inputs.width;
    arm.sizeY = inputs.thickness;
    arm.sizeZ = inputs.height * 1.01;
    module Geometry.Points.PointXYZ top; module Geometry.Points.PointXYZ under; module Geometry.Points.PointXYZ lip;
    top.x = inputs.x - inputs.width / 2;
    top.y = inputs.y + inputs.thickness - inputs.thickness * 0.01;
    top.z = inputs.z + inputs.height;
    under.x = inputs.x - inputs.width / 2;
    under.y = inputs.y + inputs.thickness - inputs.thickness * 0.01;
    under.z = inputs.z + inputs.height - inputs.hookHeight;
    lip.x = inputs.x - inputs.width / 2;
    lip.y = inputs.y + inputs.thickness + inputs.hookDepth;
    lip.z = inputs.z + inputs.height - inputs.hookHeight + inputs.hookDepth * sin(inputs.hookAngle) / cos(inputs.hookAngle);
    module Geometry.Profiles.ClosedPolygonProfile wedge;
    wedge.points = [top.point, under.point, lip.point];
    module Geometry.Planes.StandardPlane side;
    side.orientation = "YZ";
    module Geometry.Planes.OffsetPlane across;
    across.plane = side.plane; across.distance = inputs.x - inputs.width / 2;
    module Geometry.Solids.ExtrudeClosedProfile catch;
    catch.profile = wedge.profile; catch.plane = across.plane; catch.distance = inputs.width;
    let List<Solid> base = [];
    if inputs.join {
      module Geometry.Boolean.BooleanUnion armOnPart;
      armOnPart.target = local.solid; armOnPart.tool = arm.solid;
      append armOnPart.solid to base;
    } else {
      append arm.solid to base;
    }
    module Geometry.Boolean.BooleanUnion joined;
    joined.target = base[0]; joined.tool = catch.solid;
    module Geometry.Operations.FaceFrame placed;
    placed.solid = joined.solid;
    placed.part = inputs.solid;
    placed.at = inputs.at;
    placed.x = inputs.x;
    placed.y = inputs.y;
    placed.z = inputs.z;
    placed.spin = inputs.spin;
  }
}
