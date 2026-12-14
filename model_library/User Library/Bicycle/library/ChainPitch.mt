MT ChainPitch {
  descriptor { generatedBy "tools/models/gen_bicycle.py"; version "0.1"; usage Template; }
  naturalLanguage { summary "One pitch of a bicycle roller chain between pin centres p and q in the plane y = cy: two obround side plates (inner-link plates when plateOffset equals the roller half-width, outer-link plates when it is larger), the hollow roller around the pin at p, and that pin. 12.7 mm nominal pitch, 7.75 mm roller, 3.2 mm pin, 0.8 mm plates."; }
  methodSignature {
    values configuration;
    output List<Solid> parts source algorithm.parts;
  }
  configuration {
    parameter Point p required;
    parameter Point q required;
    parameter Length cy default 0 m;
    parameter Length plateOffset domain [0.001 m,0.01 m] default 0.00119 m;
  }
  algorithm {
    let List<Solid> parts = [];
    let Real dx = (inputs.q.coordinates[0] - inputs.p.coordinates[0]) / 1 m;
    let Real dz = (inputs.q.coordinates[2] - inputs.p.coordinates[2]) / 1 m;
    module Collections.Math.SquareRootReal span;
    span.value = dx * dx + dz * dz;
    let Real ux = dx / span.root;
    let Real uz = dz / span.root;
    let Real nx = 0 - uz;
    let Real nz = ux;
    let List<Point> outlineA = [];
    let List<Point> outlineB = [];
    for each a in range(6) {
      module Geometry.Points.PointXYZ qa;
      module Geometry.Points.PointXYZ qb;
      let Angle t = a * 36 deg;
      qa.x = inputs.q.coordinates[0] + 0.0042 m * (sin(t) * ux + cos(t) * nx);
      qa.y = inputs.cy + inputs.plateOffset;
      qa.z = inputs.q.coordinates[2] + 0.0042 m * (sin(t) * uz + cos(t) * nz);
      qb.x = inputs.q.coordinates[0] + 0.0042 m * (sin(t) * ux + cos(t) * nx);
      qb.y = inputs.cy - inputs.plateOffset - 0.0008 m;
      qb.z = inputs.q.coordinates[2] + 0.0042 m * (sin(t) * uz + cos(t) * nz);
      append qa.point to outlineA;
      append qb.point to outlineB;
    }
    for each a in range(6) {
      module Geometry.Points.PointXYZ pa;
      module Geometry.Points.PointXYZ pb;
      let Angle t = 180 deg + a * 36 deg;
      pa.x = inputs.p.coordinates[0] + 0.0042 m * (sin(t) * ux + cos(t) * nx);
      pa.y = inputs.cy + inputs.plateOffset;
      pa.z = inputs.p.coordinates[2] + 0.0042 m * (sin(t) * uz + cos(t) * nz);
      pb.x = inputs.p.coordinates[0] + 0.0042 m * (sin(t) * ux + cos(t) * nx);
      pb.y = inputs.cy - inputs.plateOffset - 0.0008 m;
      pb.z = inputs.p.coordinates[2] + 0.0042 m * (sin(t) * uz + cos(t) * nz);
      append pa.point to outlineA;
      append pb.point to outlineB;
    }
    module Geometry.Points.PointXYZ originA;
    originA.x = inputs.p.coordinates[0];
    originA.y = inputs.cy + inputs.plateOffset;
    originA.z = inputs.p.coordinates[2];
    module Geometry.Points.PointXYZ originB;
    originB.x = inputs.p.coordinates[0];
    originB.y = inputs.cy - inputs.plateOffset - 0.0008 m;
    originB.z = inputs.p.coordinates[2];
    module Geometry.Planes.PlaneThroughPointNormal planeA;
    planeA.point = originA.point;
    planeA.nx = 0;
    planeA.ny = 1;
    planeA.nz = 0;
    module Geometry.Planes.PlaneThroughPointNormal planeB;
    planeB.point = originB.point;
    planeB.nx = 0;
    planeB.ny = 1;
    planeB.nz = 0;
    module Geometry.Profiles.ClosedPolygonProfile profileA; profileA.points = outlineA;
    module Geometry.Profiles.ClosedPolygonProfile profileB; profileB.points = outlineB;
    module Geometry.Solids.ExtrudeClosedProfile plateBlankA;
    plateBlankA.profile = profileA.profile;
    plateBlankA.plane = planeA.plane;
    plateBlankA.distance = 0.0008 m;
    module Geometry.Solids.ExtrudeClosedProfile plateBlankB;
    plateBlankB.profile = profileB.profile;
    plateBlankB.plane = planeB.plane;
    plateBlankB.distance = 0.0008 m;
    module Geometry.Operations.AssignMaterial plateA;
    plateA.solid = plateBlankA.solid;
    plateA.material = "Stainless Steel";
    module Geometry.Operations.AssignMaterial plateB;
    plateB.solid = plateBlankB.solid;
    plateB.material = "Stainless Steel";
    module Geometry.Solids.HollowTube roller;
    roller.x1 = inputs.p.coordinates[0]; roller.y1 = inputs.cy - 0.00119 m; roller.z1 = inputs.p.coordinates[2];
    roller.x2 = inputs.p.coordinates[0]; roller.y2 = inputs.cy + 0.00119 m; roller.z2 = inputs.p.coordinates[2];
    roller.radius = 0.003875 m; roller.wall = 0.002175 m; roller.material = "Steel";
    module Bicycle.library.Strut pin;
    pin.x1 = inputs.p.coordinates[0]; pin.y1 = inputs.cy - 0.0031 m; pin.z1 = inputs.p.coordinates[2];
    pin.x2 = inputs.p.coordinates[0]; pin.y2 = inputs.cy + 0.0031 m; pin.z2 = inputs.p.coordinates[2];
    pin.radius = 0.0016 m; pin.material = "Steel";
    append plateA.solid to parts;
    append plateB.solid to parts;
    append roller.solid to parts;
    append pin.solid to parts;
  }
}
