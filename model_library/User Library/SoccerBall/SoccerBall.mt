MT SoccerBall {
  descriptor { version "1.1"; usage Instance; }
  about { summary "A match-ball concept built on a truncated icosahedron: a ball of the given diameter (220 mm by default) covered by 12 rubber pentagon and 20 white hexagon panels, each a spherical cap trimmed to its face and shrunk a little so a recessed seam shows the rubber core between them, with a purple chevron printed on every hexagon."; }
  outputs {
    output Solid core source steps.core.solid;
    output List<Solid> pentagons source steps.pentagons;
    output List<Solid> hexagons source steps.hexagons;
    output List<Solid> chevrons source steps.chevrons;
  }
  parameters {
    parameter Length diameter domain [0.1 m,0.4 m] default 0.22 m;
    parameter Length seamDepth domain [0.0002 m,0.004 m] default 0.001 m;
    parameter Real panelScale domain [0.9,0.999] default 0.982;
  }
  steps {
    // Sizes of the truncated icosahedron whose corners lie on the ball: its edge, and how far each kind of face
    // lies from the centre. Each panel is its face shrunk by panelScale towards the face centre, leaving the seams.
    let Length radius = inputs.diameter / 2;
    let Length edge = radius * 0.40354821;
    let Length pentagonDistance = radius * 0.93923362;
    let Length hexagonDistance = radius * 0.91495841;
    let Length pentagonCornerRadius = edge * 0.85065081 * inputs.panelScale;
    let Length hexagonCornerRadius = edge * inputs.panelScale;
    // The chevron is drawn for a 220 mm ball and scaled with the diameter.
    let Real chevronScale = inputs.diameter / 0.22 m;

    // Ball, core and print surface: the panels are cut from the ball, the core shows in the seams,
    // and the chevrons are cut from a sphere 0.12 mm proud of the panels.
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
    module Geometry.Solids.Sphere ball;
    ball.center = origin.point;
    ball.radius = radius;
    module Geometry.Solids.Sphere inner;
    inner.center = origin.point;
    inner.radius = radius - inputs.seamDepth;
    module Geometry.Operations.AssignMaterial core;
    core.solid = inner.solid;
    core.material = "Rubber";
    module Geometry.Solids.Sphere inkSurface;
    inkSurface.center = origin.point;
    inkSurface.radius = radius + 0.12 mm;

    // Pentagon panels: one per row, [face normal, direction from the face centre to its first corner],
    // both unit directions written as points on a 1 m sphere. Each corner turns 72 deg on from the last.
    let List<Solid> pentagons = [];
    for each face in [
      [0 m, -0.5257311121 m, -0.8506508084 m, 0.9510565163 m, 0.2628655561 m, -0.1624598481 m],
      [-0.5257311121 m, -0.8506508084 m, 0 m, -0.6881909602 m, 0.4253254042 m, 0.5877852523 m],
      [-0.8506508084 m, 0 m, -0.5257311121 m, -0.1624598481 m, 0.9510565163 m, 0.2628655561 m],
      [0 m, -0.5257311121 m, 0.8506508084 m, 0 m, 0.8506508084 m, 0.5257311121 m],
      [-0.5257311121 m, 0.8506508084 m, 0 m, 0.8506508084 m, 0.5257311121 m, 0 m],
      [0.8506508084 m, 0 m, -0.5257311121 m, 0.5257311121 m, 0 m, 0.8506508084 m],
      [0 m, 0.5257311121 m, -0.8506508084 m, 0.5877852523 m, 0.6881909602 m, 0.4253254042 m],
      [0.5257311121 m, -0.8506508084 m, 0 m, -0.2628655561 m, -0.1624598481 m, 0.9510565163 m],
      [-0.8506508084 m, 0 m, 0.5257311121 m, -0.1624598481 m, 0.9510565163 m, -0.2628655561 m],
      [0 m, 0.5257311121 m, 0.8506508084 m, -0.5877852523 m, 0.6881909602 m, -0.4253254042 m],
      [0.5257311121 m, 0.8506508084 m, 0 m, 0.6881909602 m, -0.4253254042 m, -0.5877852523 m],
      [0.8506508084 m, 0 m, 0.5257311121 m, 0.1624598481 m, 0.9510565163 m, -0.2628655561 m]
    ] {
      let Real nx = face[0] / 1 m;
      let Real ny = face[1] / 1 m;
      let Real nz = face[2] / 1 m;
      let Real ux = face[3] / 1 m;
      let Real uy = face[4] / 1 m;
      let Real uz = face[5] / 1 m;
      // the third direction of the panel's frame, square to both: v = n x u
      let Real vx = ny * uz - nz * uy;
      let Real vy = nz * ux - nx * uz;
      let Real vz = nx * uy - ny * ux;
      let List<Point> corners = [];
      for each k in range(5) {
        module Geometry.Points.PointXYZ pentagonPoint;
        pentagonPoint.x = nx * pentagonDistance + (cos(k * 72 deg) * ux + sin(k * 72 deg) * vx) * pentagonCornerRadius;
        pentagonPoint.y = ny * pentagonDistance + (cos(k * 72 deg) * uy + sin(k * 72 deg) * vy) * pentagonCornerRadius;
        pentagonPoint.z = nz * pentagonDistance + (cos(k * 72 deg) * uz + sin(k * 72 deg) * vz) * pentagonCornerRadius;
        append pentagonPoint.point to corners;
      }
      module Geometry.Profiles.ClosedPolygonProfile pentagonOutline;
      pentagonOutline.points = corners;
      module Geometry.Planes.PlaneThroughPointNormal pentagonFacePlane;
      pentagonFacePlane.point = corners[0];
      pentagonFacePlane.nx = nx;
      pentagonFacePlane.ny = ny;
      pentagonFacePlane.nz = nz;
      module Geometry.Solids.ExtrudeClosedProfile pentagonPrism;
      pentagonPrism.profile = pentagonOutline.profile;
      pentagonPrism.plane = pentagonFacePlane.plane;
      pentagonPrism.distance = radius / 4;
      module Geometry.Boolean.BooleanIntersection pentagonCap;
      pentagonCap.target = ball.solid;
      pentagonCap.tool = pentagonPrism.solid;
      module Geometry.Operations.AssignMaterial pentagon;
      pentagon.solid = pentagonCap.solid;
      pentagon.material = "Rubber";
      append pentagon.solid to pentagons;
    }

    // Hexagon panels, the same way with six corners 60 deg apart, each with a chevron printed on it.
    // The chevron's six corners are given in the panel's own frame (towards the first corner, then square to it), in mm at 220 mm.
    let List<Solid> hexagons = [];
    let List<Solid> chevrons = [];
    for each face in [
      [-0.5773502692 m, -0.5773502692 m, -0.5773502692 m, -0.3090169944 m, 0.8090169944 m, -0.5000000000 m],
      [0 m, -0.9341723590 m, -0.3568220898 m, 0.5000000000 m, -0.3090169944 m, 0.8090169944 m],
      [-0.3568220898 m, 0 m, -0.9341723590 m, 0.8090169944 m, 0.5000000000 m, -0.3090169944 m],
      [0.3568220898 m, 0 m, -0.9341723590 m, 0.8090169944 m, 0.5000000000 m, 0.3090169944 m],
      [0.5773502692 m, -0.5773502692 m, -0.5773502692 m, -0.3090169944 m, -0.8090169944 m, 0.5000000000 m],
      [-0.9341723590 m, -0.3568220898 m, 0 m, -0.3090169944 m, 0.8090169944 m, 0.5000000000 m],
      [0 m, -0.9341723590 m, 0.3568220898 m, 0.5000000000 m, 0.3090169944 m, 0.8090169944 m],
      [-0.5773502692 m, -0.5773502692 m, 0.5773502692 m, -0.8090169944 m, 0.5000000000 m, -0.3090169944 m],
      [-0.5773502692 m, 0.5773502692 m, -0.5773502692 m, 0.5000000000 m, -0.3090169944 m, -0.8090169944 m],
      [-0.9341723590 m, 0.3568220898 m, 0 m, 0.3090169944 m, 0.8090169944 m, 0.5000000000 m],
      [0.5773502692 m, -0.5773502692 m, 0.5773502692 m, 0.3090169944 m, 0.8090169944 m, 0.5000000000 m],
      [-0.3568220898 m, 0 m, 0.9341723590 m, -0.8090169944 m, 0.5000000000 m, -0.3090169944 m],
      [0.3568220898 m, 0 m, 0.9341723590 m, 0.8090169944 m, 0.5000000000 m, -0.3090169944 m],
      [0 m, 0.9341723590 m, -0.3568220898 m, 0.5000000000 m, -0.3090169944 m, -0.8090169944 m],
      [-0.5773502692 m, 0.5773502692 m, 0.5773502692 m, 0.8090169944 m, 0.5000000000 m, 0.3090169944 m],
      [0 m, 0.9341723590 m, 0.3568220898 m, 0.5000000000 m, 0.3090169944 m, -0.8090169944 m],
      [0.5773502692 m, 0.5773502692 m, -0.5773502692 m, 0.5000000000 m, 0.3090169944 m, 0.8090169944 m],
      [0.9341723590 m, -0.3568220898 m, 0 m, -0.3090169944 m, -0.8090169944 m, 0.5000000000 m],
      [0.9341723590 m, 0.3568220898 m, 0 m, 0.3090169944 m, -0.8090169944 m, 0.5000000000 m],
      [0.5773502692 m, 0.5773502692 m, 0.5773502692 m, 0.8090169944 m, -0.5000000000 m, -0.3090169944 m]
    ] {
      let Real nx = face[0] / 1 m;
      let Real ny = face[1] / 1 m;
      let Real nz = face[2] / 1 m;
      let Real ux = face[3] / 1 m;
      let Real uy = face[4] / 1 m;
      let Real uz = face[5] / 1 m;
      // the third direction of the panel's frame, square to both: v = n x u
      let Real vx = ny * uz - nz * uy;
      let Real vy = nz * ux - nx * uz;
      let Real vz = nx * uy - ny * ux;
      let List<Point> corners = [];
      for each k in range(6) {
        module Geometry.Points.PointXYZ hexagonPoint;
        hexagonPoint.x = nx * hexagonDistance + (cos(k * 60 deg) * ux + sin(k * 60 deg) * vx) * hexagonCornerRadius;
        hexagonPoint.y = ny * hexagonDistance + (cos(k * 60 deg) * uy + sin(k * 60 deg) * vy) * hexagonCornerRadius;
        hexagonPoint.z = nz * hexagonDistance + (cos(k * 60 deg) * uz + sin(k * 60 deg) * vz) * hexagonCornerRadius;
        append hexagonPoint.point to corners;
      }
      module Geometry.Profiles.ClosedPolygonProfile hexagonOutline;
      hexagonOutline.points = corners;
      module Geometry.Planes.PlaneThroughPointNormal hexagonFacePlane;
      hexagonFacePlane.point = corners[0];
      hexagonFacePlane.nx = nx;
      hexagonFacePlane.ny = ny;
      hexagonFacePlane.nz = nz;
      module Geometry.Solids.ExtrudeClosedProfile hexagonPrism;
      hexagonPrism.profile = hexagonOutline.profile;
      hexagonPrism.plane = hexagonFacePlane.plane;
      hexagonPrism.distance = radius / 4;
      module Geometry.Boolean.BooleanIntersection hexagonCap;
      hexagonCap.target = ball.solid;
      hexagonCap.tool = hexagonPrism.solid;
      module Geometry.Operations.AssignMaterial hexagon;
      hexagon.solid = hexagonCap.solid;
      hexagon.material = "Polycarbonate #eef0f2";
      append hexagon.solid to hexagons;

      let List<Point> marks = [];
      for each mark in [[-24 mm, -9 mm], [0 mm, 12 mm], [24 mm, -9 mm], [24 mm, -1 mm], [0 mm, 21 mm], [-24 mm, -1 mm]] {
        module Geometry.Points.PointXYZ markPoint;
        markPoint.x = nx * hexagonDistance + (ux * mark[0] + vx * mark[1]) * chevronScale;
        markPoint.y = ny * hexagonDistance + (uy * mark[0] + vy * mark[1]) * chevronScale;
        markPoint.z = nz * hexagonDistance + (uz * mark[0] + vz * mark[1]) * chevronScale;
        append markPoint.point to marks;
      }
      module Geometry.Profiles.ClosedPolygonProfile chevronOutline;
      chevronOutline.points = marks;
      module Geometry.Solids.ExtrudeClosedProfile chevronPrism;
      chevronPrism.profile = chevronOutline.profile;
      chevronPrism.plane = hexagonFacePlane.plane;
      chevronPrism.distance = radius / 4;
      module Geometry.Boolean.BooleanIntersection print;
      print.target = inkSurface.solid;
      print.tool = chevronPrism.solid;
      module Geometry.Operations.AssignMaterial chevron;
      chevron.solid = print.solid;
      chevron.material = "ABS Plastic #6c3fb6";
      append chevron.solid to chevrons;
    }
  }
}
