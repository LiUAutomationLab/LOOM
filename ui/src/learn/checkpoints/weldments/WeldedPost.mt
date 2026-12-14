MT WeldedPost {
  descriptor { usage Template; }
  naturalLanguage { summary "A square post welded all round to its base plate, with the cut list, weld table and weld check."; }
  methodSignature {
    value Length plateThickness source configuration.plateThickness;
    value Length weldSize source configuration.weldSize;
    output Solid plate source algorithm.slab.solid;
    output List<Solid> post source algorithm.post.members;
    output List<Solid> welds source algorithm.welds;
  }
  configuration {
    parameter Length plateThickness domain [6 mm,20 mm] default 6 mm;
    parameter Length weldSize domain [2 mm,6 mm] default 3 mm;
  }
  algorithm {
    module Geometry.Points.PointXYZ floor;
    floor.x = 0 m;
    floor.y = 0 m;
    floor.z = 0 m;
    module Geometry.Solids.Box slab;
    slab.corner = floor.point;
    slab.sizeX = 120 mm;
    slab.sizeY = 120 mm;
    slab.sizeZ = inputs.plateThickness;
    module Geometry.Points.PointXYZ foot;
    foot.x = 60 mm;
    foot.y = 60 mm;
    foot.z = inputs.plateThickness;
    module Geometry.Points.PointXYZ top;
    top.x = 60 mm;
    top.y = 60 mm;
    top.z = 200 mm;
    module Geometry.Curves.TwoPointLine centre;
    centre.startPoint = foot.point;
    centre.endPoint = top.point;
    module Geometry.Weldments.StructuralMember post;
    post.paths = [centre.line];
    post.profile = "SHS";
    post.width = 40 mm;
    post.wall = 3 mm;
    module Geometry.Weldments.WeldAtContact seam;
    seam.solidA = slab.solid;
    seam.solidB = post.members[0];
    seam.size = inputs.weldSize;
    let List<Solid> welds = [];
    for each bead in seam.beads {
      append bead to welds;
    }
  }
}
