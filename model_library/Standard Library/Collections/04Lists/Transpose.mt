MT Transpose<T> {
  descriptor { usage Template; }
  naturalLanguage { summary "Flip a rectangular list of rows into columns. Ragged rows fail explicitly; no padding, repeat-last or flattening."; useWhen "Use it to swap rows and columns in a rectangular list, for example to read data by column instead of row."; }
  methodSignature {
    value List<List<T>> rows source configuration.rows;
    output List<List<T>> columns source algorithm.columns;
  }
  configuration { parameter List<List<T>> rows required; }
  algorithm {
    let List<List<T>> columns = [];
    if count(inputs.rows) > 0 {
      let Integer width = count(inputs.rows[0]);
      for each row in inputs.rows { check count(row) == width; }
      for each columnIndex in range(width) {
        let List<T> column = [];
        for each row in inputs.rows { append row[columnIndex] to column; }
        append column to columns;
      }
    }
  }
}
