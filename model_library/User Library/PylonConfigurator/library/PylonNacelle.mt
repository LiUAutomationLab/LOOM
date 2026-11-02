MT PylonNacelle {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "A NacelleConfigurator nacelle sized by two numbers, and the radius at which a pylon sits on it. Every radius scales with the maximum radius and every length with the nacelle length, in the proportions of the default nacelle (4 m long, 1.2 m maximum radius). The seat radius is the smaller cowl radius at the two ends of the pylon chord, seatStart to seatStart + seatLength behind the inlet lip: the cowl has no dip between two stations, so a flat pylon root at that radius touches the cowl at one end and lies inside it elsewhere. details is passed to the nacelle."; }
  methodSignature {
    value Length originX source configuration.originX;
    value Length centerY source configuration.centerY;
    value Length centerZ source configuration.centerZ;
    value Length length source configuration.length;
    value Length radius source configuration.radius;
    value Length seatStart source configuration.seatStart;
    value Length seatLength source configuration.seatLength;
    value Boolean details source configuration.details;
    output Surface cowl source algorithm.nacelle.cowl;
    output Surface duct source algorithm.nacelle.duct;
    output Surface coreCowl source algorithm.nacelle.coreCowl;
    output Surface inletCone source algorithm.nacelle.inletCone;
    output Surface plug source algorithm.nacelle.plug;
    output List<Solid> tips source algorithm.nacelle.tips;
    output List<Solid> frames source algorithm.nacelle.frames;
    output List<Solid> stringers source algorithm.nacelle.stringers;
    output Integer frameCount source algorithm.nacelle.frameCount;
    output Length seatRadius source algorithm.seatRadius;
  }
  configuration {
    parameter Length originX default 0 m;
    parameter Length centerY default 0 m;
    parameter Length centerZ default 0 m;
    parameter Length length domain [0.5 m,20 m] default 4 m;
    parameter Length radius domain [0.1 m,5 m] default 1.2 m;
    parameter Length seatStart domain [0 m,20 m] default 1 m;
    parameter Length seatLength domain [0.1 m,20 m] default 2 m;
    parameter Boolean details default true;
  }
  algorithm {
    // The default nacelle's proportions: radii as fractions of the maximum radius, lengths of the nacelle length.
    let Length highlightRadius = inputs.radius * 5 / 6;
    let Length faceRadius = inputs.radius * 7 / 8;
    let Length exitRadius = inputs.radius * 17 / 24;
    let Length lipLength = inputs.length * 0.3;
    let Length faceStation = inputs.length * 0.25;
    module NacelleConfigurator.NacelleConfigurator nacelle;
    nacelle.originX = inputs.originX; nacelle.centerY = inputs.centerY; nacelle.centerZ = inputs.centerZ;
    nacelle.length = inputs.length; nacelle.maxRadius = inputs.radius;
    nacelle.highlightRadius = algorithm.highlightRadius; nacelle.faceRadius = algorithm.faceRadius; nacelle.exitRadius = algorithm.exitRadius;
    nacelle.lipLength = algorithm.lipLength; nacelle.faceStation = algorithm.faceStation;
    nacelle.coreFrontRadius = inputs.radius * 7 / 24; nacelle.coreRadius = inputs.radius * 3 / 8;
    nacelle.inletConeLength = inputs.length * 0.15; nacelle.plugLength = inputs.length * 0.225;
    nacelle.firstFrame = inputs.length * 0.075; nacelle.lastFrame = inputs.length * 0.9; nacelle.maxFramePitch = inputs.length / 8;
    nacelle.stringerRadius = inputs.radius / 100; nacelle.details = inputs.details;
    // Pylon seat: the cowl radius at both ends of the pylon chord; the smaller one.
    module NacelleConfigurator.library.NacelleShape seatFront;
    seatFront.x = inputs.seatStart; seatFront.length = inputs.length; seatFront.maxRadius = inputs.radius;
    seatFront.highlightRadius = algorithm.highlightRadius; seatFront.faceRadius = algorithm.faceRadius; seatFront.exitRadius = algorithm.exitRadius;
    seatFront.lipLength = algorithm.lipLength; seatFront.faceStation = algorithm.faceStation;
    module NacelleConfigurator.library.NacelleShape seatBack;
    seatBack.x = inputs.seatStart + inputs.seatLength; seatBack.length = inputs.length; seatBack.maxRadius = inputs.radius;
    seatBack.highlightRadius = algorithm.highlightRadius; seatBack.faceRadius = algorithm.faceRadius; seatBack.exitRadius = algorithm.exitRadius;
    seatBack.lipLength = algorithm.lipLength; seatBack.faceStation = algorithm.faceStation;
    let Length seatRadius = if seatFront.outerRadius < seatBack.outerRadius then seatFront.outerRadius else seatBack.outerRadius;
  }
}
