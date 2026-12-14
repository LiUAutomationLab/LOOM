MT Boss {
  descriptor { version "0.2"; usage Template; }
  naturalLanguage { summary "A screw boss: a round post standing up (+Z) from a flat face with a blind hole down its middle, for a self-tapping screw or a heat-set insert. x, y, z is the centre of the post where it meets the face. The post is joined to the part (it starts 1% of its height inside, so no coplanar faces remain) and the hole starts at the top of the post and goes holeDepth down; keep holeDepth no deeper than the height plus the wall below. draft leans the outside of the post inward by that angle so it leaves the mould (the diameter is at the foot); rootFillet rounds the edge where the post meets the face; ribs adds that many support ribs (gussets) round the post, ribThickness thick, reaching ribLength out from the post and ribHeight up it (sloping down to the face), the first along +X. Place several with Linear pattern or one Boss per point. at (a pick on any face of the solid) stands the boss on that face at the pick, along its outward normal, instead of on a +Z face at x, y, z (spin turns it, and its ribs, about the normal). useRule true takes the draft (at least the rule's least draft) and the rib thickness (the rule's rib ratio times its typical wall) from the part's plastic rule (Assign plastic rule; default otherwise)."; useWhen "Add a round post with a blind hole to a flat face for a self-tapping screw or heat-set insert."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value Length x source configuration.x;
    value Length y source configuration.y;
    value Length z source configuration.z;
    values configuration;
    output Solid solid source algorithm.placed.solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Length x default 0 m; parameter Length y default 0 m; parameter Length z default 0 m;
    parameter Length diameter domain [0.0001 m,10 m] default 6 mm;
    parameter Length height domain [0.0001 m,10 m] default 8 mm;
    parameter Length holeDiameter domain [0.0001 m,10 m] default 2.5 mm;
    parameter Length holeDepth domain [0.0001 m,10 m] default 6 mm;
    parameter Angle draft domain [0 deg,30 deg] default 0 deg;
    parameter Length rootFillet domain [0 m,0.1 m] default 0 m;
    parameter Integer ribs domain [0,12] default 0;
    parameter Length ribThickness domain [0.0001 m,1 m] default 1 mm;
    parameter Length ribLength domain [0.0001 m,1 m] default 4 mm;
    parameter Length ribHeight domain [0.0001 m,10 m] default 6 mm;
    parameter List<Point> at default [];
    parameter Angle spin domain [-360 deg,360 deg] default 0 deg;
    parameter Boolean useRule default false;
  }
  algorithm {
    module Geometry.Operations.FaceFrame local;
    local.solid = inputs.solid;
    local.at = inputs.at;
    local.x = inputs.x;
    local.y = inputs.y;
    local.z = inputs.z;
    local.spin = inputs.spin;
    local.inverse = true;
    module Geometry.Operations.PlasticDefaults rule;
    rule.solid = inputs.solid;
    rule.use = inputs.useRule;
    rule.draft = inputs.draft;
    rule.ribThickness = inputs.ribThickness;
    module Geometry.Points.PointXYZ foot; module Geometry.Points.PointXYZ head;
    foot.x = inputs.x; foot.y = inputs.y; foot.z = inputs.z - inputs.height * 0.01;
    head.x = inputs.x; head.y = inputs.y; head.z = inputs.z + inputs.height;
    module Geometry.Curves.TwoPointLine postAxis;
    postAxis.startPoint = foot.point; postAxis.endPoint = head.point;
    let List<Solid> pieces = [];
    if rule.draft > 0 deg {
      module Geometry.Solids.Cone post;
      post.axis = postAxis.line;
      post.radiusStart = inputs.diameter / 2 + inputs.height * 0.01 * (sin(rule.draft) / cos(rule.draft));
      post.radiusEnd = inputs.diameter / 2 - inputs.height * (sin(rule.draft) / cos(rule.draft));
      append post.solid to pieces;
    } else {
      module Geometry.Solids.Cylinder post;
      post.axis = postAxis.line; post.radius = inputs.diameter / 2;
      append post.solid to pieces;
    }
    let List<Solid> ribSolids = [];
    for each i in range(inputs.ribs) {
      module Geometry.Points.PointXYZ ribCorner;
      ribCorner.x = inputs.x + inputs.diameter * 0.45 - inputs.height * (sin(rule.draft) / cos(rule.draft));
      ribCorner.y = inputs.y - rule.ribThickness / 2;
      ribCorner.z = inputs.z - inputs.height * 0.01;
      module Geometry.Solids.Wedge rib;
      rib.corner = ribCorner.point;
      rib.sizeX = inputs.ribLength + inputs.diameter * 0.05 + inputs.height * (sin(rule.draft) / cos(rule.draft));
      rib.sizeY = rule.ribThickness;
      rib.sizeZ = inputs.ribHeight + inputs.height * 0.01; rib.topLength = 0.0001 m; rib.topOffset = 0 m;
      module Geometry.Operations.RotateSolid turned;
      turned.solid = rib.solid; turned.axis = postAxis.line; turned.angle = i * 360 deg / inputs.ribs;
      append turned.solid to ribSolids;
    }
    module Geometry.Boolean.BooleanUnion joined;
    joined.target = local.solid; joined.tool = pieces[0]; joined.tools = ribSolids;
    let List<Solid> rounded = [];
    if inputs.rootFillet > 0 m and inputs.ribs == 0 {
      module Geometry.Points.PointXYZ rootAt;
      rootAt.x = inputs.x + inputs.diameter / 2; rootAt.y = inputs.y; rootAt.z = inputs.z;
      module Geometry.Operations.FilletEdges root;
      root.solid = joined.solid;
      root.radius = inputs.rootFillet;
      root.selector = "all";
      root.at = [rootAt.point];
      append root.solid to rounded;
    } else {
      append joined.solid to rounded;
    }
    module Geometry.Points.PointXYZ mouth; module Geometry.Points.PointXYZ bottom;
    mouth.x = inputs.x; mouth.y = inputs.y; mouth.z = inputs.z + inputs.height * 1.01;
    bottom.x = inputs.x; bottom.y = inputs.y; bottom.z = inputs.z + inputs.height - inputs.holeDepth;
    module Geometry.Curves.TwoPointLine holeAxis;
    holeAxis.startPoint = mouth.point; holeAxis.endPoint = bottom.point;
    module Geometry.Solids.Cylinder bore;
    bore.axis = holeAxis.line; bore.radius = inputs.holeDiameter / 2;
    module Geometry.Boolean.BooleanDifference drill;
    drill.target = rounded[0]; drill.tool = bore.solid;
    module Geometry.Operations.FaceFrame placed;
    placed.solid = drill.solid;
    placed.part = inputs.solid;
    placed.at = inputs.at;
    placed.x = inputs.x;
    placed.y = inputs.y;
    placed.z = inputs.z;
    placed.spin = inputs.spin;
  }
}
