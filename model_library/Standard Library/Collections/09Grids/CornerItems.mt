MT CornerItems<T> {
  descriptor { usage Template; }
  naturalLanguage { summary "Four ordered outer grid corners: 00, last-row/0, last-row/last-column, 0/last-column. Requires a rectangular grid with at least two rows and columns."; useWhen "Use it to retrieve the four outer corners of a grid, for individual cell corners use CellCorners."; }
  methodSignature {
    value List<List<T>> grid source configuration.grid;
    output List<T> items source algorithm.items;
  }
  configuration { parameter List<List<T>> grid required; }
  algorithm {
    check count(inputs.grid) >= 2;
    let Integer lastRow = count(inputs.grid) - 1;
    let Integer lastColumn = count(inputs.grid[0]) - 1;
    check lastColumn >= 1;
    for each row in inputs.grid { check count(row) == lastColumn + 1; }
    let List<T> items = [inputs.grid[0][0], inputs.grid[lastRow][0], inputs.grid[lastRow][lastColumn], inputs.grid[0][lastColumn]];
  }
}
