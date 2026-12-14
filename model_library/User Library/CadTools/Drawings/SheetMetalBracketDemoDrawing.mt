MT SheetMetalBracketDemoDrawing {
  descriptor {
    role Document; profile draw; genre description;
    id "SHEETMETALBRACKETDEMO"; title "SheetMetalBracketDemo"; revision A; status draft; date "2026-11-12";
    drawnBy ""; approvedBy "";
  }
  about { object CadTools.SheetMetalBracketDemo; level type; }
  naturalLanguage { summary "Detail drawing of SheetMetalBracketDemo."; }
  sheet { size auto; standard ISO; projection first; scale auto; template TitleBlock.ISO7200; units mm; generalTolerance "ISO 2768-m"; hidden on; }
  part { material from subject; mass from subject; }
  views { view V1 front; view V2 top; view V3 left; view V4 iso; }
  notes { note "Remove all burrs and break sharp edges."; }
}
