MT KeyJoint {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Put a parallel key between a shaft and the hub on it: click the round face of the shaft on the side where the key goes. The key (DIN 6885-1) is looked up from the shaft diameter; the shaft gets a slot with round ends, the hub a slot through its bore, and the key comes out as a part of its own. length 0 takes the longest standard key that fits the hub. Shaft and hub come back changed."; useWhen "Use it to lock a gear, pulley or coupling to a shaft so they turn together."; }
  outputs {
    output Solid shaft;
    output Solid hub;
    output Solid key;
  }
  parameters {
    parameter Solid shaft required;
    parameter Solid hub required;
    parameter List<Point> at required;
    parameter Length length domain [0 m,1 m] default 0 m;
    parameter String material default "Steel";
  }
  steps {
    operation keyJoint;
  }
}
