MT BeltDrive {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A belt or a chain round the wheels you click (at), two or more, in any order: a flat belt, a V belt (SPZ, SPA, SPB, SPC), a toothed belt (T2.5, T5, T10) or a roller chain (05B to 16B). It gives the length, the nearest standard length (ISO 4184; whole teeth or an even number of links for the others) and, for two wheels, the shaft distance that fits it. A belt that is not a standard length is reported with that distance. Toothed belts are drawn without teeth, chains as two rows of side plates."; useWhen "Use it to draw a belt or chain and find its length; GearCoupling with kind belt makes the wheels turn together."; }
  outputs {
    output Solid belt;
    output Length length;
    output Length standardLength;
    output Length distance;
    output Integer count;
  }
  parameters {
    parameter List<Solid> pulleys required;
    parameter List<Point> at required;
    parameter String kind domain ["flat", "SPZ", "SPA", "SPB", "SPC", "T2.5", "T5", "T10", "chain 05B", "chain 06B", "chain 08B", "chain 10B", "chain 12B", "chain 16B"] default "SPZ";
    parameter Length width domain [0 m,2 m] default 0 m;
    parameter Length thickness domain [0 m,0.1 m] default 0 m;
    parameter String material default "";
  }
  steps {
    operation beltDrive;
  }
}
