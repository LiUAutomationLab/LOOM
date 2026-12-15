MT PipeTee {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A tee at a point on a header: the header runs along (headerDx, headerDy, headerDz) through at, headerLength long (0 means three diameters), and a branch leaves along (branchDx, branchDy, branchDz), branchLength long (0 means two diameters), at about a right angle. The branch has its own branchDiameter and branchWall; a branch larger than the header is refused (the branch table: no branch bigger than its header). The tee is a hollow solid with three ports, header1, header2 and branch, so Pipe route runs connect to it with Port in. header is the pipe or pipes the tee stands on, and the header output is the same pipes with the one that passes through at ended at each side of the tee: show it in place of them. With no header given the pipes are left as they are. Part number TEE header x branch is in the bill of materials."; useWhen "Use it to add a branch at a specific point on a straight header, defining directions and diameters directly."; }
  outputs {
    output Solid solid;
    output List<Solid> header;
  }
  parameters {
    parameter Point at required;
    parameter Real headerDx domain [-1,1] default 1;
    parameter Real headerDy domain [-1,1] default 0;
    parameter Real headerDz domain [-1,1] default 0;
    parameter Real branchDx domain [-1,1] default 0;
    parameter Real branchDy domain [-1,1] default 1;
    parameter Real branchDz domain [-1,1] default 0;
    parameter Length outsideDiameter domain [0.001 m,1 m] default 0.0603 m;
    parameter Length wall domain [0 m,0.1 m] default 0.00365 m;
    parameter Length branchDiameter domain [0.001 m,1 m] default 0.0337 m;
    parameter Length branchWall domain [0 m,0.1 m] default 0.00325 m;
    parameter Length headerLength domain [0 m,5 m] default 0 m;
    parameter Length branchLength domain [0 m,5 m] default 0 m;
    parameter String material default "Steel";
    parameter List<Solid> header default [];
    parameter String colour default "";
  }
  steps {
    operation pipeTee;
  }
}
