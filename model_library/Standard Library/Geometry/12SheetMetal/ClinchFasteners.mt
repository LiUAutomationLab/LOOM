MT ClinchFasteners {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "Self-clinching nuts, studs or standoffs in a sheet: click the sheet where one goes and the hole it needs is drilled, or click in a hole that is there and it and every hole like it gets one. fastener chooses the part from the table (hole size, least sheet thickness and least distance to the edge come from the maker's tables); length is the whole length of a stud or standoff, its part in the sheet included. A hole of another size is refused with the size to make; a sheet that is too thin and a hole too near an edge or bend are warned about. The part stands on the side that was clicked, otherSide puts it on the other. The flush head of a stud or standoff is not drawn."; useWhen "Use it for threads in sheet too thin to tap; for a screw through clearance holes use FastenersInHoles."; }
  outputs {
    output Solid solid;
    output List<Solid> parts;
    output Integer count;
    output Length hole;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter Boolean every default true;
    parameter String fastener domain specNames("clinch_fasteners") default "Nut S-M4-1";
    parameter Length length domain [0 m,0.1 m] default 0 m;
    parameter Boolean otherSide default false;
    parameter String material default "Steel";
  }
  steps {
    operation clinchFasteners;
  }
}
