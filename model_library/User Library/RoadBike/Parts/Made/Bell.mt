MT Bell {
  // A part of the RoadBike: drawn in the Handlebar's frame, moved sideways to its own middle: the bar's centre line on y through the origin, z up the
  // steering axis, x forward.
  descriptor { role Part; version "0.1"; usage Template; }

  about { summary "A small bell on the handlebar's 31.8 mm clamp section, beside the stem: a moulded base (clamp ring, centre post and the sprung striker behind the bell, for the thumb) and a 28 mm brass dome seated on the post, open underneath so it rings. Bodies, in order: base, dome."; }

  outputs {
    output List<Solid> solids source steps.parts;
  }

  parameters { }

  steps {
    let Length rimZ = 0.0225 m;            // the dome's open edge, 2.6 mm above the clamp ring

    // ---- base: clamp ring round the bar, the post the dome sits on, and the striker standing up behind the dome
    module Geometry.Solids.HollowTube ring;
    ring.x1 = 0 m; ring.y1 = -0.006 m; ring.z1 = 0 m;
    ring.x2 = 0 m; ring.y2 = 0.006 m; ring.z2 = 0 m;
    ring.radius = 0.0199 m; ring.wall = 0.004 m;
    module Geometry.Points.PointXYZ postFoot;
    postFoot.x = 0 m; postFoot.y = 0 m; postFoot.z = 0.0175 m;
    module Geometry.Solids.CylinderAt post;
    post.base = postFoot.point; post.direction = "Z"; post.height = 0.0183 m; post.radius = 0.003 m;
    module Geometry.Points.PointXYZ armFoot;
    armFoot.x = -0.0178 m; armFoot.y = 0 m; armFoot.z = 0.003 m;
    module Geometry.Points.PointXYZ armTop;
    armTop.x = -0.0178 m; armTop.y = 0 m; armTop.z = 0.026 m;
    module Geometry.Curves.TwoPointLine armLine;
    armLine.startPoint = armFoot.point; armLine.endPoint = armTop.point;
    module Geometry.Solids.Cylinder arm;
    arm.axis = armLine.line; arm.radius = 0.0015 m;
    module Geometry.Solids.Sphere knob;
    knob.center = armTop.point; knob.radius = 0.0025 m;
    module Geometry.Boolean.BooleanUnion baseMoulded;
    baseMoulded.target = ring.solid; baseMoulded.tool = post.solid; baseMoulded.tools = [arm.solid, knob.solid];

    // ---- dome: half a hollow ball, 1.5 mm thick, with the seat for the post cut into its crown
    module Geometry.Points.PointXYZ domeCentre;
    domeCentre.x = 0 m; domeCentre.y = 0 m; domeCentre.z = rimZ;
    module Geometry.Solids.Sphere outside;
    outside.center = domeCentre.point; outside.radius = 0.014 m;
    module Geometry.Solids.Sphere inside;
    inside.center = domeCentre.point; inside.radius = 0.0125 m;
    module Geometry.Boolean.BooleanDifference shell;
    shell.target = outside.solid; shell.tool = inside.solid; shell.tools = [post.solid];
    module Geometry.Planes.PlaneThroughPointNormal rim;
    rim.point = domeCentre.point; rim.nx = 0; rim.ny = 0; rim.nz = 1;
    module Geometry.Operations.TrimByPlane domeBlank;
    domeBlank.solid = shell.solid; domeBlank.plane = rim.plane; domeBlank.keep = "above";

    module Geometry.Operations.AssignMaterial baseMade;
    baseMade.solid = baseMoulded.solid; baseMade.material = "ABS Plastic"; baseMade.colour = "#1b1c1e";
    module Geometry.Operations.SetProperty base;
    base.solid = baseMade.solid; base.name = "Name"; base.value = "Bell base and striker";
    module Geometry.Operations.AssignMaterial domeMade;
    domeMade.solid = domeBlank.solid; domeMade.material = "Brass";
    module Geometry.Operations.SetProperty dome;
    dome.solid = domeMade.solid; dome.name = "Name"; dome.value = "Bell dome";
    let List<Solid> parts = [base.solid, dome.solid];
  }
}
