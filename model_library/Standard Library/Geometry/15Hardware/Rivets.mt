MT Rivets {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Solid or blind rivets through two or more sheets: click the sheet where one goes, on the side of its head, and the hole is drilled through every sheet under it; or click in a hole that is there and it and every hole like it gets one. The stack is measured at each hole: a blind rivet gets the length whose grip range holds it (ISO 15977), a solid one (DIN 660, DIN 661) the length its formed head needs. Each rivet is drawn as it sits after setting and is a part of its own. A gap between the sheets and a hole too near an edge are warned about; a stack no rivet holds is refused with the numbers."; useWhen "Use it to join sheets that are not welded; blind rivets where only one side can be reached."; }
  outputs {
    output List<Solid> sheets;
    output List<Solid> parts;
    output Integer count;
  }
  parameters {
    parameter List<Solid> joined required;
    parameter List<Point> at required;
    parameter Boolean every default true;
    parameter String kind domain ["blind", "round head", "countersunk"] default "blind";
    parameter String rivet domain specNames("rivets", "optional") default "";
    parameter String material default "Aluminium 6061";
  }
  steps {
    operation rivets;
  }
}
