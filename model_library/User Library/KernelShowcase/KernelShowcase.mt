MT KernelShowcase {
  descriptor { version "0.1"; usage Instance; }
  about { summary "One example of every native kernel operation: box, cone, torus, revolve, pipe, boolean difference and union, fillet and chamfer. Along the back row: a rounded bracket (size long, half as deep, a quarter as tall), a torus, a tapered cone and its mirror image, a bent pipe, a turned hub, twelve gear teeth patterned round a spindle, a spline hose, a 17-tooth cog, a 42-tooth chainring and a hollow frame tube. In the front row the bracket's later stages stand one behind the other: drilled with a cylinder, joined to a bolt, and given steel; beside them a chamfered cube."; }
  outputs {
    output Solid bracket source steps.bracket.solid;
    output Solid drilled source steps.drilledShown.solid;
    output Solid joined source steps.joinedShown.solid;
    output Solid ring source steps.ring.solid;
    output Solid taper source steps.taper.solid;
    output Solid hub source steps.hub.solid;
    output Solid bend source steps.bend.solid;
    output Solid chamfered source steps.chamfer.solid;
    output Solid steelBracket source steps.steel.solid;
    output Solid mirroredTaper source steps.mirrored.solid;
    output List<Solid> gearTeeth source steps.teeth.solids;
    output Solid hose source steps.hoseTube.solid;
    output Solid cog source steps.cog.solid;
    output Solid chainring source steps.chainring.solid;
    output Solid frameTube source steps.frameTube.solid;
  }
  parameters { parameter Length size domain [0.1 m,0.3 m] default 0.2 m; }
  steps {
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
    module Geometry.Operations.TranslateSolid drilledShown;
    module Geometry.Operations.TranslateSolid joinedShown;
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

    // Bracket: a block size long, rounded on its upright edges (fillet), at the origin.
    origin.x = 0 m; origin.y = 0 m; origin.z = 0 m;
    block.corner = origin.point;
    block.sizeX = inputs.size;
    block.sizeY = inputs.size / 2;
    block.sizeZ = inputs.size / 4;
    bracket.solid = block.solid; bracket.radius = 0.008 m; bracket.selector = "parallel-z";

    // Drilled (boolean difference) a quarter of the way along, shown 0.15 m in front of the bracket.
    holeStart.x = inputs.size / 4; holeStart.y = inputs.size / 4; holeStart.z = -0.01 m;
    holeEnd.x = inputs.size / 4; holeEnd.y = inputs.size / 4; holeEnd.z = inputs.size / 4 + 0.01 m;
    holeAxis.startPoint = holeStart.point; holeAxis.endPoint = holeEnd.point;
    hole.axis = holeAxis.line; hole.radius = 0.015 m;
    drill.target = bracket.solid; drill.tool = hole.solid;
    drilledShown.solid = drill.solid; drilledShown.dy = -0.15 m;

    // Joined (boolean union) to a bolt standing three quarters of the way along, shown 0.3 m in front.
    boltStart.x = inputs.size * 3 / 4; boltStart.y = inputs.size / 4; boltStart.z = 0.02 m;
    boltEnd.x = inputs.size * 3 / 4; boltEnd.y = inputs.size / 4; boltEnd.z = inputs.size / 4 + 0.04 m;
    boltAxis.startPoint = boltStart.point; boltAxis.endPoint = boltEnd.point;
    bolt.axis = boltAxis.line; bolt.radius = 0.01 m;
    join.target = drill.solid; join.tool = bolt.solid;
    joinedShown.solid = join.solid; joinedShown.dy = -0.3 m;

    // The other primitives along the back row: torus, cone, bent pipe and turned hub.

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

    // Chamfered cube in the front row, clear of the bracket stages.
    module Geometry.Points.PointXYZ cubeCorner;
    cubeCorner.x = 0.3 m; cubeCorner.y = -0.15 m; cubeCorner.z = 0 m;
    cube.corner = cubeCorner.point;
    cube.sizeX = 0.04 m;
    cube.sizeY = 0.04 m;
    cube.sizeZ = 0.04 m;
    chamfer.solid = cube.solid; chamfer.distance = 0.005 m; chamfer.selector = "top";

    // Materials: the drilled bracket given steel, shown 0.45 m in front of the bracket.
    module Geometry.Operations.TranslateSolid drilledInFront;
    drilledInFront.solid = drill.solid; drilledInFront.dy = -0.45 m;
    module Geometry.Operations.AssignMaterial steel;
    steel.solid = drilledInFront.solid; steel.material = "Steel";

    // Mirror a part instead of recomputing its coordinates.
    module Geometry.Points.PointXYZ mirrorPoint;
    module Geometry.Operations.MirrorSolid mirrored;
    mirrorPoint.x = 0 m; mirrorPoint.y = 0 m; mirrorPoint.z = 0 m;
    mirrored.solid = taper.solid;
    mirrored.point = mirrorPoint.point;
    mirrored.nx = 0;
    mirrored.ny = 1;
    mirrored.nz = 0;

    // Twelve gear teeth from one tooth, patterned round a vertical spindle as tall as the tooth.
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
    spindleB.x = 0.9 m; spindleB.y = 0.05 m; spindleB.z = 0.02 m;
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
    module Geometry.Solids.Sprocket chainring;
    chainring.cx = 1.8 m;
    chainring.cy = 0 m;
    chainring.cz = 0.1 m;
    chainring.teeth = 42;
    chainring.rootRadius = 0.0829 m;
    chainring.tipRadius = 0.0879 m;
    chainring.thickness = 0.004 m;
    chainring.boreRadius = 0.03 m;
    chainring.material = "Aluminium 7075";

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
