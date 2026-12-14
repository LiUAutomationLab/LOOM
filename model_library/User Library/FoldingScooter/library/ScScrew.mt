MT ScScrew {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A socket-head cap screw built along z: the head sits on z = 0 and reaches up, the threaded shank reaches down by its length. The head has a real hexagonal socket (across flats 0.8 of the nominal diameter) cut into it, and the shank end is chamfered. One solid, zinc-plated steel. Place it anywhere with ScrewAt."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.screw.solid;
  }
  configuration {
    parameter Length diameter domain [0.001 m,0.05 m] default 0.005 m;
    parameter Length length domain [0.002 m,0.3 m] default 0.016 m;
  }
  algorithm {
    let Length headH = inputs.diameter;
    let Length r = inputs.diameter * 0.4619;
    let Length rh = r * 0.5;
    let Length rv = r * 0.866;
    module FoldingScooter.library.ScStrut head;
    head.x1 = 0 m;
    head.y1 = 0 m;
    head.z1 = 0 m;
    head.x2 = 0 m;
    head.y2 = 0 m;
    head.z2 = headH;
    head.radius = inputs.diameter * 0.75;
    head.material = "Steel";
    module FoldingScooter.library.ScStrut shank;
    shank.x1 = 0 m;
    shank.y1 = 0 m;
    shank.z1 = 0 m - inputs.length;
    shank.x2 = 0 m;
    shank.y2 = 0 m;
    shank.z2 = 0.0002 m;
    shank.radius = inputs.diameter / 2;
    shank.material = "Steel";
    module Geometry.Points.PointXYZ h0;
    h0.x = r;
    h0.y = 0 m;
    h0.z = headH + 0.0005 m;
    module Geometry.Points.PointXYZ h1;
    h1.x = rh;
    h1.y = rv;
    h1.z = headH + 0.0005 m;
    module Geometry.Points.PointXYZ h2;
    h2.x = 0 m - rh;
    h2.y = rv;
    h2.z = headH + 0.0005 m;
    module Geometry.Points.PointXYZ h3;
    h3.x = 0 m - r;
    h3.y = 0 m;
    h3.z = headH + 0.0005 m;
    module Geometry.Points.PointXYZ h4;
    h4.x = 0 m - rh;
    h4.y = 0 m - rv;
    h4.z = headH + 0.0005 m;
    module Geometry.Points.PointXYZ h5;
    h5.x = rh;
    h5.y = 0 m - rv;
    h5.z = headH + 0.0005 m;
    module Geometry.Profiles.ClosedPolygonProfile hex;
    hex.points = [h0.point, h1.point, h2.point, h3.point, h4.point, h5.point];
    module Geometry.Planes.PlaneThroughPointNormal socketPlane;
    socketPlane.point = h0.point;
    socketPlane.nx = 0;
    socketPlane.ny = 0;
    socketPlane.nz = 0 - 1;
    module Geometry.Solids.ExtrudeClosedProfile socket;
    socket.profile = hex.profile;
    socket.plane = socketPlane.plane;
    socket.distance = inputs.diameter * 0.6 + 0.0005 m;
    module Geometry.Boolean.BooleanDifference headCut; headCut.target = head.solid; headCut.tool = socket.solid;
    module Geometry.Boolean.BooleanUnion screw; screw.target = headCut.solid; screw.tool = shank.solid;
  }
}
