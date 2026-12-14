// expected volume: 110029.2 mm3
// Volume = base plate 100*60*10 - two 10 mm bolt holes 2*pi*5^2*10 + wall 80*10*60 + gusset 1/2*30*30*8
//        = 60000 - 1570.8 + 48000 + 3600 = 110029.2 mm3.
// expected box: -50 -30 0 50 30 70 mm
// (the plate -50..50 x -30..30 x 0..10; the wall on it at y 15..25 up to z 10 + 60 = 70; the gusset at y -15..15, z 10..40)
// An assembly that passes the assembly checks: three parts, each drawn at its own origin and named as a Component; the base plate is
// grounded; the wall and the gusset are mated with OriginJoint onto named frames (JointOrigin) the base plate gives, so they follow it.
// The parts touch and do not overlap: the wall stands on the plate, the gusset stands on the plate against the wall's front face, so
// each part has two neighbours (assembly.connected: 1 group, 0 floating, 0 held by one neighbour) and geometry.interference finds 0.
MT GussetBracket {
  descriptor { role Assembly; usage Template; }
  naturalLanguage { summary "Skill example (assembly-checks): a base plate (grounded), an upright wall and a triangular gusset, each drawn at its own origin and mated onto named frames of the plate. Passes assembly.mates, assembly.connected and geometry.interference."; }
  methodSignature {
    values configuration;
    output List<Solid> base source algorithm.base.parts;
    output Solid wall source algorithm.wallOnBase.solid;
    output Solid gusset source algorithm.gussetOnBase.solid;
  }
  configuration {
    parameter Length plateThickness domain [2 mm,40 mm] default 10 mm;
    parameter Length wallThickness domain [2 mm,40 mm] default 10 mm;
    parameter Length wallHeight domain [10 mm,300 mm] default 60 mm;
    parameter Length wallFront domain [-25 mm,25 mm] default 15 mm;
    parameter Length gussetLeg domain [5 mm,100 mm] default 30 mm;
    parameter Length gussetThickness domain [2 mm,40 mm] default 8 mm;
  }
  algorithm {
    // ---- base plate, drawn where it stays: 100 x 60 mm centred on the origin, two bolt holes, top face at z = plateThickness
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch plateOutline;
    plateOutline.plane = top.plane;
    plateOutline.entities = ["rectangle edge centre O 100mm 60mm", "point h1 -35mm -15mm", "point h2 35mm -15mm",
      "circle hole1 h1 5mm", "circle hole2 h2 5mm"];
    module Geometry.Solids.ExtrudeClosedProfile plateBody;
    plateBody.profile = plateOutline.profile; plateBody.plane = plateOutline.plane; plateBody.distance = inputs.plateThickness;
    module Geometry.Assembly.Component base;
    base.solids = [plateBody.solid];
    base.name = "Base plate";
    base.grounded = true;
    // the frames the plate gives: where the wall's foot sits, and where the gusset's corner sits (against the wall's front face)
    module Geometry.Points.PointXYZ wallSeatAt;
    wallSeatAt.x = 0 mm; wallSeatAt.y = inputs.wallFront + inputs.wallThickness / 2; wallSeatAt.z = inputs.plateThickness;
    module Geometry.Joints.JointOrigin wallSeat;
    wallSeat.solid = base.parts[0]; wallSeat.at = wallSeatAt.point; wallSeat.name = "wallSeat";
    module Geometry.Points.PointXYZ gussetSeatAt;
    gussetSeatAt.x = 0 mm; gussetSeatAt.y = inputs.wallFront; gussetSeatAt.z = inputs.plateThickness;
    module Geometry.Joints.JointOrigin plateFrames;
    plateFrames.solid = wallSeat.solid; plateFrames.at = gussetSeatAt.point; plateFrames.name = "gussetSeat";

    // ---- wall, drawn at its own origin: the middle of its foot at 0, 80 wide along x, wallThickness along y, wallHeight up z
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Sketches.Sketch wallOutline;
    wallOutline.plane = front.plane;
    wallOutline.entities = ["point a -0.04 0", "point b 0.04 0", "point c 0.04 0.06", "point d -0.04 0.06",
      "line foot a b", "line right b c", "line top c d", "line left d a",
      "midpoint O foot", "horizontal foot", "horizontal top", "vertical right", "vertical left", "dim dx a b 80mm", "dim dy b c #0"];
    wallOutline.dimensions = [inputs.wallHeight];
    module Geometry.Solids.ExtrudeSymmetric wallBody;
    wallBody.profile = wallOutline.profile; wallBody.plane = wallOutline.plane; wallBody.distance = inputs.wallThickness;
    module Geometry.Assembly.Component wallPart;
    wallPart.solids = [wallBody.solid];
    wallPart.name = "Wall";
    module Geometry.Points.PointXYZ partOrigin;
    partOrigin.x = 0 mm; partOrigin.y = 0 mm; partOrigin.z = 0 mm;
    module Geometry.Joints.JointOrigin wallFoot;
    wallFoot.solid = wallPart.parts[0]; wallFoot.at = partOrigin.point; wallFoot.name = "foot";

    // ---- gusset, drawn at its own origin: the right-angle corner at 0, one leg back along -y, one leg up z, gussetThickness along x
    module Geometry.Planes.StandardPlane side;
    side.orientation = "YZ";
    module Geometry.Sketches.Sketch gussetOutline;
    gussetOutline.plane = side.plane;
    gussetOutline.entities = ["point a 0 0", "point b -0.03 0", "point c 0 0.03", "line foot a b", "line slope b c", "line back c a",
      "coincident O a", "horizontal foot", "vertical back", "dim dx b a #0", "dim dy a c #0"];
    gussetOutline.dimensions = [inputs.gussetLeg];
    module Geometry.Solids.ExtrudeSymmetric gussetBody;
    gussetBody.profile = gussetOutline.profile; gussetBody.plane = gussetOutline.plane; gussetBody.distance = inputs.gussetThickness;
    module Geometry.Assembly.Component gussetPart;
    gussetPart.solids = [gussetBody.solid];
    gussetPart.name = "Gusset";
    module Geometry.Joints.JointOrigin gussetCorner;
    gussetCorner.solid = gussetPart.parts[0]; gussetCorner.at = partOrigin.point; gussetCorner.name = "corner";

    // ---- the mates: each part's own frame onto the frame the plate gives (rigid), so both follow the plate when it changes
    module Geometry.Joints.OriginJoint wallOnBase;
    wallOnBase.solid = wallFoot.solid; wallOnBase.origin = "foot"; wallOnBase.parent = plateFrames.solid; wallOnBase.parentOrigin = "wallSeat";
    module Geometry.Joints.OriginJoint gussetOnBase;
    gussetOnBase.solid = gussetCorner.solid; gussetOnBase.origin = "corner"; gussetOnBase.parent = plateFrames.solid; gussetOnBase.parentOrigin = "gussetSeat";
  }
}
