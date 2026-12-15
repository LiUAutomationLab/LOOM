MT NewModel {
  // What this file is: a part others can use with their own sizes.
  descriptor { role Part; usage Template; }

  // What the part is and what it is for, as the library shows it.
  about { summary "A new part: one point at the origin. Sketch on a plane, then extrude, cut, fillet."; }

  // What this part gives to others; "source" is the step that makes it.
  outputs {
    output Point origin source steps.origin.point;
  }

  // Sizes you can change, such as: parameter Length width default 60 mm;
  parameters { }

  // How it is built, from top to bottom: sketch, extrude, cut, fillet.
  steps {
    module Geometry.Points.PointXYZ origin;
      origin.x = 0 m;
      origin.y = 0 m;
      origin.z = 0 m;
  }
}
