MT WeldedPost {
  descriptor { usage Template; }
  about { summary "A square post stood on a base plate, not yet welded."; }
  outputs {
    value Length plateThickness source parameters.plateThickness;
    output Solid plate source steps.slab.solid;
    output List<Solid> post source steps.post.members;
  }
  parameters {
    parameter Length plateThickness domain [6 mm,20 mm] default 6 mm;
  }
  steps {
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
  }
}
