MT UnderWingPylon {
  descriptor { version "0.2"; usage Instance; }
  naturalLanguage { summary "An engine pod for under a wing, on the nacelle and tail axes (x downstream, y right, z up): a PylonNacelle with its inlet lip at (originX, centerY, centerZ), and a pylon that is the TailConfigurator vertical tail without a rudder, standing on the cowl. The pylon root is the seat radius above the nacelle axis, its leading edge pylonStart behind the inlet lip; its tip reaches up to wingZ, the underside of the wing. wingAttachX and wingAttachZ give the tip leading edge for the assembly with a wing. details is passed to the nacelle and the pylon."; }
  methodSignature {
    value Length originX source configuration.originX;
    value Length centerY source configuration.centerY;
    value Length centerZ source configuration.centerZ;
    value Length nacelleLength source configuration.nacelleLength;
    value Length nacelleRadius source configuration.nacelleRadius;
    value Length wingZ source configuration.wingZ;
    value Length pylonStart source configuration.pylonStart;
    value Length rootChord source configuration.rootChord;
    value Length tipChord source configuration.tipChord;
    value Length sweep source configuration.sweep;
    value Real thickness source configuration.thickness;
    value Length maxRibSpacing source configuration.maxRibSpacing;
    value Length ribThickness source configuration.ribThickness;
    value Length sparRadius source configuration.sparRadius;
    value Boolean details source configuration.details;
    output Surface cowl source algorithm.pod.cowl;
    output Surface duct source algorithm.pod.duct;
    output Surface coreCowl source algorithm.pod.coreCowl;
    output Surface inletCone source algorithm.pod.inletCone;
    output Surface plug source algorithm.pod.plug;
    output List<Solid> tips source algorithm.pod.tips;
    output List<Solid> frames source algorithm.pod.frames;
    output List<Solid> stringers source algorithm.pod.stringers;
    output List<Solid> pylonRibs source algorithm.pylon.ribs;
    output List<Solid> pylonSpars source algorithm.pylon.spars;
    output List<Curve> pylonLines source algorithm.pylon.stringers;
    output Integer pylonRibCount source algorithm.pylon.ribCount;
    output Length seatRadius source algorithm.pod.seatRadius;
    output Length pylonHeight source algorithm.pylonHeight;
    output Length wingAttachX source algorithm.wingAttachX;
    output Length wingAttachZ source algorithm.wingAttachZ;
  }
  configuration {
    parameter Length originX default 0 m;
    parameter Length centerY default 0 m;
    parameter Length centerZ default 0 m;
    parameter Length nacelleLength domain [0.5 m,20 m] default 4 m;
    parameter Length nacelleRadius domain [0.1 m,5 m] default 1.2 m;
    parameter Length wingZ domain [-10 m,20 m] default 2.4 m;
    parameter Length pylonStart domain [0 m,20 m] default 1 m;
    parameter Length rootChord domain [0.1 m,10 m] default 2 m;
    parameter Length tipChord domain [0.1 m,10 m] default 1.4 m;
    parameter Length sweep domain [-2 m,10 m] default 0.4 m;
    parameter Real thickness domain [0.06,0.2] default 0.16;
    parameter Length maxRibSpacing domain [0.05 m,5 m] default 0.3 m;
    parameter Length ribThickness domain [0.002 m,0.1 m] default 0.02 m;
    parameter Length sparRadius domain [0.005 m,0.2 m] default 0.03 m;
    parameter Boolean details default true;
  }
  algorithm {
    // The nacelle, sized by two numbers, tells where the pylon root sits on its cowl.
    module PylonConfigurator.library.PylonNacelle pod;
    pod.originX = inputs.originX; pod.centerY = inputs.centerY; pod.centerZ = inputs.centerZ;
    pod.length = inputs.nacelleLength; pod.radius = inputs.nacelleRadius;
    pod.seatStart = inputs.pylonStart; pod.seatLength = inputs.rootChord; pod.details = inputs.details;
    // The pylon spans from the seat up to the wing.
    let Length pylonHeight = inputs.wingZ - inputs.centerZ - pod.seatRadius;
    check algorithm.pylonHeight >= 0.3 m;
    // The pylon is the vertical tail without a rudder, on the nacelle axis: its span starts seatRadius above it.
    module TailConfigurator.VerticalTail pylon;
    pylon.originX = inputs.originX + inputs.pylonStart; pylon.originY = inputs.centerY; pylon.originZ = inputs.centerZ;
    pylon.rootOffset = pod.seatRadius; pylon.height = algorithm.pylonHeight;
    pylon.rootChord = inputs.rootChord; pylon.tipChord = inputs.tipChord; pylon.sweep = inputs.sweep;
    pylon.thickness = inputs.thickness; pylon.rudderHinge = 1; pylon.details = inputs.details;
    pylon.maxRibSpacing = inputs.maxRibSpacing; pylon.ribThickness = inputs.ribThickness; pylon.sparRadius = inputs.sparRadius;
    // Where the wing takes the pylon: the tip leading edge.
    let Length wingAttachX = inputs.originX + inputs.pylonStart + inputs.sweep;
    let Length wingAttachZ = inputs.wingZ;
  }
}
