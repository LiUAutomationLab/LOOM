MT ScNut {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A hexagon nut built along z from z = 0, with its threaded bore through it: across flats about 1.6 times the nominal diameter, 0.8 of the diameter thick. One solid, zinc-plated steel."; }
  methodSignature {
    value Length diameter source configuration.diameter;
    output Solid solid source algorithm.nut.solid;
  }
  configuration {
    parameter Length diameter domain [0.001 m,0.05 m] default 0.008 m;
  }
  algorithm {
    let Length r = inputs.diameter * 0.924;
    let Length rh = r * 0.5;
    let Length rv = r * 0.866;
    module Geometry.Points.PointXYZ h0;
    h0.x = r;
    h0.y = 0 m;
    h0.z = 0 m;
    module Geometry.Points.PointXYZ h1;
    h1.x = rh;
    h1.y = rv;
    h1.z = 0 m;
    module Geometry.Points.PointXYZ h2;
    h2.x = 0 m - rh;
    h2.y = rv;
    h2.z = 0 m;
    module Geometry.Points.PointXYZ h3;
    h3.x = 0 m - r;
    h3.y = 0 m;
    h3.z = 0 m;
    module Geometry.Points.PointXYZ h4;
    h4.x = 0 m - rh;
    h4.y = 0 m - rv;
    h4.z = 0 m;
    module Geometry.Points.PointXYZ h5;
    h5.x = rh;
    h5.y = 0 m - rv;
    h5.z = 0 m;
    module Geometry.Profiles.ClosedPolygonProfile hex;
    hex.points = [h0.point, h1.point, h2.point, h3.point, h4.point, h5.point];
    module Geometry.Planes.PlaneThroughPointNormal base;
    base.point = h0.point;
    base.nx = 0;
    base.ny = 0;
    base.nz = 1;
    module Geometry.Solids.ExtrudeClosedProfile body;
    body.profile = hex.profile;
    body.plane = base.plane;
    body.distance = inputs.diameter * 0.8;
    module FoldingScooter.library.ScStrut bore;
    bore.x1 = 0 m;
    bore.y1 = 0 m;
    bore.z1 = 0 m - 0.001 m;
    bore.x2 = 0 m;
    bore.y2 = 0 m;
    bore.z2 = inputs.diameter * 0.8 + 0.001 m;
    bore.radius = inputs.diameter * 0.5;
    module Geometry.Boolean.BooleanDifference drilled; drilled.target = body.solid; drilled.tool = bore.solid;
    module Geometry.Operations.AssignMaterial nut; nut.solid = drilled.solid; nut.material = "Steel";
  }
}
