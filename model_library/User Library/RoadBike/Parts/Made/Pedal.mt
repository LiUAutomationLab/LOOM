MT Pedal {
  // A part of the RoadBike: drawn with the pedal spindle on the origin along +Y, outward from the crank face at y = 0, x forward, z up.
  // The left pedal (hand left) is the mirror image, running along -Y.
  descriptor { role Part; version "0.2"; usage Template; }

  about { summary "A clipless road pedal (three-bolt cleat type): a steel spindle threaded 15 mm into the crank eye (9/16 in x 20 tpi) with a collar for the 15 mm spanner; a composite body, a sleeve round the spindle's bearings carrying a wedge-shaped platform 86 mm long, 60 mm wide at the back and 24 mm at the nose, with the front hook for the cleat; and the sprung rear binding. The platform's centre is 38 mm from the crank face. hand left makes the left pedal: the mirror image, threaded left-hand (it tightens as the crank turns forward) and marked L, with its own part number. Bodies, in order: body, spindle, rear binding."; }

  outputs {
    output List<Solid> solids source steps.bodies;
  }

  parameters {
    parameter String hand domain ["right", "left"] default "right";
  }

  steps {
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m; origin.y = 0 m; origin.z = 0 m;

    // ---- spindle: the 14 mm thread in the crank eye, an 18 mm collar on the crank face, an 11 mm axle inside the body
    module Geometry.Points.PointXYZ threadEnd;
    threadEnd.x = 0 m; threadEnd.y = -0.015 m; threadEnd.z = 0 m;
    module Geometry.Solids.CylinderAt thread;
    thread.base = threadEnd.point; thread.direction = "Y"; thread.height = 0.015 m; thread.radius = 0.007 m;
    module Geometry.Solids.CylinderAt collar;
    collar.base = origin.point; collar.direction = "Y"; collar.height = 0.006 m; collar.radius = 0.009 m;
    module Geometry.Solids.CylinderAt axle;
    axle.base = origin.point; axle.direction = "Y"; axle.height = 0.058 m; axle.radius = 0.0055 m;
    module Geometry.Boolean.BooleanUnion spindleJoined;
    spindleJoined.target = thread.solid; spindleJoined.tool = collar.solid; spindleJoined.tools = [axle.solid];
    module Geometry.Operations.AssignMaterial spindleSteel;
    spindleSteel.solid = spindleJoined.solid; spindleSteel.material = "Steel 4140"; spindleSteel.colour = "#9a9da3";

    // ---- body: a 20 mm sleeve round the axle from 8 to 62 mm out, and the platform seen from above: 60 mm wide at the back, 24 mm at
    //      the nose, 13 mm thick, rounded; the front hook stands 3.5 mm above it
    module Geometry.Points.PointXYZ sleeveBase;
    sleeveBase.x = 0 m; sleeveBase.y = 0.008 m; sleeveBase.z = 0 m;
    module Geometry.Solids.CylinderAt sleeve;
    sleeve.base = sleeveBase.point; sleeve.direction = "Y"; sleeve.height = 0.054 m; sleeve.radius = 0.01 m;
    module Geometry.Sketches.Sketch platformOutline;
    platformOutline.plane = top.plane;
    platformOutline.entities = [
      "point a 42mm 26mm", "point b 42mm 50mm", "point c -44mm 68mm", "point d -44mm 8mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d a",
      "fillet f1 a 8mm", "fillet f2 b 8mm", "fillet f3 c 10mm", "fillet f4 d 10mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile platformBlank;
    platformBlank.profile = platformOutline.profile; platformBlank.plane = top.plane;
    platformBlank.startOffset = -0.006 m; platformBlank.distance = 0.013 m;
    module Geometry.Operations.FilletEdges platform;
    platform.solid = platformBlank.solid; platform.radius = 0.002 m;
    module Geometry.Sketches.Sketch hookOutline;
    hookOutline.plane = top.plane;
    hookOutline.entities = ["point h 35mm 38mm", "rectangle hook centre h 8mm 22mm round 2mm"];
    module Geometry.Solids.ExtrudeClosedProfile hook;
    hook.profile = hookOutline.profile; hook.plane = top.plane;
    hook.startOffset = 0.006 m; hook.distance = 0.0045 m;
    module Geometry.Boolean.BooleanUnion bodyJoined;
    bodyJoined.target = platform.solid; bodyJoined.tool = sleeve.solid; bodyJoined.tools = [hook.solid];
    module Geometry.Points.PointXYZ boreBase;
    boreBase.x = 0 m; boreBase.y = 0.006 m; boreBase.z = 0 m;
    module Geometry.Solids.CylinderAt axleBore;
    axleBore.base = boreBase.point; axleBore.direction = "Y"; axleBore.height = 0.0522 m; axleBore.radius = 0.0055 m;
    module Geometry.Boolean.BooleanDifference bodyBored;
    bodyBored.target = bodyJoined.solid; bodyBored.tool = axleBore.solid;
    module Geometry.Operations.AssignMaterial bodyComposite;
    bodyComposite.solid = bodyBored.solid; bodyComposite.material = "Nylon"; bodyComposite.colour = "#1b1c1e";

    // ---- rear binding: the sprung steel jaw that holds the cleat's tail, on top of the platform's back edge
    module Geometry.Sketches.Sketch bindingOutline;
    bindingOutline.plane = top.plane;
    bindingOutline.entities = ["point r -37mm 38mm", "rectangle jaw centre r 12mm 40mm round 3mm"];
    module Geometry.Solids.ExtrudeClosedProfile bindingBlank;
    bindingBlank.profile = bindingOutline.profile; bindingBlank.plane = top.plane;
    bindingBlank.startOffset = 0.007 m; bindingBlank.distance = 0.007 m;
    module Geometry.Operations.AssignMaterial bindingSteel;
    bindingSteel.solid = bindingBlank.solid; bindingSteel.material = "Stainless Steel 304"; bindingSteel.colour = "#6f7278";

    // ---- the hand: the left pedal is the mirror image (in the crank face), threaded left-hand so pedalling does not unscrew it
    let Boolean left = inputs.hand == "left";
    let List<Solid> drawn = [bodyComposite.solid, spindleSteel.solid, bindingSteel.solid];
    let List<String> names = [(if left then "Left pedal body" else "Right pedal body"), (if left then "Left pedal spindle" else "Right pedal spindle"), "Pedal rear binding"];
    let String threadName = if left then "9/16-20 UNF-2A LH" else "9/16-20 UNF-2A RH";
    let String number = if left then "PD-916-L" else "PD-916-R";
    let List<Solid> bodies = [];
    for each k in range(3) {
      module Geometry.Operations.MirrorSolid mirrored;
      mirrored.solid = drawn[k]; mirrored.point = origin.point; mirrored.nx = 0; mirrored.ny = 1; mirrored.nz = 0;
      module Geometry.Operations.SetProperty named;
      named.solid = if left then mirrored.solid else drawn[k]; named.name = "Name"; named.value = names[k];
      module Geometry.Operations.SetProperty threaded;
      threaded.solid = named.solid; threaded.name = "Thread"; threaded.value = threadName;
      module Geometry.Operations.SetProperty numbered;
      numbered.solid = threaded.solid; numbered.name = "Part number"; numbered.value = number;
      append numbered.solid to bodies;
    }
  }
}
