MT DiscSpring {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A stack of disc springs of DIN 2093 (series A stiff, B softer) on an axis line. parallel discs lie in each other and add their force; series packs stand against each other and add their travel. It is drawn at the height left after travel, and gives the force (DIN 2092) and the height. Over 75 % of the travel is reported."; useWhen "Use it for a high force over a short travel, such as a preloaded bolt; take CompressionSpring for a long travel."; }
  outputs {
    value Line axis source parameters.axis optional;
    value Solid axisSolid source parameters.axisSolid optional;
    output List<Solid> discs;
    output Real load;
    output Length length;
    output Integer count;
  }
  parameters {
    parameter String type domain ["A", "B"] default "A";
    parameter Length diameter domain [0.001 m,1 m] default 50 mm;
    parameter Integer parallel domain [1,4] default 1;
    parameter Integer series domain [1,40] default 1;
    parameter Length travel domain [0 m,1 m] default 0 m;
    parameter String material default "Steel";
    parameter Line axis optional;
    parameter Solid axisSolid optional;
    parameter List<Point> axisAt default [];
  }
  steps {
    operation discSpring;
  }
}
