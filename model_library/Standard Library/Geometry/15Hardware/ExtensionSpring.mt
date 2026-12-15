MT ExtensionSpring {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "An extension spring wound close, with a hook at each end. length is the length inside the hooks when pulled; 0 draws it free. Its rate, and the load above the initial tension, are worked out for steel spring wire (EN 13906-2) and go to the parts list."; useWhen "Use it for a spring that pulls."; }
  outputs {
    value Line axis source parameters.axis optional;
    value Solid axisSolid source parameters.axisSolid optional;
    output Solid solid;
    output Real rate;
    output Real load;
    output Length length;
  }
  parameters {
    parameter Length wire domain [0.00001 m,10 m] default 2 mm;
    parameter Length diameter domain [0.00001 m,10 m] default 20 mm;
    parameter Real turns domain [2,500] default 10;
    parameter Length length domain [0 m,10 m] default 0 m;
    parameter Boolean leftHand default false;
    parameter String material default "Steel";
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation extensionSpring;
  }
}
