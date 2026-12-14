MT ContactWeldBead {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "One weld bead along the line where two bodies touch, with a size and process; found by the kernel from their contact."; useWhen "Use it to add a weld bead where two solids touch, when you have the bodies but not the specific faces."; }
  methodSignature {
    values configuration;
    output Solid solid;
    output Integer count;
  }
  configuration {
    parameter Solid solidA required;
    parameter Solid solidB required;
    parameter Length size domain [0.0005 m,0.05 m] default 0.004 m;
    parameter Integer index domain [0,1000] default 0;
    parameter List<Solid> avoid default [];
    parameter String process domain ["MAG", "MIG", "TIG", "MMA", "Laser"] default "MAG";
    parameter String material default "Steel";
    parameter String colour default "";
  }
  algorithm {
    operation weldAtContact;
  }
}
