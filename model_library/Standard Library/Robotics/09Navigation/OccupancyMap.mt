MT OccupancyMap {
  descriptor { role Declaration; }
  about {
    summary "The floor plan of a model as a grid of free and taken squares, cut at the heights a mobile robot meets.";
    concepts {
      Robotics.Navigation;
    }
  }

  parameters {
    parameter Length cell domain [5 mm, 1000 mm] default 50 mm;
    parameter Length low domain [0 mm, 5000 mm] default 50 mm;
    parameter Length high domain [0 mm, 5000 mm] default 1500 mm;
  }

}
