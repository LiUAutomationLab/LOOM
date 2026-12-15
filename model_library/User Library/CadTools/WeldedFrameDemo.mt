MT WeldedFrameDemo {
  descriptor { version "0.1"; usage Instance; }
  about { summary "A welded rectangular frame fused into one body: four posts of square tube standing at the corners of length x width, carrying a top ring of four rails at full height. The two long rails run the full outside length over the posts; the two short rails butt between them; the posts stop under the rails. Every tube is a square tube, section wide with walls wall thick (wall 0 makes solid bars). For separate members with mitres and a cut list, see WeldedTableFrameDemo."; }
  outputs {
    output Solid solid source steps.frame.solid;
  }
  parameters {
    parameter Length length domain [0.2 m,5 m] default 1.2 m;
    parameter Length width domain [0.2 m,5 m] default 0.6 m;
    parameter Length height domain [0.2 m,5 m] default 0.8 m;
    parameter Length section domain [0.01 m,0.2 m] default 0.04 m;
    parameter Length wall domain [0 m,0.05 m] default 0.003 m;
    parameter String material default "Steel";
  }
  steps {
    check inputs.wall * 2 < inputs.section;

    // Posts: one at each corner, from the floor to the underside of the rails.
    let List<Solid> posts = [];
    for each fx in [0, 1] {
      for each fy in [0, 1] {
        module Geometry.Points.PointXYZ postFoot;
        postFoot.x = fx * inputs.length; postFoot.y = fy * inputs.width; postFoot.z = 0 m;
        module Geometry.Points.PointXYZ postHead;
        postHead.x = fx * inputs.length; postHead.y = fy * inputs.width; postHead.z = inputs.height - inputs.section;
        module Geometry.Curves.TwoPointLine postAxis;
        postAxis.startPoint = postFoot.point; postAxis.endPoint = postHead.point;
        module Geometry.Solids.RectBeam post;
        post.axis = postAxis.line;
        post.width = inputs.section; post.height = inputs.section; post.wall = inputs.wall;
        append post.solid to posts;
      }
    }

    // Long rails along length, at the front and back, over the full outside length of the frame.
    let List<Solid> rails = [];
    for each fy in [0, 1] {
      module Geometry.Points.PointXYZ longStart;
      longStart.x = 0 m - inputs.section / 2; longStart.y = fy * inputs.width; longStart.z = inputs.height - inputs.section / 2;
      module Geometry.Points.PointXYZ longEnd;
      longEnd.x = inputs.length + inputs.section / 2; longEnd.y = fy * inputs.width; longEnd.z = inputs.height - inputs.section / 2;
      module Geometry.Curves.TwoPointLine longAxis;
      longAxis.startPoint = longStart.point; longAxis.endPoint = longEnd.point;
      module Geometry.Solids.RectBeam longRail;
      longRail.axis = longAxis.line;
      longRail.width = inputs.section; longRail.height = inputs.section; longRail.wall = inputs.wall;
      append longRail.solid to rails;
    }

    // Short rails along width, at each end, butting between the long rails.
    for each fx in [0, 1] {
      module Geometry.Points.PointXYZ shortStart;
      shortStart.x = fx * inputs.length; shortStart.y = inputs.section / 2; shortStart.z = inputs.height - inputs.section / 2;
      module Geometry.Points.PointXYZ shortEnd;
      shortEnd.x = fx * inputs.length; shortEnd.y = inputs.width - inputs.section / 2; shortEnd.z = inputs.height - inputs.section / 2;
      module Geometry.Curves.TwoPointLine shortAxis;
      shortAxis.startPoint = shortStart.point; shortAxis.endPoint = shortEnd.point;
      module Geometry.Solids.RectBeam shortRail;
      shortRail.axis = shortAxis.line;
      shortRail.width = inputs.section; shortRail.height = inputs.section; shortRail.wall = inputs.wall;
      append shortRail.solid to rails;
    }

    // Weld: fuse posts and rails into one body and give it its material.
    module Geometry.Boolean.BooleanUnion welded;
    welded.target = rails[0];
    welded.tool = rails[1];
    welded.tools = [rails[2], rails[3], posts[0], posts[1], posts[2], posts[3]];
    module Geometry.Operations.AssignMaterial frame;
    frame.solid = welded.solid; frame.material = inputs.material;
  }
}
