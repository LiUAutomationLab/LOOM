MT TabAndSlot {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Tab and slot, as the sheet-metal tab and slot of other CAD programs: two parts that meet, the end face of tabPart resting on a face of slotPart, get count tabs on tabPart that pass through matching slots cut in slotPart, so they locate each other for welding or a slotted assembly. The tabs are width wide, spaced evenly along the joint's long side, as thick as the joint face is narrow, and as long as slotPart is thick there (or length when above 0); the slots are the tabs grown by clearance. Each part keeps its material and stays the sheet-metal part it was: its flat pattern has the tabs or the slots. corners round or chamfer (cornerSize) leads the tabs in, and slotRelief puts a round hole at each corner of a slot. Works for any two parts that meet face to face that way, not only sheet metal."; useWhen "Use it to make a welded or slotted sheet-metal assembly self-locating: a wall standing on a base plate, a rib in a panel, two flanges that key together."; }
  outputs {
    output Solid tabPart;
    output Solid slotPart;
  }
  parameters {
    parameter Solid tabPart required;
    parameter Solid slotPart required;
    parameter Integer count domain [1,200] default 2;
    parameter Length width domain [0.000001 m,1 m] default 10 mm;
    parameter Length length domain [0 m,1 m] default 0 m;
    parameter Length clearance domain [0 m,0.01 m] default 0.2 mm;
    parameter Length pitch domain [0 m,10 m] default 0 m;
    parameter Length endDistance domain [0 m,10 m] default 0 m;
    parameter List<Integer> skip default [];
    parameter Boolean otherEnd default false;
    parameter String corners domain ["sharp", "round", "chamfer"] default "sharp";
    parameter Length cornerSize domain [0 m,0.1 m] default 0 m;
    parameter Length slotRelief domain [0 m,0.05 m] default 0 m;
  }
  steps {
    operation tabAndSlot;
  }
}
