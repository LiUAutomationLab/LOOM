MT MobileRoute {
  descriptor { role Declaration; }
  about {
    summary "The way a round mobile robot drives between stops on a floor map, and how a two-wheel base follows it.";
    concepts {
      Robotics.Navigation;
    }
  }

  parameters {
    parameter Length radius domain [10 mm, 5000 mm] default 300 mm;
    parameter Length margin domain [0 mm, 5000 mm] default 200 mm;
    parameter Speed speed domain [0.01 m/s, 10 m/s] default 0.8 m/s;
    parameter Boolean roundTrip default false;
  }

}
