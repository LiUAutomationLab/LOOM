MT BWBConfigurator {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "Blended wing body: the fuselage of a tailless aircraft as a thick, highly swept centre body that blends into the root of the outer wing, on aircraft axes (x aft from the nose, y to the right, z up). Each side is two WingConfigurator panels with symmetric sections whose thickness ratio changes along the span: the centre body from the centreline to blendY, and the transition from blendY to wingRootY. A pressurised cabin floor lies between cabinFront and cabinRear of the local chord, out to cabinHalfWidth; BWBSection checks that the cabin has cabinHeight of headroom above the floor and that the floor is inside the body at all four corners."; }
  methodSignature {
    input Length centreChord source configuration.centreChord;
    input Real centreThickness source configuration.centreThickness;
    input Length blendY source configuration.blendY;
    input Length blendX source configuration.blendX;
    input Length blendChord source configuration.blendChord;
    input Real blendThickness source configuration.blendThickness;
    input Length wingRootY source configuration.wingRootY;
    input Length wingRootX source configuration.wingRootX;
    input Length wingRootChord source configuration.wingRootChord;
    input Real wingRootThickness source configuration.wingRootThickness;
    input Length cabinHalfWidth source configuration.cabinHalfWidth;
    input Real cabinFront source configuration.cabinFront;
    input Real cabinRear source configuration.cabinRear;
    input Length cabinHeight source configuration.cabinHeight;
    input Length floorZ source configuration.floorZ;
    input Length floorThickness source configuration.floorThickness;
    input Length ribSpacing source configuration.ribSpacing;
    input Length sparRadius source configuration.sparRadius;
    input Boolean details source configuration.details;
    output List<Solid> ribs source algorithm.allRibs.items;
    output List<Solid> spars source algorithm.allSpars.items;
    output List<Curve> lines source algorithm.allLines.items;
    output List<Solid> cabinFloor source algorithm.cabinFloor;
  }
  configuration {
    parameter Length centreChord domain [1 m,100 m] default 32 m;
    parameter Real centreThickness domain [0.06,0.3] default 0.16;
    parameter Length blendY domain [0.5 m,50 m] default 9 m;
    parameter Length blendX domain [0 m,100 m] default 15 m;
    parameter Length blendChord domain [0.5 m,100 m] default 15 m;
    parameter Real blendThickness domain [0.06,0.3] default 0.13;
    parameter Length wingRootY domain [1 m,60 m] default 13 m;
    parameter Length wingRootX domain [0 m,100 m] default 20 m;
    parameter Length wingRootChord domain [0.5 m,50 m] default 8 m;
    parameter Real wingRootThickness domain [0.06,0.3] default 0.11;
    parameter Length cabinHalfWidth domain [0.5 m,40 m] default 5.5 m;
    parameter Real cabinFront domain [0.02,0.9] default 0.12;
    parameter Real cabinRear domain [0.1,0.98] default 0.55;
    parameter Length cabinHeight domain [1 m,5 m] default 2.2 m;
    parameter Length floorZ domain [-5 m,0 m] default -1 m;
    parameter Length floorThickness domain [0.01 m,0.3 m] default 0.05 m;
    parameter Length ribSpacing domain [0.3 m,10 m] default 1.5 m;
    parameter Length sparRadius domain [0.01 m,0.3 m] default 0.06 m;
    parameter Boolean details default true;
  }
  algorithm {
    check inputs.blendY < inputs.wingRootY;
    check inputs.cabinHalfWidth < inputs.blendY;
    check inputs.cabinFront < inputs.cabinRear;
    // Body panels: on each side a centre body and a transition, both the wing with a symmetric section.
    let List<List<Solid>> ribRows = [];
    let List<List<Solid>> sparRows = [];
    let List<List<Curve>> lineRows = [];
    for each side in [1, -1] {
      module WingConfigurator.WingConfigurator centre;
      centre.side = side; centre.span = inputs.blendY;
      centre.rootChord = inputs.centreChord; centre.tipChord = inputs.blendChord; centre.sweep = inputs.blendX;
      centre.tipRise = 0 m; centre.tipTwist = 0 deg; centre.maxCamber = 0;
      centre.thickness = inputs.centreThickness; centre.thicknessChange = inputs.blendThickness - inputs.centreThickness;
      centre.maxRibSpacing = inputs.ribSpacing; centre.ribThickness = 0.04 m; centre.sparRadius = inputs.sparRadius; centre.details = inputs.details;
      module WingConfigurator.WingConfigurator transition;
      transition.side = side; transition.originX = inputs.blendX; transition.rootOffset = inputs.blendY;
      transition.span = inputs.wingRootY - inputs.blendY;
      transition.rootChord = inputs.blendChord; transition.tipChord = inputs.wingRootChord; transition.sweep = inputs.wingRootX - inputs.blendX;
      transition.tipRise = 0 m; transition.tipTwist = 0 deg; transition.maxCamber = 0;
      transition.thickness = inputs.blendThickness; transition.thicknessChange = inputs.wingRootThickness - inputs.blendThickness;
      transition.maxRibSpacing = inputs.ribSpacing; transition.ribThickness = 0.04 m; transition.sparRadius = inputs.sparRadius; transition.details = inputs.details;
      append centre.ribs to ribRows; append transition.ribs to ribRows;
      append centre.spars to sparRows; append transition.spars to sparRows;
      append centre.stringers to lineRows; append transition.stringers to lineRows;
    }
    module Collections.Lists.Flatten<Solid> allRibs;
    module Collections.Lists.Flatten<Solid> allSpars;
    module Collections.Lists.Flatten<Curve> allLines;
    allRibs.rows = algorithm.ribRows; allSpars.rows = algorithm.sparRows; allLines.rows = algorithm.lineRows;
    // Cabin: equal bays from the centreline out to cabinHalfWidth, no wider than ribSpacing. At every bay station
    // the body is probed at cabinFront and cabinRear of the local chord: the cabin must have cabinHeight of
    // headroom above the floor there, and the floor must lie inside the body.
    module Collections.Math.DivisionsForMaxSpacing cabinBays;
    cabinBays.length = inputs.cabinHalfWidth; cabinBays.maxSpacing = inputs.ribSpacing; cabinBays.maxDivisions = 40;
    let List<Length> cornerX = [];
    for each k in range(algorithm.cabinBays.divisions + 1) {
      for each f in [inputs.cabinFront, inputs.cabinRear] {
        module BWBConfigurator.library.BWBSection probe;
        probe.y = k * algorithm.cabinBays.spacing; probe.fraction = f;
        probe.centreChord = inputs.centreChord; probe.centreThickness = inputs.centreThickness;
        probe.blendY = inputs.blendY; probe.blendX = inputs.blendX; probe.blendChord = inputs.blendChord; probe.blendThickness = inputs.blendThickness;
        probe.wingRootY = inputs.wingRootY; probe.wingRootX = inputs.wingRootX; probe.wingRootChord = inputs.wingRootChord; probe.wingRootThickness = inputs.wingRootThickness;
        check probe.halfThickness - inputs.floorZ >= inputs.cabinHeight;
        check inputs.floorZ - inputs.floorThickness > -probe.halfThickness;
        append probe.x to cornerX;
      }
    }
    // Cabin floor: one flat panel per bay and side; cornerX holds front, rear, front, rear, ... station by station.
    // The corner order is mirrored on the left so that every panel is extruded upwards.
    let Length z = inputs.floorZ - inputs.floorThickness;
    let List<Solid> cabinFloor = [];
    for each k in range(algorithm.cabinBays.divisions) {
      let Length y0 = k * algorithm.cabinBays.spacing;
      let Length y1 = (k + 1) * algorithm.cabinBays.spacing;
      let Length front0 = algorithm.cornerX[2 * k];
      let Length rear0 = algorithm.cornerX[2 * k + 1];
      let Length front1 = algorithm.cornerX[2 * k + 2];
      let Length rear1 = algorithm.cornerX[2 * k + 3];
      for each side in [1, -1] {
        module Geometry.Solids.PlanarQuadPlate panel;
        panel.ax = front0; panel.ay = side * y0; panel.az = algorithm.z;
        panel.bx = if side > 0 then rear0 else front1; panel.by = if side > 0 then y0 else -y1; panel.bz = algorithm.z;
        panel.cx = rear1; panel.cy = side * y1; panel.cz = algorithm.z;
        panel.dx = if side > 0 then front1 else rear0; panel.dy = if side > 0 then y1 else -y0; panel.dz = algorithm.z;
        panel.thickness = inputs.floorThickness;
        append panel.solid to cabinFloor;
      }
    }
  }
}
