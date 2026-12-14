MT PumpAndTank {
  descriptor { usage Template; }
  naturalLanguage { summary "A pump and a tank, each with the port where a pipe joins it."; }
  methodSignature {
    value Length distance source configuration.distance;
    output Solid pump source algorithm.pumpPort.solid;
    output Solid tank source algorithm.tankPort.solid;
  }
  configuration {
    parameter Length distance domain [150 mm,600 mm] default 300 mm;
  }
  algorithm {
    module Geometry.Points.PointXYZ pumpCorner;
    pumpCorner.x = 0 m;
    pumpCorner.y = 0 m;
    pumpCorner.z = 0 m;
    module Geometry.Solids.Box pumpBody;
    pumpBody.corner = pumpCorner.point;
    pumpBody.sizeX = 40 mm;
    pumpBody.sizeY = 40 mm;
    pumpBody.sizeZ = 20 mm;
    module Geometry.Points.DirectedPoint outletAt;
    outletAt.x = 40 mm;
    outletAt.y = 20 mm;
    outletAt.z = 10 mm;
    outletAt.dx = 1;
    outletAt.dy = 0;
    outletAt.dz = 0;
    module Geometry.Pipes.PortAt pumpPort;
    pumpPort.solid = pumpBody.solid;
    pumpPort.at = outletAt.point;
    pumpPort.name = "outlet";
    pumpPort.size = 15 mm;
    module Geometry.Points.PointXYZ tankCorner;
    tankCorner.x = inputs.distance;
    tankCorner.y = 0 m;
    tankCorner.z = 0 m;
    module Geometry.Solids.Box tankBody;
    tankBody.corner = tankCorner.point;
    tankBody.sizeX = 40 mm;
    tankBody.sizeY = 40 mm;
    tankBody.sizeZ = 20 mm;
    module Geometry.Points.DirectedPoint inletAt;
    inletAt.x = inputs.distance;
    inletAt.y = 20 mm;
    inletAt.z = 10 mm;
    inletAt.dx = 0 - 1;
    inletAt.dy = 0;
    inletAt.dz = 0;
    module Geometry.Pipes.PortAt tankPort;
    tankPort.solid = tankBody.solid;
    tankPort.at = inletAt.point;
    tankPort.name = "inlet";
    tankPort.size = 15 mm;
  }
}
