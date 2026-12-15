MT CompressionSpring {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A compression spring by its wire, mean diameter, active turns and free length. Its rate, load, solid length and shear stress are worked out for steel spring wire (EN 13906-1) and go to the parts list. Click the two faces it stands between and it is drawn as long as the gap; or give length. A gap shorter than the solid length, or longer than the free length, is refused."; useWhen "Use it for a spring that pushes."; }
  outputs {
    value Solid startSolid source parameters.startSolid optional;
    value Solid endSolid source parameters.endSolid optional;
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
    parameter Real turns domain [2,500] default 8;
    parameter Length free domain [0.00001 m,10 m] default 50 mm;
    parameter Length length domain [0 m,10 m] default 0 m;
    parameter String ends domain ["closed and ground", "closed", "open"] default "closed and ground";
    parameter Solid startSolid optional;
    parameter List<Point> startAt default [];
    parameter Solid endSolid optional;
    parameter List<Point> endAt default [];
    parameter Boolean leftHand default false;
    parameter String material default "Steel";
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation compressionSpring;
  }
}
