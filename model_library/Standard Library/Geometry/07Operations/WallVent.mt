MT WallVent {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  about { summary "A vent through any wall, flat or a little curved: a round or rectangular area cut away with ribs left standing. Click the wall where the middle goes. A round vent has ribs across its middle and rings round it; a rectangle has ribs along its length and bars across (rings). length is the diameter or the length. openArea is what stays open, also written on the part. Only the wall clicked is cut."; useWhen "Use it for an air grille in a plastic or solid wall. For sheet metal use Vent."; }
  outputs {
    output Solid solid;
    output Area openArea;
  }
  parameters {
    parameter Solid solid required;
    parameter List<Point> at required;
    parameter String shape domain ["round", "rectangle"] default "round";
    parameter Length length domain [0.5 mm,10 m] default 40 mm;
    parameter Length width domain [0 m,10 m] default 25 mm;
    parameter Integer ribs domain [0,60] default 3;
    parameter Length ribWidth domain [0.05 mm,1 m] default 2 mm;
    parameter Integer rings domain [0,60] default 1;
    parameter Length ringWidth domain [0.05 mm,1 m] default 2 mm;
    parameter Angle angle domain [-360 deg,360 deg] default 0 deg;
  }
  steps {
    operation plasticVent;
  }
}
