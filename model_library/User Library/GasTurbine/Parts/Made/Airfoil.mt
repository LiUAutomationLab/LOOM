MT Airfoil {
  // The airfoil every blade and vane of the GasTurbine is made from. The blade stands along +Z, the flow runs along +X.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "One blade or vane airfoil, twisted for a free vortex: at each radius r the metal angle follows tan(angle) = swirl x meanRadius / r - blade speed x r / meanRadius, all as fractions of the axial velocity at the mean radius. Circular-arc-like camber, round nose, blunt trailing edge; the ends are trimmed to the annulus (cones through hubIn and tipIn at coneIn and hubOut and tipOut at coneOut)."; useWhen "Use it for every compressor and turbine row: bladeSpeed 0 makes a fixed vane, otherwise a rotating blade."; }

  outputs {
    output Solid solid source steps.blade.solid;
  }

  parameters {
    parameter Length x default 0 m;                                   // axial place of the middle of the airfoil
    parameter Length coneIn default -55 mm;                           // axial places where the hub and tip radii below are given
    parameter Length coneOut default 55 mm;
    parameter Length hubIn domain [10 mm,2 m] default 300 mm;          // hub and tip radius at the front and back of the row
    parameter Length hubOut domain [10 mm,2 m] default 320 mm;
    parameter Length tipIn domain [20 mm,3 m] default 550 mm;
    parameter Length tipOut domain [20 mm,3 m] default 540 mm;
    parameter Length meanRadius domain [20 mm,3 m] default 425 mm;
    parameter Length axialChord domain [2 mm,1 m] default 87 mm;       // the length along the machine axis, the same at every radius
    parameter Real bladeSpeed domain [0,5] default 1.7;                // U / Vx at the mean radius
    parameter Real swirlIn domain [-5,5] default 0.41;                 // Vt / Vx before and after the row, at the mean radius
    parameter Real swirlOut domain [-5,5] default 1;
    parameter Real thicknessHub domain [0.02,0.4] default 0.09;        // largest thickness over chord
    parameter Real thicknessTip domain [0.02,0.4] default 0.05;
    parameter Length edge domain [0.1 mm,10 mm] default 0.8 mm;        // trailing edge thickness
    parameter Real from domain [0,0.9] default 0;                      // a hollow's core: the part of the chord it takes, on the same camber line
    parameter Real to domain [0.1,1] default 1;
    parameter Integer sections domain [3,9] default 3;
    parameter Boolean coarse default false;                            // nine points round each section instead of thirteen, for small blades
    parameter Length flare domain [0 m,20 mm] default 0 mm;            // not 0: draws only the foot that spreads by this much towards the hub, to join to the airfoil
    parameter String material default "Steel";
    parameter String colour default "#b9c0c7";
  }

  steps {
    // the loft runs a little past both ends, so the trim to the annulus is clean
    let Length low = min(inputs.hubIn, inputs.hubOut) * 0.96;
    let Length high = max(inputs.tipIn, inputs.tipOut) * 1.02 + 2 mm;
    // thirteen places (nine when coarse) from the trailing edge round the nose and back, and the thickness shape there. Constants, so they are not worked out
    // again for each blade: along = sin(90 deg k / 6) squared, shape = +-5 (0.2969 sqrt(c) - 0.1260 c - 0.3516 c^2 + 0.2843 c^3 - 0.1036 c^4)
    let List<Real> along = if inputs.coarse then [1, 0.853553391, 0.5, 0.146446609, 0, 0.146446609, 0.5, 0.853553391, 1] else [1, 0.933012702, 0.75, 0.5, 0.25, 0.0669872981, 0, 0.0669872981, 0.25, 0.5, 0.75, 0.933012702, 1];
    let List<Real> shape = if inputs.coarse then [0, 0.161987304, 0.440512517, 0.442355418, 0, -0.442355418, -0.440512517, -0.161987304, 0] else [0, 0.0777625709, 0.260036587, 0.440512517, 0.4950625, 0.334543066, 0, -0.334543066, -0.4950625, -0.440512517, -0.260036587, -0.0777625709, 0];
    let List<Real> signed = if inputs.coarse then [1, 0.853553391, 0.5, 0.146446609, 0, -0.146446609, -0.5, -0.853553391, -1] else [1, 0.933012702, 0.75, 0.5, 0.25, 0.0669872981, 0, -0.0669872981, -0.25, -0.5, -0.75, -0.933012702, -1];
    let Integer many = if inputs.coarse then 9 else 13;
    let List<ClosedProfile> outlines = [];
    let Boolean foot = inputs.flare > 0 mm;
    // the foot lies along the hub cone, a little low so its edge does not stand proud of the curved platform
    let Real climb = if foot then (inputs.hubOut - inputs.hubIn) / (inputs.coneOut - inputs.coneIn) else 0;
    let Length base = inputs.hubIn + climb * (inputs.x - inputs.coneIn) - inputs.flare * 0.15;
    let List<Real> rise = if inputs.coarse then [-0.5, 0.2, 1.1] else [-0.5, 0.134, 0.5, 1.02];                 // a quarter circle in straight steps
    let List<Real> spread = if inputs.coarse then [1, 0.4, -0.2] else [1, 0.5, 0.134, -0.12];   // ends a little inside the airfoil, so the two surfaces cross cleanly
    for each k in range(if foot then count(rise) else inputs.sections) {
      let Length z = if foot then base + inputs.flare * rise[k] else low + (high - low) * k / (inputs.sections - 1);
      let Real s = (z - low) / (high - low);
      let Real more = if foot then spread[k] * inputs.flare / inputs.axialChord else 0;
      let Real from = inputs.from - more;
      let Real to = inputs.to + more;
      let Real ratio = z / inputs.meanRadius;
      let Angle angleIn = atan2(inputs.swirlIn / ratio - inputs.bladeSpeed * ratio, 1);
      let Angle angleOut = atan2(inputs.swirlOut / ratio - inputs.bladeSpeed * ratio, 1);
      let Real lean = tan((angleIn + angleOut) / 2);
      let Real bend = tan((angleIn - angleOut) / 2);
      let Real thick = inputs.thicknessHub + (inputs.thicknessTip - inputs.thicknessHub) * s + 2 * more;
      let Real tail = inputs.edge / inputs.axialChord * cos((angleIn + angleOut) / 2) / 2;
      let Real blunt = tail + max(more * 0.8, tail * -0.4);
      // each point worked out with as few operations as possible: there are thousands of them in the machine
      let Real width = to - from;
      let Real twice = 2 * bend;
      let Real level0 = 0.16667 * bend;
      let Length run = inputs.axialChord;
      let Length slant = run * lean;
      let Length x0 = inputs.x - 0.5 * run + level0 * slant;
      let Length y0 = 0 m - 0.5 * slant - level0 * run;
      let List<Point> around = [];
      for each j in range(many) {
        let Real c = from + width * along[j];
        let Real slope = bend - twice * c;
        let Real half = (shape[j] * thick + signed[j] * blunt) / sqrt(1 + slope * slope);
        let Real u = c - half * slope;
        let Real v = c * (bend - bend * c) + half;
        let Length px = x0 + run * u - slant * v;
        module Geometry.Points.PointXYZ spot(x: px, y: y0 + slant * u + run * v, z: if foot then z + climb * (px - inputs.x) else z);
        append spot.point to around;
      }
      module Geometry.Curves.InterpolatedCurve surface;
      surface.points = around;
      module Geometry.Planes.PlaneThroughPointNormal flat;
      flat.point = around[0]; flat.nx = 0 - climb; flat.ny = 0; flat.nz = 1;
      module Geometry.Sketches.Sketch outline;
      outline.plane = flat.plane; outline.curves = [surface.curve];
      outline.entities = ["curve skin 0 profile", "line blunt skin.p1 skin.p13"];
      append outline.profile to outlines;
    }
    module Geometry.Solids.LoftOptions airfoil;
    airfoil.profiles = outlines; airfoil.ruled = foot;

    // a foot stays as it is: its lower end is buried in the platform
    let List<Solid> shaped = [airfoil.solid];
    if not foot {
      // the annulus it stands in: a sector of the space between the hub cone and the tip cone, long enough for the whole airfoil
      let Length reach = inputs.axialChord * 0.75;
      let Length long = inputs.coneOut - inputs.coneIn;
      let Real before = (inputs.coneIn - inputs.x + reach) / long;
      let Real after = (inputs.x + reach - inputs.coneOut) / long;
      module GasTurbine.Parts.Made.Turned annulus;
      annulus.x = [inputs.x - reach, inputs.x + reach, inputs.x + reach, inputs.x - reach];
      annulus.r = [inputs.hubIn + (inputs.hubIn - inputs.hubOut) * before, inputs.hubOut + (inputs.hubOut - inputs.hubIn) * after,
                   inputs.tipOut + (inputs.tipOut - inputs.tipIn) * after, inputs.tipIn + (inputs.tipIn - inputs.tipOut) * before];
      annulus.startAngle = 30 deg; annulus.sweep = 120 deg;
      module Geometry.Boolean.BooleanIntersection trimmed;
      trimmed.target = airfoil.solid; trimmed.tool = annulus.solid;
      append trimmed.solid to shaped;
    }
    module Geometry.Operations.AssignMaterial blade;
    blade.solid = shaped[count(shaped) - 1]; blade.material = inputs.material; blade.colour = inputs.colour;
  }
}
