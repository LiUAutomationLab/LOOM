// Is this an open file with nothing in it yet, rather than one whose build failed or whose bodies are hidden? Then the 3D view shows the grid and the
// origin instead of "No geometry available" (hand-built assembly GAP-042).
export const emptyFile = ({ drawn, loading, evaluated, modules, hidden, failed }) => !drawn && !loading && Boolean(evaluated) && Array.isArray(modules) && modules.length === 0 && !hidden && !failed;
