MT CellCorners<T> {
  descriptor { usage Template; }
  about { summary "Ordered corners and integer addresses of every cell in a rectangular point/item grid. No wrapping or duplicated boundary cells."; useWhen "Use it to extract the four corner items and their integer addresses from a rectangular grid."; }
  outputs {
    value List<List<T>> grid source parameters.grid;
    output List<T> corner00 source steps.corner00;
    output List<T> corner10 source steps.corner10;
    output List<T> corner01 source steps.corner01;
    output List<T> corner11 source steps.corner11;
    output List<List<Integer>> addresses source steps.addresses;
  }
  parameters { parameter List<List<T>> grid required; }
  steps {
    check count(inputs.grid) >= 2;
    let Integer columns = count(inputs.grid[0]);
    check columns >= 2;
    for each row in inputs.grid { check count(row) == columns; }
    let List<T> corner00 = [];
    let List<T> corner10 = [];
    let List<T> corner01 = [];
    let List<T> corner11 = [];
    let List<List<Integer>> addresses = [];
    for each row in range(count(inputs.grid) - 1) {
      for each column in range(columns - 1) {
        append inputs.grid[row][column] to corner00;
        append inputs.grid[row+1][column] to corner10;
        append inputs.grid[row][column+1] to corner01;
        append inputs.grid[row+1][column+1] to corner11;
        append [row,column] to addresses;
      }
    }
  }
}
