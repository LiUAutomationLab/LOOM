MT RoadBikeDrawing {
  descriptor {
    role Document; profile draw; genre description;
    id "ROADBIKE"; title "RoadBike"; revision A; status draft; date "2026-11-26";
    drawnBy ""; approvedBy ""; documentType "Assembly drawing";
  }
  about { object RoadBike.RoadBike; level type; }
  naturalLanguage { summary "General assembly drawing of the road bike: side and isometric views, overall sizes, and the bill of materials with a balloon on every line."; }
  sheet { size auto; standard ISO; projection first; scale auto; template TitleBlock.ISO7200; units mm; generalTolerance "ISO 2768-m"; hidden off; }
  part { material from subject; mass from subject; }
  views { view V1 front; view V4 iso; sections none; details none; }
  annotations { dimensions overall; interfaces off; bom components; }
  notes { note "Tightening torques: see the assembly sequence on drawing ROADBIKE-EXP."; }
}
