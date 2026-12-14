MT Fork {
  // A part of the RoadBike: drawn with the crown race on the origin, z up the steering axis, x forward (the rake side).
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A carbon road fork: a hollow 1-1/8 in steerer, a sketched crown, two bent hollow blades raked forward and two sketched dropouts drilled for a 12 mm thru-axle, 100 mm apart, each with a mudguard eyelet tab, a brake post mount on the left drilled for two M5 screws, and an M5 hole under the crown for the mudguard. axleToCrown is measured along the steering axis, rake square to it."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.fork.solid;
  }

  configuration {
    parameter Length axleToCrown domain [0.34 m,0.42 m] default 0.395 m;
    parameter Length rake domain [0.03 m,0.06 m] default 0.045 m;
    parameter Length steererLength domain [0.15 m,0.32 m] default 0.25 m;
    parameter Length frontSpacing domain [0.09 m,0.11 m] default 0.1 m;
  }

  algorithm {
    let Length dropY = inputs.frontSpacing * 0.5 + 0.003 m;
    let Length axleZ = 0 m - inputs.axleToCrown;

    // steerer: hollow, from just under the crown race to the top of the stem
    module Geometry.Solids.HollowTube steerer;
    steerer.x1 = 0 m; steerer.y1 = 0 m; steerer.z1 = -0.02 m;
    steerer.x2 = 0 m; steerer.y2 = 0 m; steerer.z2 = inputs.steererLength;
    steerer.radius = 0.0143 m; steerer.wall = 0.0015 m;

    // crown: its shoulders sketched as seen from the front, 30 mm tall and 36 mm deep, its top 2 mm under the crown race (the headset's race
    // sits on it), clearing a mudguard over a 28 mm tyre
    module Geometry.Planes.StandardPlane side;
    side.orientation = "YZ";
    module Geometry.Sketches.Sketch crownOutline;
    crownOutline.plane = side.plane;
    crownOutline.entities = [
      "point a -62mm -32mm", "point b 62mm -32mm", "point c 40mm -2mm", "point d -40mm -2mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d a",
      "fillet f1 a 10mm", "fillet f2 b 10mm", "fillet f3 c 8mm", "fillet f4 d 8mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile crown;
    crown.profile = crownOutline.profile; crown.plane = side.plane; crown.startOffset = -0.018 m; crown.distance = 0.036 m;

    // dropouts: a slot round the axle up to the blade end, 6 mm thick, drilled for the axle
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Sketches.Sketch dropOutline;
    dropOutline.plane = front.plane;
    dropOutline.entities = [
      "point axle 45mm -382mm", "point top 45mm -358mm",
      "dim dx O axle #0", "dim dy O axle #1", "dim dx O top #0", "dim dy O top #2",
      "slot plate axle top 28mm", "circle axleHole axle 6mm"
    ];
    dropOutline.dimensions = [inputs.rake, axleZ, axleZ + 0.024 m];
    module Geometry.Solids.ExtrudeClosedProfile leftDropout;
    leftDropout.profile = dropOutline.profile; leftDropout.plane = front.plane;
    leftDropout.startOffset = dropY - 0.003 m; leftDropout.distance = 0.006 m;
    module Geometry.Solids.ExtrudeClosedProfile rightDropout;
    rightDropout.profile = dropOutline.profile; rightDropout.plane = front.plane;
    rightDropout.startOffset = 0 m - dropY - 0.003 m; rightDropout.distance = 0.006 m;

    // mudguard eyelets: a tab on each dropout reaching 17 mm behind and below the axle, drilled for an M5 screw
    module Geometry.Sketches.Sketch tabOutline;
    tabOutline.plane = front.plane;
    tabOutline.entities = [
      "point axle 45mm -395mm", "point eyelet 53mm -410mm",
      "dim dx O axle #0", "dim dy O axle #1", "dim dx O eyelet #2", "dim dy O eyelet #3",
      "slot tab axle eyelet 12mm"
    ];
    tabOutline.dimensions = [inputs.rake, axleZ, inputs.rake + 0.008 m, axleZ - 0.015 m];
    module Geometry.Solids.ExtrudeClosedProfile leftTab;
    leftTab.profile = tabOutline.profile; leftTab.plane = front.plane;
    leftTab.startOffset = dropY - 0.003 m; leftTab.distance = 0.006 m;
    module Geometry.Solids.ExtrudeClosedProfile rightTab;
    rightTab.profile = tabOutline.profile; rightTab.plane = front.plane;
    rightTab.startOffset = 0 m - dropY - 0.003 m; rightTab.distance = 0.006 m;

    // brake post mount: a plate on the left dropout reaching up behind the blade (144 deg round from forward, as the bike stands: at 140 the caliper's front corner touched the blade) under the
    //      caliper, drilled for its two M5 screws
    module Geometry.Sketches.Sketch mountOutline;
    mountOutline.plane = front.plane;
    mountOutline.entities = [
      "point axle 45mm -395mm", "point reach 5mm -333mm",
      "dim dx O axle #0", "dim dy O axle #1", "dim dx O reach #2", "dim dy O reach #3",
      "slot mount axle reach 34mm"
    ];
    mountOutline.dimensions = [inputs.rake, axleZ, inputs.rake - 0.0442 m, axleZ + 0.0591 m];
    module Geometry.Solids.ExtrudeClosedProfile postMount;
    postMount.profile = mountOutline.profile; postMount.plane = front.plane;
    postMount.startOffset = dropY - 0.003 m; postMount.distance = 0.006 m;

    // blades: bent hollow tubes from the crown shoulders, raked forward to the dropouts
    let List<Solid> joined = [crown.solid, leftDropout.solid, rightDropout.solid, leftTab.solid, rightTab.solid, postMount.solid];
    for each s in [-1, 1] {
      module Geometry.Points.PointXYZ shoulder;
      shoulder.x = 0 m; shoulder.y = s * 0.05 m; shoulder.z = -0.02 m;
      module Geometry.Points.PointXYZ mid;
      mid.x = inputs.rake * 0.25; mid.y = s * 0.054 m; mid.z = axleZ * 0.5;
      module Geometry.Points.PointXYZ tip;
      tip.x = inputs.rake; tip.y = s * dropY; tip.z = axleZ + 0.024 m;
      module Geometry.Weldments.BentTube blade;
      blade.points = [shoulder.point, mid.point, tip.point];
      blade.diameter = 0.024 m; blade.wall = 0.0018 m; blade.radius = 1.2 m; blade.material = "Carbon Fibre";
      append blade.solid to joined;
    }

    module Geometry.Boolean.BooleanUnion moulded;
    moulded.target = steerer.solid; moulded.tool = crown.solid; moulded.tools = joined;
    // holes: the 12 mm axle bore again (the eyelet tabs cover it), an M5 clearance through each eyelet tab, and a blind M5 tap drill in the crown's underside for the mudguard's mount bolt
    //         (the guard's mount line, 114 deg up from the axle, meets the crown's underside at its centre: a 12 mm deep hole along that line)
    module Geometry.Points.PointXYZ eyeletOut;
    eyeletOut.x = inputs.rake + 0.008 m; eyeletOut.y = -0.07 m; eyeletOut.z = axleZ - 0.015 m;
    module Geometry.Points.PointXYZ eyeletIn;
    eyeletIn.x = inputs.rake + 0.008 m; eyeletIn.y = 0.07 m; eyeletIn.z = axleZ - 0.015 m;
    module Geometry.Curves.TwoPointLine eyeletAxis;
    eyeletAxis.startPoint = eyeletOut.point; eyeletAxis.endPoint = eyeletIn.point;
    module Geometry.Solids.Cylinder eyeletDrill;
    eyeletDrill.axis = eyeletAxis.line; eyeletDrill.radius = 0.00275 m;
    module Geometry.Points.PointXYZ crownMouth;
    crownMouth.x = 0.0003 m + 0.001 m * 0.122; crownMouth.y = 0 m; crownMouth.z = -0.032 m - 0.001 m * 0.992;
    module Geometry.Points.PointXYZ crownBottom;
    crownBottom.x = 0.0003 m - 0.012 m * 0.122; crownBottom.y = 0 m; crownBottom.z = -0.032 m + 0.012 m * 0.992;
    module Geometry.Curves.TwoPointLine crownHoleAxis;
    crownHoleAxis.startPoint = crownMouth.point; crownHoleAxis.endPoint = crownBottom.point;
    module Geometry.Solids.Cylinder crownDrill;
    crownDrill.axis = crownHoleAxis.line; crownDrill.radius = 0.0021 m;
    module Geometry.Points.PointXYZ axleOut;
    axleOut.x = inputs.rake; axleOut.y = -0.07 m; axleOut.z = axleZ;
    module Geometry.Points.PointXYZ axleIn;
    axleIn.x = inputs.rake; axleIn.y = 0.07 m; axleIn.z = axleZ;
    module Geometry.Curves.TwoPointLine axleLine;
    axleLine.startPoint = axleOut.point; axleLine.endPoint = axleIn.point;
    module Geometry.Solids.Cylinder axleBore;
    axleBore.axis = axleLine.line; axleBore.radius = 0.006 m;
    let List<Solid> mountDrills = [crownDrill.solid, axleBore.solid];
    let List<Length> mountHoleX = [-0.0344 m, -0.0535 m];   // 144 deg round from forward: clear of the blade
    let List<Length> mountHoleZ = [0.0656 m, 0.0511 m];
    for each k in range(2) {
      module Geometry.Points.PointXYZ mountHoleOut;
      mountHoleOut.x = inputs.rake + mountHoleX[k]; mountHoleOut.y = 0 m - dropY - 0.01 m; mountHoleOut.z = axleZ + mountHoleZ[k];
      module Geometry.Points.PointXYZ mountHoleIn;
      mountHoleIn.x = inputs.rake + mountHoleX[k]; mountHoleIn.y = 0 m - dropY + 0.01 m; mountHoleIn.z = axleZ + mountHoleZ[k];
      module Geometry.Curves.TwoPointLine mountHoleAxis;
      mountHoleAxis.startPoint = mountHoleOut.point; mountHoleAxis.endPoint = mountHoleIn.point;
      module Geometry.Solids.Cylinder mountHole;
      mountHole.axis = mountHoleAxis.line; mountHole.radius = 0.00275 m;
      append mountHole.solid to mountDrills;
    }
    module Geometry.Boolean.BooleanDifference drilled;
    drilled.target = moulded.solid; drilled.tool = eyeletDrill.solid; drilled.tools = mountDrills;
    module Geometry.Operations.AssignMaterial fork;
    fork.solid = drilled.solid; fork.material = "Carbon Fibre"; fork.colour = "#1f3b73";
  }
}
