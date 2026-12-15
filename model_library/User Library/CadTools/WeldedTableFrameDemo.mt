MT WeldedTableFrameDemo {
  descriptor { version "0.1"; usage Instance; }
  about { summary "A welded table frame from standard stock with StructuralMember: a mitred top rectangle of SHS (its centre line at height), four SHS legs standing square under its corners, and an H stretcher of round tube a third of the way up: a cross rail between the two legs at each end, and a centre rail coped onto them. Each member carries its stock, cut length and end cuts: Weldments > Cut list downloads them grouped and totalled. Change the size, section, wall or brace tube and every member recuts."; }
  outputs {
    output List<Solid> top source steps.top.members;
    output List<Solid> legs source steps.legs.members;
    output List<Solid> brace source steps.brace.members;
  }
  parameters {
    parameter Length length domain [0.2 m,5 m] default 1.2 m;
    parameter Length width domain [0.2 m,5 m] default 0.6 m;
    parameter Length height domain [0.2 m,5 m] default 0.75 m;
    parameter Length section domain [0.02 m,0.2 m] default 0.04 m;
    parameter Length wall domain [0.001 m,0.02 m] default 0.003 m;
    parameter String braceSize domain ["CHS 21.3x2.6", "CHS 26.9x2.6", "CHS 33.7x3.2", "CHS 42.4x3.2"] default "CHS 33.7x3.2";
  }
  steps {
    // Top: a closed rectangle of SHS at height, mitred at its four corners.
    module Geometry.Points.PointXYZ t0;
    t0.x = 0 m; t0.y = 0 m; t0.z = inputs.height;
    module Geometry.Points.PointXYZ t1;
    t1.x = inputs.length; t1.y = 0 m; t1.z = inputs.height;
    module Geometry.Points.PointXYZ t2;
    t2.x = inputs.length; t2.y = inputs.width; t2.z = inputs.height;
    module Geometry.Points.PointXYZ t3;
    t3.x = 0 m; t3.y = inputs.width; t3.z = inputs.height;
    module Geometry.Curves.PolylineSegments rim;
    rim.points = [t0.point, t1.point, t2.point, t3.point];
    rim.closed = true;
    module Geometry.Weldments.StructuralMember top;
    top.paths = rim.lines;
    top.profile = "SHS";
    top.width = inputs.section;
    top.wall = inputs.wall;
    top.corner = "miter";

    // Legs: one under each corner, from the floor to the underside of the top.
    let List<Line> legLines = [];
    for each fx in [0, 1] {
      for each fy in [0, 1] {
        module Geometry.Points.PointXYZ legFoot;
        legFoot.x = fx * inputs.length; legFoot.y = fy * inputs.width; legFoot.z = 0 m;
        module Geometry.Points.PointXYZ legHead;
        legHead.x = fx * inputs.length; legHead.y = fy * inputs.width; legHead.z = inputs.height - inputs.section / 2;
        module Geometry.Curves.TwoPointLine legAxis;
        legAxis.startPoint = legFoot.point; legAxis.endPoint = legHead.point;
        append legAxis.line to legLines;
      }
    }
    module Geometry.Weldments.StructuralMember legs;
    legs.paths = legLines;
    legs.profile = "SHS";
    legs.width = inputs.section;
    legs.wall = inputs.wall;
    legs.corner = "none";

    // H stretcher a third of the way up: a cross rail between the legs at each end (leg face to leg face),
    // and a centre rail from end to end that tees into both cross rails and is coped to them.
    let List<Line> braceLines = [];
    for each fx in [0, 1] {
      module Geometry.Points.PointXYZ crossStart;
      crossStart.x = fx * inputs.length; crossStart.y = inputs.section / 2; crossStart.z = inputs.height / 3;
      module Geometry.Points.PointXYZ crossEnd;
      crossEnd.x = fx * inputs.length; crossEnd.y = inputs.width - inputs.section / 2; crossEnd.z = inputs.height / 3;
      module Geometry.Curves.TwoPointLine crossAxis;
      crossAxis.startPoint = crossStart.point; crossAxis.endPoint = crossEnd.point;
      append crossAxis.line to braceLines;
    }
    module Geometry.Points.PointXYZ centreStart;
    centreStart.x = 0 m; centreStart.y = inputs.width / 2; centreStart.z = inputs.height / 3;
    module Geometry.Points.PointXYZ centreEnd;
    centreEnd.x = inputs.length; centreEnd.y = inputs.width / 2; centreEnd.z = inputs.height / 3;
    module Geometry.Curves.TwoPointLine centreAxis;
    centreAxis.startPoint = centreStart.point; centreAxis.endPoint = centreEnd.point;
    append centreAxis.line to braceLines;
    module Geometry.Weldments.StructuralMember brace;
    brace.paths = braceLines;
    brace.size = inputs.braceSize;
    brace.tee = "cope";
  }
}
