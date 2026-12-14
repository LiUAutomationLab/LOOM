MT FlightPerformance extends Analysis.Fluids.FlowAnalysis {
  descriptor { role Declaration; }
  naturalLanguage {
    summary "How far and how well a glider flies from a launch: speed, angle, height and elevator, flown for a time, with the distance, height lost and landing it gives.";
    concepts {
      Analysis.FlowAnalysis;
    }
  }

  configuration {
    parameter Angle angle domain [-60 deg, 80 deg] default 5 deg;
    parameter Length height domain [0.1 m, 100 m] default 1.6 m;
    parameter Angle elevator domain [-15 deg, 25 deg] default 3 deg;
    parameter Time duration domain [1 s, 60 s] default 20 s;
  }

}
