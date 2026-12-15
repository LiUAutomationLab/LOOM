MT BondLayer {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The layer of glue, braze, solder or sealant in a joint: click the two faces it lies between. They must stand apart by its thickness: two flat faces that look at each other, or a round part in its bore. The layer fills the area they share and is a part of its own with its gap, area and mass; the weld table lists it and a drawing marks it as a surface joint. A gap outside the usual range for that joint is told."; useWhen "Use it where parts are glued, brazed, soldered or sealed over a face."; }
  outputs {
    output Solid solid;
    output Area area;
  }
  parameters {
    parameter Solid solid required;
    parameter Point faceA required;
    parameter Solid other required;
    parameter Point faceB required;
    parameter String kind domain ["adhesive", "brazing", "soldering", "sealant"] default "adhesive";
    parameter String product default "";
    parameter Real density domain [0,25000] default 0;
    parameter String colour default "";
  }
  steps {
    operation bondLayer;
  }
}
