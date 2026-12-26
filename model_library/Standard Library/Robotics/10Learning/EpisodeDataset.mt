MT EpisodeDataset {
  descriptor { role Declaration; }
  about {
    summary "Recorded tries of a robot program, each with the work put down a little differently: states, actions, tool path and whether it worked.";
    concepts {
      Robotics.Learning;
    }
  }

  parameters {
    parameter Integer episodes domain [1, 10000] default 20;
    parameter Length spread domain [0 mm, 1000 mm] default 20 mm;
    parameter String format domain ["parquet", "jsonl"] default "parquet";
  }

}
