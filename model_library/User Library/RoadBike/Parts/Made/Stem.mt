MT Stem {
  // A part of the RoadBike: drawn with the top of the headset's cover on the origin, z up the steering axis, x forward.
  descriptor { role Part; version "0.2"; usage Template; }

  about { summary "A road stem as bought, on its spacers: two equal spacers making up the spacer stack (spacers, 20 mm by default: two 10 mm rings), a body with a steerer clamp bored 28.6 mm and split at the back with two M5 pinch screws, a sketched neck, and a 31.8 mm bar clamp whose front half is a separate faceplate held by four ISO 4762 M5 x 16 cap screws into tapped holes in the body. The faceplate stands 1 mm off the body, so the bar is clamped."; }

  outputs {
    output List<Solid> solids source steps.solids;
  }

  parameters {
    parameter Length reach domain [0.07 m,0.13 m] default 0.1 m;
    parameter Length spacers domain [0.005 m,0.04 m] default 0.02 m;   // the whole stack, at least two 2.5 mm spacers
  }

  steps {
    let Length clampBottom = inputs.spacers;
    let Length clampZ = inputs.spacers + 0.02 m;
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";

    // ---- spacers: two equal rings on the steerer below the stem, each half the stack
    module Geometry.Sketches.Sketch spacerRing;
    spacerRing.plane = top.plane;
    spacerRing.entities = ["circle outside O 19mm", "circle bore O 14.3mm"];
    module Geometry.Solids.ExtrudeClosedProfile spacerLow;
    spacerLow.profile = spacerRing.profile; spacerLow.plane = top.plane; spacerLow.distance = inputs.spacers * 0.5;
    module Geometry.Solids.ExtrudeClosedProfile spacerHigh;
    spacerHigh.profile = spacerRing.profile; spacerHigh.plane = top.plane;
    spacerHigh.startOffset = inputs.spacers * 0.5; spacerHigh.distance = inputs.spacers * 0.5;

    // ---- steerer clamp: a 40 mm tall collar with two ears at the back, split between them
    module Geometry.Sketches.Sketch collarOutline;
    collarOutline.plane = top.plane;
    collarOutline.entities = ["circle outside O 19mm"];
    module Geometry.Solids.ExtrudeClosedProfile collar;
    collar.profile = collarOutline.profile; collar.plane = top.plane; collar.startOffset = clampBottom; collar.distance = 0.04 m;
    module Geometry.Sketches.Sketch earOutline;
    earOutline.plane = top.plane;
    earOutline.entities = ["point p -28mm -9mm", "rectangle ears p 14mm 18mm round 2mm"];
    module Geometry.Solids.ExtrudeClosedProfile ears;
    ears.profile = earOutline.profile; ears.plane = top.plane; ears.startOffset = clampBottom; ears.distance = 0.04 m;

    // ---- neck: a 34 mm slot from the steerer to the bar, seen from the side, 34 mm wide
    module Geometry.Sketches.Sketch neckOutline;
    neckOutline.plane = front.plane;
    neckOutline.entities = [
      "point s 0mm 40mm", "point b 100mm 40mm",
      "dim dx O s 0mm", "dim dy O s #0", "dim dx O b #1", "dim dy O b #0",
      "slot neck s b 34mm"
    ];
    neckOutline.dimensions = [clampZ, inputs.reach];
    module Geometry.Solids.ExtrudeClosedProfile neck;
    neck.profile = neckOutline.profile; neck.plane = front.plane; neck.startOffset = -0.017 m; neck.distance = 0.034 m;

    // ---- bar clamp: a barrel round the bar with a tab above and below it for the faceplate screws
    module Geometry.Points.PointXYZ barLeft;
    barLeft.x = inputs.reach; barLeft.y = -0.02 m; barLeft.z = clampZ;
    module Geometry.Points.PointXYZ barRight;
    barRight.x = inputs.reach; barRight.y = 0.02 m; barRight.z = clampZ;
    module Geometry.Curves.TwoPointLine barAxis;
    barAxis.startPoint = barLeft.point; barAxis.endPoint = barRight.point;
    module Geometry.Solids.Cylinder barrel;
    barrel.axis = barAxis.line; barrel.radius = 0.0215 m;
    module Geometry.Sketches.Sketch tabOutline;
    tabOutline.plane = front.plane;
    tabOutline.entities = [
      "point t 92mm 54mm", "dim dx O t #0", "dim dy O t #1", "rectangle upper t 16mm 12mm round 2mm",
      "point u 92mm 14mm", "dim dx O u #0", "dim dy O u #2", "rectangle lower u 16mm 12mm round 2mm"
    ];
    tabOutline.dimensions = [inputs.reach - 0.008 m, clampZ + 0.014 m, clampZ - 0.026 m];
    module Geometry.Solids.ExtrudeClosedProfile tabs;
    tabs.profile = tabOutline.profile; tabs.plane = front.plane; tabs.startOffset = -0.02 m; tabs.distance = 0.04 m;
    module Geometry.Boolean.BooleanUnion clampBlank;
    clampBlank.target = barrel.solid; clampBlank.tool = tabs.solid;

    // ---- the split: the clamp's front half (the faceplate) and its back half, 1 mm apart about the bar's centre plane
    module Geometry.Points.PointXYZ splitFront;
    splitFront.x = inputs.reach + 0.0005 m; splitFront.y = 0 m; splitFront.z = clampZ;
    module Geometry.Planes.PlaneThroughPointNormal faceSide;
    faceSide.point = splitFront.point; faceSide.nx = 1; faceSide.ny = 0; faceSide.nz = 0;
    module Geometry.Points.PointXYZ splitBack;
    splitBack.x = inputs.reach - 0.0005 m; splitBack.y = 0 m; splitBack.z = clampZ;
    module Geometry.Planes.PlaneThroughPointNormal bodySide;
    bodySide.point = splitBack.point; bodySide.nx = 1; bodySide.ny = 0; bodySide.nz = 0;
    module Geometry.Operations.TrimByPlane faceplateBlank;
    faceplateBlank.solid = clampBlank.solid; faceplateBlank.plane = faceSide.plane; faceplateBlank.keep = "above";
    module Geometry.Operations.TrimByPlane rearClamp;
    rearClamp.solid = clampBlank.solid; rearClamp.plane = bodySide.plane; rearClamp.keep = "below";

    // ---- the body: collar, ears, neck and the back half of the bar clamp, bored for the steerer and the bar, split at the back
    module Geometry.Operations.TrimByPlane neckBack;
    neckBack.solid = neck.solid; neckBack.plane = bodySide.plane; neckBack.keep = "below";
    module Geometry.Boolean.BooleanUnion bodyBlank;
    bodyBlank.target = collar.solid; bodyBlank.tool = neckBack.solid; bodyBlank.tools = [ears.solid, rearClamp.solid];
    module Geometry.Points.PointXYZ steerLow;
    steerLow.x = 0 m; steerLow.y = 0 m; steerLow.z = -0.01 m;
    module Geometry.Points.PointXYZ steerHigh;
    steerHigh.x = 0 m; steerHigh.y = 0 m; steerHigh.z = clampBottom + 0.05 m;
    module Geometry.Curves.TwoPointLine steerAxis;
    steerAxis.startPoint = steerLow.point; steerAxis.endPoint = steerHigh.point;
    module Geometry.Solids.Cylinder steererBore;
    steererBore.axis = steerAxis.line; steererBore.radius = 0.0143 m;
    module Geometry.Solids.Cylinder barBore;
    barBore.axis = barAxis.line; barBore.radius = 0.0159 m;
    module Geometry.Sketches.Sketch slitOutline;
    slitOutline.plane = top.plane;
    slitOutline.entities = ["point q -30mm -1mm", "rectangle slit q 18mm 2mm"];
    module Geometry.Solids.ExtrudeClosedProfile slit;
    slit.profile = slitOutline.profile; slit.plane = top.plane; slit.startOffset = clampBottom - 0.001 m; slit.distance = 0.042 m;

    // screw holes: four 4.2 mm tap drills for the faceplate, two 5.5 mm clearance holes across the ears for the pinch screws
    let List<Length> faceYs = [-0.012 m, 0.012 m, -0.012 m, 0.012 m];
    let List<Length> faceZs = [clampZ + 0.02 m, clampZ + 0.02 m, clampZ - 0.02 m, clampZ - 0.02 m];
    let List<Solid> tapDrills = [];
    let List<Solid> clearances = [];
    let List<Solid> faceScrews = [];
    for each i in range(4) {
      module Geometry.Points.PointXYZ headAt;
      headAt.x = inputs.reach + 0.008 m; headAt.y = faceYs[i]; headAt.z = faceZs[i];
      module Geometry.Points.PointXYZ tipAt;
      tipAt.x = inputs.reach - 0.014 m; tipAt.y = faceYs[i]; tipAt.z = faceZs[i];
      module Geometry.Curves.TwoPointLine screwAxis;
      screwAxis.startPoint = headAt.point; screwAxis.endPoint = tipAt.point;
      module Geometry.Solids.Cylinder tapDrill;
      tapDrill.axis = screwAxis.line; tapDrill.radius = 0.0021 m;
      module Geometry.Solids.Cylinder clearance;
      clearance.axis = screwAxis.line; clearance.radius = 0.00275 m;
      module Geometry.Hardware.IsoScrew faceScrew;
      faceScrew.size = "M5"; faceScrew.length = 0.016 m; faceScrew.axis = screwAxis.line;
      module Geometry.Operations.SetProperty faceScrewName;
      faceScrewName.solid = faceScrew.solid; faceScrewName.name = "Name"; faceScrewName.value = "Faceplate screw M5x16";
      module Geometry.Operations.SetProperty faceScrewTorque;
      faceScrewTorque.solid = faceScrewName.solid; faceScrewTorque.name = "Torque"; faceScrewTorque.value = "5 Nm";
      append tapDrill.solid to tapDrills;
      append clearance.solid to clearances;
      append faceScrewTorque.solid to faceScrews;
    }
    let List<Solid> pinchScrews = [];
    let List<Solid> bodyCuts = [barBore.solid, slit.solid];
    for each z in [clampBottom + 0.01 m, clampBottom + 0.03 m] {
      module Geometry.Points.PointXYZ pinchHead;
      pinchHead.x = -0.021 m; pinchHead.y = -0.009 m; pinchHead.z = z;
      module Geometry.Points.PointXYZ pinchTip;
      pinchTip.x = -0.021 m; pinchTip.y = 0.011 m; pinchTip.z = z;
      module Geometry.Curves.TwoPointLine pinchAxis;
      pinchAxis.startPoint = pinchHead.point; pinchAxis.endPoint = pinchTip.point;
      module Geometry.Solids.Cylinder pinchHole;
      pinchHole.axis = pinchAxis.line; pinchHole.radius = 0.00275 m;
      module Geometry.Hardware.IsoScrew pinchScrew;
      pinchScrew.size = "M5"; pinchScrew.length = 0.02 m; pinchScrew.axis = pinchAxis.line;
      module Geometry.Operations.SetProperty pinchName;
      pinchName.solid = pinchScrew.solid; pinchName.name = "Name"; pinchName.value = "Steerer pinch screw M5x20";
      module Geometry.Operations.SetProperty pinchTorque;
      pinchTorque.solid = pinchName.solid; pinchTorque.name = "Torque"; pinchTorque.value = "5 Nm";
      append pinchHole.solid to bodyCuts;
      append pinchTorque.solid to pinchScrews;
    }
    for each d in tapDrills { append d to bodyCuts; }
    module Geometry.Boolean.BooleanDifference bodyBored;
    bodyBored.target = bodyBlank.solid; bodyBored.tool = steererBore.solid; bodyBored.tools = bodyCuts;
    module Geometry.Operations.SetProperty bodyName;
    bodyName.solid = bodyBored.solid; bodyName.name = "Name"; bodyName.value = "Stem body";
    module Geometry.Operations.AssignMaterial body;
    body.solid = bodyName.solid; body.material = "Aluminium 6061"; body.colour = "#26272a";
    module Geometry.Boolean.BooleanDifference faceplateBored;
    faceplateBored.target = faceplateBlank.solid; faceplateBored.tool = barBore.solid; faceplateBored.tools = clearances;
    module Geometry.Operations.SetProperty faceplateName;
    faceplateName.solid = faceplateBored.solid; faceplateName.name = "Name"; faceplateName.value = "Stem faceplate";
    module Geometry.Operations.AssignMaterial faceplate;
    faceplate.solid = faceplateName.solid; faceplate.material = "Aluminium 6061"; faceplate.colour = "#26272a";
    module Geometry.Operations.SetProperty lowName;
    lowName.solid = spacerLow.solid; lowName.name = "Name"; lowName.value = "Steerer spacer lower";
    module Geometry.Operations.AssignMaterial lowerSpacer;
    lowerSpacer.solid = lowName.solid; lowerSpacer.material = "Aluminium 6061"; lowerSpacer.colour = "#26272a";
    module Geometry.Operations.SetProperty highName;
    highName.solid = spacerHigh.solid; highName.name = "Name"; highName.value = "Steerer spacer upper";
    module Geometry.Operations.AssignMaterial upperSpacer;
    upperSpacer.solid = highName.solid; upperSpacer.material = "Aluminium 6061"; upperSpacer.colour = "#26272a";

    let List<Solid> solids = [body.solid, faceplate.solid, lowerSpacer.solid, upperSpacer.solid];
    for each screw in faceScrews { append screw to solids; }
    for each screw in pinchScrews { append screw to solids; }
  }
}
