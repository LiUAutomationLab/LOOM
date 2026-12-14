MT TopologyOptimise {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Topology optimisation, as the generative and topology tools of other CAD programs: the stiffest shape inside the design space solid that keeps fraction of it (0.3 keeps 30 %), for the supports and loads given. fixedAt picks the faces that are held (a point on each); loadsAt picks the faces that are pushed or pulled (a point on each), each taking the force fx, fy, fz spread over it. The space is divided into cells (cells along its longest side) and solved with the SIMP method for iterations steps; the kept cells are joined into one solid and smoothed (smooth passes). The shape does not depend on the material or the size of the force, only on its direction. A finer grid (more cells) gives finer members and takes longer (40 cells: some seconds to a minute)."; useWhen "Use it to find where material is needed in a bracket, a lever, a mount or a frame part before designing it, or to lighten a part while keeping it stiff."; }
  methodSignature {
    values configuration;
    output Solid solid;
  }
  configuration {
    parameter Solid solid required;
    parameter List<Point> fixedAt required;
    parameter List<Point> loadsAt required;
    parameter Real fx default 0;
    parameter Real fy default 0;
    parameter Real fz default -1;
    parameter Real fraction domain [0.02,0.95] default 0.3;
    parameter Integer cells domain [6,80] default 30;
    parameter Integer iterations domain [1,200] default 40;
    parameter Integer smooth domain [0,50] default 3;
  }
  algorithm {
    operation topologyOptimise;
  }
}
