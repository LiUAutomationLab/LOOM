MT BrakeCaliper {
  // A part of the RoadBike: drawn with the middle of the rotor's braking band on the origin, the rotor in the XZ plane, z out from the hub.
  descriptor { role Part; version "0.2"; usage Template; }

  about { summary "A two-piston hydraulic disc caliper, post mount: a body sketched in section as a U over the rotor, 40 mm long, its back arched round the rotor (26 mm radius), with a pad window in the top, two M5 post-mount threads in its outboard face, and a mounting foot reaching outboard (-Y) where it is fixed to a fork blade instead. Two 4 mm pads sit either side of the 1.8 mm rotor with 0.3 mm to spare, held by a steel pad pin across the window; a bleed nipple stands on the top. The hose port (PortAt) is on a round banjo boss on the top at the other end. Bodies, in order: body (carrying the port), outboard pad, inboard pad, pad pin, bleed nipple."; }

  outputs {
    output List<Solid> solids source steps.bodies;
  }

  parameters {
    parameter Length footReach domain [0 m,0.03 m] default 0.012 m;
  }

  steps {
    module Geometry.Planes.StandardPlane side;
    side.orientation = "YZ";
    module Geometry.Sketches.Sketch section;
    section.plane = side.plane;
    section.entities = [
      "point a -14mm -14mm", "point b -5.5mm -14mm", "point c -5.5mm 12mm", "point d 5.5mm 12mm",
      "point e 5.5mm -14mm", "point f 9.5mm -14mm", "point g 9.5mm 20mm", "point h -14mm 20mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e f", "line l6 f g", "line l7 g h", "line l8 h a"
    ];
    module Geometry.Solids.ExtrudeClosedProfile bodyBlank;
    bodyBlank.profile = section.profile; bodyBlank.plane = side.plane;
    bodyBlank.startOffset = -0.02 m; bodyBlank.distance = 0.04 m;
    // the back arched round the rotor: what is left of the block inside a 26 mm cylinder across it, centred 4 mm inside the band's middle
    module Geometry.Points.PointXYZ archBase;
    archBase.x = 0 m; archBase.y = -0.02 m; archBase.z = -0.004 m;
    module Geometry.Solids.CylinderAt arch;
    arch.base = archBase.point; arch.direction = "Y"; arch.height = 0.04 m; arch.radius = 0.026 m;
    module Geometry.Boolean.BooleanIntersection arched;
    arched.target = bodyBlank.solid; arched.tool = arch.solid;

    // mounting foot: a block on the outboard half reaching footReach further outboard
    module Geometry.Sketches.Sketch footOutline;
    footOutline.plane = side.plane;
    footOutline.entities = [
      "point p -10mm -10mm", "dim dx O p #0", "dim dy O p -10mm",
      "rectangle foot p #1 18mm"
    ];
    footOutline.dimensions = [-0.012 m - inputs.footReach, inputs.footReach + 0.002 m];
    module Geometry.Solids.ExtrudeClosedProfile foot;
    foot.profile = footOutline.profile; foot.plane = side.plane;
    foot.startOffset = -0.018 m; foot.distance = 0.036 m;

    // banjo boss: a 7 mm round seat standing out of the arch under the hose port, its top flat at z 17 mm
    module Geometry.Points.PointXYZ bossBase;
    bossBase.x = -0.018 m; bossBase.y = -0.008 m; bossBase.z = 0.01 m;
    module Geometry.Solids.CylinderAt banjoBoss;
    banjoBoss.base = bossBase.point; banjoBoss.direction = "Z"; banjoBoss.height = 0.007 m; banjoBoss.radius = 0.0035 m;
    module Geometry.Boolean.BooleanUnion assembled;
    assembled.target = arched.solid; assembled.tool = foot.solid; assembled.tools = [banjoBoss.solid];
    // post-mount threads: two M5 tap drills (4.2 mm, 9 mm deep) in the outboard half's face, 24 mm apart, for the screws through the frame;
    // the pad window (18 x 8 mm) through the top; the pad pin's 3 mm hole across it
    let List<Solid> cuts = [];
    for each lx in [-0.012 m, 0.012 m] {
      module Geometry.Points.PointXYZ tapMouth;
      tapMouth.x = lx; tapMouth.y = -0.015 m; tapMouth.z = 0.003 m;
      module Geometry.Solids.CylinderAt tapDrill;
      tapDrill.base = tapMouth.point; tapDrill.direction = "Y"; tapDrill.height = 0.009 m; tapDrill.radius = 0.0021 m;
      append tapDrill.solid to cuts;
    }
    module Geometry.Planes.StandardPlane top;
    top.orientation = "XY";
    module Geometry.Sketches.Sketch windowOutline;
    windowOutline.plane = top.plane;
    windowOutline.entities = ["point w -9mm -4mm", "rectangle window w 18mm 8mm"];
    module Geometry.Solids.ExtrudeClosedProfile window;
    window.profile = windowOutline.profile; window.plane = top.plane;
    window.startOffset = 0.011 m; window.distance = 0.012 m;
    module Geometry.Points.PointXYZ pinStart;
    pinStart.x = 0 m; pinStart.y = -0.014 m; pinStart.z = 0.0155 m;
    module Geometry.Solids.CylinderAt pinHole;
    pinHole.base = pinStart.point; pinHole.direction = "Y"; pinHole.height = 0.0235 m; pinHole.radius = 0.0015 m;
    append pinHole.solid to cuts;
    module Geometry.Boolean.BooleanDifference tapped;
    tapped.target = assembled.solid; tapped.tool = window.solid; tapped.tools = cuts;
    module Geometry.Operations.AssignMaterial caliper;
    caliper.solid = tapped.solid; caliper.material = "Aluminium 6061"; caliper.colour = "#26272a"; caliper.finish = "anodised";

    // the hose port: the top of the banjo boss, the hose leaving outward (out from the hub)
    module Geometry.Points.DirectedPoint banjo;
    banjo.x = -0.018 m; banjo.y = -0.008 m; banjo.z = 0.017 m; banjo.dx = 0; banjo.dy = 0; banjo.dz = 1;
    module Geometry.Pipes.PortAt ported;
    ported.solid = caliper.solid; ported.at = banjo.point; ported.name = "hose"; ported.kind = "hose"; ported.size = 0.005 m;
    module Geometry.Operations.SetProperty bodyNamed;
    bodyNamed.solid = ported.solid; bodyNamed.name = "Name"; bodyNamed.value = "Brake caliper body";

    // ---- pads: 28 x 16 mm, 4 mm thick (backing plate and compound as one), 0.3 mm off the 1.8 mm rotor each side
    module Geometry.Sketches.Sketch padOutline;
    padOutline.plane = side.plane;
    padOutline.entities = ["point q -5.2mm -8mm", "rectangle pad q 4mm 16mm"];
    module Geometry.Solids.ExtrudeClosedProfile padBlank;
    padBlank.profile = padOutline.profile; padBlank.plane = side.plane;
    padBlank.startOffset = -0.014 m; padBlank.distance = 0.028 m;
    module Geometry.Operations.AssignMaterial outboardPadMade;
    outboardPadMade.solid = padBlank.solid; outboardPadMade.material = "Steel"; outboardPadMade.colour = "#4a3f36";
    module Geometry.Operations.SetProperty outboardPad;
    outboardPad.solid = outboardPadMade.solid; outboardPad.name = "Name"; outboardPad.value = "Brake pad";
    module Geometry.Points.PointXYZ centre;
    centre.x = 0 m; centre.y = 0 m; centre.z = 0 m;
    module Geometry.Operations.MirrorSolid inboardPad;
    inboardPad.solid = outboardPad.solid; inboardPad.point = centre.point; inboardPad.nx = 0; inboardPad.ny = 1; inboardPad.nz = 0;

    // ---- pad pin: 3 mm stainless, across the window in its hole
    module Geometry.Solids.CylinderAt pinRod;
    pinRod.base = pinStart.point; pinRod.direction = "Y"; pinRod.height = 0.0235 m; pinRod.radius = 0.0015 m;
    module Geometry.Operations.AssignMaterial pinSteel;
    pinSteel.solid = pinRod.solid; pinSteel.material = "Stainless Steel 304";
    module Geometry.Operations.SetProperty padPin;
    padPin.solid = pinSteel.solid; padPin.name = "Name"; padPin.value = "Pad pin";

    // ---- bleed nipple: 4 mm stainless, 8 mm tall, on the top at the end away from the hose
    module Geometry.Points.PointXYZ nippleBase;
    nippleBase.x = 0.014 m; nippleBase.y = -0.008 m; nippleBase.z = 0.0179 m;
    module Geometry.Solids.CylinderAt nippleRod;
    nippleRod.base = nippleBase.point; nippleRod.direction = "Z"; nippleRod.height = 0.008 m; nippleRod.radius = 0.002 m;
    module Geometry.Operations.AssignMaterial nippleSteel;
    nippleSteel.solid = nippleRod.solid; nippleSteel.material = "Stainless Steel 304";
    module Geometry.Operations.SetProperty bleedNipple;
    bleedNipple.solid = nippleSteel.solid; bleedNipple.name = "Name"; bleedNipple.value = "Bleed nipple";

    let List<Solid> bodies = [bodyNamed.solid, outboardPad.solid, inboardPad.solid, padPin.solid, bleedNipple.solid];
  }
}
