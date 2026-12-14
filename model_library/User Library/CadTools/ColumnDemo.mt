MT ColumnDemo {
  descriptor { version "0.1"; usage Instance; }
  naturalLanguage { summary "A steel column from the profile library: SHS 80x80x4 picked by name, with a bolted base plate on its foot (four holes) and a cap set inside its top end. Change size to another section (SHS 100x100x5, IPE 160, CHS 88.9x3.2) and the base plate, cap and cut list follow. Weldments > Cut list and Cut plan list the member; the plate and cap are part of its solid. Four gussets (8 mm plate, 80 mm up the column, 35 mm out on the plate) brace the column to its base plate, one on each face; they are their own plates in the cut list."; }
  methodSignature {
    values configuration;
    output Solid column source algorithm.capped.solid;
    output List<Solid> gussets source algorithm.gussets;
  }
  configuration {
    parameter Length height domain [0.2 m,5 m] default 1 m;
    parameter Length plate domain [0.004 m,0.05 m] default 0.012 m;
  }
  algorithm {
    module Geometry.Points.PointXYZ foot;
    foot.x = 0 m;
    foot.y = 0 m;
    foot.z = 0 m;
    module Geometry.Points.PointXYZ head;
    head.x = 0 m;
    head.y = 0 m;
    head.z = inputs.height;
    module Geometry.Curves.TwoPointLine axis; axis.startPoint = foot.point; axis.endPoint = head.point;
    module Geometry.Weldments.FrameMember post;
    post.paths = [axis.line];
    post.index = 0;
    post.size = "SHS 80x80x4";
    module Geometry.Points.PointXYZ onFoot;
    onFoot.x = 0 m;
    onFoot.y = 38 mm;
    onFoot.z = 0 m;
    module Geometry.Weldments.BasePlate shoe;
    shoe.solid = post.solid;
    shoe.at = onFoot.point;
    shoe.thickness = inputs.plate;
    shoe.overhang = 40 mm;
    shoe.holeDiameter = 14 mm;
    module Geometry.Points.PointXYZ onHead;
    onHead.x = 0 m;
    onHead.y = 38 mm;
    onHead.z = inputs.height;
    module Geometry.Weldments.EndCap capped;
    capped.solid = shoe.solid;
    capped.at = onHead.point;
    capped.thickness = 6 mm;
    capped.direction = "internal";
    capped.inset = 10 mm;
    // Gussets: a triangle on each face of the 80 mm tube, from the corner where the face meets the plate's top (z = 0, the face at
    // 40 mm from the axis), 80 mm up the face and 35 mm out along the plate (its overhang is 40 mm). Each is its own plate.
    let List<Solid> gussets = [];
    module Geometry.Points.PointXYZ gxCorner; gxCorner.x = 40 mm; gxCorner.y = 0 m; gxCorner.z = 0 m;
    module Geometry.Points.PointXYZ gxUp; gxUp.x = 40 mm; gxUp.y = 0 m; gxUp.z = 80 mm;
    module Geometry.Points.PointXYZ gxOut; gxOut.x = 75 mm; gxOut.y = 0 m; gxOut.z = 0 m;
    module Geometry.Weldments.Gusset gussetX; gussetX.corner = gxCorner.point; gussetX.alongA = gxUp.point; gussetX.alongB = gxOut.point; gussetX.thickness = 8 mm; gussetX.clip = 6 mm;
    append gussetX.solid to gussets;
    module Geometry.Points.PointXYZ gnxCorner; gnxCorner.x = -40 mm; gnxCorner.y = 0 m; gnxCorner.z = 0 m;
    module Geometry.Points.PointXYZ gnxUp; gnxUp.x = -40 mm; gnxUp.y = 0 m; gnxUp.z = 80 mm;
    module Geometry.Points.PointXYZ gnxOut; gnxOut.x = -75 mm; gnxOut.y = 0 m; gnxOut.z = 0 m;
    module Geometry.Weldments.Gusset gussetNX; gussetNX.corner = gnxCorner.point; gussetNX.alongA = gnxUp.point; gussetNX.alongB = gnxOut.point; gussetNX.thickness = 8 mm; gussetNX.clip = 6 mm;
    append gussetNX.solid to gussets;
    module Geometry.Points.PointXYZ gyCorner; gyCorner.x = 0 m; gyCorner.y = 40 mm; gyCorner.z = 0 m;
    module Geometry.Points.PointXYZ gyUp; gyUp.x = 0 m; gyUp.y = 40 mm; gyUp.z = 80 mm;
    module Geometry.Points.PointXYZ gyOut; gyOut.x = 0 m; gyOut.y = 75 mm; gyOut.z = 0 m;
    module Geometry.Weldments.Gusset gussetY; gussetY.corner = gyCorner.point; gussetY.alongA = gyUp.point; gussetY.alongB = gyOut.point; gussetY.thickness = 8 mm; gussetY.clip = 6 mm;
    append gussetY.solid to gussets;
    module Geometry.Points.PointXYZ gnyCorner; gnyCorner.x = 0 m; gnyCorner.y = -40 mm; gnyCorner.z = 0 m;
    module Geometry.Points.PointXYZ gnyUp; gnyUp.x = 0 m; gnyUp.y = -40 mm; gnyUp.z = 80 mm;
    module Geometry.Points.PointXYZ gnyOut; gnyOut.x = 0 m; gnyOut.y = -75 mm; gnyOut.z = 0 m;
    module Geometry.Weldments.Gusset gussetNY; gussetNY.corner = gnyCorner.point; gussetNY.alongA = gnyUp.point; gussetNY.alongB = gnyOut.point; gussetNY.thickness = 8 mm; gussetNY.clip = 6 mm;
    append gussetNY.solid to gussets;
  }
}
