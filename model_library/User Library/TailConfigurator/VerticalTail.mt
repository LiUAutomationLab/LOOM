MT VerticalTail {
  descriptor { version "0.3"; usage Instance; }
  naturalLanguage { summary "Vertical tail on its own axes (x downstream, y to the right, z up; origin at the root leading edge, placed at (originX, originY, originZ)): the WingConfigurator wing rolled 90 degrees so that its span runs up z, with a symmetric NACA 00xx section and a rudder aft of a hinge line. details is passed to the wing: false keeps only the root and tip ribs."; }
  methodSignature {
    value Length height source configuration.height;
    value Length rootOffset source configuration.rootOffset;
    value Length rootChord source configuration.rootChord;
    value Length tipChord source configuration.tipChord;
    value Length sweep source configuration.sweep;
    value Real thickness source configuration.thickness;
    value Real rudderHinge source configuration.rudderHinge;
    value Angle rudderDeflection source configuration.rudderDeflection;
    value Length maxRibSpacing source configuration.maxRibSpacing;
    value Length ribThickness source configuration.ribThickness;
    value Length sparRadius source configuration.sparRadius;
    value Length originX source configuration.originX;
    value Length originY source configuration.originY;
    value Length originZ source configuration.originZ;
    value Boolean details source configuration.details;
    output List<Solid> ribs source algorithm.fin.ribs;
    output List<Solid> spars source algorithm.fin.spars;
    output List<Curve> stringers source algorithm.fin.stringers;
    output List<Solid> rudder source algorithm.fin.controlRibs;
    output List<Solid> rudderHinge source algorithm.fin.hinge;
    output Integer ribCount source algorithm.fin.ribCount;
  }
  configuration {
    parameter Length height domain [0.3 m,20 m] default 2.6 m;
    parameter Length rootOffset domain [0 m,5 m] default 0 m;
    parameter Length rootChord domain [0.1 m,10 m] default 2.6 m;
    parameter Length tipChord domain [0.1 m,10 m] default 1.3 m;
    parameter Length sweep domain [-2 m,10 m] default 1.8 m;
    parameter Real thickness domain [0.06,0.2] default 0.1;
    parameter Real rudderHinge domain [0.5,1] default 0.7;
    parameter Angle rudderDeflection domain [-30 deg,30 deg] default 0 deg;
    parameter Length maxRibSpacing domain [0.05 m,5 m] default 0.4 m;
    parameter Length ribThickness domain [0.002 m,0.1 m] default 0.015 m;
    parameter Length sparRadius domain [0.005 m,0.2 m] default 0.025 m;
    parameter Length originX default 0 m;
    parameter Length originY default 0 m;
    parameter Length originZ default 0 m;
    parameter Boolean details default true;
  }
  algorithm {
    // The fin is the wing rolled 90 degrees about the chord axis: its span runs up z.
    module WingConfigurator.WingConfigurator fin;
    fin.span = inputs.height; fin.rootChord = inputs.rootChord; fin.tipChord = inputs.tipChord;
    fin.sweep = inputs.sweep; fin.tipRise = 0 m; fin.tipTwist = 0 deg;
    fin.maxCamber = 0; fin.thickness = inputs.thickness;
    fin.maxRibSpacing = inputs.maxRibSpacing; fin.ribThickness = inputs.ribThickness; fin.sparRadius = inputs.sparRadius;
    fin.roll = 90 deg; fin.side = 1; fin.rootOffset = inputs.rootOffset;
    fin.hingeFraction = inputs.rudderHinge; fin.deflection = inputs.rudderDeflection;
    fin.originX = inputs.originX; fin.originY = inputs.originY; fin.originZ = inputs.originZ; fin.details = inputs.details;
  }
}
