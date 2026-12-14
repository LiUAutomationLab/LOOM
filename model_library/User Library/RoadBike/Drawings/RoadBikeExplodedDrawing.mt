MT RoadBikeExplodedDrawing {
  descriptor {
    role Document; profile draw; genre description;
    id "ROADBIKE-EXP"; title "RoadBike - exploded view and assembly sequence"; revision A; status draft; date "2026-11-27";
    drawnBy ""; approvedBy ""; documentType "Assembly drawing";
  }
  about { object RoadBike.RoadBike; level type; }
  naturalLanguage { summary "Exploded view of the bike with a balloon for every component and bought item, the component bill of materials and the assembly sequence: each component in the order the assembly places it, the joint that places it and the screws that hold it."; }
  sheet { size A1; standard ISO; projection first; scale 1:20; template TitleBlock.ISO7200; units mm; generalTolerance "ISO 2768-m"; hidden off; }
  part { material from subject; mass from subject; }
  views { view V1 front; view V5 exploded; sections none; details none; }
  annotations { dimensions none; interfaces off; bom components; sequence on; }
  notes { note "Hoses and cables are left out of the exploded view: route them as on the general assembly drawing."; }
}
