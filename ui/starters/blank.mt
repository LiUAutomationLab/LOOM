MT NewModel {
  // What this file is: not said yet (a part, an assembly ...).
  descriptor { usage Template; }

  // What it is and what it is for, as the library shows it.
  about { summary "A blank file: one point at the origin. Say what it is, or just start building."; }

  // What this file gives to others; "source" is the step that makes it.
  outputs {
    output Point origin source steps.origin.point;
  }

  // Sizes you can change, such as: parameter Length width default 60 mm;
  parameters { }

  // How it is built, from top to bottom.
  steps {
    module Geometry.Points.PointXYZ origin;
      origin.x = 0 m;
      origin.y = 0 m;
      origin.z = 0 m;
  }
}
