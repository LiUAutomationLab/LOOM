MT FrameConstructor {
  descriptor { role Interface; }
  contract {
    interface Method build {
      input Length width;
      input Length height;
      input Length faceWidth;
      input Length depth;
      input Length gauge;
      output List<Solid> solids;
    }
  }
}
