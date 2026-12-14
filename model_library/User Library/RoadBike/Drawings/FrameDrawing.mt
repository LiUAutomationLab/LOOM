MT FrameDrawing {
  descriptor {
    role Document; profile draw; genre description;
    id "FRAME"; title "Frame"; revision A; status draft; date "2026-11-26";
    drawnBy ""; approvedBy ""; documentType "Weldment drawing";
  }
  about { object RoadBike.library.Frame; level type; }
  naturalLanguage { summary "Weldment drawing of the welded frame: its members with the bill of materials and cut list, every weld with its ISO 2553 symbol and the weld table, and its overall sizes."; }
  sheet { size auto; standard ISO; projection first; scale auto; template TitleBlock.ISO7200; units mm; generalTolerance "ISO 2768-m"; hidden on; }
  part { material from subject; mass from subject; }
  views { view V1 front; view V2 top; view V3 left; view V4 iso; }
  annotations { dimensions overall; }
  notes { note "Remove all burrs and break sharp edges."; note "TIG welds, filler 4043; all welds 3 mm fillet unless stated."; note "Head tube, seat tube and BB shell bored after welding."; }
}
