MT Connector {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A connector with named pins that a harness ends on. at is where it sits, a point on a face: the wires leave square to that face. With no solid it makes a plain housing block of pins in rows at a pitch; with solid it puts the pins on a part that is there already, such as a supplier's STEP model. name is the node the harness segments and wires use. pinNames are 1, 2, 3 and on when left empty, pin 1 at the left of the top row. breakout is how far from the pins the bundle starts: the wires fan out over it. The pins, the housing name and the part number go to the wire list, the harness bill, KBL and VEC."; useWhen "Use it for every end of a harness that has pins; give it to the parts of Harness."; }
  outputs {
    value Solid solid source parameters.solid optional;
    output Solid solid;
  }
  parameters {
    parameter Point at required;
    parameter Solid solid optional;
    parameter String name required;
    parameter Integer pins domain [0,500] default 8;
    parameter Integer rows domain [1,50] default 2;
    parameter List<String> pinNames default [];
    parameter Length pitch domain [0.1 mm,0.1 m] default 2.54 mm;
    parameter Length depth domain [0.1 mm,0.5 m] default 12 mm;
    parameter Length breakout domain [0 m,0.5 m] default 15 mm;
    parameter Angle angle default 0 deg;
    parameter String housing default "";
    parameter String partNumber default "";
    parameter String material default "Nylon";
  }
  steps {
    operation connectorPart;
  }
}
