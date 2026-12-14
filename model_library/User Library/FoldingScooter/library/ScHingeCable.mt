MT ScHingeCable {
  descriptor { version "0.1"; usage Template; }
  naturalLanguage { summary "A cable between a port on the folding column (startPart, posed with the fold) and a gland on the fixed neck (endPart), led past a clip on the stem (clipPart) and the hinge pivot (pass point, fixed). It is a run between ports, so it follows the fold: at any fold angle its ends are on the ports. Outputs the cable and its length, so the length at the folded pose can be compared with the unfolded one."; }
  methodSignature {
    values configuration;
    output Solid solid source algorithm.cable.solid;
    output Length length source algorithm.cable.needed;
    output Length lengthA source algorithm.cable.lengthA;
    output Length lengthB source algorithm.cable.lengthB;
    output Length takeUp source algorithm.cable.takeUp;
    output Integer bends source algorithm.route.bendCount;
  }
  configuration {
    parameter Solid startPart required;
    parameter Solid clipPart required;
    parameter Solid endPart required;
    parameter Solid startPartB required;
    parameter Solid clipPartB required;
    parameter Length passX domain [0 m,3 m] default 0.8 m;
    parameter Length passY domain [-1 m,1 m] default 0 m;
    parameter Length passZ domain [0 m,3 m] default 0.3 m;
    parameter String cableType default "brake cable 5";
    parameter String label default "";
    parameter Length radius domain [0.001 m,1 m] default 0.03 m;
  }
  algorithm {
    module Geometry.Pipes.PortIn startPort; startPort.solid = inputs.startPart; startPort.name = "cable";
    module Geometry.Pipes.PortIn clipPort; clipPort.solid = inputs.clipPart; clipPort.name = "cable";
    module Geometry.Pipes.PortIn endPort; endPort.solid = inputs.endPart; endPort.name = "cable";
    module Geometry.Pipes.PortIn startPortB; startPortB.solid = inputs.startPartB; startPortB.name = "cable";
    module Geometry.Pipes.PortIn clipPortB; clipPortB.solid = inputs.clipPartB; clipPortB.name = "cable";
    module Geometry.Points.PointXYZ pass;
    pass.x = inputs.passX;
    pass.y = inputs.passY;
    pass.z = inputs.passZ;
    module Geometry.Pipes.PipeRoute route;
    route.startPort = startPort.port;
    route.endPort = endPort.port;
    route.via = [clipPort.port, pass.point];
    route.radius = inputs.radius;
    module Geometry.Pipes.PipeRoute routeB;
    routeB.startPort = startPortB.port;
    routeB.endPort = endPort.port;
    routeB.via = [clipPortB.port, pass.point];
    routeB.radius = inputs.radius;
    module Geometry.Cables.CableTravel cable;
    cable.routeA = route.route;
    cable.routeB = routeB.route;
    cable.cableType = inputs.cableType;
    cable.motion = "static";
    cable.label = inputs.label;
  }
}
