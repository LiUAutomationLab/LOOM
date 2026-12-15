MT CableClip {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A clip that a harness runs through: a block on a face with the hole for the bundle. at is the place on the face, diameter the bundle it takes, angle turns it on the face so its hole points along the bundle. name is the node the harness segments use. The bundle runs through it along the hole and follows it when the part it sits on moves; the route check says when the bundle is thicker than the clip."; useWhen "Use it where a harness is held; give it to the parts of Harness. For a supplier's clip put a port of kind cable on its model with PortAt."; }
  outputs {
    output Solid solid;
  }
  parameters {
    parameter Point at required;
    parameter String name required;
    parameter Length diameter domain [0.5 mm,0.3 m] default 10 mm;
    parameter Length wall domain [0.1 mm,0.05 m] default 2 mm;
    parameter Length width domain [0.5 mm,0.2 m] default 10 mm;
    parameter Angle angle default 0 deg;
    parameter String material default "Nylon";
  }
  steps {
    operation cableClip;
  }
}
