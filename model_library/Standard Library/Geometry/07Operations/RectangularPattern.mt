MT RectangularPattern {
  descriptor { version "0.1"; usage Template; implementation Primitive; }
  naturalLanguage { summary "Rectangular pattern: a two-way grid of copies of a solid, countA along the first step (dxA, dyA, dzA) and countB along the second (dxB, dyB, dzB). skip lists places to leave empty as 'column,row' counting from 1 (the original is '1,1'), for example ['2,2', '3,1']. skipInstances leaves places out by instance number instead, the way LinearPattern's skip does: row by row, the original is 0 and cannot be skipped, so 3 columns x 2 rows number 0 1 2 / 3 4 5 and skipInstances [4] leaves out the middle of the second row. Both may be used together. The copies are one multi-body result, or one solid when join is on (copies that touch or overlap are fused). count is how many copies there are. alignment left (the default) keeps the original as the first place of each direction; centre centres the grid on it; right makes it the last. reverse runs both directions the other way."; useWhen "Use it to place a solid in a two-way grid; for a single row use LinearPattern, for a ring use CircularPattern."; }
  methodSignature {
    values configuration;
    output Solid solid;
    output Integer count;
  }
  configuration {
    parameter Solid solid required;
    parameter Length dxA default 20 mm;
    parameter Length dyA default 0 m;
    parameter Length dzA default 0 m;
    parameter Integer countA domain [1,256] default 3;
    parameter Length dxB default 0 m;
    parameter Length dyB default 20 mm;
    parameter Length dzB default 0 m;
    parameter Integer countB domain [1,256] default 2;
    parameter List<String> skip default [];
    parameter List<Integer> skipInstances default [];
    parameter Boolean join default false;
    parameter String alignment domain ["left", "centre", "right"] default "left";
    parameter Boolean reverse default false;
  }
  algorithm {
    operation rectangularPattern;
  }
}
