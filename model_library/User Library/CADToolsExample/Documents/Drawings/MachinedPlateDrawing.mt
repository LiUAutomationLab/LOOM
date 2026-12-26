MT MachinedPlateDrawing {
  descriptor {
    role Document; profile draw; genre description;
    id "MACHINEDPLATE"; title "Machined plate"; revision A; status draft; date "2026-12-24";
    drawnBy ""; approvedBy "";
  }
  about { summary "Detail drawing of MachinedPlate."; object CADToolsExample.Parts.Made.MachinedPlate; level type; }
  sheet { size auto; standard ISO; projection first; scale auto; template TitleBlock.ISO7200; units mm; generalTolerance "ISO 2768-m"; hidden on; }
  part { material from subject; mass from subject; }
  views { view V1 front; view V2 top; view V3 left; view V4 iso; }
  notes { note "Break all sharp edges 0.2 mm."; }
}
