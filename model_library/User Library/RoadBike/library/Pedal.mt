MT Pedal {
  // A part of the RoadBike: drawn with the pedal spindle on the origin along +Y, outward from the crank face at y = 0.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A flat road pedal: a 14 mm spindle threaded 15 mm into the crank eye, and a sketched, rounded platform with a window either side of the spindle. hand left makes the left pedal: the same shape turned to face -Y, threaded left-hand (it tightens as the crank turns forward) and marked L, with its own part number."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.pedal.solid;
  }

  configuration {
    parameter String hand domain ["right", "left"] default "right";
  }

  algorithm {
    module Geometry.Points.PointXYZ threadEnd;
    threadEnd.x = 0 m; threadEnd.y = -0.015 m; threadEnd.z = 0 m;
    module Geometry.Points.PointXYZ spindleEnd;
    spindleEnd.x = 0 m; spindleEnd.y = 0.09 m; spindleEnd.z = 0 m;
    module Geometry.Curves.TwoPointLine spindleAxis;
    spindleAxis.startPoint = threadEnd.point; spindleAxis.endPoint = spindleEnd.point;
    module Geometry.Solids.Cylinder spindle;
    spindle.axis = spindleAxis.line; spindle.radius = 0.007 m;

    // platform: a 95 by 75 mm rounded outline with a window either side of the spindle, 16 mm thick
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch platformOutline;
    platformOutline.plane = top.plane;
    platformOutline.entities = [
      "point c 0mm 52mm", "rectangle body centre c 95mm 75mm round 12mm",
      "point wf 30mm 52mm", "point wb -30mm 52mm",
      "rectangle frontWindow centre wf 16mm 50mm round 4mm", "rectangle backWindow centre wb 16mm 50mm round 4mm"
    ];
    module Geometry.Solids.ExtrudeClosedProfile platformBlank;
    platformBlank.profile = platformOutline.profile; platformBlank.plane = top.plane;
    platformBlank.startOffset = -0.008 m; platformBlank.distance = 0.016 m;
    module Geometry.Operations.FilletEdges platform;
    platform.solid = platformBlank.solid; platform.radius = 0.002 m;

    module Geometry.Boolean.BooleanUnion assembled;
    assembled.target = platform.solid; assembled.tool = spindle.solid;
    module Geometry.Operations.AssignMaterial alloy;
    alloy.solid = assembled.solid; alloy.material = "Aluminium 6061"; alloy.colour = "#1b1c1e";

    // the hand: a right pedal is threaded right-hand, a left pedal left-hand (so pedalling does not unscrew it); each its own part number
    let String handName = if inputs.hand == "left" then "Left pedal" else "Right pedal";
    let String thread = if inputs.hand == "left" then "9/16-20 UNF-2A LH" else "9/16-20 UNF-2A RH";
    let String number = if inputs.hand == "left" then "PD-916-L" else "PD-916-R";
    module Geometry.Operations.SetProperty named;
    named.solid = alloy.solid; named.name = "Name"; named.value = handName;
    module Geometry.Operations.SetProperty threaded;
    threaded.solid = named.solid; threaded.name = "Thread"; threaded.value = thread;
    module Geometry.Operations.SetProperty pedal;
    pedal.solid = threaded.solid; pedal.name = "Part number"; pedal.value = number;
  }
}
