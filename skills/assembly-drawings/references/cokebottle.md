# assembly-drawings: Worked assembly: the CokeBottle

`model_library/User Library/CokeBottle/CokeBottle.mt`: the glass is the base; the cola is made from its inside; the seal and the crown
are drawn at their own origins and put on the lip by RigidJoints. Its file in `Drawings/` is an older detail-style drawing (four views,
`dimensions auto`): it sizes every flute of the glass, which is the part drawing's job. Its assembly drawing:

```
MT CokeBottleAssemblyDrawing {
  descriptor {
    role Document; profile draw; genre description;
    id "COKEBOTTLE-GA"; title "CokeBottle"; revision A; status draft; date "2026-12-07";
    drawnBy ""; approvedBy ""; documentType "Assembly drawing";
  }
  about { object CokeBottle.CokeBottle; level type; }
  naturalLanguage { summary "Assembly drawing of CokeBottle: glass, cola, liner and crown."; }
  sheet { size auto; standard ISO; projection first; scale auto; template TitleBlock.ISO7200; units mm; generalTolerance "ISO 2768-m"; hidden off; }
  part { material from subject; mass from subject; }
  views { view V1 front; view V4 exploded; sections none; details none; }
  annotations { dimensions overall; bom components; sequence on; }
  notes { note "Crown crimped onto the liner on the glass lip."; }
}
```

It draws on A3 at 1:1 (the exploded view 1:5) with: the envelope 56.1 x 188; BILL OF MATERIALS 1 Glass (Glass), 2 Cola (Water),
3 Seal (Polyethylene), 4 Crown (Steel), one QTY each, with masses; balloons 1-4 on the exploded view; INTERFACES 1-3 contact, 3-4
contact, 1-2 gap 0.05 mm, **1-4 interference 0.2 mm3** (also a sheet warning: the crown's skirt cuts into the glass, a model fault the
drawing found), mate rows "3 offset 0 mm" and "4 offset 0.8 mm" (the crown seated one liner thickness up); ASSEMBLY SEQUENCE
Glass, Cola, Seal on lip (rigid joint), Crown on seal (rigid joint). Inside the glass the seal and crown sit on the lip; the
section that would show them is the first gap below.
