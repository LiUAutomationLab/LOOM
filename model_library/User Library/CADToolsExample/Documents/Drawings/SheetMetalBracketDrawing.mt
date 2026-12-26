MT SheetMetalBracketDrawing {
  descriptor {
    role Document; profile draw; genre description;
    id "SHEETMETALBRACKET"; title "Tray guide bracket"; revision A; status draft; date "2026-12-24";
    drawnBy ""; approvedBy "";
  }
  about { summary "Detail drawing of SheetMetalBracket."; object CADToolsExample.Parts.Made.SheetMetalBracket; level type; }
  sheet { size auto; standard ISO; projection first; scale auto; template TitleBlock.ISO7200; units mm; generalTolerance "ISO 2768-m"; hidden on; }
  part { material from subject; mass from subject; }
  views { view V1 front; view V2 top; view V3 left; view V4 iso; }
  notes { note "Remove all burrs and break sharp edges."; }
}
