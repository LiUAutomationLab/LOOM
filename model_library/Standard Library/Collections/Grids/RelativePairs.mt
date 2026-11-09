MT RelativePairs<T> {
  descriptor { usage Template; }
  naturalLanguage { summary "Select corresponding grid items at an explicit row and column offset. Out-of-grid neighbors are excluded, never wrapped."; }
  methodSignature {
    input List<List<T>> grid source configuration.grid;
    input Integer rowOffset source configuration.rowOffset;
    input Integer columnOffset source configuration.columnOffset;
    output List<T> first source algorithm.first;
    output List<T> second source algorithm.second;
    output List<List<Integer>> addresses source algorithm.addresses;
    output List<List<Integer>> neighborAddresses source algorithm.neighborAddresses;
  }
  configuration {
    parameter List<List<T>> grid required;
    parameter Integer rowOffset default 1;
    parameter Integer columnOffset default 1;
  }
  algorithm {
    let List<T> first = [];
    let List<T> second = [];
    let List<List<Integer>> addresses = [];
    let List<List<Integer>> neighborAddresses = [];
    for each row in range(count(inputs.grid)) {
      for each column in range(count(inputs.grid[row])) {
        let Integer nextRow = row + inputs.rowOffset;
        let Integer nextColumn = column + inputs.columnOffset;
        if nextRow >= 0 and nextRow < count(inputs.grid) {
          if nextColumn >= 0 and nextColumn < count(inputs.grid[nextRow]) {
            append inputs.grid[row][column] to first;
            append inputs.grid[nextRow][nextColumn] to second;
            append [row,column] to addresses;
            append [nextRow,nextColumn] to neighborAddresses;
          }
        }
      }
    }
  }
}
