MT ColumnDemo {
  descriptor { version "0.1"; usage Instance; }
  about { summary "A steel column of square hollow section (80 x 80 x 4 mm by default) with a bolted base plate on its foot, a cap set inside its top end, and four gussets bracing it to the plate. Change side or wall and the plate, cap and gussets follow. Weldments > Cut list lists the member and the gussets."; }
  outputs {
    output Solid column source steps.capped.solid;
    output List<Solid> gussets source steps.gussets.solids;
  }
  parameters {
    parameter Length height domain [0.2 m,5 m] default 1 m;
    parameter Length side domain [0.02 m,0.15 m] default 0.08 m;
    parameter Length wall domain [0.002 m,0.01 m] default 0.004 m;
    parameter Length plate domain [0.004 m,0.05 m] default 0.012 m;
  }
  steps {
    check inputs.wall * 4 < inputs.side;

    // The column: one SHS member along the vertical axis.
    module Geometry.Points.PointXYZ foot;
    foot.x = 0 m;
    foot.y = 0 m;
    foot.z = 0 m;
    module Geometry.Points.PointXYZ head;
    head.x = 0 m;
    head.y = 0 m;
    head.z = inputs.height;
    module Geometry.Curves.TwoPointLine axis;
    axis.startPoint = foot.point;
    axis.endPoint = head.point;
    module Geometry.Weldments.FrameMember post;
    post.paths = [axis.line];
    post.index = 0;
    post.profile = "SHS";
    post.width = inputs.side;
    post.height = inputs.side;
    post.wall = inputs.wall;

    // Base plate on the foot and a cap inside the head, each found by a point in the tube wall at that end.
    module Geometry.Points.PointXYZ onFoot;
    onFoot.x = 0 m;
    onFoot.y = inputs.side / 2 - inputs.wall / 2;
    onFoot.z = 0 m;
    module Geometry.Weldments.BasePlate shoe;
    shoe.solid = post.solid;
    shoe.at = onFoot.point;
    shoe.thickness = inputs.plate;
    shoe.overhang = 40 mm;
    shoe.holeDiameter = 14 mm;
    module Geometry.Points.PointXYZ onHead;
    onHead.x = 0 m;
    onHead.y = inputs.side / 2 - inputs.wall / 2;
    onHead.z = inputs.height;
    module Geometry.Weldments.EndCap capped;
    capped.solid = shoe.solid;
    capped.at = onHead.point;
    capped.thickness = 6 mm;
    capped.direction = "internal";
    capped.inset = 10 mm;

    // Gussets: one triangle on the +X face, from the corner where the face meets the plate top (z = 0),
    // one section width up the face and out across the plate to 5 mm short of its edge (overhang 40 mm),
    // then patterned round the column axis onto all four faces.
    module Geometry.Points.PointXYZ gussetCorner;
    gussetCorner.x = inputs.side / 2;
    gussetCorner.y = 0 m;
    gussetCorner.z = 0 m;
    module Geometry.Points.PointXYZ gussetUp;
    gussetUp.x = inputs.side / 2;
    gussetUp.y = 0 m;
    gussetUp.z = inputs.side;
    module Geometry.Points.PointXYZ gussetOut;
    gussetOut.x = inputs.side / 2 + 35 mm;
    gussetOut.y = 0 m;
    gussetOut.z = 0 m;
    module Geometry.Weldments.Gusset gusset;
    gusset.corner = gussetCorner.point;
    gusset.alongA = gussetUp.point;
    gusset.alongB = gussetOut.point;
    gusset.thickness = 8 mm;
    gusset.clip = 6 mm;
    module Geometry.Operations.CircularPattern gussets;
    gussets.solid = gusset.solid;
    gussets.axis = axis.line;
    gussets.count = 4;
  }
}
