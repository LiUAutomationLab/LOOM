MT NewModel {
  // This file's kind (role) and whether it is reusable (Template).
  descriptor { role Part; usage Template; }

  // One plain sentence for the library. Rewrite it for your part.
  naturalLanguage { summary "A new part: one point at the origin. Sketch on a plane, then extrude, cut, fillet."; }

  // What comes out; "source" names the step that makes it.
  methodSignature {
    output Point origin source algorithm.origin.point;
  }

  // Changeable inputs, e.g.  parameter Length width default 60 mm;
  configuration { }

  // Steps, top to bottom. Next: a sketch, then Extrude, Cut or Fillet.
  algorithm {
    module Geometry.Points.PointXYZ origin;
    origin.x = 0 m;
    origin.y = 0 m;
    origin.z = 0 m;
  }
}
