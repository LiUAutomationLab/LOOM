MT WallBend {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Native sheet-metal bend between two walls, as CATIA's Bend: wall is a flat plate of its own (a box, an extrude, any outline with holes), one sheet thickness thick, standing on an edge of sheet with its inside face through the line where the two would meet sharp; it is joined to the sheet by a true bend of the sheet's radius (or bendRadius). The sheet is cut back to where the bend starts and the wall to where it ends, the wall keeps its own outline, and it unfolds like a flange. Put the point at on the sheet edge, on the face the wall stands toward. The wall may be narrower than the edge (a relief is cut beside it) but not wider; 1 to 135 degrees."; useWhen "Use it when a wall was drawn as a separate plate meeting the sheet at a sharp corner and needs a real bend."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid sheet required;
    parameter Solid wall required;
    parameter Point at required;
    parameter Length bendRadius domain [0 m,0.5 m] default 0 m;
    parameter String relief domain ["rectangular", "round", "none"] default "rectangular";
  }
  algorithm {
    operation sheetWallBend;
  }
}
