MT HoleWizard {
  descriptor { version "0.2"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native hole wizard: a metric hole in the flat face nearest the point at, along that face's normal into the material (put the point on the face; it need not be exact). size (M1.6 to M64, or 1/4 to 3/4 inch) sets the diameters from the hole_sizes spec pack (Standard Library/Specs/hole_sizes.json). kind simple is the clearance hole for the size (fit normal or close), counterbore adds the cap-screw counterbore, counterdrill the same width and depth made by a bigger drill (a 118 degree step down to the hole), countersink the 90 degree countersink, tapped drills the tap drill (the thread is recorded in the part's Holes property, which the bill of materials lists). depth 0 goes right through, otherwise the hole is blind to that depth. diameter, when not 0, replaces the table's bore. In a sheet-metal part a through hole is carried through bends into the flat pattern. fit is normal or close (clearance), or a reamed fit from the hole_fits pack such as H7: the hole is the nominal size (the size, or diameter) to its tolerance, made by drilling under size and reaming. point is flat, 118 or 135: the drill point on the bottom of a blind hole. spot is none, 90 or 120: a spot drill of that point angle first, so the drill does not wander. plated is no or yes: a plated hole goes in its own Excellon file (_PTH). slotLength, when not 0, makes a slot of the hole width and that length end to end (kind simple), running slotAngle from the face's X direction; the Excellon file routes it with G85. head is the screw the counterbore is sized for: socket (ISO 4762 cap screw, the default), button (ISO 7380), low head (DIN 7984) or hex (ISO 4017 bolt); headGap sinks the head that much deeper. cboreDiameter, cboreDepth, csinkDiameter and csinkAngle, when not 0, replace the table's counterbore and countersink (angle 0 = 90 degrees). edgeAt (two picks on straight edges of the face) and edgeDistances (two lengths) place the hole on the face picked by at, that far in from each edge. upToAt (a pick on a flat face of the solid) drills until the hole reaches that face: the depth is worked out. easeOut standard or short drills a blind tapped hole past its thread by the thread runout (DIN 76-1: 2.5 or 1.25 pitches), so the tap can cut the full thread to depth. positions (points: picks on the face, or the points of Sketch points) puts the same hole at each of them as well as at at, in one feature. nearSink, when not 0, is the width of a 90 degree countersink opening the top of the hole; farSink one where a through hole comes out. pipeThread (a name of the pipe_threads spec pack: NPT, R for BSPT taper, G for BSPP parallel, 1/16 to 2 inch), when given, makes a tapped pipe-thread hole: its tap drill, reamed to the 1:16 taper over the thread length for NPT and R, the thread named in the Holes property; size is then not used."; useWhen "Use it to drill a standard hole in a flat face, at one point or (positions) at several."; }
  methodSignature {
    value Solid solid source configuration.solid;
    value Point at source configuration.at;
    value String size source configuration.size;
    value String kind source configuration.kind;
    value String fit source configuration.fit;
    value Length depth source configuration.depth;
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter Point at required;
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
    parameter List<Point> edgeAt default [];
    parameter List<Length> edgeDistances default [];
    parameter String pipeThread domain specNames("pipe_threads", "optional") default "";
    parameter List<Point> upToAt default [];
    parameter String easeOut domain ["none", "standard", "short"] default "none";
    parameter List<Point> positions default [];
    parameter Length nearSink domain [0 m,0.5 m] default 0 m;
    parameter Length farSink domain [0 m,0.5 m] default 0 m;
  }
  algorithm {
    operation holeWizard;
  }
}
