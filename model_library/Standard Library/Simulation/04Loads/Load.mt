MT Load {
  descriptor { role Declaration; }
  about {
    summary "One load on a design: a force and a moment at a point, on a picked face, or spread along a member.";
    concepts {
      Simulation.Load;
    }
  }

  parameters {
    parameter String kind domain ["point", "face", "line"] default "point";
    parameter List<Length> at default [];
    parameter List<Real> force default [0, 0, 0];
    parameter List<Real> moment default [0, 0, 0];
    parameter List<Real> normal default [];
    parameter Length reach domain [0 m, 10 m] default 0 m;
    parameter List<Length> along default [];
  }

}
