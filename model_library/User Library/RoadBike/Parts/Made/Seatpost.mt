MT Seatpost {
  // A part of the RoadBike: drawn on its own axis along Z, the origin where it leaves the seat tube, x forward. On the bike it leans back
  // with the seat tube (seatAngle from level), so its head is drawn leaning forward by the same amount: the saddle rails then lie level.
  descriptor { role Part; version "0.2"; usage Template; }

  about { summary "A 27.2 mm in-line seatpost with a two-bolt head: a hollow post running insertion deep into the seat tube, a solid head and neck, a lower cradle the saddle rails lie on, an upper clamp plate over them, and two M5 bolts (one ahead of the post, one behind) through real holes that pull the plate down; tightening one and loosening the other sets the saddle's tilt. The cradle's top is level on the bike and carries the rails at z = exposed + 24 mm up the post (4.8 mm more, measured upright). Bodies, in order: post with head and cradle, clamp plate, front bolt, rear bolt."; }

  outputs {
    output List<Solid> solids source steps.bodies;
  }

  parameters {
    parameter Length exposed domain [0.08 m,0.3 m] default 0.16 m;
    parameter Length insertion domain [0.08 m,0.2 m] default 0.12 m;
    parameter Angle seatAngle domain [70 deg,76 deg] default 73.5 deg;
  }

  steps {
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    // level (h) and upright (u) on the bike, in the post's own directions: the post leans back 90 deg - seatAngle
    let Real hx = sin(inputs.seatAngle);
    let Real hz = 0 - cos(inputs.seatAngle);
    let Real ux = cos(inputs.seatAngle);
    let Real uz = sin(inputs.seatAngle);
    // the clamp point: under the rails, on the post's axis line carried 4.8 mm upright
    let Length px = 0.0048 m * ux;
    let Length pz = inputs.exposed + 0.024 m + 0.0048 m * uz;

    // ---- post: the hollow tube, a solid head on its top and a 14 mm neck up into the cradle
    module Geometry.Solids.HollowTube tube;
    tube.x1 = 0 m; tube.y1 = 0 m; tube.z1 = 0 m - inputs.insertion;
    tube.x2 = 0 m; tube.y2 = 0 m; tube.z2 = inputs.exposed;
    tube.radius = 0.0136 m; tube.wall = 0.0016 m;
    module Geometry.Points.PointXYZ headBase;
    headBase.x = 0 m; headBase.y = 0 m; headBase.z = inputs.exposed - 0.004 m;
    module Geometry.Solids.CylinderAt head;
    head.base = headBase.point; head.direction = "Z"; head.height = 0.014 m; head.radius = 0.0136 m;
    module Geometry.Solids.CylinderAt neck;
    neck.base = headBase.point; neck.direction = "Z"; neck.height = 0.026 m; neck.radius = 0.007 m;

    // ---- cradle: 36 mm long, 9 mm deep, 54 mm wide, its top level under the rails; the plate: 34 mm long, 4 mm thick, on top of them
    let List<Real> alongSign = [-1, 1, 1, -1];
    let List<Real> upSign = [-1, -1, 1, 1];
    let List<Length> cradleDims = [];
    let List<Length> plateDims = [];
    for each k in range(4) {
      append px + alongSign[k] * 0.018 m * hx + (upSign[k] * 0.0045 m - 0.0045 m) * ux to cradleDims;
      append pz + alongSign[k] * 0.018 m * hz + (upSign[k] * 0.0045 m - 0.0045 m) * uz to cradleDims;
      append px + alongSign[k] * 0.017 m * hx + (upSign[k] * 0.002 m + 0.009 m) * ux to plateDims;
      append pz + alongSign[k] * 0.017 m * hz + (upSign[k] * 0.002 m + 0.009 m) * uz to plateDims;
    }
    module Geometry.Sketches.Sketch cradleOutline;
    cradleOutline.plane = front.plane;
    cradleOutline.entities = [
      "point a -16mm 174mm", "point b 19mm 164mm", "point c 21mm 173mm", "point d -13mm 183mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d a",
      "dim dx O a #0", "dim dy O a #1", "dim dx O b #2", "dim dy O b #3", "dim dx O c #4", "dim dy O c #5", "dim dx O d #6", "dim dy O d #7"
    ];
    cradleOutline.dimensions = cradleDims;
    module Geometry.Solids.ExtrudeClosedProfile cradleBlank;
    cradleBlank.profile = cradleOutline.profile; cradleBlank.plane = front.plane;
    cradleBlank.startOffset = -0.027 m; cradleBlank.distance = 0.054 m;
    module Geometry.Operations.FilletEdges cradle;
    cradle.solid = cradleBlank.solid; cradle.radius = 0.002 m;
    module Geometry.Sketches.Sketch plateOutline;
    plateOutline.plane = front.plane;
    plateOutline.entities = [
      "point a -13mm 187mm", "point b 20mm 177mm", "point c 21mm 181mm", "point d -12mm 191mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d a",
      "dim dx O a #0", "dim dy O a #1", "dim dx O b #2", "dim dy O b #3", "dim dx O c #4", "dim dy O c #5", "dim dx O d #6", "dim dy O d #7"
    ];
    plateOutline.dimensions = plateDims;
    module Geometry.Solids.ExtrudeClosedProfile plateBlank;
    plateBlank.profile = plateOutline.profile; plateBlank.plane = front.plane;
    plateBlank.startOffset = -0.027 m; plateBlank.distance = 0.054 m;
    module Geometry.Operations.FilletEdges plateRounded;
    plateRounded.solid = plateBlank.solid; plateRounded.radius = 0.0015 m;

    // ---- the two bolts, 13 mm ahead of and behind the clamp point, upright on the bike: a 5 mm shank from under the cradle to the
    //      plate's top, an 8.5 mm head under the cradle; 5.3 mm holes through the cradle and the plate
    let List<Solid> boltHoles = [];
    let List<Solid> bolts = [];
    for each s in [1, -1] {
      module Geometry.Points.PointXYZ under;
      under.x = px + s * 0.013 m * hx - 0.0125 m * ux; under.y = 0 m; under.z = pz + s * 0.013 m * hz - 0.0125 m * uz;
      module Geometry.Solids.CylinderAt hole;
      hole.base = under.point; hole.direction = "vector"; hole.dx = ux; hole.dy = 0; hole.dz = uz; hole.height = 0.026 m; hole.radius = 0.00265 m;
      append hole.solid to boltHoles;
      module Geometry.Solids.CylinderAt shank;
      shank.base = under.point; shank.direction = "vector"; shank.dx = ux; shank.dy = 0; shank.dz = uz; shank.height = 0.0235 m; shank.radius = 0.0025 m;
      module Geometry.Solids.CylinderAt boltHead;
      boltHead.base = under.point; boltHead.direction = "vector"; boltHead.dx = ux; boltHead.dy = 0; boltHead.dz = uz; boltHead.height = 0.0035 m; boltHead.radius = 0.00425 m;
      module Geometry.Boolean.BooleanUnion boltJoined;
      boltJoined.target = shank.solid; boltJoined.tool = boltHead.solid;
      module Geometry.Operations.AssignMaterial boltSteel;
      boltSteel.solid = boltJoined.solid; boltSteel.material = "Stainless Steel 304";
      module Geometry.Operations.SetProperty bolt;
      bolt.solid = boltSteel.solid; bolt.name = "Name"; bolt.value = if s > 0 then "Saddle clamp bolt M5, front" else "Saddle clamp bolt M5, rear";
      append bolt.solid to bolts;
    }

    module Geometry.Boolean.BooleanUnion postJoined;
    postJoined.target = tube.solid; postJoined.tool = head.solid; postJoined.tools = [neck.solid, cradle.solid];
    module Geometry.Boolean.BooleanDifference postDrilled;
    postDrilled.target = postJoined.solid; postDrilled.tool = boltHoles[0]; postDrilled.tools = boltHoles;
    module Geometry.Operations.AssignMaterial postAl;
    postAl.solid = postDrilled.solid; postAl.material = "Aluminium 6061"; postAl.colour = "#26272a"; postAl.finish = "anodised";
    module Geometry.Operations.SetProperty post;
    post.solid = postAl.solid; post.name = "Name"; post.value = "Seatpost 27.2 mm";
    module Geometry.Boolean.BooleanDifference plateDrilled;
    plateDrilled.target = plateRounded.solid; plateDrilled.tool = boltHoles[0]; plateDrilled.tools = boltHoles;
    module Geometry.Operations.AssignMaterial plateAl;
    plateAl.solid = plateDrilled.solid; plateAl.material = "Aluminium 6061"; plateAl.colour = "#26272a"; plateAl.finish = "anodised";
    module Geometry.Operations.SetProperty plate;
    plate.solid = plateAl.solid; plate.name = "Name"; plate.value = "Saddle clamp plate";

    let List<Solid> bodies = [post.solid, plate.solid, bolts[0], bolts[1]];
  }
}
