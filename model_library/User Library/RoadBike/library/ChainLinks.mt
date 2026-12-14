MT ChainLinks {
  // A part of the RoadBike: drawn with the rear axle on the origin, x forward, z up, the chain on its chainline y = 44.2 mm.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A 110-link 1/2 x 11/128 in road chain, link by link: 55 inner links (two figure-8 inner plates and two 7.75 mm rollers) and 55 outer links (two outer plates and two 3.6 mm pins), laid on the real chain path: round the 50 tooth ring and the 19 tooth cog, then down through the rear derailleur's upper jockey wheel (wrapped the other way) and lower jockey wheel and forward to the ring. The path is one sketch of arcs and tangent lines; the lower jockey wheel sits where the loop is exactly 110 pitches long. The inner links are a pattern on the path two pitches apart, the outer links are placed on it at the odd pitches between them."; }

  methodSignature {
    values configuration;
    output List<Solid> solids source algorithm.links;
    output Integer count source algorithm.linkCount;
    output Curve path source algorithm.loop.path;
  }

  configuration { }

  algorithm {
    let Integer linkCount = 110;
    let Integer pairs = 55;
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";

    // ---- the chain path (pin centres): ring (centre c, the bottom bracket), cog (the axle, O), upper jockey ju (wrapped clockwise),
    //      lower jockey jl; every straight run tangent to the wheels at its ends. Pitch radii: teeth x 2.02 mm, as Cranks and Wheel draw them.
    module Geometry.Sketches.Sketch loop;
    loop.plane = front.plane;
    loop.entities = [
      "point c 410mm -70mm", "point ju -15mm -72mm", "point jl 0mm -141.96mm",
      "dim dx O c 410mm", "dim dy O c -70mm", "dim dx O ju -15mm", "dim dy O ju -72mm", "dim dx O jl 0mm", "dim dy O jl -141.965mm",
      "point ft 411.82mm 30.98mm", "point fb 408.33mm -170.99mm",
      "point rt 0.69mm 38.37mm", "point rx -27.74mm -26.53mm",
      "point ja 1.06mm -56.64mm", "point jb 4.92mm -81.84mm",
      "point la -19.92mm -132.12mm", "point lb -0.37mm -164.18mm",
      "arc ring c fb ft", "arc cog O rt rx", "arc upperJockey ju ja jb cw", "arc lowerJockey jl la lb",
      "line upper ft rt", "line drop rx ja", "line cage jb la", "line lower lb fb",
      "tangent upper ring", "tangent upper cog", "tangent drop cog", "tangent drop upperJockey",
      "tangent cage upperJockey", "tangent cage lowerJockey", "tangent lower lowerJockey", "tangent lower ring",
      "dim radius ring 101mm", "dim radius cog 38.38mm", "dim radius upperJockey 22.22mm", "dim radius lowerJockey 22.22mm"
    ];

    // ---- one inner link and one outer link, drawn centred on the origin along +x (pins 12.7 mm apart), the chain's mid-plane at y = 0
    module Geometry.Sketches.Sketch innerOutline;
    innerOutline.plane = front.plane;
    innerOutline.entities = ["point a -6.35mm 0mm", "point b 6.35mm 0mm", "slot plate a b 7mm", "circle holeA a 1.85mm", "circle holeB b 1.85mm"];
    module Geometry.Sketches.Sketch outerOutline;
    outerOutline.plane = front.plane;
    outerOutline.entities = ["point a -6.35mm 0mm", "point b 6.35mm 0mm", "slot plate a b 6.6mm", "circle holeA a 1.8mm", "circle holeB b 1.8mm"];
    // plates 0.75 mm thick: inner plates either side of the 2.18 mm rollers, outer plates outside them (an XZ extrude runs toward -y)
    module Geometry.Solids.ExtrudeClosedProfile innerRightBlank;
    innerRightBlank.profile = innerOutline.profile; innerRightBlank.plane = front.plane;
    innerRightBlank.startOffset = -0.00184 m; innerRightBlank.distance = 0.00075 m;
    module Geometry.Solids.ExtrudeClosedProfile innerLeftBlank;
    innerLeftBlank.profile = innerOutline.profile; innerLeftBlank.plane = front.plane;
    innerLeftBlank.startOffset = 0.00109 m; innerLeftBlank.distance = 0.00075 m;
    module Geometry.Solids.ExtrudeClosedProfile outerRightBlank;
    outerRightBlank.profile = outerOutline.profile; outerRightBlank.plane = front.plane;
    outerRightBlank.startOffset = -0.00259 m; outerRightBlank.distance = 0.00075 m;
    module Geometry.Solids.ExtrudeClosedProfile outerLeftBlank;
    outerLeftBlank.profile = outerOutline.profile; outerLeftBlank.plane = front.plane;
    outerLeftBlank.startOffset = 0.00184 m; outerLeftBlank.distance = 0.00075 m;

    // the figure-8 waist: two round cuts across all four plates, above and below the middle
    module Geometry.Points.PointXYZ waistTopL;
    waistTopL.x = 0 m; waistTopL.y = -0.004 m; waistTopL.z = 0.0056 m;
    module Geometry.Points.PointXYZ waistTopR;
    waistTopR.x = 0 m; waistTopR.y = 0.004 m; waistTopR.z = 0.0056 m;
    module Geometry.Points.PointXYZ waistLowL;
    waistLowL.x = 0 m; waistLowL.y = -0.004 m; waistLowL.z = -0.0056 m;
    module Geometry.Points.PointXYZ waistLowR;
    waistLowR.x = 0 m; waistLowR.y = 0.004 m; waistLowR.z = -0.0056 m;
    module Geometry.Curves.TwoPointLine waistTopAxis;
    waistTopAxis.startPoint = waistTopL.point; waistTopAxis.endPoint = waistTopR.point;
    module Geometry.Curves.TwoPointLine waistLowAxis;
    waistLowAxis.startPoint = waistLowL.point; waistLowAxis.endPoint = waistLowR.point;
    module Geometry.Solids.Cylinder waistTop;
    waistTop.axis = waistTopAxis.line; waistTop.radius = 0.0028 m;
    module Geometry.Solids.Cylinder waistLow;
    waistLow.axis = waistLowAxis.line; waistLow.radius = 0.0028 m;

    // rollers (7.75 mm, 2.18 mm wide) and pins (3.6 mm, 5.88 mm long); the inner link runs on the pins with 0.05 mm clearance (3.7 mm bore)
    module Geometry.Solids.HollowTube rollerA;
    rollerA.x1 = -0.00635 m; rollerA.y1 = -0.00109 m; rollerA.z1 = 0 m; rollerA.x2 = -0.00635 m; rollerA.y2 = 0.00109 m; rollerA.z2 = 0 m;
    rollerA.radius = 0.003875 m; rollerA.wall = 0.002025 m; rollerA.material = "Steel";
    module Geometry.Solids.HollowTube rollerB;
    rollerB.x1 = 0.00635 m; rollerB.y1 = -0.00109 m; rollerB.z1 = 0 m; rollerB.x2 = 0.00635 m; rollerB.y2 = 0.00109 m; rollerB.z2 = 0 m;
    rollerB.radius = 0.003875 m; rollerB.wall = 0.002025 m; rollerB.material = "Steel";
    module Geometry.Points.PointXYZ pinAL;
    pinAL.x = -0.00635 m; pinAL.y = -0.00294 m; pinAL.z = 0 m;
    module Geometry.Points.PointXYZ pinAR;
    pinAR.x = -0.00635 m; pinAR.y = 0.00294 m; pinAR.z = 0 m;
    module Geometry.Points.PointXYZ pinBL;
    pinBL.x = 0.00635 m; pinBL.y = -0.00294 m; pinBL.z = 0 m;
    module Geometry.Points.PointXYZ pinBR;
    pinBR.x = 0.00635 m; pinBR.y = 0.00294 m; pinBR.z = 0 m;
    module Geometry.Curves.TwoPointLine pinAAxis;
    pinAAxis.startPoint = pinAL.point; pinAAxis.endPoint = pinAR.point;
    module Geometry.Curves.TwoPointLine pinBAxis;
    pinBAxis.startPoint = pinBL.point; pinBAxis.endPoint = pinBR.point;
    module Geometry.Solids.Cylinder pinA;
    pinA.axis = pinAAxis.line; pinA.radius = 0.0018 m;
    module Geometry.Solids.Cylinder pinB;
    pinB.axis = pinBAxis.line; pinB.radius = 0.0018 m;

    // the two links, each one steel body
    module Geometry.Boolean.BooleanUnion innerPlates;
    innerPlates.target = innerLeftBlank.solid; innerPlates.tool = rollerA.solid; innerPlates.tools = [rollerB.solid, innerRightBlank.solid];
    module Geometry.Boolean.BooleanDifference innerShaped;
    innerShaped.target = innerPlates.solid; innerShaped.tool = waistTop.solid; innerShaped.tools = [waistLow.solid];
    module Geometry.Boolean.BooleanUnion outerPlates;
    outerPlates.target = outerLeftBlank.solid; outerPlates.tool = pinA.solid; outerPlates.tools = [pinB.solid, outerRightBlank.solid];
    module Geometry.Boolean.BooleanDifference outerShaped;
    outerShaped.target = outerPlates.solid; outerShaped.tool = waistTop.solid; outerShaped.tools = [waistLow.solid];
    module Geometry.Operations.AssignMaterial innerLink;
    innerLink.solid = innerShaped.solid; innerLink.material = "Steel 4140";
    module Geometry.Operations.AssignMaterial outerLink;
    outerLink.solid = outerShaped.solid; outerLink.material = "Steel 4140";

    // ---- round the path: inner links every two pitches from the start, outer links at the odd pitches between them. The pattern tools
    //      rebuild a path from its points, so the sketch's loop is divided every half pitch (6.35 mm) and a smooth curve run through the points:
    //      on the sketch path itself the copies turn chord by chord and the pins of neighbouring links miss each other.
    module Geometry.Curves.DivideCurve stations;
    stations.curve = loop.path; stations.count = 220;
    let List<Point> openStations = [];
    for each k in range(220) { append stations.points[k] to openStations; }   // the loop closes on its start: leave the repeated end point out
    module Geometry.Curves.InterpolatedCurve smoothPath;
    smoothPath.points = openStations;
    // ---- onto the path's start, the way the pattern reads it (its point and direction at distance 0), on the chainline
    module Geometry.Points.PointOnCurve start;
    start.curve = smoothPath.curve; start.fraction = 0;
    module Geometry.Points.PointXYZ linkCentre;
    linkCentre.x = 0 m; linkCentre.y = 0 m; linkCentre.z = 0 m;
    module Geometry.Assembly.MateSolid innerOnPath;
    innerOnPath.solid = innerLink.solid; innerOnPath.fromPoint = linkCentre.point; innerOnPath.fromNx = 1; innerOnPath.fromNy = 0; innerOnPath.fromNz = 0;
    innerOnPath.toPoint = start.point; innerOnPath.toNx = start.direction[0]; innerOnPath.toNy = start.direction[1]; innerOnPath.toNz = start.direction[2];
    module Geometry.Assembly.MateSolid outerOnPath;
    outerOnPath.solid = outerLink.solid; outerOnPath.fromPoint = linkCentre.point; outerOnPath.fromNx = 1; outerOnPath.fromNy = 0; outerOnPath.fromNz = 0;
    outerOnPath.toPoint = start.point; outerOnPath.toNx = start.direction[0]; outerOnPath.toNy = start.direction[1]; outerOnPath.toNz = start.direction[2];
    module Geometry.Operations.TranslateSolid innerAtStart;
    innerAtStart.solid = innerOnPath.solid; innerAtStart.dy = 0.0442 m;
    module Geometry.Operations.TranslateSolid outerAtStart;
    outerAtStart.solid = outerOnPath.solid; outerAtStart.dy = 0.0442 m;

    module Geometry.Operations.PatternOnPath innerLinks;
    innerLinks.solid = innerAtStart.solid; innerLinks.path = smoothPath.curve; innerLinks.count = pairs; innerLinks.spacing = 0.0254 m;
    let List<Solid> links = [];
    for each piece in innerLinks.solids { append piece to links; }
    for each k in range(pairs) {
      module Geometry.Operations.PlaceOnPath outer;
      outer.solid = outerAtStart.solid; outer.path = smoothPath.curve; outer.index = 2 * k + 1; outer.count = linkCount; outer.spacing = 0.0127 m;
      append outer.solid to links;
    }
  }
}
