MT NewModel {
  // What this file is: planes and sketches that other parts stand on.
  descriptor { role Part; usage Template; skeleton true; }

  // What the skeleton is and what it is for, as the library shows it.
  about { summary "A new skeleton: one layout sketch. Other parts are placed on its points and lines, or read them."; }

  // What an assembly and its parts can use. To add a plane, an axis,
  // a point or a sketch, right-click it and choose Use in other parts.
  outputs {
    output Plane layout source steps.layout.plane;
  }

  // Sizes you can change, such as: parameter Length width default 60 mm;
  parameters { }

  // The planes and the sketches, from top to bottom.
  steps {
    module Geometry.Planes.StandardPlane base;
      base.orientation = "XY";
    module Geometry.Sketches.Sketch layout;
      layout.plane = base.plane;
      layout.entities = ["point origin 0 0 fixed"];
  }
}
