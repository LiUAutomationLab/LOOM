MT SheetCorner {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "The corner between two separate sheets, such as two panels of a box: click the broad face of one wall, then of the other. The edge of each is run on or cut back to the corner where the walls meet, cut square. kind first covers runs the first over the end of the second, second covers the other way, corner to corner stops both at the inside of the other for a weld; gap is the room left between them. Both stay parts of their own and each flat pattern has its new edge."; useWhen "Use it when the panels are separate parts; for two flanges of one sheet use ClosedCorner."; }
  outputs {
    output Solid first;
    output Solid second;
  }
  parameters {
    parameter Solid solid required;
    parameter Point faceA required;
    parameter Solid other required;
    parameter Point faceB required;
    parameter String kind domain ["first covers", "second covers", "corner to corner"] default "first covers";
    parameter Length gap domain [0 m,0.05 m] default 0.1 mm;
  }
  steps {
    operation twoSheetCorner;
  }
}
