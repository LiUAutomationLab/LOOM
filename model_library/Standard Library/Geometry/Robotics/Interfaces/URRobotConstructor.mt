MT URRobotConstructor {
  descriptor { role Interface; }
  contract {
    interface Method construct {
      input Length item;
      output URRobotSpec result;
    }
  }
}
