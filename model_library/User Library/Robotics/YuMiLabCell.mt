MT YuMiLabCell {
  descriptor { version "0.2"; usage Instance; }
  about { summary "A lab cell of the digital-twin papers by Nambiar and co-authors (Machines 2025, Production and Manufacturing Research 2026): the ABB YuMi of YuMi.mt on a table with a microscope-slide tray, a holder for the sorted slides and a depth camera on a post. The robot is a copy of the steps of YuMi.mt, so a change there has to be made here too. ABB YuMi, IRB 14000: a two-armed collaborative robot, 7 joints per arm, 559 mm reach, 0.5 kg payload per arm, with a two-finger gripper on each arm. Forward is +X, the robot stands on the table at tableHeight. Q1 to Q7 of an arm follow the chain, which in ABB's numbering is J1, J2, J7, J3, J4, J5, J6; all zero is the zero pose of the URDF, and the defaults are a pose with both hands in front. Each finger opens 0 to 25 mm. Joint positions and limits: yumi_description (Orebro University, commit fb7f57d, BSD-2-Clause), checked against yumi-crew (commit 93cb168, Apache-2.0) and ABB data, except that joint 3 stands 40.5 mm off the axis of joint 7 as ABB gives it (the ROS files say 41.88). Shapes were measured from the meshes of those two packages and drawn here with arcs, lines and smooth skins; no mesh is used. Masses: ABB gives 38 kg for the robot; how it is shared between the parts, and the 0.25 kg of each gripper, are estimates here, not ABB data. Left out: the logo, the cap screws, the sockets in detail and the two guide pins under the feet (their place is not confirmed). The tool point stored in Stations/YuMiLabCell.station.json is the face of the bare flange, given from the tip of the hand, so it holds only while the grippers are fitted."; }
  outputs {
    output Solid body source steps.bodyLifted.solid;
    output Solid basePlate source steps.baseLifted.solid;
    output List<Solid> fittings source steps.fittings;
    output List<Solid> leftArm source steps.leftArm;
    output List<Solid> rightArm source steps.rightArm;
    output Solid tableTop source steps.tableTop.solid;
    output Solid tableLegA source steps.tableLegA.solid;
    output Solid tableLegB source steps.tableLegB.solid;
    output Solid tableLegC source steps.tableLegC.solid;
    output Solid tableLegD source steps.tableLegD.solid;
    output Solid trayBase source steps.trayBase.solid;
    output Solid trayWallA source steps.trayWallA.solid;
    output Solid trayWallB source steps.trayWallB.solid;
    output Solid trayWallC source steps.trayWallC.solid;
    output Solid trayWallD source steps.trayWallD.solid;
    output Solid holderA source steps.holderA.solid;
    output Solid holderB source steps.holderB.solid;
    output Solid cameraPost source steps.cameraPost.solid;
    output Solid cameraArm source steps.cameraArm.solid;
    output Solid cameraBody source steps.cameraBody.solid;
    output Solid cameraGlass source steps.cameraGlass.solid;
    output Solid cameraLensLeft source steps.cameraLensLeft.solid;
    output Solid cameraProjector source steps.cameraProjector.solid;
    output Solid cameraLensRight source steps.cameraLensRight.solid;
    output Solid cameraRgb source steps.cameraRgb.solid;
    output Solid slideA1 source steps.slideA1.solid;
    output Solid slideA2 source steps.slideA2.solid;
    output Solid slideA3 source steps.slideA3.solid;
    output Solid slideA4 source steps.slideA4.solid;
    output Solid slideA5 source steps.slideA5.solid;
    output Solid labelA1 source steps.labelA1.solid;
    output Solid labelA2 source steps.labelA2.solid;
    output Solid labelA3 source steps.labelA3.solid;
    output Solid labelA4 source steps.labelA4.solid;
    output Solid labelA5 source steps.labelA5.solid;
    output Solid slideB1 source steps.slideB1.solid;
    output Solid slideB2 source steps.slideB2.solid;
    output Solid slideB3 source steps.slideB3.solid;
    output Solid labelB1 source steps.labelB1.solid;
    output Solid labelB2 source steps.labelB2.solid;
    output Solid labelB3 source steps.labelB3.solid;
  }
  parameters {
    // Joint angles, in the order of the chain. The limits are ABB's.
    parameter Angle leftQ1 domain [-168.5 deg, 168.5 deg] default 0 deg;   // J1
    parameter Angle leftQ2 domain [-143.5 deg, 43.5 deg] default -130 deg;   // J2
    parameter Angle leftQ3 domain [-168.5 deg, 168.5 deg] default 135 deg;   // J7
    parameter Angle leftQ4 domain [-123.5 deg, 80 deg] default 30 deg;   // J3
    parameter Angle leftQ5 domain [-290 deg, 290 deg] default 0 deg;   // J4
    parameter Angle leftQ6 domain [-88 deg, 138 deg] default 40 deg;   // J5
    parameter Angle leftQ7 domain [-229 deg, 229 deg] default 0 deg;   // J6
    parameter Length leftGrip domain [0 m, 0.025 m] default 0.012 m;   // how far each finger is open
    parameter Angle rightQ1 domain [-168.5 deg, 168.5 deg] default 0 deg;   // J1
    parameter Angle rightQ2 domain [-143.5 deg, 43.5 deg] default -130 deg;   // J2
    parameter Angle rightQ3 domain [-168.5 deg, 168.5 deg] default -135 deg;   // J7
    parameter Angle rightQ4 domain [-123.5 deg, 80 deg] default 30 deg;   // J3
    parameter Angle rightQ5 domain [-290 deg, 290 deg] default 0 deg;   // J4
    parameter Angle rightQ6 domain [-88 deg, 138 deg] default 40 deg;   // J5
    parameter Angle rightQ7 domain [-229 deg, 229 deg] default 0 deg;   // J6
    parameter Length rightGrip domain [0 m, 0.025 m] default 0.012 m;   // how far each finger is open
    parameter Boolean grippers default true;   // false: bare flanges
    // Radii of the four round housings, the rounds of their caps and the light discs on them
    parameter Length shoulderRadius domain [40 mm, 50 mm] default 47.5 mm;
    parameter Length elbowRadius domain [40 mm, 50 mm] default 47 mm;
    parameter Length capRound domain [1 mm, 6 mm] default 4 mm;
    parameter Length shoulderDiscRadius domain [20 mm, 36 mm] default 31 mm;
    parameter Length elbowDiscRadius domain [10 mm, 24 mm] default 17 mm;
    parameter String bodyColour default "Polycarbonate #e9ebec";
    parameter String armColour default "Polycarbonate #55585c";
    parameter String capColour default "Polycarbonate #6b6e72";
    parameter String discColour default "Polycarbonate #d5d8da";
    parameter String seamColour default "Polycarbonate #f4f5f5";
    parameter String gripperColour default "Polycarbonate #eceeef";
    parameter String fingerColour default "Polycarbonate #3c3f43";
    parameter String cabinetColour default "Aluminium 6061 #d7dadc";
    // The mounting holes in the toes
    parameter Length footHole domain [3 mm, 9 mm] default 6 mm;
    parameter Length footSeat domain [6 mm, 16 mm] default 10.5 mm;
    parameter Length tableHeight domain [0.4 m, 1.2 m] default 0.75 m;
    parameter String tableColour default "Oak";
    parameter String trayColour default "Aluminium 6061";
    parameter String slideColour default "Glass";
    parameter String labelColour default "Polycarbonate #eef0f2";
    parameter String cameraColour default "Aluminium 6061 #c4c7cc";
    parameter String cameraGlassColour default "Polycarbonate #16171a";
  }
  steps {
    // ==== the robot: the steps of YuMi.mt, copied, standing on the table. It is a copy because Motion and Robotics read joint steps only at the
    // top level of a model: with the robot as a module inside this one they had to guess the joints and lost the right gripper.
    let Length footHeight = inputs.tableHeight + 100 mm;
    module Geometry.Points.PointXYZ origin;
    module Geometry.Planes.StandardPlane front; front.orientation = "XZ";
    module Geometry.Planes.StandardPlane side; side.orientation = "YZ";
    module Geometry.Planes.StandardPlane top; top.orientation = "XY";
    // ==== One arm, drawn once at zero angles in the frame of joint 1 (its axis up along z, the forearm towards -x). Both arms are copies of it.
    // ---- the four round housings of an arm: links 1 to 4 end in one design, drawn on the XZ plane where the arm stands at zero.
    // Its outline goes round two circles: the large one is on the joint axis, the small one leans towards the rest of the link.
    module Geometry.Sketches.Sketch outline1; outline1.plane = front.plane;
    outline1.sizes = [r1 = inputs.shoulderRadius, r2 = 32 mm];
    outline1.entities = ["point c 30.000mm 100.000mm fixed", "point d 4.000mm 74.000mm fixed", "point a1 46.299mm 55.384mm", "point a2 14.980mm 43.943mm", "point b1 -14.616mm 116.299mm", "point b2 -26.057mm 84.980mm", "arc big c a1 b1", "line low b1 b2", "arc small d b2 a2", "line up a2 a1", "tangent big low", "tangent low small", "tangent small up", "tangent up big", "dim radius big r1", "dim radius small r2"];
    module Geometry.Sketches.Sketch inner1; inner1.plane = front.plane;
    inner1.sizes = [r1 = inputs.shoulderRadius - 1.6 mm, r2 = 30.4 mm];
    inner1.entities = ["point c 30.000mm 100.000mm fixed", "point d 4.000mm 74.000mm fixed", "point a1 45.750mm 56.887mm", "point a2 14.431mm 45.446mm", "point b1 -13.113mm 115.750mm", "point b2 -24.554mm 84.431mm", "arc big c a1 b1", "line low b1 b2", "arc small d b2 a2", "line up a2 a1", "tangent big low", "tangent low small", "tangent small up", "tangent up big", "dim radius big r1", "dim radius small r2"];
    module Geometry.Sketches.Sketch outline2; outline2.plane = front.plane;
    outline2.sizes = [r1 = inputs.shoulderRadius, r2 = 32 mm];
    outline2.entities = ["point c 30.000mm 100.000mm fixed", "point d 6.000mm 126.000mm fixed", "point a1 -15.490mm 86.327mm", "point a2 -24.646mm 116.789mm", "point b1 47.263mm 144.252mm", "point b2 17.630mm 155.812mm", "arc big c a1 b1", "line low b1 b2", "arc small d b2 a2", "line up a2 a1", "tangent big low", "tangent low small", "tangent small up", "tangent up big", "dim radius big r1", "dim radius small r2"];
    module Geometry.Sketches.Sketch inner2; inner2.plane = front.plane;
    inner2.sizes = [r1 = inputs.shoulderRadius - 1.6 mm, r2 = 30.4 mm];
    inner2.entities = ["point c 30.000mm 100.000mm fixed", "point d 6.000mm 126.000mm fixed", "point a1 -13.957mm 86.788mm", "point a2 -23.113mm 117.249mm", "point b1 46.681mm 142.762mm", "point b2 17.048mm 154.321mm", "arc big c a1 b1", "line low b1 b2", "arc small d b2 a2", "line up a2 a1", "tangent big low", "tangent low small", "tangent small up", "tangent up big", "dim radius big r1", "dim radius small r2"];
    module Geometry.Sketches.Sketch outline3; outline3.plane = front.plane;
    outline3.sizes = [r1 = inputs.elbowRadius, r2 = 30 mm];
    outline3.entities = ["point c -40.500mm 351.560mm fixed", "point d -14.000mm 335.000mm fixed", "point a1 2.082mm 371.453mm", "point a2 13.180mm 347.698mm", "point b1 -39.716mm 304.567mm", "point b2 -13.499mm 305.004mm", "arc big c a1 b1", "line low b1 b2", "arc small d b2 a2", "line up a2 a1", "tangent big low", "tangent low small", "tangent small up", "tangent up big", "dim radius big r1", "dim radius small r2"];
    module Geometry.Sketches.Sketch inner3; inner3.plane = front.plane;
    inner3.sizes = [r1 = inputs.elbowRadius - 1.6 mm, r2 = 28.4 mm];
    inner3.entities = ["point c -40.500mm 351.560mm fixed", "point d -14.000mm 335.000mm fixed", "point a1 0.633mm 370.776mm", "point a2 11.731mm 347.021mm", "point b1 -39.742mm 306.166mm", "point b2 -13.526mm 306.604mm", "arc big c a1 b1", "line low b1 b2", "arc small d b2 a2", "line up a2 a1", "tangent big low", "tangent low small", "tangent small up", "tangent up big", "dim radius big r1", "dim radius small r2"];
    module Geometry.Sketches.Sketch outline4; outline4.plane = front.plane;
    outline4.sizes = [r1 = inputs.elbowRadius, r2 = 31 mm];
    outline4.entities = ["point c -40.500mm 351.560mm fixed", "point d -66.000mm 377.000mm fixed", "point a1 -85.020mm 336.495mm", "point a2 -95.364mm 367.063mm", "point b1 -25.540mm 396.115mm", "point b2 -56.133mm 406.388mm", "arc big c a1 b1", "line low b1 b2", "arc small d b2 a2", "line up a2 a1", "tangent big low", "tangent low small", "tangent small up", "tangent up big", "dim radius big r1", "dim radius small r2"];
    module Geometry.Sketches.Sketch inner4; inner4.plane = front.plane;
    inner4.sizes = [r1 = inputs.elbowRadius - 1.6 mm, r2 = 29.4 mm];
    inner4.entities = ["point c -40.500mm 351.560mm fixed", "point d -66.000mm 377.000mm fixed", "point a1 -83.504mm 337.008mm", "point a2 -93.849mm 367.576mm", "point b1 -26.049mm 394.599mm", "point b2 -56.642mm 404.871mm", "arc big c a1 b1", "line low b1 b2", "arc small d b2 a2", "line up a2 a1", "tangent big low", "tangent low small", "tangent small up", "tangent up big", "dim radius big r1", "dim radius small r2"];
    let List<ClosedProfile> outlines = [outline1.profile, outline2.profile, outline3.profile, outline4.profile];
    let List<ClosedProfile> inners = [inner1.profile, inner2.profile, inner3.profile, inner4.profile];
    let List<Real> away = [1, -1, 1, -1];                          // links 1 and 3 have their cap towards -Y, links 2 and 4 towards +Y
    let List<Length> axisX = [30 mm, 30 mm, -40.5 mm, -40.5 mm];   // where the joint axis of the housing stands
    let List<Length> axisZ = [100 mm, 100 mm, 351.56 mm, 351.56 mm];
    let List<Length> from = [11 mm, 10 mm, 10.5 mm, 10 mm];        // the housing runs from here ...
    let List<Length> to = [53 mm, 53 mm, 51.5 mm, 51.5 mm];        // ... to the seam under its cap
    let List<Length> capEnd = [78 mm, 78 mm, 79 mm, 78.2 mm];
    let List<Length> wide = [73 mm, 73 mm, 63 mm, 73 mm];          // the cone that shapes the cap: its radius at the seam ...
    let List<Length> narrow = [37 mm, 37 mm, 25 mm, 24 mm];        // ... and at the end
    let List<Length> discRadius = [inputs.shoulderDiscRadius, inputs.shoulderDiscRadius, inputs.elbowDiscRadius, inputs.elbowDiscRadius];
    let List<Length> discDepth = [5 mm, 8 mm, 9 mm, 6 mm];         // how far the disc sits below the rim of the cap
    let List<Solid> housings = [];
    let List<Solid> seams = [];
    let List<Solid> caps = [];
    let List<Solid> discs = [];
    for each i in range(4) {
      module Geometry.Solids.ExtrudeClosedProfile housing; housing.profile = outlines[i]; housing.plane = front.plane;
      housing.startOffset = away[i] * from[i]; housing.distance = away[i] * (to[i] - from[i]);
      module Geometry.Solids.ExtrudeClosedProfile seam; seam.profile = inners[i]; seam.plane = front.plane;
      seam.startOffset = away[i] * (to[i] - 2 mm); seam.distance = away[i] * 5 mm;
      module Geometry.Solids.ExtrudeClosedProfile capBlank; capBlank.profile = outlines[i]; capBlank.plane = front.plane;
      capBlank.startOffset = away[i] * (to[i] + 1.6 mm); capBlank.distance = away[i] * (capEnd[i] - to[i] - 1.6 mm);
      module Geometry.Points.PointXYZ coneA; coneA.x = axisX[i]; coneA.y = 0 mm - away[i] * to[i]; coneA.z = axisZ[i];
      module Geometry.Points.PointXYZ coneB; coneB.x = axisX[i]; coneB.y = 0 mm - away[i] * capEnd[i]; coneB.z = axisZ[i];
      module Geometry.Curves.TwoPointLine coneAxis; coneAxis.startPoint = coneA.point; coneAxis.endPoint = coneB.point;
      module Geometry.Solids.Cone cone; cone.axis = coneAxis.line; cone.radiusStart = wide[i]; cone.radiusEnd = narrow[i];
      module Geometry.Boolean.BooleanIntersection dome; dome.target = capBlank.solid; dome.tool = cone.solid;
      module Geometry.Solids.CylinderAt recess; recess.base = coneB.point; recess.direction = "Y"; recess.radius = discRadius[i]; recess.height = away[i] * discDepth[i];
      module Geometry.Boolean.BooleanDifference dished; dished.target = dome.solid; dished.tool = recess.solid;
      module Geometry.Operations.FilletEdges rim; rim.solid = dished.solid; rim.radius = inputs.capRound;
      rim.at = [Pick(axisX[i] + narrow[i], 0 mm - away[i] * capEnd[i], axisZ[i])];
      module Geometry.Points.PointXYZ discAt; discAt.x = axisX[i]; discAt.y = 0 mm - away[i] * (capEnd[i] - discDepth[i]); discAt.z = axisZ[i];
      module Geometry.Solids.CylinderAt disc; disc.base = discAt.point; disc.direction = "Y"; disc.radius = discRadius[i]; disc.height = 0 mm - away[i] * 1.5 mm;
      append housing.solid to housings;
      append seam.solid to seams;
      append rim.solid to caps;
      append disc.solid to discs;
    }
    // ---- link 1: a flared collar on the body, a saddle for link 2 to turn in, and the shoulder housing on one side
    module Geometry.Sketches.Sketch collarOutline; collarOutline.plane = front.plane;
    collarOutline.entities = ["point p1 0.000mm -20.000mm", "point p2 36.000mm -20.000mm", "point p3 36.000mm 0.000mm", "point p4 61.500mm 0.000mm", "point p5 49.500mm 22.000mm", "point p6 1.818mm -18.281mm", "point p7 0.000mm 22.000mm", "line e0 p1 p2", "line e1 p2 p3", "line e2 p3 p4", "arc e3 p6 p4 p5", "line e4 p5 p7", "line e5 p7 p1"];
    module Geometry.Points.PointXYZ upA; upA.x = 0 mm; upA.y = 0 mm; upA.z = 0 mm;
    module Geometry.Points.PointXYZ upB; upB.x = 0 mm; upB.y = 0 mm; upB.z = 100 mm;
    module Geometry.Curves.TwoPointLine up; up.startPoint = upA.point; up.endPoint = upB.point;
    module Geometry.Solids.RevolveProfile collar; collar.profile = collarOutline.profile; collar.axis = up.line;
    module Geometry.Sketches.Sketch neckOutline1; neckOutline1.plane = front.plane;
    neckOutline1.entities = ["point p1 -47.500mm 20.000mm", "point p2 -47.500mm 45.000mm", "point p3 14.000mm 144.700mm", "point p4 90.278mm 28.830mm", "point p5 30.000mm 100.000mm", "point p6 64.000mm 67.000mm", "point p7 47.500mm 42.000mm", "point p8 86.452mm 34.237mm", "point p9 47.500mm 20.000mm", "line e0 p1 p2", "arc e1 p4 p2 p3 cw", "line e2 p3 p5", "line e3 p5 p6", "arc e4 p8 p6 p7", "line e5 p7 p9", "line e6 p9 p1"];
    module Geometry.Solids.ExtrudeClosedProfile neckSlab1; neckSlab1.profile = neckOutline1.profile; neckSlab1.plane = front.plane; neckSlab1.startOffset = 11 mm; neckSlab1.distance = 42 mm;
    module Geometry.Points.PointXYZ neckRound1At; neckRound1At.x = 0 mm; neckRound1At.y = 0 mm; neckRound1At.z = 20 mm;
    module Geometry.Solids.CylinderAt neckRound1; neckRound1.base = neckRound1At.point; neckRound1.direction = "Z"; neckRound1.radius = 47.5 mm; neckRound1.height = 130 mm;
    module Geometry.Boolean.BooleanIntersection neck1; neck1.target = neckSlab1.solid; neck1.tool = neckRound1.solid;
    module Geometry.Points.PointXYZ saddleBlank1At; saddleBlank1At.x = 0 mm; saddleBlank1At.y = 0 mm; saddleBlank1At.z = 20 mm;
    module Geometry.Solids.CylinderAt saddleBlank1; saddleBlank1.base = saddleBlank1At.point; saddleBlank1.direction = "Z"; saddleBlank1.radius = 47.5 mm; saddleBlank1.height = 45 mm;
    module Geometry.Points.PointXYZ saddleAt1; saddleAt1.x = 0 mm; saddleAt1.y = 0 mm; saddleAt1.z = 34 mm;
    module Geometry.Planes.PlaneThroughPointNormal saddleTop1; saddleTop1.point = saddleAt1.point; saddleTop1.nx = 0.2; saddleTop1.nz = 1;
    module Geometry.Operations.TrimByPlane saddle1; saddle1.solid = saddleBlank1.solid; saddle1.plane = saddleTop1.plane; saddle1.keep = "below";
    module Geometry.Operations.FilletEdges saddleSoft1; saddleSoft1.solid = saddle1.solid; saddleSoft1.radius = 7 mm; saddleSoft1.at = [Pick(0 mm, 47.5 mm, 34 mm)];
    module Geometry.Boolean.BooleanUnion shell1; shell1.target = collar.solid; shell1.tool = saddleSoft1.solid; shell1.tools = [neck1.solid, housings[0]];
    module Geometry.Operations.AssignMaterial link1ShellPaint; link1ShellPaint.solid = shell1.solid; link1ShellPaint.material = inputs.bodyColour;
    module Geometry.Operations.SetProperty link1Shell; link1Shell.solid = link1ShellPaint.solid; link1Shell.name = "Mass"; link1Shell.value = "0.5263 kg";
    module Geometry.Operations.AssignMaterial link1SeamPaint; link1SeamPaint.solid = seams[0]; link1SeamPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty link1Seam; link1Seam.solid = link1SeamPaint.solid; link1Seam.name = "Mass"; link1Seam.value = "0.0261 kg";
    module Geometry.Operations.AssignMaterial link1CapPaint; link1CapPaint.solid = caps[0]; link1CapPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty link1Cap; link1Cap.solid = link1CapPaint.solid; link1Cap.name = "Mass"; link1Cap.value = "0.1021 kg";
    module Geometry.Operations.AssignMaterial link1DiscPaint; link1DiscPaint.solid = discs[0]; link1DiscPaint.material = inputs.discColour;
    module Geometry.Operations.SetProperty link1Disc; link1Disc.solid = link1DiscPaint.solid; link1Disc.name = "Mass"; link1Disc.value = "0.0030 kg";
    // ---- link 2: the drum that turns on link 1, a neck round it and the upper arm sleeve
    module Geometry.Points.PointXYZ drum2At; drum2At.x = 30 mm; drum2At.y = -10.5 mm; drum2At.z = 100 mm;
    module Geometry.Solids.CylinderAt drum2; drum2.base = drum2At.point; drum2.direction = "Y"; drum2.radius = 47 mm; drum2.height = 22 mm;
    module Geometry.Sketches.Sketch neckOutline2; neckOutline2.plane = front.plane;
    neckOutline2.entities = ["point p1 -14.000mm 82.000mm", "point p2 -33.500mm 155.000mm", "point p3 94.725mm 150.148mm", "point p4 -33.500mm 186.000mm", "point p5 33.500mm 186.000mm", "point p6 33.500mm 174.000mm", "point p7 64.000mm 133.000mm", "point p8 87.207mm 182.109mm", "point p9 30.000mm 100.000mm", "arc e0 p3 p1 p2 cw", "line e1 p2 p4", "line e2 p4 p5", "line e3 p5 p6", "arc e4 p8 p6 p7", "line e5 p7 p9", "line e6 p9 p1"];
    module Geometry.Solids.ExtrudeClosedProfile neckSlab2; neckSlab2.profile = neckOutline2.profile; neckSlab2.plane = front.plane; neckSlab2.startOffset = -53 mm; neckSlab2.distance = 98 mm;
    module Geometry.Sketches.Sketch neckOval2; neckOval2.plane = top.plane; neckOval2.sizes = [a = 33.5 mm, b = 42.5 mm]; neckOval2.entities = ["point c 0mm 0mm fixed", "ellipse rim c a b"];
    module Geometry.Solids.ExtrudeClosedProfile neckRound2; neckRound2.profile = neckOval2.profile; neckRound2.plane = top.plane; neckRound2.startOffset = 80 mm; neckRound2.distance = 106 mm;
    module Geometry.Boolean.BooleanIntersection neckFull2; neckFull2.target = neckSlab2.solid; neckFull2.tool = neckRound2.solid;
    module Geometry.Points.PointXYZ clear2At; clear2At.x = 30 mm; clear2At.y = -60 mm; clear2At.z = 100 mm;
    module Geometry.Solids.CylinderAt clear2; clear2.base = clear2At.point; clear2.direction = "Y"; clear2.radius = 70 mm; clear2.height = 70 mm;
    module Geometry.Points.PointXYZ under2At; under2At.x = -60 mm; under2At.y = -60 mm; under2At.z = 60 mm;
    module Geometry.Solids.Box under2; under2.corner = under2At.point; under2.sizeX = 160 mm; under2.sizeY = 70 mm; under2.sizeZ = 100 mm;
    module Geometry.Boolean.BooleanDifference neck2; neck2.target = neckFull2.solid; neck2.tool = clear2.solid; neck2.tools = [under2.solid];
    module Geometry.Boolean.BooleanUnion shell2; shell2.target = neck2.solid; shell2.tool = housings[1]; shell2.tools = [drum2.solid];
    // the sleeve: a smooth skin over oval sections, in two covers with the core showing between them
    let List<Length> sleeve2At = [182 mm, 200 mm, 222 mm, 245 mm, 263.5 mm];      // where each section stands
    let List<Length> sleeve2A = [35 mm, 40 mm, 47.5 mm, 53 mm, 51.8 mm];       // its two half-widths
    let List<Length> sleeve2B = [45 mm, 47 mm, 50.2 mm, 53.4 mm, 52 mm];
    let List<ClosedProfile> sleeve2Rings = [];
    for each i in range(5) {
      module Geometry.Planes.OffsetPlane at; at.plane = top.plane; at.distance = sleeve2At[i];
      module Geometry.Sketches.Sketch ring; ring.plane = at.plane; ring.sizes = [a = sleeve2A[i], b = sleeve2B[i]]; ring.entities = ["point c 0mm 0mm fixed", "ellipse rim c a b"];
      append ring.profile to sleeve2Rings;
    }
    module Geometry.Solids.LoftOptions sleeve2; sleeve2.profiles = sleeve2Rings;
    let List<ClosedProfile> sleeve2CoreRings = [];
    for each i in range(5) {
      module Geometry.Planes.OffsetPlane at; at.plane = top.plane; at.distance = sleeve2At[i];
      module Geometry.Sketches.Sketch ring; ring.plane = at.plane; ring.sizes = [a = sleeve2A[i] - 2.2 mm, b = sleeve2B[i] - 2.2 mm]; ring.entities = ["point c 0mm 0mm fixed", "ellipse rim c a b"];
      append ring.profile to sleeve2CoreRings;
    }
    module Geometry.Solids.LoftOptions sleeve2Core; sleeve2Core.profiles = sleeve2CoreRings;
    module Geometry.Points.PointXYZ gap2At; gap2At.x = -70 mm; gap2At.y = -7.5 mm; gap2At.z = 170 mm;
    module Geometry.Solids.Box gap2; gap2.corner = gap2At.point; gap2.sizeX = 140 mm; gap2.sizeY = 15 mm; gap2.sizeZ = 100 mm;
    module Geometry.Boolean.BooleanDifference cover2; cover2.target = sleeve2.solid; cover2.tool = sleeve2Core.solid; cover2.tools = [gap2.solid]; cover2.bodies = "keep all";
    module Geometry.Points.PointXYZ sleeveEnd2At; sleeveEnd2At.x = 0 mm; sleeveEnd2At.y = 0 mm; sleeveEnd2At.z = 262 mm;
    module Geometry.Solids.CylinderAt sleeveEnd2; sleeveEnd2.base = sleeveEnd2At.point; sleeveEnd2.direction = "Z"; sleeveEnd2.radius = 48.5 mm; sleeveEnd2.height = 10.8 mm;
    module Geometry.Operations.AssignMaterial link2ShellPaint; link2ShellPaint.solid = shell2.solid; link2ShellPaint.material = inputs.bodyColour;
    module Geometry.Operations.SetProperty link2Shell; link2Shell.solid = link2ShellPaint.solid; link2Shell.name = "Mass"; link2Shell.value = "0.4115 kg";
    module Geometry.Operations.AssignMaterial link2CoverPaint; link2CoverPaint.solid = cover2.solid; link2CoverPaint.material = inputs.bodyColour;
    module Geometry.Operations.SetProperty link2Cover; link2Cover.solid = link2CoverPaint.solid; link2Cover.name = "Mass"; link2Cover.value = "0.0318 kg";
    module Geometry.Operations.AssignMaterial link2CorePaint; link2CorePaint.solid = sleeve2Core.solid; link2CorePaint.material = inputs.discColour;
    module Geometry.Operations.SetProperty link2Core; link2Core.solid = link2CorePaint.solid; link2Core.name = "Mass"; link2Core.value = "0.3643 kg";
    module Geometry.Operations.AssignMaterial link2EndPaint; link2EndPaint.solid = sleeveEnd2.solid; link2EndPaint.material = inputs.bodyColour;
    module Geometry.Operations.SetProperty link2End; link2End.solid = link2EndPaint.solid; link2End.name = "Mass"; link2End.value = "0.0533 kg";
    module Geometry.Operations.AssignMaterial link2SeamPaint; link2SeamPaint.solid = seams[1]; link2SeamPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty link2Seam; link2Seam.solid = link2SeamPaint.solid; link2Seam.name = "Mass"; link2Seam.value = "0.0258 kg";
    module Geometry.Operations.AssignMaterial link2CapPaint; link2CapPaint.solid = caps[1]; link2CapPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty link2Cap; link2Cap.solid = link2CapPaint.solid; link2Cap.name = "Mass"; link2Cap.value = "0.0957 kg";
    module Geometry.Operations.AssignMaterial link2DiscPaint; link2DiscPaint.solid = discs[1]; link2DiscPaint.material = inputs.discColour;
    module Geometry.Operations.SetProperty link2Disc; link2Disc.solid = link2DiscPaint.solid; link2Disc.name = "Mass"; link2Disc.value = "0.0030 kg";
    // ---- link 3: as link 1, one size smaller and leaning the other way, dark
    module Geometry.Points.PointXYZ ring3At; ring3At.x = 0 mm; ring3At.y = 0 mm; ring3At.z = 273.3 mm;
    module Geometry.Solids.CylinderAt ring3; ring3.base = ring3At.point; ring3.direction = "Z"; ring3.radius = 45.5 mm; ring3.height = 6.5 mm;
    module Geometry.Sketches.Sketch neckOutline3; neckOutline3.plane = front.plane;
    neckOutline3.entities = ["point p1 47.500mm 279.000mm", "point p2 47.000mm 288.000mm", "point p3 -8.000mm 386.000mm", "point p4 -126.055mm 255.311mm", "point p5 -40.500mm 351.560mm", "point p6 -67.000mm 312.000mm", "point p7 -47.500mm 290.000mm", "point p8 -75.202mm 285.088mm", "point p9 -47.500mm 279.000mm", "line e0 p1 p2", "arc e1 p4 p2 p3", "line e2 p3 p5", "line e3 p5 p6", "arc e4 p8 p6 p7 cw", "line e5 p7 p9", "line e6 p9 p1"];
    module Geometry.Solids.ExtrudeClosedProfile neckSlab3; neckSlab3.profile = neckOutline3.profile; neckSlab3.plane = front.plane; neckSlab3.startOffset = 10.8 mm; neckSlab3.distance = 40 mm;
    module Geometry.Points.PointXYZ neckRound3At; neckRound3At.x = 0 mm; neckRound3At.y = 0 mm; neckRound3At.z = 283 mm;
    module Geometry.Solids.CylinderAt neckRound3; neckRound3.base = neckRound3At.point; neckRound3.direction = "Z"; neckRound3.radius = 47.2 mm; neckRound3.height = 130 mm;
    module Geometry.Boolean.BooleanIntersection neck3; neck3.target = neckSlab3.solid; neck3.tool = neckRound3.solid;
    module Geometry.Points.PointXYZ saddleBlank3At; saddleBlank3At.x = 0 mm; saddleBlank3At.y = 0 mm; saddleBlank3At.z = 279 mm;
    module Geometry.Solids.CylinderAt saddleBlank3; saddleBlank3.base = saddleBlank3At.point; saddleBlank3.direction = "Z"; saddleBlank3.radius = 47.5 mm; saddleBlank3.height = 45 mm;
    module Geometry.Points.PointXYZ saddleAt3; saddleAt3.x = 0 mm; saddleAt3.y = 0 mm; saddleAt3.z = 299.5 mm;
    module Geometry.Planes.PlaneThroughPointNormal saddleTop3; saddleTop3.point = saddleAt3.point; saddleTop3.nx = -0.1; saddleTop3.nz = 1;
    module Geometry.Operations.TrimByPlane saddle3; saddle3.solid = saddleBlank3.solid; saddle3.plane = saddleTop3.plane; saddle3.keep = "below";
    module Geometry.Operations.FilletEdges saddleSoft3; saddleSoft3.solid = saddle3.solid; saddleSoft3.radius = 9 mm; saddleSoft3.at = [Pick(0 mm, 47.5 mm, 299.5 mm)];
    module Geometry.Boolean.BooleanUnion shell3; shell3.target = saddleSoft3.solid; shell3.tool = neck3.solid; shell3.tools = [housings[2]];
    module Geometry.Operations.AssignMaterial link3ShellPaint; link3ShellPaint.solid = shell3.solid; link3ShellPaint.material = inputs.armColour;
    module Geometry.Operations.SetProperty link3Shell; link3Shell.solid = link3ShellPaint.solid; link3Shell.name = "Mass"; link3Shell.value = "0.3382 kg";
    module Geometry.Operations.AssignMaterial link3RingPaint; link3RingPaint.solid = ring3.solid; link3RingPaint.material = inputs.seamColour;
    module Geometry.Operations.SetProperty link3Ring; link3Ring.solid = link3RingPaint.solid; link3Ring.name = "Mass"; link3Ring.value = "0.0282 kg";
    module Geometry.Operations.AssignMaterial link3SeamPaint; link3SeamPaint.solid = seams[2]; link3SeamPaint.material = inputs.seamColour;
    module Geometry.Operations.SetProperty link3Seam; link3Seam.solid = link3SeamPaint.solid; link3Seam.name = "Mass"; link3Seam.value = "0.0239 kg";
    module Geometry.Operations.AssignMaterial link3CapPaint; link3CapPaint.solid = caps[2]; link3CapPaint.material = inputs.armColour;
    module Geometry.Operations.SetProperty link3Cap; link3Cap.solid = link3CapPaint.solid; link3Cap.name = "Mass"; link3Cap.value = "0.0883 kg";
    module Geometry.Operations.AssignMaterial link3DiscPaint; link3DiscPaint.solid = discs[2]; link3DiscPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty link3Disc; link3Disc.solid = link3DiscPaint.solid; link3Disc.name = "Mass"; link3Disc.value = "0.0009 kg";
    // ---- link 4: as link 2, one size smaller; its sleeve runs along -X
    module Geometry.Points.PointXYZ drum4At; drum4At.x = -40.5 mm; drum4At.y = -10 mm; drum4At.z = 351.56 mm;
    module Geometry.Solids.CylinderAt drum4; drum4.base = drum4At.point; drum4.direction = "Y"; drum4.radius = 38 mm; drum4.height = 22 mm;
    module Geometry.Sketches.Sketch neckOutline4; neckOutline4.plane = front.plane;
    neckOutline4.entities = ["point p1 -114.000mm 428.000mm", "point p2 -84.000mm 427.000mm", "point p3 2.000mm 373.000mm", "point p4 -86.550mm 327.457mm", "point p5 -40.500mm 351.560mm", "point p6 -78.000mm 323.000mm", "point p7 -104.000mm 356.000mm", "point p8 -152.500mm 291.045mm", "point p9 -114.000mm 356.000mm", "line e0 p1 p2", "arc e1 p4 p2 p3 cw", "line e2 p3 p5", "line e3 p5 p6", "arc e4 p8 p6 p7", "line e5 p7 p9", "line e6 p9 p1"];
    module Geometry.Solids.ExtrudeClosedProfile neckSlab4; neckSlab4.profile = neckOutline4.profile; neckSlab4.plane = front.plane; neckSlab4.startOffset = -51.5 mm; neckSlab4.distance = 93.5 mm;
    module Geometry.Sketches.Sketch neckOval4; neckOval4.plane = side.plane; neckOval4.sizes = [a = 40.3 mm, b = 35.3 mm]; neckOval4.entities = ["point c 0mm 392.06mm fixed", "ellipse rim c a b"];
    module Geometry.Solids.ExtrudeClosedProfile neckRound4; neckRound4.profile = neckOval4.profile; neckRound4.plane = side.plane; neckRound4.startOffset = -114 mm; neckRound4.distance = 130 mm;
    module Geometry.Boolean.BooleanIntersection neckFull4; neckFull4.target = neckSlab4.solid; neckFull4.tool = neckRound4.solid;
    module Geometry.Points.PointXYZ clear4At; clear4At.x = -40.5 mm; clear4At.y = -60 mm; clear4At.z = 351.56 mm;
    module Geometry.Solids.CylinderAt clear4; clear4.base = clear4At.point; clear4.direction = "Y"; clear4.radius = 60 mm; clear4.height = 70 mm;
    module Geometry.Points.PointXYZ under4At; under4At.x = -97 mm; under4At.y = -60 mm; under4At.z = 300 mm;
    module Geometry.Solids.Box under4; under4.corner = under4At.point; under4.sizeX = 137 mm; under4.sizeY = 70 mm; under4.sizeZ = 160 mm;
    module Geometry.Boolean.BooleanDifference neck4; neck4.target = neckFull4.solid; neck4.tool = clear4.solid; neck4.tools = [under4.solid];
    module Geometry.Boolean.BooleanUnion shell4; shell4.target = neck4.solid; shell4.tool = housings[3]; shell4.tools = [drum4.solid];
    let List<Length> sleeve4At = [-125 mm, -140 mm, -160 mm, -181 mm, -196.5 mm];      // where each section stands
    let List<Length> sleeve4A = [41.8 mm, 44 mm, 45.8 mm, 47.4 mm, 45 mm];       // its two half-widths
    let List<Length> sleeve4B = [35 mm, 37.5 mm, 40.7 mm, 43.8 mm, 42 mm];
    let List<ClosedProfile> sleeve4Rings = [];
    for each i in range(5) {
      module Geometry.Planes.OffsetPlane at; at.plane = side.plane; at.distance = sleeve4At[i];
      module Geometry.Sketches.Sketch ring; ring.plane = at.plane; ring.sizes = [a = sleeve4A[i], b = sleeve4B[i]]; ring.entities = ["point c 0mm 392.06mm fixed", "ellipse rim c a b"];
      append ring.profile to sleeve4Rings;
    }
    module Geometry.Solids.LoftOptions sleeve4; sleeve4.profiles = sleeve4Rings;
    let List<ClosedProfile> sleeve4CoreRings = [];
    for each i in range(5) {
      module Geometry.Planes.OffsetPlane at; at.plane = side.plane; at.distance = sleeve4At[i];
      module Geometry.Sketches.Sketch ring; ring.plane = at.plane; ring.sizes = [a = sleeve4A[i] - 2.2 mm, b = sleeve4B[i] - 2.2 mm]; ring.entities = ["point c 0mm 392.06mm fixed", "ellipse rim c a b"];
      append ring.profile to sleeve4CoreRings;
    }
    module Geometry.Solids.LoftOptions sleeve4Core; sleeve4Core.profiles = sleeve4CoreRings;
    module Geometry.Points.PointXYZ gap4At; gap4At.x = -200 mm; gap4At.y = -6 mm; gap4At.z = 330 mm;
    module Geometry.Solids.Box gap4; gap4.corner = gap4At.point; gap4.sizeX = 80 mm; gap4.sizeY = 12 mm; gap4.sizeZ = 120 mm;
    module Geometry.Boolean.BooleanDifference cover4; cover4.target = sleeve4.solid; cover4.tool = sleeve4Core.solid; cover4.tools = [gap4.solid]; cover4.bodies = "keep all";
    module Geometry.Sketches.Sketch waist4; waist4.plane = side.plane; waist4.sizes = [a = 38 mm, b = 31.5 mm]; waist4.entities = ["point c 0mm 392.06mm fixed", "ellipse rim c a b"];
    module Geometry.Solids.ExtrudeClosedProfile sleeveNeck4; sleeveNeck4.profile = waist4.profile; sleeveNeck4.plane = side.plane; sleeveNeck4.startOffset = -126 mm; sleeveNeck4.distance = 13 mm;
    module Geometry.Points.PointXYZ sleeveEnd4At; sleeveEnd4At.x = -204.6 mm; sleeveEnd4At.y = 0 mm; sleeveEnd4At.z = 392.06 mm;
    module Geometry.Solids.CylinderAt sleeveEnd4; sleeveEnd4.base = sleeveEnd4At.point; sleeveEnd4.direction = "X"; sleeveEnd4.radius = 39 mm; sleeveEnd4.height = 9 mm;
    module Geometry.Operations.AssignMaterial link4ShellPaint; link4ShellPaint.solid = shell4.solid; link4ShellPaint.material = inputs.armColour;
    module Geometry.Operations.SetProperty link4Shell; link4Shell.solid = link4ShellPaint.solid; link4Shell.name = "Mass"; link4Shell.value = "0.3569 kg";
    module Geometry.Operations.AssignMaterial link4CoverPaint; link4CoverPaint.solid = cover4.solid; link4CoverPaint.material = inputs.armColour;
    module Geometry.Operations.SetProperty link4Cover; link4Cover.solid = link4CoverPaint.solid; link4Cover.name = "Mass"; link4Cover.value = "0.0251 kg";
    module Geometry.Operations.AssignMaterial link4CorePaint; link4CorePaint.solid = sleeve4Core.solid; link4CorePaint.material = inputs.seamColour;
    module Geometry.Operations.SetProperty link4Core; link4Core.solid = link4CorePaint.solid; link4Core.name = "Mass"; link4Core.value = "0.2487 kg";
    module Geometry.Operations.AssignMaterial link4NeckPaint; link4NeckPaint.solid = sleeveNeck4.solid; link4NeckPaint.material = inputs.armColour;
    module Geometry.Operations.SetProperty link4Neck; link4Neck.solid = link4NeckPaint.solid; link4Neck.name = "Mass"; link4Neck.value = "0.0327 kg";
    module Geometry.Operations.AssignMaterial link4EndPaint; link4EndPaint.solid = sleeveEnd4.solid; link4EndPaint.material = inputs.armColour;
    module Geometry.Operations.SetProperty link4End; link4End.solid = link4EndPaint.solid; link4End.name = "Mass"; link4End.value = "0.0287 kg";
    module Geometry.Operations.AssignMaterial link4SeamPaint; link4SeamPaint.solid = seams[3]; link4SeamPaint.material = inputs.seamColour;
    module Geometry.Operations.SetProperty link4Seam; link4Seam.solid = link4SeamPaint.solid; link4Seam.name = "Mass"; link4Seam.value = "0.0253 kg";
    module Geometry.Operations.AssignMaterial link4CapPaint; link4CapPaint.solid = caps[3]; link4CapPaint.material = inputs.armColour;
    module Geometry.Operations.SetProperty link4Cap; link4Cap.solid = link4CapPaint.solid; link4Cap.name = "Mass"; link4Cap.value = "0.0951 kg";
    module Geometry.Operations.AssignMaterial link4DiscPaint; link4DiscPaint.solid = discs[3]; link4DiscPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty link4Disc; link4Disc.solid = link4DiscPaint.solid; link4Disc.name = "Mass"; link4Disc.value = "0.0009 kg";
    // ---- link 5: a disc on the forearm and a curved bracket to the wrist, cut from its side view and its top view
    module Geometry.Points.PointXYZ bracketEndAt; bracketEndAt.x = -305.5 mm; bracketEndAt.y = -33.4 mm; bracketEndAt.z = 365.06 mm;
    module Geometry.Solids.CylinderAt bracketEnd; bracketEnd.base = bracketEndAt.point; bracketEnd.direction = "Y"; bracketEnd.radius = 32.4 mm; bracketEnd.height = -25 mm;
    let List<Length> bracketX = [-209.5 mm, -221 mm, -231 mm, -243 mm, -262 mm, -284 mm, -306 mm, -326 mm];      // where each section stands along X
    let List<Length> bracketY = [0 mm, -4.5 mm, -27.5 mm, -43 mm, -47.3 mm, -46.5 mm, -46 mm, -45.6 mm];      // its centre
    let List<Length> bracketZ = [392.06 mm, 392 mm, 392.4 mm, 392.4 mm, 388.5 mm, 378 mm, 368.5 mm, 365.6 mm];
    let List<Length> bracketWide = [82.6 mm, 86 mm, 55 mm, 37 mm, 33 mm, 28 mm, 26 mm, 23 mm];      // its size
    let List<Length> bracketHigh = [82.6 mm, 80 mm, 76 mm, 69 mm, 65 mm, 72 mm, 70 mm, 48 mm];
    let List<Length> bracketRound = [41 mm, 37 mm, 26 mm, 17 mm, 15 mm, 13 mm, 12.4 mm, 11 mm];      // its corner radius
    let List<ClosedProfile> bracketRings = [];
    for each i in range(8) {
      module Geometry.Profiles.RoundedRectangleProfile ring; ring.centerX = bracketX[i]; ring.centerY = bracketY[i]; ring.centerZ = bracketZ[i]; ring.ux = 0; ring.uy = 1;
      ring.width = bracketWide[i]; ring.height = bracketHigh[i]; ring.cornerRadius = bracketRound[i];
      append ring.profile to bracketRings;
    }
    module Geometry.Solids.LoftOptions bracket; bracket.profiles = bracketRings;
    module Geometry.Points.PointXYZ hub5A; hub5A.x = -305.5 mm; hub5A.y = -56 mm; hub5A.z = 365.06 mm;
    module Geometry.Points.PointXYZ hub5B; hub5B.x = -305.5 mm; hub5B.y = -70.4 mm; hub5B.z = 365.06 mm;
    module Geometry.Curves.TwoPointLine hub5Axis; hub5Axis.startPoint = hub5A.point; hub5Axis.endPoint = hub5B.point;
    module Geometry.Solids.Cone hub5Cone; hub5Cone.axis = hub5Axis.line; hub5Cone.radiusStart = 32 mm; hub5Cone.radiusEnd = 21 mm;
    module Geometry.Boolean.BooleanUnion shell5Full; shell5Full.target = bracket.solid; shell5Full.tool = bracketEnd.solid; shell5Full.tools = [hub5Cone.solid];
    module Geometry.Points.PointXYZ hub5RecessAt; hub5RecessAt.x = -305.5 mm; hub5RecessAt.y = -80 mm; hub5RecessAt.z = 365.06 mm;
    module Geometry.Solids.CylinderAt hub5Recess; hub5Recess.base = hub5RecessAt.point; hub5Recess.direction = "Y"; hub5Recess.radius = 14.6 mm; hub5Recess.height = 19 mm;
    module Geometry.Boolean.BooleanDifference shell5; shell5.target = shell5Full.solid; shell5.tool = hub5Recess.solid;
    module Geometry.Points.PointXYZ ring5At; ring5At.x = -204.8 mm; ring5At.y = 0 mm; ring5At.z = 392.06 mm;
    module Geometry.Solids.CylinderAt ring5; ring5.base = ring5At.point; ring5.direction = "X"; ring5.radius = 37.5 mm; ring5.height = -4.2 mm;
    module Geometry.Points.PointXYZ disc5At; disc5At.x = -305.5 mm; disc5At.y = -61 mm; disc5At.z = 365.06 mm;
    module Geometry.Solids.CylinderAt disc5; disc5.base = disc5At.point; disc5.direction = "Y"; disc5.radius = 14.6 mm; disc5.height = -1.5 mm;
    module Geometry.Points.PointXYZ drum5At; drum5At.x = -305.5 mm; drum5At.y = -33 mm; drum5At.z = 365.06 mm;
    module Geometry.Solids.CylinderAt drum5; drum5.base = drum5At.point; drum5.direction = "Y"; drum5.radius = 25 mm; drum5.height = 6 mm;
    module Geometry.Operations.AssignMaterial link5ShellPaint; link5ShellPaint.solid = shell5.solid; link5ShellPaint.material = inputs.armColour;
    module Geometry.Operations.SetProperty link5Shell; link5Shell.solid = link5ShellPaint.solid; link5Shell.name = "Mass"; link5Shell.value = "0.2210 kg";
    module Geometry.Operations.AssignMaterial link5RingPaint; link5RingPaint.solid = ring5.solid; link5RingPaint.material = inputs.seamColour;
    module Geometry.Operations.SetProperty link5Ring; link5Ring.solid = link5RingPaint.solid; link5Ring.name = "Mass"; link5Ring.value = "0.0124 kg";
    module Geometry.Operations.AssignMaterial link5DiscPaint; link5DiscPaint.solid = disc5.solid; link5DiscPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty link5Disc; link5Disc.solid = link5DiscPaint.solid; link5Disc.name = "Mass"; link5Disc.value = "0.0007 kg";
    module Geometry.Operations.AssignMaterial link5DrumPaint; link5DrumPaint.solid = drum5.solid; link5DrumPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty link5Drum; link5Drum.solid = link5DrumPaint.solid; link5Drum.name = "Mass"; link5Drum.value = "0.0079 kg";
    // ---- link 6: the wrist, a smooth skin over rounded rectangles that ends in a round nose on the axis of joint 5
    let List<Length> wristX = [-290 mm, -286.5 mm, -286 mm, -291 mm, -301 mm, -305 mm, -305.5 mm];      // the centre of each section
    let List<Length> wristY = [-19 mm, -7 mm, 11 mm, 26 mm, 40 mm, 54 mm, 66.5 mm];      // where it stands along Y
    let List<Length> wristZ = [383 mm, 382 mm, 381.6 mm, 375 mm, 365.6 mm, 365.1 mm, 365.06 mm];
    let List<Length> wristWide = [80 mm, 91 mm, 93 mm, 87 mm, 66 mm, 49.5 mm, 35 mm];      // its size
    let List<Length> wristHigh = [88 mm, 99 mm, 101 mm, 86 mm, 57.5 mm, 45.6 mm, 35 mm];
    let List<Length> wristRound = [34 mm, 40 mm, 42 mm, 38 mm, 27 mm, 22 mm, 17 mm];      // its corner radius
    let List<ClosedProfile> wristRings = [];
    for each i in range(7) {
      module Geometry.Profiles.RoundedRectangleProfile ring; ring.centerX = wristX[i]; ring.centerY = wristY[i]; ring.centerZ = wristZ[i]; 
      ring.width = wristWide[i]; ring.height = wristHigh[i]; ring.cornerRadius = wristRound[i];
      append ring.profile to wristRings;
    }
    module Geometry.Solids.LoftOptions wrist; wrist.profiles = wristRings;
    module Geometry.Points.PointXYZ wristRecessAt; wristRecessAt.x = -305.5 mm; wristRecessAt.y = 70 mm; wristRecessAt.z = 365.06 mm;
    module Geometry.Solids.CylinderAt wristRecess; wristRecess.base = wristRecessAt.point; wristRecess.direction = "Y"; wristRecess.radius = 10.8 mm; wristRecess.height = -17 mm;
    module Geometry.Boolean.BooleanDifference shell6; shell6.target = wrist.solid; shell6.tool = wristRecess.solid;
    module Geometry.Points.PointXYZ wristDiscAt; wristDiscAt.x = -305.5 mm; wristDiscAt.y = 53 mm; wristDiscAt.z = 365.06 mm;
    module Geometry.Solids.CylinderAt wristDisc; wristDisc.base = wristDiscAt.point; wristDisc.direction = "Y"; wristDisc.radius = 10.8 mm; wristDisc.height = 1.5 mm;
    module Geometry.Points.PointXYZ wristDrumAt; wristDrumAt.x = -305.5 mm; wristDrumAt.y = -26.4 mm; wristDrumAt.z = 365.06 mm;
    module Geometry.Solids.CylinderAt wristDrum; wristDrum.base = wristDrumAt.point; wristDrum.direction = "Y"; wristDrum.radius = 25 mm; wristDrum.height = 12 mm;
    module Geometry.Operations.AssignMaterial link6ShellPaint; link6ShellPaint.solid = shell6.solid; link6ShellPaint.material = inputs.armColour;
    module Geometry.Operations.SetProperty link6Shell; link6Shell.solid = link6ShellPaint.solid; link6Shell.name = "Mass"; link6Shell.value = "0.2988 kg";
    module Geometry.Operations.AssignMaterial link6DiscPaint; link6DiscPaint.solid = wristDisc.solid; link6DiscPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty link6Disc; link6Disc.solid = link6DiscPaint.solid; link6Disc.name = "Mass"; link6Disc.value = "0.0004 kg";
    module Geometry.Operations.AssignMaterial link6DrumPaint; link6DrumPaint.solid = wristDrum.solid; link6DrumPaint.material = inputs.capColour;
    module Geometry.Operations.SetProperty link6Drum; link6Drum.solid = link6DrumPaint.solid; link6Drum.name = "Mass"; link6Drum.value = "0.0157 kg";
    // ---- link 7: the tool flange. Drawn with its face up on its own axis, then set on the wrist: the face is 7 mm past the joint 6 frame.
    module Geometry.Points.PointXYZ flangeDiscAt; flangeDiscAt.x = 0 mm; flangeDiscAt.y = 0 mm; flangeDiscAt.z = 0 mm;
    module Geometry.Solids.CylinderAt flangeDisc; flangeDisc.base = flangeDiscAt.point; flangeDisc.direction = "Z"; flangeDisc.radius = 26.5 mm; flangeDisc.height = 7 mm;
    module Geometry.Points.PointXYZ flangeTabsAAt; flangeTabsAAt.x = -31.5 mm; flangeTabsAAt.y = -4 mm; flangeTabsAAt.z = 0 mm;
    module Geometry.Solids.Box flangeTabsA; flangeTabsA.corner = flangeTabsAAt.point; flangeTabsA.sizeX = 63 mm; flangeTabsA.sizeY = 8 mm; flangeTabsA.sizeZ = 7 mm;
    module Geometry.Points.PointXYZ flangeTabsBAt; flangeTabsBAt.x = -4 mm; flangeTabsBAt.y = -31.5 mm; flangeTabsBAt.z = 0 mm;
    module Geometry.Solids.Box flangeTabsB; flangeTabsB.corner = flangeTabsBAt.point; flangeTabsB.sizeX = 8 mm; flangeTabsB.sizeY = 63 mm; flangeTabsB.sizeZ = 7 mm;
    module Geometry.Points.PointXYZ flangeHubAt; flangeHubAt.x = 0 mm; flangeHubAt.y = 0 mm; flangeHubAt.z = -10 mm;
    module Geometry.Solids.CylinderAt flangeHub; flangeHub.base = flangeHubAt.point; flangeHub.direction = "Z"; flangeHub.radius = 24.2 mm; flangeHub.height = 11 mm;
    module Geometry.Points.PointXYZ airPipeAt; airPipeAt.x = 0 mm; airPipeAt.y = -19 mm; airPipeAt.z = 6 mm;
    module Geometry.Solids.CylinderAt airPipe; airPipe.base = airPipeAt.point; airPipe.direction = "Z"; airPipe.radius = 3.75 mm; airPipe.height = 6.5 mm;
    module Geometry.Boolean.BooleanUnion flangeBlank; flangeBlank.target = flangeDisc.solid; flangeBlank.tool = flangeTabsA.solid; flangeBlank.tools = [flangeTabsB.solid, flangeHub.solid, airPipe.solid];
    let List<Length> flangeHoleX = [28.3 mm, -28.3 mm, 0 mm, 0 mm, 15 mm, 0 mm, 0 mm];       // four screw holes, the dowel hole, the centre bore, the air pipe
    let List<Length> flangeHoleY = [0 mm, 0 mm, 28.3 mm, -28.3 mm, 0 mm, 0 mm, -19 mm];
    let List<Length> flangeHoleRadius = [1.45 mm, 1.45 mm, 1.45 mm, 1.45 mm, 1 mm, 7.5 mm, 2.2 mm];
    let List<Length> flangeHoleFloor = [-1 mm, -1 mm, -1 mm, -1 mm, 3 mm, 2 mm, 2 mm];
    let List<Solid> flangeDrills = [];
    for each i in range(7) {
      module Geometry.Points.PointXYZ drillAt; drillAt.x = flangeHoleX[i]; drillAt.y = flangeHoleY[i]; drillAt.z = flangeHoleFloor[i];
      module Geometry.Solids.CylinderAt drill; drill.base = drillAt.point; drill.radius = flangeHoleRadius[i]; drill.height = 20 mm;
      append drill.solid to flangeDrills;
    }
    module Geometry.Boolean.BooleanDifference flange; flange.target = flangeBlank.solid; flange.tool = flangeDrills[0]; flange.tools = flangeDrills;
    module Geometry.Operations.PlaceByMatrix flangeAt; flangeAt.solid = flange.solid;
    flangeAt.m11 = 0; flangeAt.m13 = -1; flangeAt.m31 = 1; flangeAt.m33 = 0; flangeAt.dx = -334.5 mm; flangeAt.dz = 392.06 mm;
    module Geometry.Operations.AssignMaterial link7FlangePaint; link7FlangePaint.solid = flangeAt.solid; link7FlangePaint.material = inputs.discColour;
    module Geometry.Operations.SetProperty link7Flange; link7Flange.solid = link7FlangePaint.solid; link7Flange.name = "Mass"; link7Flange.value = "0.0227 kg";
    // ---- the gripper, a part of its own: a smooth body and two fingers that slide apart. Drawn on its mounting face, fingers up. The real fingers run on rails that pass each other inside the hand; here each rail stops at its own side, and the pads stop 0.1 mm short of the middle, so closed fingers do not count as a collision.
    let List<Length> handX = [0 mm, 0 mm, 0 mm, 0 mm, 0 mm, 0 mm, 0 mm, 0 mm];      // the centre of each section
    let List<Length> handY = [0 mm, 0 mm, 0 mm, 0 mm, 0 mm, 0 mm, 0 mm, 0 mm];
    let List<Length> handZ = [0 mm, 10 mm, 21 mm, 34 mm, 50 mm, 65 mm, 80 mm, 93 mm];      // where it stands along Z
    let List<Length> handWide = [67 mm, 70 mm, 80 mm, 83 mm, 81.4 mm, 77.4 mm, 69.5 mm, 62.5 mm];      // its size
    let List<Length> handHigh = [68.6 mm, 68 mm, 67.6 mm, 67.2 mm, 64.4 mm, 56 mm, 39 mm, 25.4 mm];
    let List<Length> handRound = [31 mm, 31 mm, 30 mm, 28 mm, 26 mm, 24 mm, 18 mm, 11 mm];      // its corner radius
    let List<ClosedProfile> handRings = [];
    for each i in range(8) {
      module Geometry.Profiles.RoundedRectangleProfile ring; ring.centerX = handX[i]; ring.centerY = handY[i]; ring.centerZ = handZ[i]; ring.vy = 1; ring.vz = 0;
      ring.width = handWide[i]; ring.height = handHigh[i]; ring.cornerRadius = handRound[i];
      append ring.profile to handRings;
    }
    module Geometry.Solids.LoftOptions hand; hand.profiles = handRings;
    module Geometry.Profiles.RoundedRectangleProfile mouth; mouth.centerZ = 80.7 mm; mouth.vy = 1; mouth.vz = 0; mouth.width = 59.5 mm; mouth.height = 21.6 mm; mouth.cornerRadius = 9 mm;
    module Geometry.Planes.OffsetPlane mouthPlane; mouthPlane.plane = top.plane; mouthPlane.distance = 80.7 mm;
    module Geometry.Solids.ExtrudeClosedProfile mouthCut; mouthCut.profile = mouth.profile; mouthCut.plane = mouthPlane.plane; mouthCut.distance = 20 mm;
    module Geometry.Boolean.BooleanDifference handShell; handShell.target = hand.solid; handShell.tool = mouthCut.solid;
    module Geometry.Points.PointXYZ buttonLAt; buttonLAt.x = -37.5 mm; buttonLAt.y = -18 mm; buttonLAt.z = 38 mm;
    module Geometry.Solids.CylinderAt buttonL; buttonL.base = buttonLAt.point; buttonL.direction = "X"; buttonL.radius = 8 mm; buttonL.height = 20 mm;
    module Geometry.Points.PointXYZ buttonRAt; buttonRAt.x = 37.5 mm; buttonRAt.y = -18 mm; buttonRAt.z = 38 mm;
    module Geometry.Solids.CylinderAt buttonR; buttonR.base = buttonRAt.point; buttonR.direction = "X"; buttonR.radius = 8 mm; buttonR.height = -20 mm;
    module Geometry.Sketches.Sketch fingerSide; fingerSide.plane = side.plane;
    fingerSide.entities = ["point p1 -2.500mm 4.500mm", "point p2 8.000mm 4.500mm", "point p3 16.600mm 11.000mm", "point p4 16.000mm 18.000mm", "point p5 13.000mm 46.000mm", "point p6 1.200mm 46.000mm", "point p7 7.100mm 46.294mm", "point p8 -3.000mm 16.000mm", "line e0 p1 p2", "line e1 p2 p3", "line e2 p3 p4", "line e3 p4 p5", "arc e4 p7 p5 p6", "line e5 p6 p8", "line e6 p8 p1"];
    module Geometry.Solids.ExtrudeClosedProfile fingerTower; fingerTower.profile = fingerSide.profile; fingerTower.plane = side.plane; fingerTower.distance = -10.5 mm;
    module Geometry.Sketches.Sketch fingerFront; fingerFront.plane = front.plane;
    fingerFront.entities = ["point p1 -0.100mm 0.000mm", "point p2 -5.000mm 0.000mm", "point p3 -5.000mm 6.000mm", "point p4 -10.600mm 11.000mm", "point p5 -5.500mm 52.300mm", "point p6 -0.100mm 52.300mm", "line e0 p1 p2", "line e1 p2 p3", "line e2 p3 p4", "line e3 p4 p5", "line e4 p5 p6", "line e5 p6 p1"];
    module Geometry.Solids.ExtrudeClosedProfile fingerTaper; fingerTaper.profile = fingerFront.profile; fingerTaper.plane = front.plane; fingerTaper.startOffset = -30 mm; fingerTaper.distance = 60 mm;
    module Geometry.Boolean.BooleanIntersection fingerBlade; fingerBlade.target = fingerTower.solid; fingerBlade.tool = fingerTaper.solid;
    module Geometry.Points.PointXYZ fingerRailAt; fingerRailAt.x = -10 mm; fingerRailAt.y = -4.6 mm; fingerRailAt.z = 0 mm;
    module Geometry.Solids.Box fingerRail; fingerRail.corner = fingerRailAt.point; fingerRail.sizeX = 9.9 mm; fingerRail.sizeY = 10.4 mm; fingerRail.sizeZ = 5 mm;
    module Geometry.Boolean.BooleanUnion finger; finger.target = fingerBlade.solid; finger.tool = fingerRail.solid;
    // both sit on the flange face, turned half a turn about its axis; the second finger is the first one turned round the same way
    module Geometry.Operations.PlaceByMatrix fingerHomeA; fingerHomeA.solid = finger.solid; fingerHomeA.dy = -6.5 mm; fingerHomeA.dz = 81.7 mm;
    module Geometry.Operations.PlaceByMatrix fingerHomeB; fingerHomeB.solid = finger.solid; fingerHomeB.m11 = -1; fingerHomeB.m22 = -1; fingerHomeB.dy = 6.5 mm; fingerHomeB.dz = 81.7 mm;
    module Geometry.Operations.PlaceByMatrix gripperHandAt; gripperHandAt.solid = handShell.solid; gripperHandAt.m11 = 0; gripperHandAt.m13 = -1; gripperHandAt.m22 = -1; gripperHandAt.m31 = -1; gripperHandAt.m33 = 0; gripperHandAt.dx = -341.5 mm; gripperHandAt.dz = 392.06 mm;
    module Geometry.Operations.AssignMaterial gripperHandPaint; gripperHandPaint.solid = gripperHandAt.solid; gripperHandPaint.material = inputs.gripperColour;
    module Geometry.Operations.SetProperty gripperHand; gripperHand.solid = gripperHandPaint.solid; gripperHand.name = "Mass"; gripperHand.value = "0.2359 kg";
    module Geometry.Operations.PlaceByMatrix gripperButtonLAt; gripperButtonLAt.solid = buttonL.solid; gripperButtonLAt.m11 = 0; gripperButtonLAt.m13 = -1; gripperButtonLAt.m22 = -1; gripperButtonLAt.m31 = -1; gripperButtonLAt.m33 = 0; gripperButtonLAt.dx = -341.5 mm; gripperButtonLAt.dz = 392.06 mm;
    module Geometry.Operations.AssignMaterial gripperButtonLPaint; gripperButtonLPaint.solid = gripperButtonLAt.solid; gripperButtonLPaint.material = inputs.discColour;
    module Geometry.Operations.SetProperty gripperButtonL; gripperButtonL.solid = gripperButtonLPaint.solid; gripperButtonL.name = "Mass"; gripperButtonL.value = "0.0027 kg";
    module Geometry.Operations.PlaceByMatrix gripperButtonRAt; gripperButtonRAt.solid = buttonR.solid; gripperButtonRAt.m11 = 0; gripperButtonRAt.m13 = -1; gripperButtonRAt.m22 = -1; gripperButtonRAt.m31 = -1; gripperButtonRAt.m33 = 0; gripperButtonRAt.dx = -341.5 mm; gripperButtonRAt.dz = 392.06 mm;
    module Geometry.Operations.AssignMaterial gripperButtonRPaint; gripperButtonRPaint.solid = gripperButtonRAt.solid; gripperButtonRPaint.material = inputs.discColour;
    module Geometry.Operations.SetProperty gripperButtonR; gripperButtonR.solid = gripperButtonRPaint.solid; gripperButtonR.name = "Mass"; gripperButtonR.value = "0.0027 kg";
    module Geometry.Operations.PlaceByMatrix gripperFingerAAt; gripperFingerAAt.solid = fingerHomeA.solid; gripperFingerAAt.m11 = 0; gripperFingerAAt.m13 = -1; gripperFingerAAt.m22 = -1; gripperFingerAAt.m31 = -1; gripperFingerAAt.m33 = 0; gripperFingerAAt.dx = -341.5 mm; gripperFingerAAt.dz = 392.06 mm;
    module Geometry.Operations.AssignMaterial gripperFingerAPaint; gripperFingerAPaint.solid = gripperFingerAAt.solid; gripperFingerAPaint.material = inputs.fingerColour;
    module Geometry.Operations.SetProperty gripperFingerA; gripperFingerA.solid = gripperFingerAPaint.solid; gripperFingerA.name = "Mass"; gripperFingerA.value = "0.0043 kg";
    module Geometry.Operations.PlaceByMatrix gripperFingerBAt; gripperFingerBAt.solid = fingerHomeB.solid; gripperFingerBAt.m11 = 0; gripperFingerBAt.m13 = -1; gripperFingerBAt.m22 = -1; gripperFingerBAt.m31 = -1; gripperFingerBAt.m33 = 0; gripperFingerBAt.dx = -341.5 mm; gripperFingerBAt.dz = 392.06 mm;
    module Geometry.Operations.AssignMaterial gripperFingerBPaint; gripperFingerBPaint.solid = gripperFingerBAt.solid; gripperFingerBPaint.material = inputs.fingerColour;
    module Geometry.Operations.SetProperty gripperFingerB; gripperFingerB.solid = gripperFingerBPaint.solid; gripperFingerB.name = "Mass"; gripperFingerB.value = "0.0043 kg";
    let List<Solid> handParts = [];
    if inputs.grippers {
      append gripperHand.solid to handParts;
      append gripperButtonL.solid to handParts;
      append gripperButtonR.solid to handParts;
    }
    // ==== The seven joint axes of the arm at zero angles
    module Geometry.Points.PointXYZ axisFrom_1; module Geometry.Points.PointXYZ axisTo_1; axisTo_1.z = 100 mm;
    module Geometry.Curves.TwoPointLine axis_1; axis_1.startPoint = axisFrom_1.point; axis_1.endPoint = axisTo_1.point;   // J1
    module Geometry.Points.PointXYZ axisFrom_2; axisFrom_2.x = 30 mm; axisFrom_2.z = 100 mm; module Geometry.Points.PointXYZ axisTo_2; axisTo_2.x = 30 mm; axisTo_2.y = -100 mm; axisTo_2.z = 100 mm;
    module Geometry.Curves.TwoPointLine axis_2; axis_2.startPoint = axisFrom_2.point; axis_2.endPoint = axisTo_2.point;   // J2
    module Geometry.Points.PointXYZ axisFrom_3; axisFrom_3.z = 272.83 mm; module Geometry.Points.PointXYZ axisTo_3; axisTo_3.z = 372.83 mm;
    module Geometry.Curves.TwoPointLine axis_3; axis_3.startPoint = axisFrom_3.point; axis_3.endPoint = axisTo_3.point;   // J7
    module Geometry.Points.PointXYZ axisFrom_4; axisFrom_4.x = -40.5 mm; axisFrom_4.z = 351.56 mm; module Geometry.Points.PointXYZ axisTo_4; axisTo_4.x = -40.5 mm; axisTo_4.y = -100 mm; axisTo_4.z = 351.56 mm;
    module Geometry.Curves.TwoPointLine axis_4; axis_4.startPoint = axisFrom_4.point; axis_4.endPoint = axisTo_4.point;   // J3
    module Geometry.Points.PointXYZ axisFrom_5; axisFrom_5.x = -205.11 mm; axisFrom_5.z = 392.06 mm; module Geometry.Points.PointXYZ axisTo_5; axisTo_5.x = -305.11 mm; axisTo_5.z = 392.06 mm;
    module Geometry.Curves.TwoPointLine axis_5; axis_5.startPoint = axisFrom_5.point; axis_5.endPoint = axisTo_5.point;   // J4
    module Geometry.Points.PointXYZ axisFrom_6; axisFrom_6.x = -305.5 mm; axisFrom_6.z = 365.06 mm; module Geometry.Points.PointXYZ axisTo_6; axisTo_6.x = -305.5 mm; axisTo_6.y = -100 mm; axisTo_6.z = 365.06 mm;
    module Geometry.Curves.TwoPointLine axis_6; axis_6.startPoint = axisFrom_6.point; axis_6.endPoint = axisTo_6.point;   // J5
    module Geometry.Points.PointXYZ axisFrom_7; axisFrom_7.x = -334.5 mm; axisFrom_7.z = 392.06 mm; module Geometry.Points.PointXYZ axisTo_7; axisTo_7.x = -434.5 mm; axisTo_7.z = 392.06 mm;
    module Geometry.Curves.TwoPointLine axis_7; axis_7.startPoint = axisFrom_7.point; axis_7.endPoint = axisTo_7.point;   // J6
    module Geometry.Points.PointXYZ fingerAt; fingerAt.x = -425.2 mm; fingerAt.z = 392.06 mm;
    let List<Solid> link1Parts = [link1Shell.solid, link1Seam.solid, link1Cap.solid, link1Disc.solid];
    let List<Solid> link2Parts = [link2Shell.solid, link2Cover.solid, link2Core.solid, link2End.solid, link2Seam.solid, link2Cap.solid, link2Disc.solid];
    let List<Solid> link3Parts = [link3Shell.solid, link3Ring.solid, link3Seam.solid, link3Cap.solid, link3Disc.solid];
    let List<Solid> link4Parts = [link4Shell.solid, link4Cover.solid, link4Core.solid, link4Neck.solid, link4End.solid, link4Seam.solid, link4Cap.solid, link4Disc.solid];
    let List<Solid> link5Parts = [link5Shell.solid, link5Ring.solid, link5Disc.solid, link5Drum.solid];
    let List<Solid> link6Parts = [link6Shell.solid, link6Disc.solid, link6Drum.solid];
    let List<Solid> link7Parts = [link7Flange.solid];
    let List<Line> jointAxes = [axis_1.line, axis_2.line, axis_3.line, axis_4.line, axis_5.line, axis_6.line, axis_7.line];
    // ---- where the two arms stand on the body: roll, pitch and yaw of the shoulder frames from the URDF, made into rotation matrices (row, column).
    // Left and right are not an exact mirror.
    let Angle rollL = 0.9781 rad; let Angle pitchL = -0.5716 rad; let Angle yawL = 2.318 rad;   // left
    let Real mountL11 = cos(yawL) * cos(pitchL); let Real mountL12 = cos(yawL) * sin(pitchL) * sin(rollL) - sin(yawL) * cos(rollL); let Real mountL13 = cos(yawL) * sin(pitchL) * cos(rollL) + sin(yawL) * sin(rollL);
    let Real mountL21 = sin(yawL) * cos(pitchL); let Real mountL22 = sin(yawL) * sin(pitchL) * sin(rollL) + cos(yawL) * cos(rollL); let Real mountL23 = sin(yawL) * sin(pitchL) * cos(rollL) - cos(yawL) * sin(rollL);
    let Real mountL31 = 0 - sin(pitchL); let Real mountL32 = cos(pitchL) * sin(rollL); let Real mountL33 = cos(pitchL) * cos(rollL);
    let Angle rollR = -0.9795 rad; let Angle pitchR = -0.5682 rad; let Angle yawR = -2.3155 rad;   // right
    let Real mountR11 = cos(yawR) * cos(pitchR); let Real mountR12 = cos(yawR) * sin(pitchR) * sin(rollR) - sin(yawR) * cos(rollR); let Real mountR13 = cos(yawR) * sin(pitchR) * cos(rollR) + sin(yawR) * sin(rollR);
    let Real mountR21 = sin(yawR) * cos(pitchR); let Real mountR22 = sin(yawR) * sin(pitchR) * sin(rollR) + cos(yawR) * cos(rollR); let Real mountR23 = sin(yawR) * sin(pitchR) * cos(rollR) - cos(yawR) * sin(rollR);
    let Real mountR31 = 0 - sin(pitchR); let Real mountR32 = cos(pitchR) * sin(rollR); let Real mountR33 = cos(pitchR) * cos(rollR);
    let List<Real> leftMount = [mountL11, mountL12, mountL13, mountL21, mountL22, mountL23, mountL31, mountL32, mountL33];
    let List<Length> leftShoulder = [53.55 mm, 72.5 mm, footHeight + 414.92 mm];
    let List<Real> rightMount = [mountR11, mountR12, mountR13, mountR21, mountR22, mountR23, mountR31, mountR32, mountR33];
    let List<Length> rightShoulder = [53.55 mm, -72.5 mm, footHeight + 414.92 mm];
    // ==== The left arm: fingers, then the joints from the wrist back to the shoulder; each one carries what the one before it moved
    module Geometry.Joints.SliderJoint leftFingerA; leftFingerA.solid = gripperFingerA.solid; leftFingerA.fromPoint = fingerAt.point; leftFingerA.toPoint = fingerAt.point;
    leftFingerA.fromNz = 1; leftFingerA.toNz = 1; leftFingerA.offset = inputs.leftGrip; leftFingerA.offsetMin = 0 m; leftFingerA.offsetMax = 0.025 m;
    module Geometry.Joints.SliderJoint leftFingerB; leftFingerB.solid = gripperFingerB.solid; leftFingerB.fromPoint = fingerAt.point; leftFingerB.toPoint = fingerAt.point;
    leftFingerB.fromNz = -1; leftFingerB.toNz = -1; leftFingerB.offset = inputs.leftGrip; leftFingerB.offsetMin = 0 m; leftFingerB.offsetMax = 0.025 m;
    let List<Solid> leftHand = [];
    for each item in handParts { append item to leftHand; }
    if inputs.grippers {
      append leftFingerA.solid to leftHand;
      append leftFingerB.solid to leftHand;
    }
    module Geometry.Joints.RotateJoint leftJoint_7; leftJoint_7.solids = link7Parts; leftJoint_7.carried = leftHand; leftJoint_7.axis = jointAxes[6]; leftJoint_7.angle = inputs.leftQ7;
    module Geometry.Joints.RotateJoint leftJoint_6; leftJoint_6.solids = link6Parts; leftJoint_6.carried = leftJoint_7.posed; leftJoint_6.axis = jointAxes[5]; leftJoint_6.angle = inputs.leftQ6;
    module Geometry.Joints.RotateJoint leftJoint_5; leftJoint_5.solids = link5Parts; leftJoint_5.carried = leftJoint_6.posed; leftJoint_5.axis = jointAxes[4]; leftJoint_5.angle = inputs.leftQ5;
    module Geometry.Joints.RotateJoint leftJoint_4; leftJoint_4.solids = link4Parts; leftJoint_4.carried = leftJoint_5.posed; leftJoint_4.axis = jointAxes[3]; leftJoint_4.angle = inputs.leftQ4;
    module Geometry.Joints.RotateJoint leftJoint_3; leftJoint_3.solids = link3Parts; leftJoint_3.carried = leftJoint_4.posed; leftJoint_3.axis = jointAxes[2]; leftJoint_3.angle = inputs.leftQ3;
    module Geometry.Joints.RotateJoint leftJoint_2; leftJoint_2.solids = link2Parts; leftJoint_2.carried = leftJoint_3.posed; leftJoint_2.axis = jointAxes[1]; leftJoint_2.angle = inputs.leftQ2;
    module Geometry.Joints.RotateJoint leftJoint_1; leftJoint_1.solids = link1Parts; leftJoint_1.carried = leftJoint_2.posed; leftJoint_1.axis = jointAxes[0]; leftJoint_1.angle = inputs.leftQ1;
    // onto its shoulder
    let List<Solid> leftArm = [];
    for each item in leftJoint_1.posed {
      module Geometry.Operations.PlaceByMatrix leftPlaced; leftPlaced.solid = item;
      leftPlaced.m11 = leftMount[0]; leftPlaced.m12 = leftMount[1]; leftPlaced.m13 = leftMount[2];
      leftPlaced.m21 = leftMount[3]; leftPlaced.m22 = leftMount[4]; leftPlaced.m23 = leftMount[5];
      leftPlaced.m31 = leftMount[6]; leftPlaced.m32 = leftMount[7]; leftPlaced.m33 = leftMount[8];
      leftPlaced.dx = leftShoulder[0]; leftPlaced.dy = leftShoulder[1]; leftPlaced.dz = leftShoulder[2];
      append leftPlaced.solid to leftArm;
    }
    // ==== The right arm: fingers, then the joints from the wrist back to the shoulder; each one carries what the one before it moved
    module Geometry.Joints.SliderJoint rightFingerA; rightFingerA.solid = gripperFingerA.solid; rightFingerA.fromPoint = fingerAt.point; rightFingerA.toPoint = fingerAt.point;
    rightFingerA.fromNz = 1; rightFingerA.toNz = 1; rightFingerA.offset = inputs.rightGrip; rightFingerA.offsetMin = 0 m; rightFingerA.offsetMax = 0.025 m;
    module Geometry.Joints.SliderJoint rightFingerB; rightFingerB.solid = gripperFingerB.solid; rightFingerB.fromPoint = fingerAt.point; rightFingerB.toPoint = fingerAt.point;
    rightFingerB.fromNz = -1; rightFingerB.toNz = -1; rightFingerB.offset = inputs.rightGrip; rightFingerB.offsetMin = 0 m; rightFingerB.offsetMax = 0.025 m;
    let List<Solid> rightHand = [];
    for each item in handParts { append item to rightHand; }
    if inputs.grippers {
      append rightFingerA.solid to rightHand;
      append rightFingerB.solid to rightHand;
    }
    module Geometry.Joints.RotateJoint rightJoint_7; rightJoint_7.solids = link7Parts; rightJoint_7.carried = rightHand; rightJoint_7.axis = jointAxes[6]; rightJoint_7.angle = inputs.rightQ7;
    module Geometry.Joints.RotateJoint rightJoint_6; rightJoint_6.solids = link6Parts; rightJoint_6.carried = rightJoint_7.posed; rightJoint_6.axis = jointAxes[5]; rightJoint_6.angle = inputs.rightQ6;
    module Geometry.Joints.RotateJoint rightJoint_5; rightJoint_5.solids = link5Parts; rightJoint_5.carried = rightJoint_6.posed; rightJoint_5.axis = jointAxes[4]; rightJoint_5.angle = inputs.rightQ5;
    module Geometry.Joints.RotateJoint rightJoint_4; rightJoint_4.solids = link4Parts; rightJoint_4.carried = rightJoint_5.posed; rightJoint_4.axis = jointAxes[3]; rightJoint_4.angle = inputs.rightQ4;
    module Geometry.Joints.RotateJoint rightJoint_3; rightJoint_3.solids = link3Parts; rightJoint_3.carried = rightJoint_4.posed; rightJoint_3.axis = jointAxes[2]; rightJoint_3.angle = inputs.rightQ3;
    module Geometry.Joints.RotateJoint rightJoint_2; rightJoint_2.solids = link2Parts; rightJoint_2.carried = rightJoint_3.posed; rightJoint_2.axis = jointAxes[1]; rightJoint_2.angle = inputs.rightQ2;
    module Geometry.Joints.RotateJoint rightJoint_1; rightJoint_1.solids = link1Parts; rightJoint_1.carried = rightJoint_2.posed; rightJoint_1.axis = jointAxes[0]; rightJoint_1.angle = inputs.rightQ1;
    // onto its shoulder
    let List<Solid> rightArm = [];
    for each item in rightJoint_1.posed {
      module Geometry.Operations.PlaceByMatrix rightPlaced; rightPlaced.solid = item;
      rightPlaced.m11 = rightMount[0]; rightPlaced.m12 = rightMount[1]; rightPlaced.m13 = rightMount[2];
      rightPlaced.m21 = rightMount[3]; rightPlaced.m22 = rightMount[4]; rightPlaced.m23 = rightMount[5];
      rightPlaced.m31 = rightMount[6]; rightPlaced.m32 = rightMount[7]; rightPlaced.m33 = rightMount[8];
      rightPlaced.dx = rightShoulder[0]; rightPlaced.dy = rightShoulder[1]; rightPlaced.dz = rightShoulder[2];
      append rightPlaced.solid to rightArm;
    }
    // ==== The body
    // ---- the body, drawn about its own origin: the underside of the two toes is at z = 0, the control cabinet hangs below it
    module Geometry.Sketches.Sketch columnPlan; columnPlan.plane = top.plane;
    columnPlan.entities = ["point p1 -360.000mm -70.000mm", "point p2 -356.000mm -92.000mm", "point p3 -330.000mm -110.000mm", "point p4 -165.000mm -104.000mm", "point p5 -144.000mm -90.000mm", "point p6 -169.500mm -74.500mm", "point p7 -144.000mm 90.000mm", "point p8 -381.205mm 0.000mm", "point p9 -165.000mm 104.000mm", "point p10 -169.500mm 74.500mm", "point p11 -330.000mm 110.000mm", "point p12 -356.000mm 92.000mm", "point p13 -360.000mm 70.000mm", "line e0 p1 p2", "line e1 p2 p3", "line e2 p3 p4", "arc e3 p6 p4 p5", "arc e4 p8 p5 p7", "arc e5 p10 p7 p9", "line e6 p9 p11", "line e7 p11 p12", "line e8 p12 p13", "line e9 p13 p1"];
    module Geometry.Solids.ExtrudeClosedProfile column; column.profile = columnPlan.profile; column.plane = top.plane; column.startOffset = -88 mm; column.distance = 398 mm;
    module Geometry.Sketches.Sketch flareSide; flareSide.plane = front.plane;
    flareSide.entities = ["point p1 -160.000mm -5.000mm", "point p2 0.000mm -5.000mm", "point p3 0.000mm 20.000mm", "point p4 -4.000mm 24.000mm", "point p5 -40.000mm 46.000mm", "point p6 -160.000mm 190.000mm", "point p7 -2.316mm 199.404mm", "line e0 p1 p2", "line e1 p2 p3", "line e2 p3 p4", "line e3 p4 p5", "arc e4 p7 p5 p6 cw", "line e5 p6 p1"];
    module Geometry.Solids.ExtrudeClosedProfile flare; flare.profile = flareSide.profile; flare.plane = front.plane; flare.startOffset = -104.6 mm; flare.distance = 209.2 mm;
    module Geometry.Sketches.Sketch footPlan; footPlan.plane = top.plane;
    footPlan.entities = ["point p1 -318.000mm -112.000mm", "point p2 -300.000mm -190.000mm", "point p3 -292.000mm -198.500mm", "point p4 20.000mm -188.500mm", "point p5 126.000mm -177.500mm", "point p6 -10.830mm 624.816mm", "point p7 133.000mm -168.000mm", "point p8 134.900mm -108.000mm", "point p9 129.000mm -102.000mm", "point p10 -2.000mm -95.000mm", "point p11 -2.000mm 95.000mm", "point p12 129.000mm 102.000mm", "point p13 134.900mm 108.000mm", "point p14 133.000mm 168.000mm", "point p15 126.000mm 177.500mm", "point p16 20.000mm 188.500mm", "point p17 -10.830mm -624.816mm", "point p18 -292.000mm 198.500mm", "point p19 -300.000mm 190.000mm", "point p20 -318.000mm 112.000mm", "line e0 p1 p2", "line e1 p2 p3", "line e2 p3 p4", "arc e3 p6 p4 p5", "line e4 p5 p7", "line e5 p7 p8", "line e6 p8 p9", "line e7 p9 p10", "line e8 p10 p11", "line e9 p11 p12", "line e10 p12 p13", "line e11 p13 p14", "line e12 p14 p15", "arc e13 p17 p15 p16", "line e14 p16 p18", "line e15 p18 p19", "line e16 p19 p20", "line e17 p20 p1"];
    module Geometry.Sketches.Sketch footSide; footSide.plane = front.plane;
    footSide.entities = ["point p1 -325.000mm 0.000mm", "point p2 135.000mm 0.000mm", "point p3 134.000mm 22.000mm", "point p4 120.000mm 35.000mm", "point p5 120.324mm 21.311mm", "point p6 -60.000mm 67.000mm", "point p7 -318.000mm 90.000mm", "point p8 -289.541mm -1049.305mm", "point p9 -325.000mm 82.000mm", "line e0 p1 p2", "line e1 p2 p3", "arc e2 p5 p3 p4", "line e3 p4 p6", "arc e4 p8 p6 p7", "line e5 p7 p9", "line e6 p9 p1"];
    module Geometry.Solids.ExtrudeClosedProfile footA; footA.profile = footPlan.profile; footA.plane = top.plane; footA.startOffset = 0 mm; footA.distance = 100 mm;
    module Geometry.Solids.ExtrudeClosedProfile footB; footB.profile = footSide.profile; footB.plane = front.plane; footB.startOffset = -205 mm; footB.distance = 410 mm;
    // the toes fall off outwards: a shallow roof
    module Geometry.Sketches.Sketch footRoof; footRoof.plane = side.plane;
    footRoof.entities = ["point p1 -205.000mm 0.000mm", "point p2 205.000mm 0.000mm", "point p3 205.000mm 75.000mm", "point p4 100.000mm 93.000mm", "point p5 -100.000mm 93.000mm", "point p6 -205.000mm 75.000mm", "line e0 p1 p2", "line e1 p2 p3", "line e2 p3 p4", "line e3 p4 p5", "line e4 p5 p6", "line e5 p6 p1"];
    module Geometry.Solids.ExtrudeClosedProfile footC; footC.profile = footRoof.profile; footC.plane = side.plane; footC.startOffset = -330 mm; footC.distance = 480 mm;
    module Geometry.Boolean.BooleanIntersection footBlank; footBlank.target = footA.solid; footBlank.tool = footB.solid; footBlank.tools = [footC.solid];
    module Geometry.Sketches.Sketch footNotch; footNotch.plane = top.plane;
    footNotch.entities = ["point p1 -150.000mm -104.000mm", "point p2 0.000mm -103.500mm", "point p3 150.000mm -102.500mm", "point p4 150.000mm 102.500mm", "point p5 0.000mm 103.500mm", "point p6 -150.000mm 104.000mm", "line e0 p1 p2", "line e1 p2 p3", "line e2 p3 p4", "line e3 p4 p5", "line e4 p5 p6", "line e5 p6 p1"];
    module Geometry.Solids.ExtrudeClosedProfile footNotchCut; footNotchCut.profile = footNotch.profile; footNotchCut.plane = top.plane; footNotchCut.startOffset = -1 mm; footNotchCut.distance = 120 mm;
    module Geometry.Boolean.BooleanDifference foot; foot.target = footBlank.solid; foot.tool = footNotchCut.solid; foot.bodies = "keep all";
    // the head: a smooth skin, and the two shoulders, each square to its first joint axis
    let List<Length> headSkinX = [-360.7 mm, -350 mm, -330 mm, -280 mm, -200 mm, -120 mm, -60 mm, -20 mm, 12 mm, 36 mm, 56 mm];      // where each section stands along X
    let List<Length> headSkinY = [0 mm, 0 mm, 0 mm, 0 mm, 0 mm, 0 mm, 0 mm, 0 mm, 0 mm, 0 mm, 0 mm];      // its centre
    let List<Length> headSkinZ = [349 mm, 355 mm, 363.5 mm, 370.5 mm, 374.5 mm, 378 mm, 387 mm, 390.25 mm, 393.5 mm, 395 mm, 396 mm];
    let List<Length> headSkinWide = [192 mm, 214 mm, 236 mm, 245 mm, 247 mm, 248 mm, 250 mm, 252 mm, 242 mm, 184 mm, 90 mm];      // its size
    let List<Length> headSkinHigh = [98 mm, 140 mm, 167 mm, 193 mm, 187 mm, 182 mm, 166 mm, 160.5 mm, 151 mm, 122 mm, 88 mm];
    let List<Length> headSkinRound = [38 mm, 46 mm, 52 mm, 54 mm, 54 mm, 54 mm, 54 mm, 54 mm, 54 mm, 45 mm, 36 mm];      // its corner radius
    let List<ClosedProfile> headSkinRings = [];
    for each i in range(11) {
      module Geometry.Profiles.RoundedRectangleProfile ring; ring.centerX = headSkinX[i]; ring.centerY = headSkinY[i]; ring.centerZ = headSkinZ[i]; ring.ux = 0; ring.uy = 1;
      ring.width = headSkinWide[i]; ring.height = headSkinHigh[i]; ring.cornerRadius = headSkinRound[i];
      append ring.profile to headSkinRings;
    }
    module Geometry.Solids.LoftOptions headSkin; headSkin.profiles = headSkinRings;
    let List<Real> sideOf = [1, -1];                 // left, right
    let List<Real> shoulderNx = [mountL13, mountR13];
    let List<Real> shoulderNy = [mountL23, mountR23];
    let List<Real> shoulderNz = [mountL33, mountR33];
    let List<Solid> shoulders = [];
    let List<Solid> bores = [];
    let List<Plane> shoulderFaces = [];
    for each i in range(2) {
      module Geometry.Points.PointXYZ shoulderAt; shoulderAt.x = 53.55 mm; shoulderAt.y = sideOf[i] * 72.5 mm; shoulderAt.z = 414.92 mm;
      module Geometry.Planes.PlaneThroughPointNormal shoulderFace; shoulderFace.point = shoulderAt.point;
      shoulderFace.nx = shoulderNx[i]; shoulderFace.ny = shoulderNy[i]; shoulderFace.nz = shoulderNz[i];
      module Geometry.Points.PointXYZ backAt; backAt.x = 53.55 mm - shoulderNx[i] * 95 mm; backAt.y = sideOf[i] * 72.5 mm - shoulderNy[i] * 95 mm; backAt.z = 414.92 mm - shoulderNz[i] * 95 mm;
      module Geometry.Curves.TwoPointLine shoulderAxis; shoulderAxis.startPoint = shoulderAt.point; shoulderAxis.endPoint = backAt.point;
      module Geometry.Solids.Cone shoulder; shoulder.axis = shoulderAxis.line; shoulder.radiusStart = 62.4 mm; shoulder.radiusEnd = 71 mm;
      module Geometry.Solids.CylinderAt bore; bore.base = shoulderAt.point; bore.direction = "vector"; bore.radius = 36.5 mm; bore.height = -32 mm;
      bore.dx = shoulderNx[i]; bore.dy = shoulderNy[i]; bore.dz = shoulderNz[i];
      append shoulder.solid to shoulders;
      append bore.solid to bores;
      append shoulderFace.plane to shoulderFaces;
    }
    module Geometry.Operations.TrimByPlane headCutL; headCutL.solid = headSkin.solid; headCutL.plane = shoulderFaces[0]; headCutL.keep = "below";
    module Geometry.Operations.TrimByPlane headCut; headCut.solid = headCutL.solid; headCut.plane = shoulderFaces[1]; headCut.keep = "below";
    module Geometry.Boolean.BooleanUnion headFull; headFull.target = headCut.solid; headFull.tool = shoulders[0]; headFull.tools = [shoulders[1]];
    module Geometry.Boolean.BooleanDifference head; head.target = headFull.solid; head.tool = bores[0]; head.tools = [bores[1]];
    // eight mounting holes through the toes, each with a seat for the screw head
    let List<Solid> footDrills = [];
    for each i in range(8) {
      let Integer row = floor(i / 4);
      let Integer place = i - 4 * row;
      let List<Length> holeY = [-162 mm, -124 mm, 124 mm, 162 mm];
      module Geometry.Points.PointXYZ holeAt; holeAt.x = 20 mm + row * 80 mm; holeAt.y = holeY[place]; holeAt.z = -20 mm;
      module Geometry.Solids.CylinderAt hole; hole.base = holeAt.point; hole.radius = inputs.footHole / 2; hole.height = 140 mm;
      module Geometry.Points.PointXYZ seatAt; seatAt.x = 20 mm + row * 80 mm; seatAt.y = holeY[place]; seatAt.z = 12 mm;
      module Geometry.Solids.CylinderAt seat; seat.base = seatAt.point; seat.radius = inputs.footSeat / 2; seat.height = 100 mm;
      append hole.solid to footDrills;
      append seat.solid to footDrills;
    }
    module Geometry.Boolean.BooleanUnion torsoFull; torsoFull.target = column.solid; torsoFull.tool = flare.solid; torsoFull.tools = [foot.solid, head.solid];
    // the cabinet slides in under the body
    module Geometry.Points.PointXYZ cabinetRoomAt; cabinetRoomAt.x = -324 mm; cabinetRoomAt.y = -161 mm; cabinetRoomAt.z = -100 mm;
    module Geometry.Solids.Box cabinetRoom; cabinetRoom.corner = cabinetRoomAt.point; cabinetRoom.sizeX = 334 mm; cabinetRoom.sizeY = 322 mm; cabinetRoom.sizeZ = 95.1 mm;
    module Geometry.Boolean.BooleanDifference torso; torso.target = torsoFull.solid; torso.tool = cabinetRoom.solid; torso.tools = footDrills;
    module Geometry.Operations.AssignMaterial bodyPaint; bodyPaint.solid = torso.solid; bodyPaint.material = inputs.bodyColour;
    module Geometry.Operations.SetProperty body; body.solid = bodyPaint.solid; body.name = "Mass"; body.value = "25.0462 kg";
    // the control cabinet, with its plugs, fan grilles and four rubber feet
    module Geometry.Sketches.Sketch cabinetPlan; cabinetPlan.plane = top.plane;
    cabinetPlan.entities = ["point p1 -323.000mm -110.000mm", "point p2 -305.000mm -157.500mm", "point p3 -3.000mm -157.500mm", "point p4 0.000mm -154.500mm", "point p5 0.000mm 154.500mm", "point p6 -3.000mm 157.500mm", "point p7 -305.000mm 157.500mm", "point p8 -323.000mm 110.000mm", "line e0 p1 p2", "line e1 p2 p3", "line e2 p3 p4", "line e3 p4 p5", "line e4 p5 p6", "line e5 p6 p7", "line e6 p7 p8", "line e7 p8 p1"];
    module Geometry.Solids.ExtrudeClosedProfile cabinetBox; cabinetBox.profile = cabinetPlan.profile; cabinetBox.plane = top.plane; cabinetBox.startOffset = -91.5 mm; cabinetBox.distance = 86.5 mm;
    let List<Solid> slots = [];
    for each i in range(20) {
      let Integer bank = floor(i / 10);
      module Geometry.Points.PointXYZ slotAt; slotAt.x = -3 mm; slotAt.y = -138 mm + bank * 208 mm + (i - 10 * bank) * 7 mm; slotAt.z = -76 mm;
      module Geometry.Solids.Box slot; slot.corner = slotAt.point; slot.sizeX = 10 mm; slot.sizeY = 3.2 mm; slot.sizeZ = 56 mm;
      append slot.solid to slots;
    }
    module Geometry.Boolean.BooleanDifference cabinetCut; cabinetCut.target = cabinetBox.solid; cabinetCut.tool = slots[0]; cabinetCut.tools = slots;
    module Geometry.Operations.AssignMaterial basePlatePaint; basePlatePaint.solid = cabinetCut.solid; basePlatePaint.material = inputs.cabinetColour;
    module Geometry.Operations.SetProperty basePlate; basePlate.solid = basePlatePaint.solid; basePlate.name = "Mass"; basePlate.value = "5.8231 kg";
    module Geometry.Points.PointXYZ plugAAt; plugAAt.x = -262 mm; plugAAt.y = -157 mm; plugAAt.z = -47 mm;
    module Geometry.Solids.CylinderAt plugA; plugA.base = plugAAt.point; plugA.direction = "Y"; plugA.radius = 12 mm; plugA.height = -22 mm;
    module Geometry.Points.PointXYZ plugBAt; plugBAt.x = -210 mm; plugBAt.y = -157 mm; plugBAt.z = -47 mm;
    module Geometry.Solids.CylinderAt plugB; plugB.base = plugBAt.point; plugB.direction = "Y"; plugB.radius = 9 mm; plugB.height = -22 mm;
    module Geometry.Points.PointXYZ plugCAt; plugCAt.x = -128 mm; plugCAt.y = 157 mm; plugCAt.z = -70 mm;
    module Geometry.Solids.Box plugC; plugC.corner = plugCAt.point; plugC.sizeX = 43 mm; plugC.sizeY = 9 mm; plugC.sizeZ = 45 mm;
    module Geometry.Points.PointXYZ plugDAt; plugDAt.x = -285 mm; plugDAt.y = 157 mm; plugDAt.z = -70 mm;
    module Geometry.Solids.Box plugD; plugD.corner = plugDAt.point; plugD.sizeX = 135 mm; plugD.sizeY = 3 mm; plugD.sizeZ = 50 mm;
    let List<Solid> plugs = [];
    for each item in [plugA.solid, plugB.solid, plugC.solid, plugD.solid] {
      module Geometry.Operations.AssignMaterial plugDarkPaint; plugDarkPaint.solid = item; plugDarkPaint.material = inputs.capColour;
      module Geometry.Operations.SetProperty plugDark; plugDark.solid = plugDarkPaint.solid; plugDark.name = "Mass"; plugDark.value = "0.0200 kg";
      append plugDark.solid to plugs;
    }
    let List<Solid> feet = [];
    for each i in range(4) {
      module Geometry.Points.PointXYZ rubberAt; rubberAt.x = -30 mm - floor(i / 2) * 270 mm; rubberAt.y = 132 mm - (i - 2 * floor(i / 2)) * 264 mm; rubberAt.z = -100 mm;
      module Geometry.Solids.CylinderAt rubber; rubber.base = rubberAt.point; rubber.radius = 8 mm; rubber.height = 9 mm;
      module Geometry.Operations.AssignMaterial rubberDarkPaint; rubberDarkPaint.solid = rubber.solid; rubberDarkPaint.material = inputs.fingerColour;
      module Geometry.Operations.SetProperty rubberDark; rubberDark.solid = rubberDarkPaint.solid; rubberDark.name = "Mass"; rubberDark.value = "0.0050 kg";
      append rubberDark.solid to feet;
    }
    // ==== The body onto the floor
    module Geometry.Operations.PlaceByMatrix bodyLifted; bodyLifted.solid = body.solid; bodyLifted.dz = footHeight;
    module Geometry.Operations.PlaceByMatrix baseLifted; baseLifted.solid = basePlate.solid; baseLifted.dz = footHeight;
    let List<Solid> fittings = [];
    for each item in plugs {
      module Geometry.Operations.PlaceByMatrix plugLifted; plugLifted.solid = item; plugLifted.dz = footHeight;
      append plugLifted.solid to fittings;
    }
    for each item in feet {
      module Geometry.Operations.PlaceByMatrix footLifted; footLifted.solid = item; footLifted.dz = footHeight;
      append footLifted.solid to fittings;
    }
    // ==== the table, the tray, the slides in their holders and the camera
    module Geometry.Points.PointXYZ tableTopC;
    tableTopC.x = -0.45000 m; tableTopC.y = -0.60000 m; tableTopC.z = inputs.tableHeight - 0.04 m;
    module Geometry.Solids.Box tableTopRaw;
    tableTopRaw.corner = tableTopC.point;
    tableTopRaw.sizeX = 1.3 m;
    tableTopRaw.sizeY = 1.2 m;
    tableTopRaw.sizeZ = 0.04 m;
    module Geometry.Operations.AssignMaterial tableTop;
    tableTop.solid = tableTopRaw.solid; tableTop.material = inputs.tableColour;
    module Geometry.Points.PointXYZ tableLegAC;
    tableLegAC.x = -0.42000 m; tableLegAC.y = -0.57000 m; tableLegAC.z = 0 m;
    module Geometry.Solids.Box tableLegARaw;
    tableLegARaw.corner = tableLegAC.point;
    tableLegARaw.sizeX = 0.03 m;
    tableLegARaw.sizeY = 0.03 m;
    tableLegARaw.sizeZ = inputs.tableHeight - 0.04 m;
    module Geometry.Operations.AssignMaterial tableLegA;
    tableLegA.solid = tableLegARaw.solid; tableLegA.material = inputs.tableColour;
    module Geometry.Points.PointXYZ tableLegBC;
    tableLegBC.x = -0.42000 m; tableLegBC.y = 0.54000 m; tableLegBC.z = 0 m;
    module Geometry.Solids.Box tableLegBRaw;
    tableLegBRaw.corner = tableLegBC.point;
    tableLegBRaw.sizeX = 0.03 m;
    tableLegBRaw.sizeY = 0.03 m;
    tableLegBRaw.sizeZ = inputs.tableHeight - 0.04 m;
    module Geometry.Operations.AssignMaterial tableLegB;
    tableLegB.solid = tableLegBRaw.solid; tableLegB.material = inputs.tableColour;
    module Geometry.Points.PointXYZ tableLegCC;
    tableLegCC.x = 0.80000 m; tableLegCC.y = -0.57000 m; tableLegCC.z = 0 m;
    module Geometry.Solids.Box tableLegCRaw;
    tableLegCRaw.corner = tableLegCC.point;
    tableLegCRaw.sizeX = 0.03 m;
    tableLegCRaw.sizeY = 0.03 m;
    tableLegCRaw.sizeZ = inputs.tableHeight - 0.04 m;
    module Geometry.Operations.AssignMaterial tableLegC;
    tableLegC.solid = tableLegCRaw.solid; tableLegC.material = inputs.tableColour;
    module Geometry.Points.PointXYZ tableLegDC;
    tableLegDC.x = 0.80000 m; tableLegDC.y = 0.54000 m; tableLegDC.z = 0 m;
    module Geometry.Solids.Box tableLegDRaw;
    tableLegDRaw.corner = tableLegDC.point;
    tableLegDRaw.sizeX = 0.03 m;
    tableLegDRaw.sizeY = 0.03 m;
    tableLegDRaw.sizeZ = inputs.tableHeight - 0.04 m;
    module Geometry.Operations.AssignMaterial tableLegD;
    tableLegD.solid = tableLegDRaw.solid; tableLegD.material = inputs.tableColour;
    module Geometry.Points.PointXYZ trayBaseC;
    trayBaseC.x = 0.27000 m; trayBaseC.y = -0.34000 m; trayBaseC.z = inputs.tableHeight;
    module Geometry.Solids.Box trayBaseRaw;
    trayBaseRaw.corner = trayBaseC.point;
    trayBaseRaw.sizeX = 0.24 m;
    trayBaseRaw.sizeY = 0.46 m;
    trayBaseRaw.sizeZ = 0.008 m;
    module Geometry.Operations.AssignMaterial trayBase;
    trayBase.solid = trayBaseRaw.solid; trayBase.material = inputs.trayColour;
    module Geometry.Points.PointXYZ trayWallAC;
    trayWallAC.x = 0.27000 m; trayWallAC.y = -0.34000 m; trayWallAC.z = inputs.tableHeight + 0.0080 m;
    module Geometry.Solids.Box trayWallARaw;
    trayWallARaw.corner = trayWallAC.point;
    trayWallARaw.sizeX = 0.004 m;
    trayWallARaw.sizeY = 0.46 m;
    trayWallARaw.sizeZ = 0.012 m;
    module Geometry.Operations.AssignMaterial trayWallA;
    trayWallA.solid = trayWallARaw.solid; trayWallA.material = inputs.trayColour;
    module Geometry.Points.PointXYZ trayWallBC;
    trayWallBC.x = 0.50600 m; trayWallBC.y = -0.34000 m; trayWallBC.z = inputs.tableHeight + 0.0080 m;
    module Geometry.Solids.Box trayWallBRaw;
    trayWallBRaw.corner = trayWallBC.point;
    trayWallBRaw.sizeX = 0.004 m;
    trayWallBRaw.sizeY = 0.46 m;
    trayWallBRaw.sizeZ = 0.012 m;
    module Geometry.Operations.AssignMaterial trayWallB;
    trayWallB.solid = trayWallBRaw.solid; trayWallB.material = inputs.trayColour;
    module Geometry.Points.PointXYZ trayWallCC;
    trayWallCC.x = 0.27400 m; trayWallCC.y = -0.34000 m; trayWallCC.z = inputs.tableHeight + 0.0080 m;
    module Geometry.Solids.Box trayWallCRaw;
    trayWallCRaw.corner = trayWallCC.point;
    trayWallCRaw.sizeX = 0.232 m;
    trayWallCRaw.sizeY = 0.004 m;
    trayWallCRaw.sizeZ = 0.012 m;
    module Geometry.Operations.AssignMaterial trayWallC;
    trayWallC.solid = trayWallCRaw.solid; trayWallC.material = inputs.trayColour;
    module Geometry.Points.PointXYZ trayWallDC;
    trayWallDC.x = 0.27400 m; trayWallDC.y = 0.11600 m; trayWallDC.z = inputs.tableHeight + 0.0080 m;
    module Geometry.Solids.Box trayWallDRaw;
    trayWallDRaw.corner = trayWallDC.point;
    trayWallDRaw.sizeX = 0.232 m;
    trayWallDRaw.sizeY = 0.004 m;
    trayWallDRaw.sizeZ = 0.012 m;
    module Geometry.Operations.AssignMaterial trayWallD;
    trayWallD.solid = trayWallDRaw.solid; trayWallD.material = inputs.trayColour;
    module Geometry.Points.PointXYZ holderABlockC;
    holderABlockC.x = 0.30000 m; holderABlockC.y = -0.09000 m; holderABlockC.z = inputs.tableHeight + 0.0080 m;
    module Geometry.Solids.Box holderABlockRaw;
    holderABlockRaw.corner = holderABlockC.point;
    holderABlockRaw.sizeX = 0.094 m;
    holderABlockRaw.sizeY = 0.178 m;
    holderABlockRaw.sizeZ = 0.01 m;
    module Geometry.Points.PointXYZ holderAPocket1C;
    holderAPocket1C.x = 0.3080 m; holderAPocket1C.y = -0.0820 m; holderAPocket1C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box holderAPocket_1;
    holderAPocket_1.corner = holderAPocket1C.point;
    holderAPocket_1.sizeX = 0.078 m;
    holderAPocket_1.sizeY = 0.028 m;
    holderAPocket_1.sizeZ = 0.003 m;
    module Geometry.Boolean.BooleanDifference holderACut_1;
    holderACut_1.target = holderABlockRaw.solid; holderACut_1.tool = holderAPocket_1.solid;
    module Geometry.Points.PointXYZ holderAPocket2C;
    holderAPocket2C.x = 0.3080 m; holderAPocket2C.y = -0.0480 m; holderAPocket2C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box holderAPocket_2;
    holderAPocket_2.corner = holderAPocket2C.point;
    holderAPocket_2.sizeX = 0.078 m;
    holderAPocket_2.sizeY = 0.028 m;
    holderAPocket_2.sizeZ = 0.003 m;
    module Geometry.Boolean.BooleanDifference holderACut_2;
    holderACut_2.target = holderACut_1.solid; holderACut_2.tool = holderAPocket_2.solid;
    module Geometry.Points.PointXYZ holderAPocket3C;
    holderAPocket3C.x = 0.3080 m; holderAPocket3C.y = -0.0140 m; holderAPocket3C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box holderAPocket_3;
    holderAPocket_3.corner = holderAPocket3C.point;
    holderAPocket_3.sizeX = 0.078 m;
    holderAPocket_3.sizeY = 0.028 m;
    holderAPocket_3.sizeZ = 0.003 m;
    module Geometry.Boolean.BooleanDifference holderACut_3;
    holderACut_3.target = holderACut_2.solid; holderACut_3.tool = holderAPocket_3.solid;
    module Geometry.Points.PointXYZ holderAPocket4C;
    holderAPocket4C.x = 0.3080 m; holderAPocket4C.y = 0.0200 m; holderAPocket4C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box holderAPocket_4;
    holderAPocket_4.corner = holderAPocket4C.point;
    holderAPocket_4.sizeX = 0.078 m;
    holderAPocket_4.sizeY = 0.028 m;
    holderAPocket_4.sizeZ = 0.003 m;
    module Geometry.Boolean.BooleanDifference holderACut_4;
    holderACut_4.target = holderACut_3.solid; holderACut_4.tool = holderAPocket_4.solid;
    module Geometry.Points.PointXYZ holderAPocket5C;
    holderAPocket5C.x = 0.3080 m; holderAPocket5C.y = 0.0540 m; holderAPocket5C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box holderAPocket_5;
    holderAPocket_5.corner = holderAPocket5C.point;
    holderAPocket_5.sizeX = 0.078 m;
    holderAPocket_5.sizeY = 0.028 m;
    holderAPocket_5.sizeZ = 0.003 m;
    module Geometry.Boolean.BooleanDifference holderACut_5;
    holderACut_5.target = holderACut_4.solid; holderACut_5.tool = holderAPocket_5.solid;
    module Geometry.Operations.AssignMaterial holderA;
    holderA.solid = holderACut_5.solid; holderA.material = inputs.trayColour;
    module Geometry.Points.PointXYZ slideA1C;
    slideA1C.x = 0.30900 m; slideA1C.y = -0.08100 m; slideA1C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box slideA1Raw;
    slideA1Raw.corner = slideA1C.point;
    slideA1Raw.sizeX = 0.076 m;
    slideA1Raw.sizeY = 0.026 m;
    slideA1Raw.sizeZ = 0.001 m;
    module Geometry.Operations.AssignMaterial slideA1;
    slideA1.solid = slideA1Raw.solid; slideA1.material = inputs.slideColour;
    module Geometry.Points.PointXYZ labelA1C;
    labelA1C.x = 0.36700 m; labelA1C.y = -0.08100 m; labelA1C.z = inputs.tableHeight + 0.0184 m;
    module Geometry.Solids.Box labelA1Raw;
    labelA1Raw.corner = labelA1C.point;
    labelA1Raw.sizeX = 0.018 m;
    labelA1Raw.sizeY = 0.026 m;
    labelA1Raw.sizeZ = 0.0003 m;
    module Geometry.Operations.AssignMaterial labelA1;
    labelA1.solid = labelA1Raw.solid; labelA1.material = inputs.labelColour;
    module Geometry.Points.PointXYZ slideA2C;
    slideA2C.x = 0.30900 m; slideA2C.y = -0.04700 m; slideA2C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box slideA2Raw;
    slideA2Raw.corner = slideA2C.point;
    slideA2Raw.sizeX = 0.076 m;
    slideA2Raw.sizeY = 0.026 m;
    slideA2Raw.sizeZ = 0.001 m;
    module Geometry.Operations.AssignMaterial slideA2;
    slideA2.solid = slideA2Raw.solid; slideA2.material = inputs.slideColour;
    module Geometry.Points.PointXYZ labelA2C;
    labelA2C.x = 0.36700 m; labelA2C.y = -0.04700 m; labelA2C.z = inputs.tableHeight + 0.0184 m;
    module Geometry.Solids.Box labelA2Raw;
    labelA2Raw.corner = labelA2C.point;
    labelA2Raw.sizeX = 0.018 m;
    labelA2Raw.sizeY = 0.026 m;
    labelA2Raw.sizeZ = 0.0003 m;
    module Geometry.Operations.AssignMaterial labelA2;
    labelA2.solid = labelA2Raw.solid; labelA2.material = inputs.labelColour;
    module Geometry.Points.PointXYZ slideA3C;
    slideA3C.x = 0.30900 m; slideA3C.y = -0.01300 m; slideA3C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box slideA3Raw;
    slideA3Raw.corner = slideA3C.point;
    slideA3Raw.sizeX = 0.076 m;
    slideA3Raw.sizeY = 0.026 m;
    slideA3Raw.sizeZ = 0.001 m;
    module Geometry.Operations.AssignMaterial slideA3;
    slideA3.solid = slideA3Raw.solid; slideA3.material = inputs.slideColour;
    module Geometry.Points.PointXYZ labelA3C;
    labelA3C.x = 0.36700 m; labelA3C.y = -0.01300 m; labelA3C.z = inputs.tableHeight + 0.0184 m;
    module Geometry.Solids.Box labelA3Raw;
    labelA3Raw.corner = labelA3C.point;
    labelA3Raw.sizeX = 0.018 m;
    labelA3Raw.sizeY = 0.026 m;
    labelA3Raw.sizeZ = 0.0003 m;
    module Geometry.Operations.AssignMaterial labelA3;
    labelA3.solid = labelA3Raw.solid; labelA3.material = inputs.labelColour;
    module Geometry.Points.PointXYZ slideA4C;
    slideA4C.x = 0.30900 m; slideA4C.y = 0.02100 m; slideA4C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box slideA4Raw;
    slideA4Raw.corner = slideA4C.point;
    slideA4Raw.sizeX = 0.076 m;
    slideA4Raw.sizeY = 0.026 m;
    slideA4Raw.sizeZ = 0.001 m;
    module Geometry.Operations.AssignMaterial slideA4;
    slideA4.solid = slideA4Raw.solid; slideA4.material = inputs.slideColour;
    module Geometry.Points.PointXYZ labelA4C;
    labelA4C.x = 0.36700 m; labelA4C.y = 0.02100 m; labelA4C.z = inputs.tableHeight + 0.0184 m;
    module Geometry.Solids.Box labelA4Raw;
    labelA4Raw.corner = labelA4C.point;
    labelA4Raw.sizeX = 0.018 m;
    labelA4Raw.sizeY = 0.026 m;
    labelA4Raw.sizeZ = 0.0003 m;
    module Geometry.Operations.AssignMaterial labelA4;
    labelA4.solid = labelA4Raw.solid; labelA4.material = inputs.labelColour;
    module Geometry.Points.PointXYZ slideA5C;
    slideA5C.x = 0.30900 m; slideA5C.y = 0.05500 m; slideA5C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box slideA5Raw;
    slideA5Raw.corner = slideA5C.point;
    slideA5Raw.sizeX = 0.076 m;
    slideA5Raw.sizeY = 0.026 m;
    slideA5Raw.sizeZ = 0.001 m;
    module Geometry.Operations.AssignMaterial slideA5;
    slideA5.solid = slideA5Raw.solid; slideA5.material = inputs.slideColour;
    module Geometry.Points.PointXYZ labelA5C;
    labelA5C.x = 0.36700 m; labelA5C.y = 0.05500 m; labelA5C.z = inputs.tableHeight + 0.0184 m;
    module Geometry.Solids.Box labelA5Raw;
    labelA5Raw.corner = labelA5C.point;
    labelA5Raw.sizeX = 0.018 m;
    labelA5Raw.sizeY = 0.026 m;
    labelA5Raw.sizeZ = 0.0003 m;
    module Geometry.Operations.AssignMaterial labelA5;
    labelA5.solid = labelA5Raw.solid; labelA5.material = inputs.labelColour;
    module Geometry.Points.PointXYZ holderBBlockC;
    holderBBlockC.x = 0.30000 m; holderBBlockC.y = -0.31000 m; holderBBlockC.z = inputs.tableHeight + 0.0080 m;
    module Geometry.Solids.Box holderBBlockRaw;
    holderBBlockRaw.corner = holderBBlockC.point;
    holderBBlockRaw.sizeX = 0.094 m;
    holderBBlockRaw.sizeY = 0.178 m;
    holderBBlockRaw.sizeZ = 0.01 m;
    module Geometry.Points.PointXYZ holderBPocket1C;
    holderBPocket1C.x = 0.3080 m; holderBPocket1C.y = -0.3020 m; holderBPocket1C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box holderBPocket_1;
    holderBPocket_1.corner = holderBPocket1C.point;
    holderBPocket_1.sizeX = 0.078 m;
    holderBPocket_1.sizeY = 0.028 m;
    holderBPocket_1.sizeZ = 0.003 m;
    module Geometry.Boolean.BooleanDifference holderBCut_1;
    holderBCut_1.target = holderBBlockRaw.solid; holderBCut_1.tool = holderBPocket_1.solid;
    module Geometry.Points.PointXYZ holderBPocket2C;
    holderBPocket2C.x = 0.3080 m; holderBPocket2C.y = -0.2680 m; holderBPocket2C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box holderBPocket_2;
    holderBPocket_2.corner = holderBPocket2C.point;
    holderBPocket_2.sizeX = 0.078 m;
    holderBPocket_2.sizeY = 0.028 m;
    holderBPocket_2.sizeZ = 0.003 m;
    module Geometry.Boolean.BooleanDifference holderBCut_2;
    holderBCut_2.target = holderBCut_1.solid; holderBCut_2.tool = holderBPocket_2.solid;
    module Geometry.Points.PointXYZ holderBPocket3C;
    holderBPocket3C.x = 0.3080 m; holderBPocket3C.y = -0.2340 m; holderBPocket3C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box holderBPocket_3;
    holderBPocket_3.corner = holderBPocket3C.point;
    holderBPocket_3.sizeX = 0.078 m;
    holderBPocket_3.sizeY = 0.028 m;
    holderBPocket_3.sizeZ = 0.003 m;
    module Geometry.Boolean.BooleanDifference holderBCut_3;
    holderBCut_3.target = holderBCut_2.solid; holderBCut_3.tool = holderBPocket_3.solid;
    module Geometry.Points.PointXYZ holderBPocket4C;
    holderBPocket4C.x = 0.3080 m; holderBPocket4C.y = -0.2000 m; holderBPocket4C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box holderBPocket_4;
    holderBPocket_4.corner = holderBPocket4C.point;
    holderBPocket_4.sizeX = 0.078 m;
    holderBPocket_4.sizeY = 0.028 m;
    holderBPocket_4.sizeZ = 0.003 m;
    module Geometry.Boolean.BooleanDifference holderBCut_4;
    holderBCut_4.target = holderBCut_3.solid; holderBCut_4.tool = holderBPocket_4.solid;
    module Geometry.Points.PointXYZ holderBPocket5C;
    holderBPocket5C.x = 0.3080 m; holderBPocket5C.y = -0.1660 m; holderBPocket5C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box holderBPocket_5;
    holderBPocket_5.corner = holderBPocket5C.point;
    holderBPocket_5.sizeX = 0.078 m;
    holderBPocket_5.sizeY = 0.028 m;
    holderBPocket_5.sizeZ = 0.003 m;
    module Geometry.Boolean.BooleanDifference holderBCut_5;
    holderBCut_5.target = holderBCut_4.solid; holderBCut_5.tool = holderBPocket_5.solid;
    module Geometry.Operations.AssignMaterial holderB;
    holderB.solid = holderBCut_5.solid; holderB.material = inputs.trayColour;
    module Geometry.Points.PointXYZ slideB1C;
    slideB1C.x = 0.30900 m; slideB1C.y = -0.30100 m; slideB1C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box slideB1Raw;
    slideB1Raw.corner = slideB1C.point;
    slideB1Raw.sizeX = 0.076 m;
    slideB1Raw.sizeY = 0.026 m;
    slideB1Raw.sizeZ = 0.001 m;
    module Geometry.Operations.AssignMaterial slideB1;
    slideB1.solid = slideB1Raw.solid; slideB1.material = inputs.slideColour;
    module Geometry.Points.PointXYZ labelB1C;
    labelB1C.x = 0.36700 m; labelB1C.y = -0.30100 m; labelB1C.z = inputs.tableHeight + 0.0184 m;
    module Geometry.Solids.Box labelB1Raw;
    labelB1Raw.corner = labelB1C.point;
    labelB1Raw.sizeX = 0.018 m;
    labelB1Raw.sizeY = 0.026 m;
    labelB1Raw.sizeZ = 0.0003 m;
    module Geometry.Operations.AssignMaterial labelB1;
    labelB1.solid = labelB1Raw.solid; labelB1.material = inputs.labelColour;
    module Geometry.Points.PointXYZ slideB2C;
    slideB2C.x = 0.30900 m; slideB2C.y = -0.26700 m; slideB2C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box slideB2Raw;
    slideB2Raw.corner = slideB2C.point;
    slideB2Raw.sizeX = 0.076 m;
    slideB2Raw.sizeY = 0.026 m;
    slideB2Raw.sizeZ = 0.001 m;
    module Geometry.Operations.AssignMaterial slideB2;
    slideB2.solid = slideB2Raw.solid; slideB2.material = inputs.slideColour;
    module Geometry.Points.PointXYZ labelB2C;
    labelB2C.x = 0.36700 m; labelB2C.y = -0.26700 m; labelB2C.z = inputs.tableHeight + 0.0184 m;
    module Geometry.Solids.Box labelB2Raw;
    labelB2Raw.corner = labelB2C.point;
    labelB2Raw.sizeX = 0.018 m;
    labelB2Raw.sizeY = 0.026 m;
    labelB2Raw.sizeZ = 0.0003 m;
    module Geometry.Operations.AssignMaterial labelB2;
    labelB2.solid = labelB2Raw.solid; labelB2.material = inputs.labelColour;
    module Geometry.Points.PointXYZ slideB3C;
    slideB3C.x = 0.30900 m; slideB3C.y = -0.23300 m; slideB3C.z = inputs.tableHeight + 0.0174 m;
    module Geometry.Solids.Box slideB3Raw;
    slideB3Raw.corner = slideB3C.point;
    slideB3Raw.sizeX = 0.076 m;
    slideB3Raw.sizeY = 0.026 m;
    slideB3Raw.sizeZ = 0.001 m;
    module Geometry.Operations.AssignMaterial slideB3;
    slideB3.solid = slideB3Raw.solid; slideB3.material = inputs.slideColour;
    module Geometry.Points.PointXYZ labelB3C;
    labelB3C.x = 0.36700 m; labelB3C.y = -0.23300 m; labelB3C.z = inputs.tableHeight + 0.0184 m;
    module Geometry.Solids.Box labelB3Raw;
    labelB3Raw.corner = labelB3C.point;
    labelB3Raw.sizeX = 0.018 m;
    labelB3Raw.sizeY = 0.026 m;
    labelB3Raw.sizeZ = 0.0003 m;
    module Geometry.Operations.AssignMaterial labelB3;
    labelB3.solid = labelB3Raw.solid; labelB3.material = inputs.labelColour;
    module Geometry.Points.PointXYZ cameraPostA;
    cameraPostA.x = 0.3470 m; cameraPostA.y = 0.2800 m; cameraPostA.z = inputs.tableHeight;
    module Geometry.Points.PointXYZ cameraPostB;
    cameraPostB.x = 0.3470 m; cameraPostB.y = 0.2800 m; cameraPostB.z = inputs.tableHeight + 0.4660 m;
    module Geometry.Curves.TwoPointLine cameraPostAx;
    cameraPostAx.startPoint = cameraPostA.point; cameraPostAx.endPoint = cameraPostB.point;
    module Geometry.Solids.Cylinder cameraPostRaw;
    cameraPostRaw.axis = cameraPostAx.line; cameraPostRaw.radius = 0.012 m;
    module Geometry.Operations.AssignMaterial cameraPost;
    cameraPost.solid = cameraPostRaw.solid; cameraPost.material = inputs.trayColour;
    module Geometry.Points.PointXYZ cameraArmC;
    cameraArmC.x = 0.33700 m; cameraArmC.y = -0.01000 m; cameraArmC.z = inputs.tableHeight + 0.4500 m;
    module Geometry.Solids.Box cameraArmRaw;
    cameraArmRaw.corner = cameraArmC.point;
    cameraArmRaw.sizeX = 0.02 m;
    cameraArmRaw.sizeY = 0.302 m;
    cameraArmRaw.sizeZ = 0.016 m;
    module Geometry.Operations.AssignMaterial cameraArm;
    cameraArm.solid = cameraArmRaw.solid; cameraArm.material = inputs.trayColour;
    module Geometry.Points.PointXYZ cameraBodyC;
    cameraBodyC.x = 0.33450 m; cameraBodyC.y = -0.04500 m; cameraBodyC.z = inputs.tableHeight + 0.4250 m;
    module Geometry.Solids.Box cameraBodyRaw;
    cameraBodyRaw.corner = cameraBodyC.point;
    cameraBodyRaw.sizeX = 0.025 m;
    cameraBodyRaw.sizeY = 0.09 m;
    cameraBodyRaw.sizeZ = 0.025 m;
    module Geometry.Operations.AssignMaterial cameraBody;
    cameraBody.solid = cameraBodyRaw.solid; cameraBody.material = inputs.cameraColour;
    module Geometry.Points.PointXYZ cameraGlassC;
    cameraGlassC.x = 0.33580 m; cameraGlassC.y = -0.04420 m; cameraGlassC.z = inputs.tableHeight + 0.4240 m;
    module Geometry.Solids.Box cameraGlassRaw;
    cameraGlassRaw.corner = cameraGlassC.point;
    cameraGlassRaw.sizeX = 0.0225 m;
    cameraGlassRaw.sizeY = 0.0884 m;
    cameraGlassRaw.sizeZ = 0.001 m;
    module Geometry.Operations.AssignMaterial cameraGlass;
    cameraGlass.solid = cameraGlassRaw.solid; cameraGlass.material = inputs.cameraGlassColour;
    module Geometry.Points.PointXYZ cameraLensLeftA;
    cameraLensLeftA.x = 0.3470 m; cameraLensLeftA.y = -0.0250 m; cameraLensLeftA.z = inputs.tableHeight + 0.4225 m;
    module Geometry.Points.PointXYZ cameraLensLeftB;
    cameraLensLeftB.x = 0.3470 m; cameraLensLeftB.y = -0.0250 m; cameraLensLeftB.z = inputs.tableHeight + 0.4240 m;
    module Geometry.Curves.TwoPointLine cameraLensLeftAx;
    cameraLensLeftAx.startPoint = cameraLensLeftA.point; cameraLensLeftAx.endPoint = cameraLensLeftB.point;
    module Geometry.Solids.Cylinder cameraLensLeftRaw;
    cameraLensLeftRaw.axis = cameraLensLeftAx.line; cameraLensLeftRaw.radius = 0.0035 m;
    module Geometry.Operations.AssignMaterial cameraLensLeft;
    cameraLensLeft.solid = cameraLensLeftRaw.solid; cameraLensLeft.material = inputs.cameraGlassColour;
    module Geometry.Points.PointXYZ cameraProjectorA;
    cameraProjectorA.x = 0.3470 m; cameraProjectorA.y = 0.0000 m; cameraProjectorA.z = inputs.tableHeight + 0.4225 m;
    module Geometry.Points.PointXYZ cameraProjectorB;
    cameraProjectorB.x = 0.3470 m; cameraProjectorB.y = 0.0000 m; cameraProjectorB.z = inputs.tableHeight + 0.4240 m;
    module Geometry.Curves.TwoPointLine cameraProjectorAx;
    cameraProjectorAx.startPoint = cameraProjectorA.point; cameraProjectorAx.endPoint = cameraProjectorB.point;
    module Geometry.Solids.Cylinder cameraProjectorRaw;
    cameraProjectorRaw.axis = cameraProjectorAx.line; cameraProjectorRaw.radius = 0.0045 m;
    module Geometry.Operations.AssignMaterial cameraProjector;
    cameraProjector.solid = cameraProjectorRaw.solid; cameraProjector.material = inputs.cameraGlassColour;
    module Geometry.Points.PointXYZ cameraLensRightA;
    cameraLensRightA.x = 0.3470 m; cameraLensRightA.y = 0.0250 m; cameraLensRightA.z = inputs.tableHeight + 0.4225 m;
    module Geometry.Points.PointXYZ cameraLensRightB;
    cameraLensRightB.x = 0.3470 m; cameraLensRightB.y = 0.0250 m; cameraLensRightB.z = inputs.tableHeight + 0.4240 m;
    module Geometry.Curves.TwoPointLine cameraLensRightAx;
    cameraLensRightAx.startPoint = cameraLensRightA.point; cameraLensRightAx.endPoint = cameraLensRightB.point;
    module Geometry.Solids.Cylinder cameraLensRightRaw;
    cameraLensRightRaw.axis = cameraLensRightAx.line; cameraLensRightRaw.radius = 0.0035 m;
    module Geometry.Operations.AssignMaterial cameraLensRight;
    cameraLensRight.solid = cameraLensRightRaw.solid; cameraLensRight.material = inputs.cameraGlassColour;
    module Geometry.Points.PointXYZ cameraRgbA;
    cameraRgbA.x = 0.3470 m; cameraRgbA.y = 0.0375 m; cameraRgbA.z = inputs.tableHeight + 0.4225 m;
    module Geometry.Points.PointXYZ cameraRgbB;
    cameraRgbB.x = 0.3470 m; cameraRgbB.y = 0.0375 m; cameraRgbB.z = inputs.tableHeight + 0.4240 m;
    module Geometry.Curves.TwoPointLine cameraRgbAx;
    cameraRgbAx.startPoint = cameraRgbA.point; cameraRgbAx.endPoint = cameraRgbB.point;
    module Geometry.Solids.Cylinder cameraRgbRaw;
    cameraRgbRaw.axis = cameraRgbAx.line; cameraRgbRaw.radius = 0.0035 m;
    module Geometry.Operations.AssignMaterial cameraRgb;
    cameraRgb.solid = cameraRgbRaw.solid; cameraRgb.material = inputs.cameraGlassColour;
  }
}
