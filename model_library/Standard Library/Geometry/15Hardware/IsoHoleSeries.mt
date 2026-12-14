MT IsoHoleSeries {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "The same standard hole at every point of at, in one module: a bolt circle, a row of mounting holes or a grid, instead of one Hole wizard line per hole. kind is simple (clearance), counterbore, countersink or tapped; size, fit, depth and diameter work as in Hole wizard. Each point names the face nearest it, so the points can sit on different faces. The holes are listed in the part's Holes property. fit may be a reamed fit such as H7; point is flat, 118 or 135 for the drill point of a blind hole. spot is none, 90 or 120: a spot drill of that point angle first, so the drill does not wander. plated is no or yes: a plated hole goes in its own Excellon file (_PTH). slotLength, when not 0, makes a slot of the hole width and that length end to end (kind simple), running slotAngle from the face's X direction; the Excellon file routes it with G85. head, headGap, cboreDiameter, cboreDepth, csinkDiameter and csinkAngle size the counterbore or countersink as in Hole wizard. upToAt (a pick on a flat face) drills every hole until it reaches that face. easeOut standard or short drills blind tapped holes past the thread by its runout (2.5 or 1.25 pitches). For a hole at every point of a sketch, give at the points of Sketch points. Sizes run M1.6 to M64 and 1/4 to 3/4 inch (the hole_sizes spec pack); kind counterdrill is a counterbore made by a bigger drill. nearSink and farSink, when not 0, are 90 degree countersinks at the top and where a through hole comes out. edgeAt (clicks on two straight edges of the face) and edgeDistances (two per hole, in the order of at, or two for the first hole only) place each hole exactly those distances in from the two edges, on the face under its click. pipeThread (a name of the pipe_threads spec pack: NPT, R for BSPT taper, G for BSPP parallel, 1/16 to 2 inch), when given, makes a tapped pipe-thread hole: its tap drill, reamed to the 1:16 taper over the thread length for NPT and R, the thread named in the Holes property; size is then not used."; useWhen "Use it to place the same standard hole at multiple points, like a bolt circle or grid, instead of one Hole wizard line per hole."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value List<Point> at source configuration.at;
    value String size source configuration.size;
    value String kind source configuration.kind;
    value String fit source configuration.fit;
    value Length depth source configuration.depth;
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter String size domain specNames("hole_sizes") default "M6";
    parameter String kind domain ["simple", "counterbore", "countersink", "tapped", "counterdrill"] default "simple";
    parameter String fit domain specNames("hole_fits") default "normal";
    parameter String point domain ["flat", "118", "135"] default "flat";
    parameter String spot domain ["none", "90", "120"] default "none";
    parameter String plated domain ["no", "yes"] default "no";
    parameter Length slotLength domain [0 m,1 m] default 0 m;
    parameter Angle slotAngle domain [0 deg,180 deg] default 0 deg;
    parameter Length depth domain [0 m,10 m] default 0 m;
    parameter Length diameter domain [0 m,0.2 m] default 0 m;
    parameter String head domain ["socket", "button", "low head", "hex"] default "socket";
    parameter Length headGap domain [0 m,0.1 m] default 0 m;
    parameter Length cboreDiameter domain [0 m,0.5 m] default 0 m;
    parameter Length cboreDepth domain [0 m,0.5 m] default 0 m;
    parameter Length csinkDiameter domain [0 m,0.5 m] default 0 m;
    parameter Angle csinkAngle domain [0 deg,179 deg] default 0 deg;
    parameter List<Point> upToAt default [];
    parameter String easeOut domain ["none", "standard", "short"] default "none";
    parameter Length nearSink domain [0 m,0.5 m] default 0 m;
    parameter Length farSink domain [0 m,0.5 m] default 0 m;
    parameter List<Point> edgeAt default [];
    parameter List<Length> edgeDistances default [];
    parameter String pipeThread domain specNames("pipe_threads", "optional") default "";
  }
  algorithm {
    operation holeSeries;
  }
}
