MT IsoTappedHoleSeries {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The same ISO threaded hole at every point of at, in one module. size, pitch (coarse, fine or a number in mm), depth (0 is through), tolerance (6H or 6G), hand and detail (cosmetic or modeled) work as in Tapped hole. Modeled threads in many holes are slow to build: use cosmetic for layout and modeled for the final model. point is flat, 118 or 135: the drill point on the bottom of a blind hole. spot is none, 90 or 120: a spot drill of that point angle first, so the drill does not wander."; useWhen "Use it to cut the same ISO threaded hole at multiple points in one solid, for a single hole use IsoTappedHole."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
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
    operation tappedHoleSeries;
  }
}
