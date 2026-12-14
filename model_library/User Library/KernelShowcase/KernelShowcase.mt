MT KernelShowcase {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "One example of every native kernel operation: box, cone, torus, revolve, pipe, boolean difference and union, fillet and chamfer. A rounded bracket is drilled with a cylinder, a torus and a tapered cone sit beside it, a bent pipe and a turned hub complete the set."; }
  methodSignature {
    output Solid bracket source algorithm.bracket.solid;
    output Solid drilled source algorithm.drill.solid;
    output Solid joined source algorithm.join.solid;
    output Solid ring source algorithm.ring.solid;
    output Solid taper source algorithm.taper.solid;
    output Solid hub source algorithm.hub.solid;
    output Solid bend source algorithm.bend.solid;
    output Solid chamfered source algorithm.chamfer.solid;
    output Solid steelBracket source algorithm.steel.solid;
    output Solid mirroredTaper source algorithm.mirrored.solid;
    output List<Solid> gearTeeth source algorithm.teeth.solids;
    output Solid hose source algorithm.hoseTube.solid;
    output Solid cog source algorithm.cog.solid;
    output Solid chainring source algorithm.ring_42.solid;
    output Solid frameTube source algorithm.frameTube.solid;
  }
  configuration { parameter Length size default 0.2 m; }
  algorithm {
    module Geometry.Points.PointXYZ origin;
    module Geometry.Solids.Box block;
    module Geometry.Operations.FilletEdges bracket;
    module Geometry.Points.PointXYZ holeStart; module Geometry.Points.PointXYZ holeEnd;
    module Geometry.Curves.TwoPointLine holeAxis;
    module Geometry.Solids.Cylinder hole;
    module Geometry.Boolean.BooleanDifference drill;
    module Geometry.Points.PointXYZ boltStart; module Geometry.Points.PointXYZ boltEnd;
    module Geometry.Curves.TwoPointLine boltAxis;
    module Geometry.Solids.Cylinder bolt;
    module Geometry.Boolean.BooleanUnion join;
    module Geometry.Points.PointXYZ ringCentre;
    module Geometry.Solids.Torus ring;
    module Geometry.Points.PointXYZ coneStart; module Geometry.Points.PointXYZ coneEnd;
    module Geometry.Curves.TwoPointLine coneAxis;
    module Geometry.Solids.Cone taper;
    module Geometry.Points.PointXYZ p1;
    module Geometry.Points.PointXYZ p2;
    module Geometry.Points.PointXYZ p3;
    module Geometry.Points.PointXYZ p4;
    module Geometry.Curves.Polyline route;
    module Geometry.Solids.PipeAlongCurve bend;
    module Geometry.Points.PointXYZ r1;
    module Geometry.Points.PointXYZ r2;
    module Geometry.Points.PointXYZ r3;
    module Geometry.Points.PointXYZ r4;
    module Geometry.Profiles.ClosedPolygonProfile section;
    module Geometry.Points.PointXYZ axA; module Geometry.Points.PointXYZ axB;
    module Geometry.Curves.TwoPointLine turnAxis;
    module Geometry.Solids.RevolveProfile hub;
    module Geometry.Solids.Box cube;
    module Geometry.Operations.ChamferEdges chamfer;

    origin.x = 0 m; origin.y = 0 m; origin.z = 0 m;
    block.corner = origin.point;
    block.sizeX = 0.2 m;
    block.sizeY = 0.1 m;
    block.sizeZ = 0.05 m;
    bracket.solid = block.solid; bracket.radius = 0.008 m; bracket.selector = "parallel-z";

    holeStart.x = 0.05 m; holeStart.y = 0.05 m; holeStart.z = -0.01 m;
    holeEnd.x = 0.05 m; holeEnd.y = 0.05 m; holeEnd.z = 0.06 m;
    holeAxis.startPoint = holeStart.point; holeAxis.endPoint = holeEnd.point;
    hole.axis = holeAxis.line; hole.radius = 0.015 m;
    drill.target = bracket.solid; drill.tool = hole.solid;

    boltStart.x = 0.15 m; boltStart.y = 0.05 m; boltStart.z = 0.02 m;
    boltEnd.x = 0.15 m; boltEnd.y = 0.05 m; boltEnd.z = 0.09 m;
    boltAxis.startPoint = boltStart.point; boltAxis.endPoint = boltEnd.point;
    bolt.axis = boltAxis.line; bolt.radius = 0.01 m;
    join.target = drill.solid; join.tool = bolt.solid;

    ringCentre.x = 0.35 m; ringCentre.y = 0.05 m; ringCentre.z = 0.05 m;
    ring.center = ringCentre.point;
    ring.nx = 0;
    ring.ny = 1;
    ring.nz = 0;
    ring.majorRadius = 0.05 m;
    ring.minorRadius = 0.01 m;

    coneStart.x = 0.5 m; coneStart.y = 0.05 m; coneStart.z = 0 m;
    coneEnd.x = 0.5 m; coneEnd.y = 0.05 m; coneEnd.z = 0.12 m;
    coneAxis.startPoint = coneStart.point; coneAxis.endPoint = coneEnd.point;
    taper.axis = coneAxis.line; taper.radiusStart = 0.03 m; taper.radiusEnd = 0.01 m;

    p1.x = 0.6 m; p1.y = 0 m; p1.z = 0 m;
    p2.x = 0.6 m; p2.y = 0 m; p2.z = 0.12 m;
    p3.x = 0.72 m; p3.y = 0 m; p3.z = 0.12 m;
    p4.x = 0.72 m; p4.y = 0.1 m; p4.z = 0.12 m;
    route.points = [p1.point, p2.point, p3.point, p4.point];
    bend.path = route.curve; bend.radius = 0.01 m;

    r1.x = 0.8 m; r1.y = 0.05 m; r1.z = 0 m;
    r2.x = 0.85 m; r2.y = 0.05 m; r2.z = 0 m;
    r3.x = 0.85 m; r3.y = 0.05 m; r3.z = 0.03 m;
    r4.x = 0.8 m; r4.y = 0.05 m; r4.z = 0.08 m;
    section.points = [r1.point, r2.point, r3.point, r4.point];
    axA.x = 0.8 m; axA.y = 0.05 m; axA.z = 0 m;
    axB.x = 0.8 m; axB.y = 0.05 m; axB.z = 0.1 m;
    turnAxis.startPoint = axA.point; turnAxis.endPoint = axB.point;
    hub.profile = section.profile; hub.axis = turnAxis.line; hub.angle = 360 deg;

    cube.corner = origin.point;
    cube.sizeX = 0.04 m;
    cube.sizeY = 0.04 m;
    cube.sizeZ = 0.04 m;
    chamfer.solid = cube.solid; chamfer.distance = 0.005 m; chamfer.selector = "top";

    // Materials ride along: the drilled bracket is steel, and so is everything derived from it.
    module Geometry.Operations.AssignMaterial steel;
    steel.solid = drill.solid; steel.material = "Steel";

    // Mirror a part instead of recomputing its coordinates.
    module Geometry.Points.PointXYZ mirrorPoint;
    module Geometry.Operations.MirrorSolid mirrored;
    mirrorPoint.x = 0 m; mirrorPoint.y = 0 m; mirrorPoint.z = 0 m;
    mirrored.solid = taper.solid;
    mirrored.point = mirrorPoint.point;
    mirrored.nx = 0;
    mirrored.ny = 1;
    mirrored.nz = 0;

    // Twelve gear teeth from one tooth.
    module Geometry.Points.PointXYZ toothCorner;
    module Geometry.Solids.Box tooth;
    module Geometry.Points.PointXYZ spindleA; module Geometry.Points.PointXYZ spindleB;
    module Geometry.Curves.TwoPointLine spindle;
    module Geometry.Operations.CircularPattern teeth;
    toothCorner.x = 0.93 m; toothCorner.y = 0.045 m; toothCorner.z = 0 m;
    tooth.corner = toothCorner.point;
    tooth.sizeX = 0.02 m;
    tooth.sizeY = 0.01 m;
    tooth.sizeZ = 0.02 m;
    spindleA.x = 0.9 m; spindleA.y = 0.05 m; spindleA.z = 0 m;
    spindleB.x = 0.9 m; spindleB.y = 0.05 m; spindleB.z = 1 m;
    spindle.startPoint = spindleA.point; spindle.endPoint = spindleB.point;
    teeth.solid = tooth.solid; teeth.axis = spindle.line; teeth.count = 12;

    // A smooth tube through four points: a true spline sweep, not straight segments.
    module Geometry.Points.PointXYZ h1;
    module Geometry.Points.PointXYZ h2;
    module Geometry.Points.PointXYZ h3;
    module Geometry.Points.PointXYZ h4;
    module Geometry.Curves.InterpolatedCurve hosePath;
    module Geometry.Solids.PipeAlongCurve hoseTube;
    h1.x = 1.1 m; h1.y = 0 m; h1.z = 0 m;
    h2.x = 1.2 m; h2.y = 0.06 m; h2.z = 0.05 m;
    h3.x = 1.3 m; h3.y = -0.06 m; h3.z = 0.1 m;
    h4.x = 1.4 m; h4.y = 0 m; h4.z = 0.15 m;
    hosePath.points = [h1.point, h2.point, h3.point, h4.point];
    hoseTube.path = hosePath.curve; hoseTube.radius = 0.008 m;

    // Real toothed sprockets: 17-tooth cassette cog and 42-tooth chainring at 12.7 mm chain pitch.
    module Geometry.Solids.Sprocket cog;
    cog.cx = 1.6 m;
    cog.cy = 0 m;
    cog.cz = 0.05 m;
    cog.teeth = 17;
    cog.rootRadius = 0.0152 m;
    cog.tipRadius = 0.0196 m;
    cog.thickness = 0.002 m;
    cog.boreRadius = 0.008 m;
    cog.material = "Steel";
    module Geometry.Solids.Sprocket ring_42;
    ring_42.cx = 1.8 m;
    ring_42.cy = 0 m;
    ring_42.cz = 0.1 m;
    ring_42.teeth = 42;
    ring_42.rootRadius = 0.0829 m;
    ring_42.tipRadius = 0.0879 m;
    ring_42.thickness = 0.004 m;
    ring_42.boreRadius = 0.03 m;
    ring_42.material = "Aluminium 7075";

    // A hollow tube: 32 mm outer diameter, 1.5 mm wall.
    module Geometry.Solids.HollowTube frameTube;
    frameTube.x1 = 2.0 m;
    frameTube.y1 = 0 m;
    frameTube.z1 = 0 m;
    frameTube.x2 = 2.0 m;
    frameTube.y2 = 0 m;
    frameTube.z2 = 0.5 m;
    frameTube.radius = 0.016 m; frameTube.wall = 0.0015 m; frameTube.material = "Aluminium 6061";
  }
}
