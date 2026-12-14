MT MoveFace {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Move face (translate or rotate): the faces at names (points on them; pick them in the 3D view) are moved by dx, dy, dz (mode translate) or turned by angle about the axis line (mode rotate), and the solid follows. The faces of a feature (a hole, a pocket, a slot, a boss) move as that feature: a hole picked by its wall and moved 10 mm along X is drilled 10 mm further along, the old place filled. One flat face of the body itself moves as its plane, the solid extended or cut back to it: a top face lifted 5 mm adds 5 mm, a side face turned 10 deg about one of its edges leans the side. For moving faces along their own normals use Offset face; for one face pushed or pulled, Press pull."; useWhen "Use it to move or tilt existing faces of a solid, or to move a hole or boss as a feature, without editing the feature that made them."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter String mode domain ["translate", "rotate"] default "translate";
    parameter Length dx domain [-10 m,10 m] default 0 mm;
    parameter Length dy domain [-10 m,10 m] default 0 mm;
    parameter Length dz domain [-10 m,10 m] default 0 mm;
    parameter Line axis optional;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
  }
  algorithm {
    operation moveFace;
  }
}
