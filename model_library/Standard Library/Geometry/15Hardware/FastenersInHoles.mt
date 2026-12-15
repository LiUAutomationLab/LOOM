MT FastenersInHoles {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Screws for holes that go through the parts of an assembly, read from the holes: click one hole (holeAt on holeSolid) and give the parts it goes through, and that hole and every like hole of the part gets a screw, its washers and its nut. size auto takes the biggest screw whose ISO 273 close clearance hole goes into the holes, or the size of the thread when the last part is tapped; the screw then goes into that part and takes no nut. The length is the shortest standard one that stands pastNut pitches past the nut, or has engagement screw diameters in the thread; it follows the parts when they get thicker. The head goes at the end nearest the click, away from a tapped part, into a counterbore or countersink. head auto is a countersunk screw (ISO 10642) in a countersunk hole and a socket head screw (ISO 4762) elsewhere. With no click every hole of the first part that goes on into another part is filled. grade and coating go on the part numbers."; useWhen "Use it in an assembly to screw parts together through holes that are there already; for one screw of a size you choose use FastenerInHole, to drill the holes first use HoleThroughParts."; }
  outputs {
    value Solid holeSolid source parameters.holeSolid optional;
    output List<Solid> parts;
    output Integer count;
  }
  parameters {
    parameter List<Solid> joined required;
    parameter Solid holeSolid optional;
    parameter List<Point> holeAt default [];
    parameter Boolean every default true;
    parameter String size domain ["auto", "M3", "M4", "M5", "M6", "M8", "M10", "M12", "M16", "M20"] default "auto";
    parameter String head domain ["auto", "socket head", "hex head", "countersunk", "button head"] default "auto";
    parameter String washers domain ["auto", "both", "under the head", "under the nut", "none"] default "auto";
    parameter String nut domain ["auto", "hex nut", "lock nut", "none"] default "auto";
    parameter Real pastNut domain [0,20] default 1;
    parameter Real engagement domain [0.5,5] default 1;
    parameter String grade domain ["", "4.6", "5.8", "8.8", "10.9", "12.9", "A2-50", "A2-70", "A4-70", "A4-80"] default "";
    parameter String coating default "";
    parameter String material default "Steel";
  }
  steps {
    operation fastenersInHoles;
  }
}
