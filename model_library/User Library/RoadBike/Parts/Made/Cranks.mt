MT Cranks {
  // A part of the RoadBike: drawn with the spindle on the origin along Y (+Y is the drive side), the right arm along +X.
  descriptor { role Part; version "0.2"; usage Template; }

  about { summary "A compact road crankset as its real pieces: the right arm with its four-arm spider and the 24 mm spindle (one forging), the left arm, a 50 and a 34 tooth chainring on the 110 mm bolt circle, and four chainring bolts through real holes in both rings and the spider. Each arm tapers from a 40 mm boss round the spindle to a 26 mm pedal eye, 15 mm thick with rounded edges, the eye drilled 14 mm for the pedal's 9/16 in thread. The spider's arms lie between the rings: the big ring bolts to their outer face, the small ring to a standoff on their inner face. The big ring is on the 44.3 mm chainline, the small one 5 mm inboard. Bodies, in order: right arm with spider and spindle, left arm, big ring, small ring, four bolts."; }

  outputs {
    output List<Solid> solids source steps.bodies;
  }

  parameters {
    parameter Length crankLength domain [0.155 m,0.185 m] default 0.1725 m;
    parameter Integer bigRing domain [44,56] default 50;
    parameter Integer smallRing domain [30,40] default 34;
  }

  steps {
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Points.PointXYZ axisA;
    axisA.x = 0 m; axisA.y = -0.08 m; axisA.z = 0 m;
    module Geometry.Points.PointXYZ axisB;
    axisB.x = 0 m; axisB.y = 0.08 m; axisB.z = 0 m;
    module Geometry.Curves.TwoPointLine axis;
    axis.startPoint = axisA.point; axis.endPoint = axisB.point;

    // ---- one arm (the right one): one outline round the spindle boss (20 mm radius) and the pedal eye (13 mm), its sides tangent to
    //      both, the eye drilled 14 mm for the pedal thread; 15 mm thick, every edge rounded 2.5 mm (3 mm would not fit the 6 mm wall round the eye)
    module Geometry.Sketches.Sketch armOutline;
    armOutline.plane = front.plane;
    armOutline.entities = [
      "point eye 172.5mm 0mm", "point a 0.8mm 20mm", "point b 173mm 13mm", "point c 173mm -13mm", "point d 0.8mm -20mm",
      "arc bossArc O a d", "arc eyeArc eye c b", "line top a b", "line bottom c d",
      "circle pedalThread eye 7mm",
      "dim dx O eye #0", "dim dy O eye 0mm",
      "tangent top bossArc", "tangent top eyeArc", "tangent bottom bossArc", "tangent bottom eyeArc",
      "dim radius bossArc 20mm", "dim radius eyeArc 13mm"
    ];
    armOutline.dimensions = [inputs.crankLength];
    module Geometry.Solids.ExtrudeClosedProfile armBlank;
    armBlank.profile = armOutline.profile; armBlank.plane = front.plane;
    armBlank.startOffset = -0.075 m; armBlank.distance = 0.015 m;
    module Geometry.Operations.FilletEdges arm;
    arm.solid = armBlank.solid; arm.radius = 0.0025 m;
    // the left arm: the same arm half a turn round the spindle, on the other side
    module Geometry.Operations.RotateSolid leftArmTurned;
    leftArmTurned.solid = arm.solid; leftArmTurned.axis = axis.line; leftArmTurned.angle = 180 deg;
    module Geometry.Points.PointXYZ mirrorAt;
    mirrorAt.x = 0 m; mirrorAt.y = 0 m; mirrorAt.z = 0 m;
    module Geometry.Operations.MirrorSolid leftArmMirrored;
    leftArmMirrored.solid = leftArmTurned.solid; leftArmMirrored.point = mirrorAt.point; leftArmMirrored.nx = 0; leftArmMirrored.ny = 1; leftArmMirrored.nz = 0;
    // bored 24 mm for the spindle, which ends 5 mm inside it
    module Geometry.Points.PointXYZ leftBoreBase;
    leftBoreBase.x = 0 m; leftBoreBase.y = -0.076 m; leftBoreBase.z = 0 m;
    module Geometry.Solids.CylinderAt leftBore;
    leftBore.base = leftBoreBase.point; leftBore.direction = "Y"; leftBore.height = 0.018 m; leftBore.radius = 0.012 m;
    module Geometry.Boolean.BooleanDifference leftArmBored;
    leftArmBored.target = leftArmMirrored.solid; leftArmBored.tool = leftBore.solid;
    module Geometry.Operations.AssignMaterial leftArmAl;
    leftArmAl.solid = leftArmBored.solid; leftArmAl.material = "Aluminium 7075"; leftArmAl.colour = "#34353a"; leftArmAl.finish = "anodised";
    module Geometry.Operations.SetProperty leftArm;
    leftArm.solid = leftArmAl.solid; leftArm.name = "Name"; leftArm.value = "Crank arm left";

    // ---- spindle (24 mm, from inside the left arm to inside the right) and the spider: a 64 mm hub behind the right arm, four 24 mm
    //      arms out to the 110 mm bolt circle lying between the rings (1.8 mm thick there), a 13 mm standoff under each for the small ring
    module Geometry.Points.PointXYZ spindleBase;
    spindleBase.x = 0 m; spindleBase.y = -0.07 m; spindleBase.z = 0 m;
    module Geometry.Solids.CylinderAt spindle;
    spindle.base = spindleBase.point; spindle.direction = "Y"; spindle.height = 0.14 m; spindle.radius = 0.012 m;
    module Geometry.Points.PointXYZ spiderHubBase;
    spiderHubBase.x = 0 m; spiderHubBase.y = 0.0415 m; spiderHubBase.z = 0 m;
    module Geometry.Solids.CylinderAt spiderHub;
    spiderHub.base = spiderHubBase.point; spiderHub.direction = "Y"; spiderHub.height = 0.0185 m; spiderHub.radius = 0.032 m;
    module Geometry.Sketches.Sketch spiderArmOutline;
    spiderArmOutline.plane = front.plane;
    spiderArmOutline.entities = ["point boltA 38.891mm 38.891mm", "slot spiderArm O boltA 24mm"];
    module Geometry.Solids.ExtrudeClosedProfile spiderArm;
    spiderArm.profile = spiderArmOutline.profile; spiderArm.plane = front.plane;
    spiderArm.startOffset = -0.0433 m; spiderArm.distance = 0.0018 m;
    module Geometry.Operations.CircularPattern spiderArms;
    spiderArms.solid = spiderArm.solid; spiderArms.axis = axis.line; spiderArms.count = 4;
    module Geometry.Points.PointXYZ standoffBase;
    standoffBase.x = 0.038891 m; standoffBase.y = 0.0403 m; standoffBase.z = 0.038891 m;
    module Geometry.Solids.CylinderAt standoff;
    standoff.base = standoffBase.point; standoff.direction = "Y"; standoff.height = 0.0012 m; standoff.radius = 0.0065 m;
    module Geometry.Operations.CircularPattern standoffs;
    standoffs.solid = standoff.solid; standoffs.axis = axis.line; standoffs.count = 4;
    let List<Solid> spiderPieces = [spiderHub.solid];
    for each piece in spiderArms.solids { append piece to spiderPieces; }
    for each piece in standoffs.solids { append piece to spiderPieces; }
    module Geometry.Boolean.BooleanUnion rightJoined;
    rightJoined.target = arm.solid; rightJoined.tool = spindle.solid; rightJoined.tools = spiderPieces;

    // the four bolt holes (8.2 mm) through the spider and both rings, on the 110 mm circle
    module Geometry.Points.PointXYZ boltHoleBase;
    boltHoleBase.x = 0.038891 m; boltHoleBase.y = 0.036 m; boltHoleBase.z = 0.038891 m;
    module Geometry.Solids.CylinderAt boltHole;
    boltHole.base = boltHoleBase.point; boltHole.direction = "Y"; boltHole.height = 0.012 m; boltHole.radius = 0.0041 m;
    module Geometry.Operations.CircularPattern boltHoles;
    boltHoles.solid = boltHole.solid; boltHoles.axis = axis.line; boltHoles.count = 4;
    let List<Solid> holes = [];
    for each piece in boltHoles.solids { append piece to holes; }
    // the spindle is hollow: bored 19 mm from end to end
    module Geometry.Points.PointXYZ spindleBoreBase;
    spindleBoreBase.x = 0 m; spindleBoreBase.y = -0.071 m; spindleBoreBase.z = 0 m;
    module Geometry.Solids.CylinderAt spindleBore;
    spindleBore.base = spindleBoreBase.point; spindleBore.direction = "Y"; spindleBore.height = 0.134 m; spindleBore.radius = 0.0095 m;
    append spindleBore.solid to holes;
    module Geometry.Boolean.BooleanDifference rightDrilled;
    rightDrilled.target = rightJoined.solid; rightDrilled.tool = holes[0]; rightDrilled.tools = holes;
    module Geometry.Operations.AssignMaterial rightAl;
    rightAl.solid = rightDrilled.solid; rightAl.material = "Aluminium 7075"; rightAl.colour = "#34353a"; rightAl.finish = "anodised";
    module Geometry.Operations.SetProperty rightArm;
    rightArm.solid = rightAl.solid; rightArm.name = "Name"; rightArm.value = "Crank arm right with spider and spindle";

    // ---- chainrings: real tooth counts on the 12.7 mm pitch, 2 mm thick, open to 100 mm inside, drilled for the four bolts
    module Geometry.Solids.Sprocket bigBlank;
    bigBlank.cy = 0.0433 m; bigBlank.teeth = inputs.bigRing;
    bigBlank.rootRadius = inputs.bigRing * 0.00202 m - 0.0039 m; bigBlank.tipRadius = inputs.bigRing * 0.00202 m + 0.0024 m;
    bigBlank.thickness = 0.002 m; bigBlank.boreRadius = 0.048 m; bigBlank.material = "Aluminium 7075";
    module Geometry.Boolean.BooleanDifference bigDrilled;
    bigDrilled.target = bigBlank.solid; bigDrilled.tool = holes[0]; bigDrilled.tools = holes;
    module Geometry.Operations.AssignMaterial bigAl;
    bigAl.solid = bigDrilled.solid; bigAl.material = "Aluminium 7075"; bigAl.colour = "#c6c9ce";
    module Geometry.Operations.SetProperty bigChainring;
    bigChainring.solid = bigAl.solid; bigChainring.name = "Name"; bigChainring.value = "Chainring outer 110 BCD";
    module Geometry.Solids.Sprocket smallBlank;
    smallBlank.cy = 0.0383 m; smallBlank.teeth = inputs.smallRing;
    smallBlank.rootRadius = inputs.smallRing * 0.00202 m - 0.0039 m; smallBlank.tipRadius = inputs.smallRing * 0.00202 m + 0.0024 m;
    smallBlank.thickness = 0.002 m; smallBlank.boreRadius = 0.048 m; smallBlank.material = "Aluminium 7075";
    module Geometry.Boolean.BooleanDifference smallDrilled;
    smallDrilled.target = smallBlank.solid; smallDrilled.tool = holes[0]; smallDrilled.tools = holes;
    module Geometry.Operations.AssignMaterial smallAl;
    smallAl.solid = smallDrilled.solid; smallAl.material = "Aluminium 7075"; smallAl.colour = "#c6c9ce";
    module Geometry.Operations.SetProperty smallChainring;
    smallChainring.solid = smallAl.solid; smallChainring.name = "Name"; smallChainring.value = "Chainring inner 110 BCD";

    // ---- chainring bolts: an 8 mm sleeve through the small ring, the standoff, the spider and the big ring, a 10 mm head on each end
    module Geometry.Points.PointXYZ boltBase;
    boltBase.x = 0.038891 m; boltBase.y = 0.037 m; boltBase.z = 0.038891 m;
    module Geometry.Solids.CylinderAt boltShank;
    boltShank.base = boltBase.point; boltShank.direction = "Y"; boltShank.height = 0.0096 m; boltShank.radius = 0.004 m;
    module Geometry.Solids.CylinderAt boltNut;
    boltNut.base = boltBase.point; boltNut.direction = "Y"; boltNut.height = 0.0013 m; boltNut.radius = 0.005 m;
    module Geometry.Points.PointXYZ boltHeadBase;
    boltHeadBase.x = 0.038891 m; boltHeadBase.y = 0.0453 m; boltHeadBase.z = 0.038891 m;
    module Geometry.Solids.CylinderAt boltHead;
    boltHead.base = boltHeadBase.point; boltHead.direction = "Y"; boltHead.height = 0.0013 m; boltHead.radius = 0.005 m;
    module Geometry.Boolean.BooleanUnion boltJoined;
    boltJoined.target = boltShank.solid; boltJoined.tool = boltNut.solid; boltJoined.tools = [boltHead.solid];
    module Geometry.Operations.AssignMaterial boltSteel;
    boltSteel.solid = boltJoined.solid; boltSteel.material = "Steel"; boltSteel.colour = "#8d9096";
    module Geometry.Operations.SetProperty bolt;
    bolt.solid = boltSteel.solid; bolt.name = "Name"; bolt.value = "Chainring bolt M8x0.75";
    module Geometry.Operations.CircularPattern bolts;
    bolts.solid = bolt.solid; bolts.axis = axis.line; bolts.count = 4;

    let List<Solid> bodies = [rightArm.solid, leftArm.solid, bigChainring.solid, smallChainring.solid];
    for each piece in bolts.solids { append piece to bodies; }
  }
}
