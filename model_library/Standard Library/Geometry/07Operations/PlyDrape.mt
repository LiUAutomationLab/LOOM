MT PlyDrape {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "One ply of woven cloth laid on a face, and the flat shape to cut for it. The cloth is taken as a net of threads that do not stretch and turn where they cross. It starts at the point at (empty: the middle of the face), with the fibres along the direction dx, dy, dz turned by angle, the angle of the ply. You get the net on the face, coloured by how much the cloth shears (blue none, red past lockingAngle), the flat ply as a thin sheet with its holes, its outline as a profile, the largest shear and the flat area. A flat face, a cylinder and a cone roll out exactly, with no shear; other faces are read from the net, as closely as its cells allow. A tube or cone that goes all the way round is cut open along the line where its face closes on itself. lockingAngle is where a cloth begins to wrinkle: 40 degrees is typical of a woven cloth, not a value of your material, so take it from a test or the data sheet. cell is the size of a cell of the net, 0 for about 1200 cells. One face at a time. A face the cloth cannot follow is refused, and the message says where. Forces, friction, thickness and stretch are not taken in."; useWhen "Use it to see whether a ply can be laid on a curved face without wrinkles, and to cut it."; }
  outputs {
    output Solid solid;
    output Surface net;
    output ClosedProfile profile;
    output Angle maxShear;
    output Area area;
  }
  parameters {
    parameter Surface surface required;
    parameter List<Point> at default [];
    parameter Real dx domain [-1000,1000] default 1;
    parameter Real dy domain [-1000,1000] default 0;
    parameter Real dz domain [-1000,1000] default 0;
    parameter Angle angle domain [-180 deg,180 deg] default 0 deg;
    parameter Angle lockingAngle domain [1 deg,85 deg] default 40 deg;
    parameter Length cell domain [0 m,10 m] default 0 mm;
    parameter Length thickness domain [0.000001 m,0.1 m] default 0.25 mm;
  }
  steps {
    operation plyDrape;
  }
}
