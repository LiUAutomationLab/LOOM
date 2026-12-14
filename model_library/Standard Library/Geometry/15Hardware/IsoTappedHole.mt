MT IsoTappedHole {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "A threaded hole (ISO metric, Unified inch or pipe) in the face nearest a point, along that face's normal into the material. The bore is the thread's internal minor diameter (the tap drill); detail modeled also cuts the helical groove out to the major diameter. depth 0 goes through. size, pitch (coarse, fine or a number in mm), tolerance (6H or 6G) and hand work as for a threaded rod. The thread, such as M8x1-6H, is recorded in the part's Holes property, and a through hole in a sheet is carried through its bends in the flat pattern. Inch and pipe threads work too: size 1/4 or #10 (Unified, pitch coarse is UNC and fine is UNF, classes 2A 3A 1A external and 2B 3B 1B internal), G1/4 (BSP parallel, 55 degrees), R1/4 (BSP taper) or NPT1/4 (taper 1:16, drawn as a cosmetic cone). point is flat, 118 or 135: the drill point on the bottom of a blind hole. spot is none, 90 or 120: a spot drill of that point angle first, so the drill does not wander."; useWhen "Use it to cut a single threaded hole in a solid at a specific point, for multiple holes use IsoTappedHoleSeries."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Point at required;
    parameter String size default "M6";
    parameter String pitch default "coarse";
    parameter Length depth domain [0 m,10 m] default 0 m;
    parameter String point domain ["flat", "118", "135"] default "flat";
    parameter String spot domain ["none", "90", "120"] default "none";
    parameter String tolerance domain ["6H", "6G", "2B", "3B", "1B", "A", "std"] default "6H";
    parameter String hand domain ["right", "left"] default "right";
    parameter String detail domain ["cosmetic", "modeled"] default "cosmetic";
  }
  algorithm {
    operation tappedHole;
  }
}
