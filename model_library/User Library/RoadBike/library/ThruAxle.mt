MT ThruAxle {
  // A part of the RoadBike: drawn with the axle centre on the origin and its axis along Y; the head and lever on the left (-Y), the thread on the right.
  descriptor { role Part; version "0.1"; usage Template; }

  naturalLanguage { summary "A 12 mm thru-axle (M12 x 1.5 thread): a turned shaft and head revolved from one section, a 12 mm threaded end, and a folding lever sketched from the side and rounded. length is head face to thread end: about 123 mm for a 100 mm front hub, 165 mm for a 142 mm rear hub."; }

  methodSignature {
    values configuration;
    output Solid solid source algorithm.tightened.solid;
  }

  configuration {
    parameter Length length domain [0.1 m,0.2 m] default 0.123 m;
  }

  algorithm {
    let Length half = inputs.length * 0.5;
    module Geometry.Planes.StandardPlane side;
    side.orientation = "YZ";
    module Geometry.Points.PointXYZ axisA;
    axisA.x = 0 m; axisA.y = -0.2 m; axisA.z = 0 m;
    module Geometry.Points.PointXYZ axisB;
    axisB.x = 0 m; axisB.y = 0.2 m; axisB.z = 0 m;
    module Geometry.Curves.TwoPointLine axis;
    axis.startPoint = axisA.point; axis.endPoint = axisB.point;

    // turned section (u along the axle, v the radius): head 20 mm across and 5 mm thick, 12 mm shaft, 11.8 mm thread core for the last 12 mm
    module Geometry.Sketches.Sketch section;
    section.plane = side.plane;
    section.entities = [
      "point a -66.5mm 0mm", "point b -66.5mm 10mm", "point c -61.5mm 10mm", "point d -61.5mm 6mm",
      "point e 49.5mm 6mm", "point f 49.5mm 5.9mm", "point g 61.5mm 5.9mm", "point h 61.5mm 0mm",
      "line l1 a b", "line l2 b c", "line l3 c d", "line l4 d e", "line l5 e f", "line l6 f g", "line l7 g h", "line l8 h a",
      "dim dx O a #0", "dim dx O b #0", "dim dx O c #1", "dim dx O d #1", "dim dx O e #2", "dim dx O f #2", "dim dx O g #3", "dim dx O h #3",
      "dim dy O a 0mm", "dim dy O h 0mm", "dim dy O b 10mm", "dim dy O c 10mm", "dim dy O d 6mm", "dim dy O e 6mm", "dim dy O f 5.9mm", "dim dy O g 5.9mm"
    ];
    section.dimensions = [0 m - half - 0.005 m, 0 m - half, half - 0.012 m, half];
    module Geometry.Solids.RevolveProfile turned;
    turned.profile = section.profile; turned.axis = axis.line; turned.angle = 360 deg;

    // lever: a 60 mm arm folded flat against the head, sketched on the head's outer face plane
    module Geometry.Planes.StandardPlane front;
    front.orientation = "XZ";
    module Geometry.Sketches.Sketch leverOutline;
    leverOutline.plane = front.plane;
    leverOutline.entities = ["point tip 55mm 0mm", "slot lever O tip 14mm"];
    module Geometry.Solids.ExtrudeClosedProfile leverBlank;
    leverBlank.profile = leverOutline.profile; leverBlank.plane = front.plane;
    leverBlank.startOffset = half + 0.005 m; leverBlank.distance = 0.004 m;
    module Geometry.Operations.FilletEdges lever;
    lever.solid = leverBlank.solid; lever.radius = 0.0015 m;

    module Geometry.Boolean.BooleanUnion joined;
    joined.target = turned.solid; joined.tool = lever.solid;
    module Geometry.Operations.AssignMaterial axle;
    axle.solid = joined.solid; axle.material = "Aluminium 7075";
    module Geometry.Operations.SetProperty tightened;          // the thread into the drive-side dropout: its tightening torque
    tightened.solid = axle.solid; tightened.name = "Torque"; tightened.value = "12 Nm";
  }
}
